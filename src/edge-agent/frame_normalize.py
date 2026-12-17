"""Frame the application inside a monitor capture (ADR 0001, 0071).

The OS window bounds narrow the search when available. Automatic capture
lets the DINOv3 screen head inspect that window or the entire monitor.
Manual captures and routers without a screen head can also use a uniform
desktop background to recover the application bounds. An unchanged frame
tells the worker that no window could be framed.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from PIL import Image, ImageChops

# Rect in coordinate dello schermo virtuale, come le restituisce GetWindowRect.
Rect = Tuple[int, int, int, int]

# Windows desktop / taskbar surfaces: never an application window.
SHELL_WINDOW_CLASSES: frozenset[str] = frozenset({
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
})


def is_shell_window(class_name: str) -> bool:
    """Return True when `class_name` belongs to the Windows desktop or taskbar."""
    return class_name in SHELL_WINDOW_CLASSES


@dataclass(frozen=True)
class CaptureWindow:
    hwnd: int
    pid: int
    title: str = field(repr=False)
    rect: Rect
    class_name: str = ""

    @property
    def identity(self) -> tuple[int, int, str]:
        return self.hwnd, self.pid, self.title

    @property
    def is_shell(self) -> bool:
        return is_shell_window(self.class_name)


@lru_cache(maxsize=1)
def _capture_window_api() -> Any:
    import ctypes
    from ctypes import wintypes as w

    api = ctypes.WinDLL("user32", use_last_error=True)
    signatures = (
        ("GetForegroundWindow", [], w.HWND),
        ("WindowFromPoint", [w.POINT], w.HWND),
        ("GetAncestor", [w.HWND, w.UINT], w.HWND),
        ("GetWindowRect", [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL),
        ("GetWindowThreadProcessId", [w.HWND, ctypes.POINTER(w.DWORD)], w.DWORD),
        ("GetWindowTextW", [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int),
        ("GetClassNameW", [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int),
    )
    for name, args, result in signatures:
        fn = getattr(api, name)
        fn.argtypes, fn.restype = args, result
    return api


def _window_class_name(api: Any, hwnd: int) -> str:
    import ctypes

    buf = ctypes.create_unicode_buffer(256)
    length = api.GetClassNameW(hwnd, buf, len(buf))
    return buf.value if length > 0 else ""


def covers_monitor(rect: Rect, monitor: Dict[str, int]) -> bool:
    """Whether a window shows on this monitor, beyond the invisible border a maximized neighbour reaches into it."""
    left, top, right, bottom = rect
    width = min(monitor["left"] + monitor["width"], right) - max(monitor["left"], left)
    height = min(monitor["top"] + monitor["height"], bottom) - max(monitor["top"], top)
    return min(width, height) >= _MIN_CROP_SIDE


def window_clipped_sides(rect: Rect, monitor: Dict[str, int]) -> tuple[str, ...]:
    """Compare visible OS bounds, before cropping, in virtual desktop coordinates."""
    x, y = monitor.get("left", 0), monitor.get("top", 0)
    clips = (rect[0] < x, rect[1] < y, rect[2] > x + monitor["width"], rect[3] > y + monitor["height"])
    return tuple(side for side, cut in zip(("left", "top", "right", "bottom"), clips) if cut)


def _visible_bounds(hwnd: int, fallback: Rect) -> Rect:
    """Exclude invisible resize borders returned by GetWindowRect on maximized windows."""
    import ctypes
    from ctypes import wintypes as w

    bounds = w.RECT()
    try:
        # DWMWA_EXTENDED_FRAME_BOUNDS, physical screen pixels like mss.
        result = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            w.HWND(hwnd), 9, ctypes.byref(bounds), ctypes.sizeof(bounds))
        if result == 0 and bounds.right > bounds.left and bounds.bottom > bounds.top:
            return (bounds.left, bounds.top, bounds.right, bounds.bottom)
    except (AttributeError, OSError):
        pass
    return fallback


def capture_window(monitor: Dict[str, int]) -> CaptureWindow | None:
    """Sample the active application window on this monitor, regardless of its title."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as w

    try:
        api = _capture_window_api()
        hwnd = api.GetForegroundWindow()
        class_name = _window_class_name(api, hwnd) if hwnd else ""
        rect = w.RECT()
        left, top = monitor["left"], monitor["top"]
        width, height = monitor["width"], monitor["height"]
        if (not hwnd or is_shell_window(class_name)
                or not api.GetWindowRect(hwnd, ctypes.byref(rect))
                or not covers_monitor((rect.left, rect.top, rect.right, rect.bottom), monitor)):
            # Focus may be on a second monitor, the taskbar, or the desktop:
            # inspect the top-level window actually covering the monitor center.
            point = w.POINT(left + width // 2, top + height // 2)
            hwnd = api.GetAncestor(api.WindowFromPoint(point), 2)  # GA_ROOT
            if not hwnd or not api.GetWindowRect(hwnd, ctypes.byref(rect)):
                return None
            class_name = _window_class_name(api, hwnd)
        pid = w.DWORD()
        if not api.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
            return None
        title = ctypes.create_unicode_buffer(1024)
        if pid.value != os.getpid():
            api.GetWindowTextW(hwnd, title, len(title))
        return CaptureWindow(
            hwnd, pid.value, title.value, _visible_bounds(hwnd, (rect.left, rect.top, rect.right, rect.bottom)), class_name
        )
    except OSError:
        return None

# UNCHANGED leaves the whole monitor available to the screen head (ADR 0001, 0071).
# The worker pauses automatic capture when no catalogue page can be framed.
WINDOW_RECT = "window-rect"
CONTENT_RECT = "content-rect"
UNCHANGED = "unchanged"

# Scostamento massimo di luminanza perche' due pixel contino come stesso colore.
_COLOR_TOLERANCE = 24

# Sotto questa dimensione un ritaglio non e' una finestra applicativa.
_MIN_CROP_SIDE = 16

# Margine minimo di sfondo su ogni lato perche' si possa parlare di "finestra
# dentro un desktop": senza margine la finestra riempie il monitor e il frame
# gia' e' l'applicativo.
_MIN_DESKTOP_MARGIN = 8


def crop_to_rect(img: Image.Image, monitor: Dict[str, int], window_rect: Optional[Rect]) -> Image.Image:
    """Ritaglia il frame sul rettangolo della finestra.

    `monitor` e' il dict di mss (left/top/width/height in coordinate dello
    schermo virtuale); `window_rect` e' (left, top, right, bottom) nelle stesse
    coordinate. Se l'intersezione col monitor e' vuota o degenere il frame torna
    invariato: una finestra su un altro monitor non deve produrre un ritaglio.
    """
    if window_rect is None:
        return img

    left, top, right, bottom = window_rect
    x1 = max(0, left - int(monitor.get("left", 0)))
    y1 = max(0, top - int(monitor.get("top", 0)))
    x2 = min(img.width, right - int(monitor.get("left", 0)))
    y2 = min(img.height, bottom - int(monitor.get("top", 0)))

    if x2 - x1 < _MIN_CROP_SIDE or y2 - y1 < _MIN_CROP_SIDE:
        return img

    return img.crop((x1, y1, x2, y2))


def detect_app_rect(img: Image.Image, *, tolerance: int = _COLOR_TOLERANCE) -> Optional[Rect]:
    """Rettangolo della finestra dedotto dallo sfondo uniforme che la circonda.

    Restituisce None quando i quattro angoli non concordano (c'e' altro sul
    desktop, o la finestra e' massimizzata) oppure quando il contenuto tocca un
    bordo del frame: in entrambi i casi non c'e' uno sfondo su cui basarsi.
    """
    rgb = img.convert("RGB")
    w, h = rgb.size
    if w < _MIN_CROP_SIDE or h < _MIN_CROP_SIDE:
        return None

    corners = [
        rgb.getpixel((0, 0)),
        rgb.getpixel((w - 1, 0)),
        rgb.getpixel((0, h - 1)),
        rgb.getpixel((w - 1, h - 1)),
    ]
    reference = corners[0]
    for corner in corners[1:]:
        if max(abs(a - b) for a, b in zip(corner, reference)) > tolerance:
            return None

    background = Image.new("RGB", rgb.size, reference)
    mask = ImageChops.difference(rgb, background).convert("L").point(
        lambda v: 255 if v > tolerance else 0
    )
    bbox = mask.getbbox()
    if bbox is None:
        return None

    x1, y1, x2, y2 = bbox
    if x2 - x1 < _MIN_CROP_SIDE or y2 - y1 < _MIN_CROP_SIDE:
        return None
    margins = (x1, y1, w - x2, h - y2)
    if min(margins) < _MIN_DESKTOP_MARGIN:
        return None

    return bbox


def select_window_rect(
    title_substring: str,
    windows: Iterable[Dict[str, Any]],
    own_pid: int,
) -> Optional[Rect]:
    """Sceglie fra le finestre candidate quella che inquadra l'applicativo.

    Pura di proposito: l'enumerazione di sistema sta in find_window_rect(), qui
    resta la sola decisione, che e' la parte che puo' sbagliare in silenzio.

    Due regole, entrambe nate da difetti osservati:

    1. Le finestre del nostro stesso processo sono escluse. L'agent intitola la
       propria finestra "BPER Edge Agent" (ui/main_window.py) e config.ini cerca
       "BPER": senza questa esclusione l'agent trova se stesso, e siccome un
       ritaglio riuscito ferma normalize_frame() prima del ripiego, a router ed
       estrazione arriva uno screenshot dell'agent.
    2. Fra piu' candidate vince l'area maggiore, non l'ordine di enumerazione.
       L'ordine non e' una prova di niente: una finestra vecchia o in secondo
       piano poteva vincere per caso. La sessione in cui l'operatore lavora e'
       quella grande. E' un arbitraggio, non una validazione: non dimostra che
       la finestra scelta contenga davvero l'applicativo.
    """
    needle = (title_substring or "").strip().lower()
    if not needle:
        return None

    best: Optional[Rect] = None
    best_area = 0
    for win in windows:
        title = str(win.get("title") or "")
        if needle not in title.lower():
            continue
        if win.get("pid") == own_pid:
            continue
        rect = win.get("rect")
        if not rect:
            continue
        left, top, right, bottom = rect
        area = max(0, right - left) * max(0, bottom - top)
        if area <= 0:
            continue
        if area > best_area:
            best, best_area = (left, top, right, bottom), area

    return best


def _enumerate_windows() -> List[Dict[str, Any]]:
    """Finestre visibili con titolo: {title, pid, rect}. Solo Windows."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    out: List[Dict[str, Any]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _visit(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        rect = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append({
            "title": buffer.value,
            "pid": int(pid.value),
            "rect": (rect.left, rect.top, rect.right, rect.bottom),
        })
        return True  # enumerazione completa: la scelta e' di select_window_rect()

    user32.EnumWindows(_visit, 0)
    return out


def find_window_rect(title_substring: str) -> Optional[Rect]:
    """Rect della finestra visibile che meglio corrisponde alla sottostringa.

    Solo Windows, via user32 con ctypes: nessuna dipendenza aggiuntiva. Fuori da
    Windows, senza sottostringa o in caso di qualunque errore restituisce None,
    e la normalizzazione ripiega sul rilevamento da contenuto.
    """
    if not (title_substring or "").strip() or sys.platform != "win32":
        return None
    try:
        return select_window_rect(title_substring, _enumerate_windows(), os.getpid())
    except Exception:  # noqa: BLE001 — la cattura non deve dipendere da user32
        return None


def valid_crop_rect(rect: Optional[Rect], size: Tuple[int, int]) -> Optional[Rect]:
    """Clamp `rect` to `size` and return it when large enough to hold a window, else None."""
    if rect is None:
        return None
    width, height = size
    x1 = max(0, min(width, int(rect[0])))
    y1 = max(0, min(height, int(rect[1])))
    x2 = max(0, min(width, int(rect[2])))
    y2 = max(0, min(height, int(rect[3])))
    if x2 - x1 < _MIN_CROP_SIDE or y2 - y1 < _MIN_CROP_SIDE:
        return None
    return (x1, y1, x2, y2)


_valid_crop_rect = valid_crop_rect


def narrows_monitor(frame_size: tuple[int, int], monitor_size: tuple[int, int]) -> bool:
    """A full-screen host supplies no independent edges for the application inside it."""
    return frame_size[0] < monitor_size[0] or frame_size[1] < monitor_size[1]


def normalize_frame(
    img: Image.Image,
    monitor: Dict[str, int],
    window_rect_provider: Callable[[], Optional[Rect]],
    content_locator: Optional[Callable[[Image.Image, bool], Optional[Rect]]] = None,
    skip_background: bool = False,
) -> Tuple[Image.Image, str]:
    """Frame ritagliato sull'applicativo: finestra dal sistema, poi contenuto.

    Restituisce anche quale strategia ha agito (WINDOW_RECT / CONTENT_RECT /
    UNCHANGED). Il chiamante deve poterlo dire: UNCHANGED lascia passare un frame
    a schermo intero, e le coordinate relative a valle cadono su contenuto
    diverso da quello su cui sono tarate.

    Quando `content_locator` e' fornito, il rettangolo di sistema e' un indizio
    in cui cercare prima (es. browser dentro desktop remoto), e in sua assenza
    il localizzatore ripiega sull'intero monitor quando lo sfondo non e' uniforme.
    """
    try:
        window_rect = window_rect_provider()
    except Exception:  # noqa: BLE001 — un provider di sistema non deve fermare la cattura
        window_rect = None

    if window_rect is not None:
        cropped = crop_to_rect(img, monitor, window_rect)
        # With the automatic screen head, a full-monitor session is the same
        # observation as the monitor. The worker still checks the original
        # bounds separately for clipping across physical screens.
        if cropped is not img and (not skip_background or narrows_monitor(cropped.size, img.size)):
            if content_locator is not None:
                try:
                    inner = valid_crop_rect(content_locator(cropped, True), cropped.size)
                except Exception:  # noqa: BLE001 — un localizzatore fallito non deve fermare la cattura
                    inner = None
                if inner is not None and inner != (0, 0, cropped.width, cropped.height):
                    return cropped.crop(inner), CONTENT_RECT
            return cropped, WINDOW_RECT

    # With `skip_background` the screen head sees the desktop without a background-based crop (ADR 0071).
    content_rect = None if skip_background else detect_app_rect(img)
    if content_rect is not None:
        return img.crop(content_rect), CONTENT_RECT

    if content_locator is not None:
        try:
            located = valid_crop_rect(content_locator(img, False), img.size)
        except Exception:  # noqa: BLE001 — un localizzatore fallito non deve fermare la cattura
            located = None
        if located is not None:
            if located == (0, 0, img.width, img.height):
                return img, CONTENT_RECT
            return img.crop(located), CONTENT_RECT

    return img, UNCHANGED

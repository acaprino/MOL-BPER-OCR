"""Generate an independent synthetic capture test. No fitting or tuning on these cases."""
import argparse
from collections.abc import Iterator
import json
from pathlib import Path
import threading
from http.server import ThreadingHTTPServer

from desktop_cases import case
from plan import SCREENS, eligible


# Each case has a different identity, seed and application window.
PROFILES = (
    (0, "reference", (1920, 1080), 311, None),
    (5, "maximized", (1440, 1120), 412, None),
    (10, "free", (1920, 1080), 283, None),
    (3, "maximized", (1536, 1040), 274, None),
    (4, "free", (2560, 1440), 424, (345, 114, 1625, 1139)),
    (1, "free", (2880, 1620), 515, (1050, 160, 2586, 1250)),
    (2, "panel", (2160, 1200), 106, None),
    (7, "maximized", (2560, 1440), 357, None),
)


Profile = tuple[dict, str, tuple[int, int], int, tuple[int, int, int, int] | None]


def profiles(session_check: bool = False, compact_check: bool = False, *,
             preserve_check: bool = False) -> Iterator[Profile]:
    if preserve_check:
        shots = (
            (1, "reference", (1920, 1080), 991, None),
            (2, "maximized", (2048, 1152), 1001, None),
            (4, "free", (1920, 1200), 995, (52, 33, 1872, 1126)),
            (5, "free", (2160, 1280), 996, (183, 92, 1783, 1132)),
            (6, "panel", (1792, 1120), 994, None),
            (8, "panel", (2048, 1152), 993, None),
            (0, "free", (2560, 1440), 997, (770, 98, 2120, 1123)),
            (3, "free", (2880, 1620), 1000, (205, 303, 1695, 1393)),
            (7, "free", (3200, 1800), 1002, (1234, 420, 2534, 1445)),
        )
        for i, (kind, mode, size, seed, window) in enumerate(shots):
            practice = case(960 + kind, split="test")
            practice.update(key=f"preserve-pef-{i+1:02d}", number=str(87969300+i))
            practice["name"] = practice["subjects"][0]["name"] = (
                "PAGANELLI LUCARINI MAGNOLI CONTARINI RINALDUCCI BERTAGLIA FINARDI SARACINO FERRAZZI".split()[i]
                + " " + "LUCA MAURO AGATA GINO EVA GIORGIO MANUELA MARIANNA MARCO".split()[i])
            yield practice, mode, size, seed, window
        return
    if compact_check:
        shots = (
            (1, "reference", (1920, 1080), 723, None),
            (3, "maximized", (2560, 1440), 944, None),
            (5, "panel", (1920, 1200), 867, None),
            (0, "free", (2160, 1280), 528, (570, 92, 1850, 1052)),
            (4, "free", (2720, 1530), 603, (97, 190, 1597, 1260)),
            (7, "free", (3200, 1800), 767, (1346, 285, 2766, 1295)),
        )
        for i, (kind, mode, size, seed, window) in enumerate(shots):
            practice = case(840 + kind, split="test")
            practice.update(key=f"compact-pef-{i+1:02d}", number=str(87969200+i))
            practice["name"] = practice["subjects"][0]["name"] = (
                "ORTENZI VILLABIANCA FONTANESI PELLEGATTI ALESSANDRI LUCCHETTI".split()[i] + " "
                + "LISA DANIELE LAURA SERGIO EMMA SILVIA".split()[i])
            yield practice, mode, size, seed, window
        return
    if session_check:
        # Separate identities for fullscreen hosts. Pair each visible list
        # with an occlusion and an off-screen application on the same desktop.
        screens = ((1920, 1080), (1600, 1000), (2048, 1152), (2560, 1440))
        for i, size in enumerate(screens):
            practice = case(720 + i * 3, split="test")
            practice.update(key=f"session-pef-{i+1:02d}", number=str(87969100 + i))
            practice["name"] = practice["subjects"][0]["name"] = (
                "LEVANTI DELLAVALLE VILLALTA ALTIMARI".split()[i] + " "
                + "LARA MARCO LISA MAURO".split()[i])
            yield practice, "maximized", size, 127 + i*79, None
        return
    for i, (kind, mode, size, seed, window) in enumerate(PROFILES):
        practice = case(600 + kind, split="test")
        practice.update(key=f"verifica-pef-{i+1:02d}", number=str(87969000 + i))
        practice["name"] = practice["subjects"][0]["name"] = (
            "VALMONTE FIORAVANTI COSTAMARE SELVINI FERRANTI ROSATI ALBINI VIOLANI".split()[i] + " "
            + "ELENA LUCA DAVIDE SOFIA NICOLA GIULIA ENEA TERESA".split()[i])
        yield practice, mode, size, seed, window


def jobs(profile: Profile, *, compact_check: bool = False, preserve_check: bool = False) -> Iterator[dict]:
    p, mode, size, seed, window = profile
    screens = [k for k in SCREENS if (k != "p9" or compact_check or preserve_check) and eligible(p, k)]
    # The creation date already fits at this width. A horizontal scroll
    # would produce exactly the same pixels as p1, counted a second time.
    if (compact_check or preserve_check) and mode == "maximized" and size[0] >= 2560:
        screens = [k for k in screens if k != "p2"]
    if preserve_check:
        screens.extend(["menu", "empty"])
    for key in screens + ["home", "search", "instruction", "word_case", "otherhost", "qcase"]:
        job = dict(id=p["key"]+"-"+key, case=p["key"], key=key, mode=mode, seed=seed, size=list(size),
                   peer=p["key"], other="word", zoom=100)
        if window:
            job["window"] = window
        yield job
        if key == "p1":
            for state in ("overlap", "outside"):
                yield dict(job, id=job["id"]+"-"+state, mode=state)


def render(out: Path, chromium: str, session_check: bool = False, compact_check: bool = False,
           *, preserve_check: bool = False) -> None:
    from playwright.sync_api import sync_playwright
    import capture

    out.mkdir(parents=True, exist_ok=True)
    cases = [p for p, *_ in profiles(session_check, compact_check, preserve_check=preserve_check)]
    capture.CASES.update({p["key"]: p for p in cases})
    capture.LocalSite.assets = capture.capture_assets(out)
    capture.LocalSite.assets["/api/mutui.json"] = (
        json.dumps(dict(capture.GRAPH_DATA, cases=cases), ensure_ascii=False).encode(), "application/json")
    server = ThreadingHTTPServer(("127.0.0.1", 0), capture.LocalSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    capture.BASE = f"http://127.0.0.1:{server.server_port}"
    rows = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chromium, headless=True,
                                         args=["--disable-dev-shm-usage", "--disable-background-networking"])
            page = browser.new_page(locale="it-IT", device_scale_factor=1)
            page.set_default_timeout(10000)
            page.goto(capture.BASE + "/?percorso=home&fermo=1")
            for profile in profiles(session_check, compact_check, preserve_check=preserve_check):
                for job in jobs(profile, compact_check=compact_check, preserve_check=preserve_check):
                    if session_check and job["key"] != "p1":
                        continue
                    uid = job["id"]
                    row, data = capture.shoot(page, job, browser.version)
                    name = uid + ".png"
                    (out / name).write_bytes(data)
                    rows.append(dict(id=uid, file=name, group=job["case"], page=row["step"] or job["key"],
                                     label=row["classe_head"], monitor=row["dimensione"], theme=row["tema"],
                                     app=row["applicativo_esatto"], bar=row["barra"], split="test", fit=False,
                                     **{k: row[k] for k in ("window_original", "window_box", "viewport_box",
                                                            "window_state", "sha256", "container", "seed")}))
                print(profile[0]["key"], len(rows), flush=True)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    if len(set(r["sha256"] for r in rows)) != len(rows):
        raise ValueError("Repeated desktop")
    (out / "manifest.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows),
                                         encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--compact-check", action="store_true", help="Render the separate small-window benchmark")
    group.add_argument("--session-check", action="store_true", help="Render only the independent fullscreen host checks")
    group.add_argument("--preserve-check", action="store_true", help="Render independent controls across window sizes")
    args = parser.parse_args()
    render(args.out, args.chromium, args.session_check, args.compact_check, preserve_check=args.preserve_check)

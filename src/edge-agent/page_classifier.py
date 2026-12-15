from __future__ import annotations

"""
page_classifier.py

Classificatore ML per le pagine BPER basato su prototipi di embedding
(DINOv2 ViT-S/14 + cosine similarity).

Importantissimo:
    - Se torch/torchvision non sono disponibili o non si caricano (es. DLL mancanti
      su Windows), il classificatore NON fa crashare l'app:
        * si mette in stato "disabled"
        * classify() restituisce sempre (None, 0.0)
        * info() spiega perché è disabilitato

In questo modo:
    - l'applicazione gira anche senza motore ML
    - puoi sistemare l'ambiente Torch con calma
"""

import base64
import json
import hashlib
import logging
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from PIL import Image, ImageStat

from page_registry import PageRegistry

logger = logging.getLogger(__name__)

# ============================================================
# Costanti DINOv2 (unica definizione: bootstrap e router le importano da qui)
# ============================================================
# Ref pinnato a un commit: evita la chiamata di rete di torch.hub per risolvere
# il branch (bloccante dietro proxy) e congela il codice remoto a una revisione nota.
DINOV2_HUB_REPO = "facebookresearch/dinov2:7764ea0f912e53c92e82eb78a2a1631e92725fc8"
DINOV2_MODEL_NAME = "dinov2_vits14"
DINOV2_WEIGHTS_URL = "https://dl.fbaipublicfiles.com/dinov2/dinov2_vits14/dinov2_vits14_pretrain.pth"
DINOV2_WEIGHTS_FILENAME = "dinov2_vits14_pretrain.pth"
DINOV2_WEIGHTS_SHA256 = "b938bf1bc15cd2ec0feacfe3a1bb553fe8ea9ca46a7e1d8d00217f29aef60cd9"

# Tuning condiviso del classificatore BPER
#
# ROI sull'area applicativa, non sulla cromatura del browser. La ROI precedente
# (0.0, 0.12, 1.0, 0.30) inquadrava la barra delle tab: sui template stessi
# riconosceva 5 pagine su 9, e su un frame a schermo intero 1 su 9.
DEFAULT_CROP_ROI = (0.0, 0.20, 1.0, 0.98)

# Soglia sul punteggio *centrato* (vedi _refresh_proto_matrix). Sui coseni
# grezzi qualunque soglia era inutile: pagine diverse dello stesso applicativo
# condividono quasi tutti i pixel e stavano tutte fra 0.91 e 1.00, con margini
# di 0.003 fra la prima e la seconda. Togliendo la componente comune il margine
# medio sale a circa 0.11 e un rifiuto torna esprimibile.
DEFAULT_SIMILARITY_THRESHOLD = 0.35

# Margine minimo tra il miglior prototipo di pagina e la miglior classe SCARTO-*.
# Distingue le pagine PEF vere dai negativi al confine senza penalizzare le viste
# PEF quasi identiche fra loro (es. tooltip su Gestione Fidi, margine ~0.009).
DEFAULT_REJECT_MARGIN = 0.10

# Lato del quadrato dato in pasto a DINOv2. Multiplo di 14 (patch size).
EMBED_SIDE = 224
PATCH_SIZE = 14

# Parametri della localizzazione dal contenuto (usa lo stesso backbone DINOv2).
LOCALIZE_SWEEP_WIDTH = 672
LOCALIZE_ASPECTS = (0.9, 1.1, 1.3, 1.6, 1.9, 2.2)
DIRECT_WINDOW_CONFIDENCE = 0.70
# A browser's viewport fills its OS window but for the toolbar above it: at most this share of a side, or
# OS_VIEWPORT_MIN_PX, to the left, right and bottom. Measured: 18 px at most around a framed window, 60 px at least
# around one nested in a remote desktop (outputs/shape-router-v2/app-probes/nested-window.json).
OS_VIEWPORT_INSET = 0.01
OS_VIEWPORT_MIN_PX = 16
# Grey-level spread, at 256 px wide, under which a frame shows nothing to read. A uniform frame is 0; the flattest
# control screenshots are 5.5 (a Home page in a 3654 px window) and 6.3 (a target page), so 2 keeps every one of them
# (outputs/shape-router-v2/app-probes/blank-stddev.json).
EMPTY_FRAME_MAX_STDDEV = 2.0

# Griglia spaziale dei patch token per il riconoscimento di finestre parziali (stesso DINOv2).
PATCH_GRID_SIDE = 336  # 24x24 patch da 14 px
PATCH_GRID_DIM = 96    # sottospazio ortogonale SVD condiviso sulle pagine di riferimento
PARTIAL_ALIGN_FRACTIONS = (0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.35)
PARTIAL_MIN_ALIGN = 0.60

# Ripiego sul ritaglio sinistro quando una finestra molto larga (>1.55) ridispone la pagina a sinistra.
WIDE_ASPECT_THRESHOLD = 1.55
WIDE_CROP_ASPECT = 1.45

# Prefisso delle classi di SCARTO: prototipi che rappresentano cio' che NON e' una
# pagina del processo. Sono normali cartelle di prototipi, quindi la costruzione non
# cambia; cio' che cambia e' come classify() riporta una loro vittoria.
#
# Senza di esse il classificatore *deve* scegliere una pagina: misurato su fotogrammi
# reali, il 100% dei negativi veniva assegnato a una pagina, per costruzione e non per
# errore. Tre classi separate per tipo (BPER fuori processo, altro applicativo, schermate
# vuote) portano i falsi positivi dal 44% al 20% senza perdere accuratezza; un unico
# prototipo mediato si ferma al 44%, perche' media categorie che non si somigliano.
# Vedi docs/adr/0008.
REJECT_PREFIX = "SCARTO"


@dataclass
class Classification:
    """Esito completo di una classificazione.

    `label` resta None quando la risposta non e' una pagina, ma il perche' cambia la
    decisione di chi chiama:
      - `rejected_by` valorizzato: il frame ha perso contro un prototipo di scarto, cioe'
        e' stato *riconosciuto* come non-pagina. Interrogare l'LLM ha poco senso.
      - `rejected_by` None e score sotto soglia: semplicemente non riconosciuto. E' qui
        che un ripiego sull'LLM puo' pagare.

    `margin` e' la distanza dal secondo classificato: e' la grandezza su cui si decide
    se fidarsi della risposta locale, perche' l'accuratezza da sola non dice se una
    singola risposta e' separabile dalla successiva.
    """

    label: Optional[str]
    score: float
    margin: float
    runner_up: Optional[str]
    rejected_by: Optional[str]
    reject_margin: Optional[float] = None


@dataclass(frozen=True)
class WindowLocation:
    """Esito della localizzazione della finestra dal contenuto del fotogramma."""

    rect: Optional[Tuple[int, int, int, int]]
    page: Optional[str]
    score: float
    sweep_score: float
    reason: str
    from_cache: bool = False
    partial: bool = False
    clipped_sides: Tuple[str, ...] = ()
    verdict: Optional[Classification] = field(default=None, compare=False)
    verdict_clipped_sides: Tuple[str, ...] = field(default=(), compare=False)


def _encode_patch_grids(
    page_grids: Dict[str, Any], side: int = PATCH_GRID_SIDE, dim: int = PATCH_GRID_DIM
) -> Dict[str, Any]:
    """Compress [G, G, D] per-page patch grids into a shared SVD basis + int8 per-cell tensors."""
    import numpy as np
    import torch

    labels = sorted(page_grids.keys())
    if not labels:
        return {}
    stacked = torch.stack([page_grids[lbl].float() for lbl in labels], dim=0)  # [N, G, G, D]
    grid_size = int(stacked.shape[1])
    emb_dim = int(stacked.shape[-1])
    flat = stacked.reshape(-1, emb_dim)
    _, _, vh = torch.linalg.svd(flat, full_matrices=False)
    out_dim = min(dim, int(vh.shape[0]))
    basis = vh[:out_dim].T.contiguous()  # [D, out_dim]
    proj = stacked @ basis  # [N, G, G, out_dim]

    basis_b64 = base64.b64encode(zlib.compress(basis.numpy().astype(np.float16).tobytes(), level=9)).decode("ascii")
    pages_payload: Dict[str, Dict[str, str]] = {}
    for idx, lbl in enumerate(labels):
        cell = proj[idx]
        scale = cell.abs().amax(dim=-1, keepdim=True).clamp(min=1e-6)
        q = torch.clamp(torch.round(cell / scale * 127.0), -127, 127).to(torch.int8).numpy()
        s = scale.squeeze(-1).numpy().astype(np.float16)
        pages_payload[lbl] = {
            "q": base64.b64encode(zlib.compress(q.tobytes(), level=9)).decode("ascii"),
            "scale": base64.b64encode(zlib.compress(s.tobytes(), level=9)).decode("ascii"),
        }
    return {
        "side": int(side),
        "grid": grid_size,
        "dim": out_dim,
        "emb_dim": emb_dim,
        "basis": basis_b64,
        "pages": pages_payload,
    }


def _decode_patch_grids(
    payload: Dict[str, Any], torch_mod: Any
) -> Tuple[List[str], Any, Any]:
    """Reconstruct (labels, basis [D, k], grids [N, k, G, G]) from serialized patch_grids."""
    import numpy as np

    grid_size = int(payload["grid"])
    out_dim = int(payload["dim"])
    emb_dim = int(payload["emb_dim"])
    basis_np = np.frombuffer(
        zlib.decompress(base64.b64decode(payload["basis"])), dtype=np.float16
    ).reshape(emb_dim, out_dim).astype(np.float32)
    basis = torch_mod.from_numpy(basis_np.copy())

    pages = payload.get("pages") or {}
    labels = sorted(pages.keys())
    if not labels:
        return [], None, None
    grids = []
    for lbl in labels:
        entry = pages[lbl]
        q_np = np.frombuffer(
            zlib.decompress(base64.b64decode(entry["q"])), dtype=np.int8
        ).reshape(grid_size, grid_size, out_dim).astype(np.float32)
        s_np = np.frombuffer(
            zlib.decompress(base64.b64decode(entry["scale"])), dtype=np.float16
        ).reshape(grid_size, grid_size, 1).astype(np.float32)
        grids.append(torch_mod.from_numpy((q_np * (s_np / 127.0)).copy()))
    stacked = torch_mod.stack(grids, dim=0).permute(0, 3, 1, 2).contiguous()  # [N, k, G, G]
    return labels, basis, stacked


def shows_nothing(image: Image.Image) -> bool:
    """A frame of one colour, as a blank monitor or a page still loading shows it."""
    grey = image.convert("L")
    if not grey.width or not grey.height:
        return False
    grey = grey.resize((256, max(1, round(256 * grey.height / grey.width))), Image.Resampling.BICUBIC)
    return ImageStat.Stat(grey).stddev[0] < EMPTY_FRAME_MAX_STDDEV


def _fills_os_window(rect: Tuple[int, int, int, int], size: Tuple[int, int]) -> bool:
    """Whether a located window is the OS window's own viewport: flush with its left, right and bottom edges."""
    left, _top, right, bottom = rect
    width, height = size
    side = max(OS_VIEWPORT_MIN_PX, round(OS_VIEWPORT_INSET * width))
    foot = max(OS_VIEWPORT_MIN_PX, round(OS_VIEWPORT_INSET * height))
    return left <= side and width - right <= side and height - bottom <= foot


def _toolbar_digest(image: Image.Image, viewport: Tuple[int, int, int, int]) -> bytes:
    """The pixels above a browser viewport: the same toolbar is the same window, showing the same kind of page."""
    return hashlib.blake2b(image.crop((0, 0, image.width, viewport[1])).tobytes(), digest_size=16).digest()


def _shows_pef_table_sections(image: Image.Image) -> bool:
    """Detect the additional navy table headers that contradict the Notes layout."""
    import numpy as np

    thumbnail = image.convert("RGB")
    thumbnail.thumbnail((900, 900), Image.Resampling.BILINEAR)
    red, green, blue = np.asarray(thumbnail).transpose(2, 0, 1)
    # OCR contrast stretching can turn the navy virtually black.
    dark = (red < 80) & (green < 90) & (blue < 155)
    height, width = dark.shape
    coverage = dark.sum(axis=1)
    rows = np.flatnonzero(coverage > 0.20 * width)
    rows = rows[rows > 0.17 * height]  # exclude the browser toolbar
    if not rows.size:
        return False

    # Text can interrupt a bar for a few scan lines. Group them into one header.
    breaks = np.flatnonzero(np.diff(rows) > max(2, round(0.008 * height))) + 1
    right_edges = []
    for band in np.split(rows, breaks):
        if len(band) < 2 or band[-1] - band[0] > 0.06 * height:
            continue
        row = dark[band[coverage[band].argmax()]]
        runs = np.flatnonzero(np.diff(np.r_[False, row, False])).reshape(-1, 2)
        left, right = max(runs, key=lambda span: span[1] - span[0])
        if right - left > 0.20 * width:
            right_edges.append(right)

    # Notes has the common navigation and identity bars. A third aligned header
    # belongs to a content table (Elenco Soggetti, FIDI or GARANZIE).
    return any(sum(abs(x - right) < 0.025 * width for x in right_edges) >= 3
               for right in right_edges)


def _scan_dataset_images(templates_dir: Path) -> Dict[str, List[Path]]:
    """
    Scansiona templates_dir e costruisce {page_type: [path_img, ...]}.

    Unisce immagini in root (page_type = stem del file) e sottocartelle
    (page_type = nome cartella). Serve solo a costruire i prototipi fuori
    dall'app (tools/build_prototypes.py, test): l'app non legge immagini.
    """
    page_images: Dict[str, List[Path]] = {}

    root_imgs = sorted(
        p
        for p in templates_dir.glob("*")
        if p.is_file()
        and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}
    )
    for img_path in root_imgs:
        page_type = img_path.stem
        if page_type not in page_images:
            page_images[page_type] = []
        page_images[page_type].append(img_path)

    subdirs = [d for d in templates_dir.iterdir() if d.is_dir()]
    for subdir in sorted(subdirs):
        imgs = sorted(
            p
            for p in subdir.glob("*")
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}
        )
        if imgs:
            if subdir.name not in page_images:
                page_images[subdir.name] = []
            page_images[subdir.name].extend(imgs)

    if not page_images:
        raise RuntimeError(
            f"Nessuna immagine trovata in {templates_dir} "
            "(né in root, né in sottocartelle)."
        )

    return page_images


def embedding_geometry(crop_roi: Optional[Tuple[float, float, float, float]] = None,
                       reject_classes: int = 0) -> str:
    """Identita' del modo in cui un embedding viene prodotto.

    Fa parte della chiave di cache insieme all'hash del dataset. Prototipi e
    query devono essere immersi nello stesso modo: una cache indicizzata solo sul
    contenuto dei file continuerebbe a servire vettori costruiti con una ROI o un
    resize precedenti mentre le query usano i nuovi, e ogni punteggio diventa
    priva di senso senza che nulla lo segnali.

    `reject_classes` fa parte della chiave perche' aggiungere prototipi di scarto
    cambia il *comportamento*, non solo i dati: la stessa query che prima doveva
    per forza scegliere una pagina ora puo' essere rifiutata. L'hash del dataset
    cambierebbe comunque (le cartelle sono immagini in piu'), ma dichiararlo qui
    rende esplicito che le due configurazioni non sono intercambiabili.
    """
    roi = DEFAULT_CROP_ROI if crop_roi is None else crop_roi
    return (
        f"model={DINOV2_MODEL_NAME}"
        f"|roi={tuple(round(float(v), 4) for v in roi) if roi else None}"
        f"|resize={EMBED_SIDE}x{EMBED_SIDE}-squash"
        f"|score=centered-cosine"
        f"|reject={reject_classes}"
        f"|patch={PATCH_GRID_SIDE}"
    )


def _prototypes_ready(data: Dict, crop_roi: Optional[Tuple[float, float, float, float]] = None) -> bool:
    """I prototipi ci sono e sono stati immersi come lo sono le query di oggi."""
    protos = data.get("prototypes") or {}
    n_reject = sum(1 for k in protos if k.startswith(REJECT_PREFIX))
    return bool(protos) and data.get("geometry") == embedding_geometry(crop_roi, reject_classes=n_reject)


def cache_is_valid(templates_dir: Path, cache_path: Optional[Path] = None) -> bool:
    """
    True se i prototipi distribuiti con l'app esistono e valgono per l'embedding corrente.

    Non legge immagini e non importa torch: usabile dal pre-flight.
    """
    cache = Path(cache_path) if cache_path else Path(templates_dir) / "bper_page_prototypes.json"
    try:
        return _prototypes_ready(json.loads(cache.read_text(encoding="utf-8")))
    except Exception:
        return False


@dataclass
class Prototype:
    """
    Rappresenta il prototipo di un page_type.

    Attributes:
        page_type: nome logico della pagina (es. "ricerca_pratica").
        embedding: vettore L2-normalizzato (shape [D]) su CPU (torch.Tensor o simile).
        count: numero di immagini usate per costruire il prototipo.
    """
    page_type: str
    embedding: Any
    count: int


class BPERPagePrototypeClassifier:
    """
    Classificatore pagina BPER basato su prototipi e DINOv2 ViT-S/14.

    Modalità operative:
        - NORMAL: torch/torchvision disponibili → estrazione feature reale
        - DISABLED: torch non disponibile / DLL mancanti → nessuna classificazione,
                    ma l'app continua a funzionare (classify() → (None, 0.0))

    Dataset supportato (due modalità):

      1) Modalità semplice:
         templates_dir/
            ricerca_pratica.png
            elenco_pratiche.png
            cruscotto_soggetti.png
            fidi_garanzie.png

      2) Modalità estesa:
         templates_dir/
            ricerca_pratica/
                img1.png
                img2.png
                ...
            elenco_pratiche/
                ...
            cruscotto_soggetti/
                ...
            fidi_garanzie/
                ...
    """

    patch_size = PATCH_SIZE
    localize_sweep_width = LOCALIZE_SWEEP_WIDTH

    def __init__(
            self,
            templates_dir: Path,
            *,
            cache_path: Optional[Path] = None,
            crop_roi: Optional[Tuple[float, float, float, float]] = None,
            similarity_threshold: float = 0.75,
            min_reject_margin: float = 0.0,
            device: str = "cpu",
            build_from: Optional[Dict[str, List[Path]]] = None,
    ) -> None:
        """
        Args:
            templates_dir:
                Directory che contiene il dataset delle pagine.

            cache_path:
                File JSON dei prototipi distribuiti con l'app.
                Se None, usa templates_dir / "bper_page_prototypes.json".

            crop_roi:
                ROI relativa (x1, y1, x2, y2) in [0,1] da applicare prima del resize.
                Se None, usa l’immagine intera.

            similarity_threshold:
                Soglia minima di similarità coseno per accettare un match.

            device:
                "cpu" o "cuda". In scenari edge è tipicamente "cpu".

            build_from:
                Solo fuori dall'app (tools/build_prototypes.py, test): costruisce i
                prototipi da queste immagini e li scrive in cache_path. Senza, il
                classificatore carica i prototipi distribuiti con l'app e non legge
                immagini (ADR 0030).
        """
        self.templates_dir = Path(templates_dir)
        try:
            pages = PageRegistry.load(self.templates_dir / "prompts.json").pages
        except (OSError, ValueError, TypeError, AttributeError):
            # A missing or damaged page catalog must not disable the local classifier.
            pages = []
        self._pages_without_table_sections = {
            page.template for page in pages if page.template and page.ml_excludes_table_sections
        }
        if cache_path is None:
            cache_path = self.templates_dir / "bper_page_prototypes.json"
        self.cache_path = Path(cache_path)

        self.crop_roi = crop_roi
        self.similarity_threshold = float(similarity_threshold)
        self.min_reject_margin = max(0.0, float(min_reject_margin))
        self.requested_device = device

        # Stato di abilitazione: se torch non è disponibile, resta disabilitato
        self._disabled: bool = False
        self._import_error: Optional[str] = None

        # Riferimenti a torch / torchvision caricati lazy
        self._torch = None
        self._models = None
        self._T = None

        # Oggetti popolati solo se torch è disponibile
        self.device = None
        self.model = None
        self.embedding_dim: Optional[int] = None
        self.transform = None

        # Prototipi
        self.prototypes: Dict[str, Prototype] = {}
        self._proto_labels: List[str] = []
        self._proto_matrix = None  # torch.Tensor [N, D] su CPU
        self._proto_matrix_centered = None  # [N, D], centroide sottratto
        self._proto_mean = None  # [D], centroide dei prototipi
        self._patch_detector = None  # [D], vettore contrastivo per la ricerca densa sui patch token
        # The OS window size, the viewport last found filling it and its toolbar's digest: while the toolbar is the
        # same, a browser window is framed once rather than on every capture.
        self._os_viewport: Optional[Tuple[Tuple[int, int], Tuple[int, int, int, int], bytes]] = None
        self._patch_grid_labels: List[str] = []
        self._patch_basis = None  # [D, k], base SVD per le griglie patch di pagina
        self._patch_grids = None  # [N, k, G, G], griglie spaziali delle pagine di riferimento
        self._patch_grids_payload: Optional[Dict[str, Any]] = None

        # Provo a caricare torch in maniera difensiva
        self._lazy_init_torch()

        if self._disabled:
            # Se torch non è disponibile, non alziamo errori qui:
            # l'app continua a girare e classify() non riconoscerà nulla.
            return

        if not self.templates_dir.exists():
            # In modalità abilitata ha senso fallire subito se gli asset mancano
            raise FileNotFoundError(f"templates_dir non trovato: {self.templates_dir}")

        # I prototipi distribuiti si controllano prima di caricare il modello:
        # un file mancante o vecchio ferma l'avvio senza scaricare DINOv2.
        shipped = None if build_from is not None else self._read_shipped_prototypes()

        self._init_feature_extractor_and_transform()
        if build_from is not None:
            self._build_prototypes(build_from)
            self._save_prototypes_to_cache(self._compute_dataset_hash(build_from))
        else:
            self._load_prototypes_from_cache(shipped)

    # -------------------------------------------------------------------------
    # Inizializzazione torch/torchvision
    # -------------------------------------------------------------------------

    def _lazy_init_torch(self) -> None:
        """
        Tenta l'import di torch/torchvision.

        Se fallisce (es. DLL mancanti su Windows), mette il classifier
        in stato DISABLED, senza far crashare l'applicazione.
        """
        try:
            import torch  # type: ignore[import]
            from torchvision import models, transforms as T  # type: ignore[import]
        except Exception as e:  # noqa: BLE001
            self._disabled = True
            self._import_error = (
                f"Impossibile importare torch/torchvision: {e}. "
                "Il classificatore ML è DISABILITATO. "
                "Verifica l'installazione di PyTorch e delle DLL di sistema."
            )
            # Non rilanciamo eccezione: l'app deve continuare.
            return

        # Se siamo qui, torch è disponibile
        self._torch = torch
        self._models = models
        self._T = T

        if self.requested_device == "cuda" and not torch.cuda.is_available():
            self.device = torch.device("cpu")
        else:
            self.device = torch.device(self.requested_device)

        self._disabled = False
        self._import_error = None

    # -------------------------------------------------------------------------
    # Inizializzazione modello / dataset
    # -------------------------------------------------------------------------

    def _init_feature_extractor_and_transform(self) -> None:
        """
        Carica DINOv2-Small (ViT-S/14) pre-addestrata e crea:
            - feature_extractor
            - embedding_dim
            - transform (resize + normalizzazione specifica DINOv2)
        """
        torch = self._torch
        T = self._T
        assert torch is not None and T is not None

        # Carichiamo DINOv2 Small tramite TorchHub
        # 'dinov2_vits14' è la versione Small, bilanciata per l'edge
        self.model = torch.hub.load(DINOV2_HUB_REPO, DINOV2_MODEL_NAME)

        # L'embedding dimension per ViT-S/14 è 384
        self.embedding_dim = 384

        self.model = self.model.to(self.device)
        self.model.eval()

        # Resize non conservativo delle proporzioni (squash), senza CenterCrop:
        # T.Resize(int) scala il lato CORTO, quindi su una ROI larga il
        # CenterCrop che seguiva teneva solo il quadrato centrale. Con la vecchia
        # ROI erano 224 px su 1555, cioe' il 14% della larghezza: al
        # classificatore arrivava un pezzo di barra delle tab e nessun contenuto
        # di pagina. Schiacciare l'intera ROI nel quadrato conserva tutto, e le
        # 9 pagine differiscono per la disposizione del contenuto, non per le
        # proporzioni.
        self.transform = T.Compose(
            [
                T.Resize(
                    (EMBED_SIDE, EMBED_SIDE),
                    interpolation=T.InterpolationMode.BICUBIC,
                ),
                T.ToTensor(),
                T.Normalize(
                    mean=[0.485, 0.456, 0.406],
                    std=[0.229, 0.224, 0.225],
                ),
            ]
        )

    @staticmethod
    def _compute_dataset_hash(page_images: Dict[str, List[Path]]) -> str:
        """
        Hash stabile basato su nome file + digest del contenuto: sopravvive a
        clone, spostamenti della cartella ed estrazioni zip (path e mtime no).
        """
        h = hashlib.sha1()
        for page_type in sorted(page_images.keys()):
            for p in sorted(page_images[page_type]):
                try:
                    content_digest = hashlib.sha1(p.read_bytes()).hexdigest()
                except (FileNotFoundError, OSError):
                    continue
                h.update(page_type.encode("utf-8"))
                h.update(p.name.encode("utf-8"))
                h.update(content_digest.encode("utf-8"))
        return h.hexdigest()

    def _read_shipped_prototypes(self) -> Dict:
        """I prototipi distribuiti con l'app; l'app non li ricalcola mai (ADR 0030)."""
        if not self.cache_path.exists():
            raise FileNotFoundError(
                f"Prototipi delle pagine assenti: {self.cache_path}. "
                "Si generano con tools/build_prototypes.py e si distribuiscono con l'app."
            )
        data = json.loads(self.cache_path.read_text(encoding="utf-8"))
        if not _prototypes_ready(data, self.crop_roi):
            raise RuntimeError(
                f"I prototipi in {self.cache_path} sono stati calcolati con un altro embedding "
                "(modello, ROI, resize o classi di scarto): rigenerali con tools/build_prototypes.py."
            )
        return data

    def _build_prototypes(self, page_images: Dict[str, List[Path]]) -> None:
        """
        Costruisce i prototipi come media degli embedding normalizzati.
        """
        if self._disabled:
            return

        torch = self._torch
        assert torch is not None and self.embedding_dim is not None

        self.prototypes.clear()
        self._proto_labels = []
        self._proto_matrix = None
        page_grids: Dict[str, Any] = {}

        with torch.no_grad():
            for page_type, paths in page_images.items():
                if not paths:
                    continue

                acc = torch.zeros(self.embedding_dim, dtype=torch.float32, device="cpu")
                grid_acc = None
                count = 0
                is_reject = page_type.startswith(REJECT_PREFIX)

                for img_path in paths:
                    try:
                        from PIL import Image

                        img = Image.open(img_path).convert("RGB")
                    except Exception:
                        continue

                    emb = self._compute_embedding(img)
                    if emb is None:
                        continue

                    acc += emb
                    count += 1
                    if not is_reject:
                        g = self._compute_patch_grid(img)
                        if g is not None:
                            grid_acc = g if grid_acc is None else grid_acc + g

                if count == 0:
                    continue

                proto = acc / count
                proto = torch.nn.functional.normalize(proto, p=2, dim=0)

                self.prototypes[page_type] = Prototype(
                    page_type=page_type,
                    embedding=proto.cpu(),
                    count=count,
                )
                if grid_acc is not None:
                    page_grids[page_type] = torch.nn.functional.normalize(grid_acc / count, p=2, dim=-1)

        self._refresh_proto_matrix()
        if page_grids:
            self._patch_grids_payload = _encode_patch_grids(page_grids)
            self._patch_grid_labels, self._patch_basis, self._patch_grids = _decode_patch_grids(
                self._patch_grids_payload, torch
            )
        else:
            self._patch_grids_payload = None
            self._patch_grid_labels, self._patch_basis, self._patch_grids = [], None, None

    def _refresh_proto_matrix(self) -> None:
        """Aggiorna la matrice [N, D] di prototipi, il centroide e le etichette.

        Oltre alla matrice grezza calcola quella *centrata*: sottratto il
        centroide dei prototipi, ogni vettore conserva solo cio' che distingue
        quella pagina dalle altre. Sulle pagine di uno stesso applicativo la
        componente condivisa domina il coseno (similarita' fra pagine diverse fra
        0.91 e 1.00, margini di 0.003 fra prima e seconda): togliendola il
        vincitore non cambia ma il margine medio passa a circa 0.11, e la soglia
        di rifiuto torna a significare qualcosa.
        """
        if self._disabled:
            self._proto_labels = []
            self._proto_matrix = None
            self._proto_matrix_centered = None
            self._proto_mean = None
            self._patch_detector = None
            return

        torch = self._torch
        assert torch is not None

        if not self.prototypes:
            self._proto_labels = []
            self._proto_matrix = None
            self._proto_matrix_centered = None
            self._proto_mean = None
            self._patch_detector = None
            return

        labels = sorted(self.prototypes.keys())
        mats = [self.prototypes[pt].embedding.unsqueeze(0) for pt in labels]
        mat = torch.cat(mats, dim=0)  # [N, D]

        self._proto_labels = labels
        self._proto_matrix = mat

        page_vecs = [self.prototypes[pt].embedding for pt in labels if not pt.startswith(REJECT_PREFIX)]
        reject_vecs = [self.prototypes[pt].embedding for pt in labels if pt.startswith(REJECT_PREFIX)]
        if page_vecs:
            page_mean = torch.nn.functional.normalize(torch.stack(page_vecs).mean(dim=0), p=2, dim=0)
            if reject_vecs:
                reject_mean = torch.nn.functional.normalize(torch.stack(reject_vecs).mean(dim=0), p=2, dim=0)
                self._patch_detector = torch.nn.functional.normalize(page_mean - reject_mean, p=2, dim=0)
            else:
                self._patch_detector = page_mean
        else:
            self._patch_detector = None

        # Con un solo prototipo il centroide coincide col prototipo e la
        # differenza e' il vettore nullo: si resta sul coseno grezzo.
        if len(labels) < 2:
            self._proto_mean = None
            self._proto_matrix_centered = None
            return

        self._proto_mean = mat.mean(dim=0)
        self._proto_matrix_centered = torch.nn.functional.normalize(
            mat - self._proto_mean, p=2, dim=1
        )

    def _save_prototypes_to_cache(self, dataset_hash: str) -> None:
        """Serializza i prototipi in JSON."""
        if self._disabled:
            return

        data = {
            "dataset_hash": dataset_hash,
            "geometry": embedding_geometry(
                self.crop_roi,
                reject_classes=sum(1 for k in self.prototypes if k.startswith(REJECT_PREFIX)),
            ),
            "created_at": int(time.time()),
            "prototypes": {},
        }

        for pt, proto in self.prototypes.items():
            data["prototypes"][pt] = {
                "embedding": proto.embedding.tolist(),
                "count": proto.count,
            }
        if self._patch_grids_payload:
            data["patch_grids"] = self._patch_grids_payload

        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with self.cache_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            # Problema di I/O non blocca il funzionamento runtime
            pass

    def _load_prototypes_from_cache(self, data: Dict) -> None:
        """Carica i prototipi da un dict JSON."""
        if self._disabled:
            return

        torch = self._torch
        assert torch is not None

        self.prototypes.clear()

        protos = data.get("prototypes", {}) or {}
        for pt, payload in protos.items():
            emb_list = payload.get("embedding")
            count = payload.get("count", 0)
            if not emb_list:
                continue

            emb = torch.tensor(emb_list, dtype=torch.float32)
            emb = torch.nn.functional.normalize(emb, p=2, dim=0)

            self.prototypes[pt] = Prototype(
                page_type=pt,
                embedding=emb.cpu(),
                count=int(count),
            )

        self._refresh_proto_matrix()
        patch_payload = data.get("patch_grids")
        if isinstance(patch_payload, dict) and patch_payload.get("pages"):
            self._patch_grids_payload = patch_payload
            self._patch_grid_labels, self._patch_basis, self._patch_grids = _decode_patch_grids(
                patch_payload, torch
            )
        else:
            self._patch_grids_payload = None
            self._patch_grid_labels, self._patch_basis, self._patch_grids = [], None, None

    # -------------------------------------------------------------------------
    # ROI & embedding
    # -------------------------------------------------------------------------

    def _apply_roi(self, image) -> any:
        """
        Applica la ROI (x1,y1,x2,y2) in [0,1] se configurata.

        Se crop_roi è None, restituisce l'immagine originale.
        """
        if self.crop_roi is None:
            return image

        x1_rel, y1_rel, x2_rel, y2_rel = self.crop_roi
        w, h = image.size

        x1 = max(0, min(w, int(x1_rel * w)))
        y1 = max(0, min(h, int(y1_rel * h)))
        x2 = max(0, min(w, int(x2_rel * w)))
        y2 = max(0, min(h, int(y2_rel * h)))

        if x2 <= x1 or y2 <= y1:
            return image

        return image.crop((x1, y1, x2, y2))

    def _compute_embedding(self, image) -> Optional[Any]:
        """
        Calcola embedding L2-normalizzato [D] (torch.Tensor su CPU).

        Restituisce None se il classificatore è disabilitato o in caso di errore.
        """
        if self._disabled:
            return None

        torch = self._torch
        assert torch is not None and self.transform is not None and self.device is not None

        try:
            img = image.convert("RGB")
            img = self._apply_roi(img)
            tensor = self.transform(img).unsqueeze(0).to(self.device)  # [1,3,H,W]
        except Exception:
            return None

        with torch.no_grad():
            feat = self._class_token(tensor)  # [1, 384]
            feat = feat.view(-1)
            emb = torch.nn.functional.normalize(feat, p=2, dim=0)

        return emb.cpu()

    def _class_token(self, tensor: Any) -> Any:
        return self.model(tensor)

    def _patch_tokens(self, tensor: Any) -> Any:
        return self.model.forward_features(tensor)["x_norm_patchtokens"][0].cpu()

    def _sweep_content_box(
        self, image: Image.Image
    ) -> Optional[Tuple[float, Tuple[int, int, int, int]]]:
        """Find the patch-grid box most aligned with BPER pages vs rejects using the same backbone."""
        if self._disabled or self.model is None or self._patch_detector is None:
            return None
        torch = self._torch
        T = self._T
        assert torch is not None and T is not None and self.device is not None

        width, height = image.size
        patch = self.patch_size
        if width < patch * 6 or height < patch * 6:
            return None
        sweep_w = max(EMBED_SIDE, (min(width, self.localize_sweep_width) // patch) * patch)
        sweep_h = max(patch * 6, round(sweep_w * height / width / patch) * patch)
        resized = image.convert("RGB").resize((sweep_w, sweep_h), Image.Resampling.BICUBIC)
        tensor = T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])(
            T.ToTensor()(resized)
        ).unsqueeze(0).to(self.device)

        with torch.no_grad():
            tokens = self._patch_tokens(tensor)
        grid = torch.nn.functional.normalize(tokens, dim=-1).reshape(
            sweep_h // patch, sweep_w // patch, -1
        )
        rows, cols, dim = grid.shape
        integral = torch.zeros(rows + 1, cols + 1, dim, dtype=grid.dtype)
        integral[1:, 1:] = grid.cumsum(0).cumsum(1)

        detector = self._patch_detector
        min_w = max(6, cols // 6)
        best_score = -2.0
        best_box: Optional[Tuple[int, int, int, int]] = None
        for wide in range(min_w, cols + 1, 2):
            for tall in sorted({round(wide / aspect) for aspect in LOCALIZE_ASPECTS}):
                if not 6 <= tall <= rows:
                    continue
                sums = (
                    integral[tall:, wide:]
                    - integral[tall:, :-wide]
                    - integral[:-tall, wide:]
                    + integral[:-tall, :-wide]
                )
                scores = torch.nn.functional.normalize(sums, dim=-1) @ detector
                peak = float(scores.max().item())
                if peak > best_score:
                    top, left = divmod(int(scores.argmax().item()), scores.shape[1])
                    best_score = peak
                    best_box = (left, top, left + wide, top + tall)

        if best_box is None:
            return None
        left, top, right, bottom = best_box
        to_x, to_y = width / cols, height / rows
        return (
            best_score,
            (round(left * to_x), round(top * to_y), round(right * to_x), round(bottom * to_y)),
        )

    def locate_window(
        self, image: Image.Image, *, within_os_window: bool = False
    ) -> WindowLocation:
        """Locate the BPER window rectangle from frame pixels using patch tokens + edge framing."""
        if self._disabled or self.model is None or self._patch_detector is None:
            return WindowLocation(None, None, 0.0, 0.0, "disabled")
        if shows_nothing(image):  # nothing to find: the capture pauses on it without a search
            return WindowLocation(None, None, 0.0, 0.0, "empty-frame")

        from window_finder import assess_visibility, frame_window

        direct: Optional[Classification] = None
        confident = False
        if within_os_window:
            memo = self._os_viewport
            if memo is not None and memo[0] == image.size and memo[2] == _toolbar_digest(image, memo[1]):
                # The same host window as last framed (a browser or any other application), the strip above its
                # page unchanged: the page still fills the viewport.
                page = self.classify_detailed(image.crop(memo[1]))
                if page.label is not None and page.score >= DIRECT_WINDOW_CONFIDENCE:
                    return WindowLocation(
                        memo[1], page.label, page.score, 0.0, "direct-os-window",
                        verdict=page, verdict_clipped_sides=(),
                    )
            direct = self.classify_detailed(image)
            confident = direct.label is not None and direct.score >= DIRECT_WINDOW_CONFIDENCE

        sweep = self._sweep_content_box(image)
        if sweep is None:
            if confident and direct is not None:
                return WindowLocation(
                    None, direct.label, direct.score, 0.0, "direct-os-window",
                    verdict=direct, verdict_clipped_sides=(),
                )
            return WindowLocation(
                None, None, 0.0, 0.0, "sweep-empty",
                verdict=direct, verdict_clipped_sides=(),
            )
        sweep_score, content_box = sweep

        rect = frame_window(image, content_box)
        if confident and direct is not None and _fills_os_window(rect, image.size):
            # The page is the OS window's own viewport. A window nested in a remote desktop leaves a margin, and
            # there the whole-window answer, however confident, does not say where the page is. Without a toolbar
            # (full screen) nothing tells the same window again: it is framed on every capture.
            if rect[1] < OS_VIEWPORT_MIN_PX:
                self._os_viewport = None
                return WindowLocation(
                    None, direct.label, direct.score, sweep_score, "direct-os-window",
                    verdict=direct, verdict_clipped_sides=(),
                )
            # The head was trained on pages alone: whatever the host window draws above one (a browser's toolbar,
            # another application's title and menu bars) moves its answer among the views of a page, at times to
            # another page. So it reads the viewport, and the strip above only tells the window (ADR 0065).
            self._os_viewport = (image.size, rect, _toolbar_digest(image, rect))
            page = self.classify_detailed(image.crop(rect))
            reason = "direct-os-window" if page.label is not None else f"rejected:{page.rejected_by or 'unrecognized'}"
            return WindowLocation(
                rect, page.label, page.score, sweep_score, reason, verdict=page, verdict_clipped_sides=(),
            )
        if within_os_window and rect == (0, 0, image.width, image.height):
            return WindowLocation(
                None, None, 0.0, sweep_score, "no-nested-window",
                verdict=direct, verdict_clipped_sides=(),
            )

        vis = assess_visibility(image, rect)
        align_sides = tuple(dict.fromkeys((*vis.clipped_sides, *vis.covered_sides)))
        candidate = image.crop(rect)
        verdict = self.classify_detailed_aligned(candidate, align_sides)
        if verdict.label is None:
            reason = f"rejected:{verdict.rejected_by}" if verdict.rejected_by else "unrecognized"
            # Inside an OS window the window found is handed back even when it is no page: the router reads it, not
            # the remote desktop around it, which the head can take for a page.
            return WindowLocation(
                rect if within_os_window else None, None, verdict.score, sweep_score, reason,
                verdict=verdict if within_os_window else None,
                verdict_clipped_sides=align_sides if within_os_window else (),
            )
        if (direct is not None and direct.label is not None and not confident and verdict.score <= direct.score
                and _fills_os_window(rect, image.size)):  # never a remote desktop read whole
            return WindowLocation(
                None, direct.label, direct.score, sweep_score, "os-window-better",
                verdict=direct, verdict_clipped_sides=(),
            )
        return WindowLocation(
            rect, verdict.label, verdict.score, sweep_score, "localized",
            partial=vis.partial, clipped_sides=align_sides,
            verdict=verdict, verdict_clipped_sides=align_sides,
        )

    def _compute_patch_grid(self, image: Image.Image, side: int = PATCH_GRID_SIDE) -> Optional[Any]:
        """Compute L2-normalized [G, G, D] patch tokens on the ROI at resolution `side x side`."""
        if self._disabled or self.model is None or self._T is None or self.device is None:
            return None
        torch = self._torch
        T = self._T
        assert torch is not None
        try:
            roi = self._apply_roi(image.convert("RGB"))
            resized = roi.resize((side, side), Image.Resampling.BICUBIC)
            tensor = T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])(
                T.ToTensor()(resized)
            ).unsqueeze(0).to(self.device)
        except Exception:
            return None
        with torch.no_grad():
            tokens = self._patch_tokens(tensor)
        grid_size = side // self.patch_size
        return torch.nn.functional.normalize(tokens, p=2, dim=-1).reshape(grid_size, grid_size, -1)

    def classify_detailed_aligned(
        self, image: Image.Image, clipped_sides: Tuple[str, ...] = ()
    ) -> "Classification":
        """Classify a clipped/covered window by matching visible spatial patch tokens against
        the matching slice of each page prototype."""
        base = self.classify_detailed(image)
        if not clipped_sides or self._disabled or base.rejected_by is not None:
            return base
        patch_grids = getattr(self, "_patch_grids", None)
        patch_basis = getattr(self, "_patch_basis", None)
        grid_labels = getattr(self, "_patch_grid_labels", None)
        if patch_grids is None or patch_basis is None or not grid_labels or len(grid_labels) < 2:
            return base
        q = self._compute_patch_grid(image, PATCH_GRID_SIDE)
        if q is None:
            return base
        torch = self._torch
        assert torch is not None
        F = torch.nn.functional
        q_proj = q @ patch_basis  # [G, G, k]
        gs = int(q_proj.shape[0])
        num_pages = len(grid_labels)

        best_align = -1e9
        best_p_vis = None
        for frac in PARTIAL_ALIGN_FRACTIONS:
            x0 = frac if "left" in clipped_sides else 0.0
            x1 = 1.0 - frac if "right" in clipped_sides else 1.0
            y0 = frac if "top" in clipped_sides else 0.0
            y1 = 1.0 - frac if "bottom" in clipped_sides else 1.0
            if x1 <= x0 or y1 <= y0:
                continue
            xs = torch.linspace(x0 + (x1 - x0) / (2 * gs), x1 - (x1 - x0) / (2 * gs), gs) * 2.0 - 1.0
            ys = torch.linspace(y0 + (y1 - y0) / (2 * gs), y1 - (y1 - y0) / (2 * gs), gs) * 2.0 - 1.0
            gy, gx = torch.meshgrid(ys, xs, indexing="ij")
            grid = torch.stack([gx, gy], dim=-1).unsqueeze(0).expand(num_pages, -1, -1, -1)
            sampled = F.grid_sample(patch_grids, grid, mode="bilinear", align_corners=False)
            p_vis = sampled.permute(0, 2, 3, 1)  # [N, G, G, k]
            align = float((p_vis * q_proj.unsqueeze(0)).sum(dim=-1).mean(dim=(1, 2)).max().item())
            if align > best_align:
                best_align = align
                best_p_vis = p_vis

        if best_p_vis is None or best_align < PARTIAL_MIN_ALIGN:
            return base

        m_vis = best_p_vis.mean(dim=0, keepdim=True)
        p_c = (best_p_vis - m_vis).reshape(num_pages, -1)
        q_c = (q_proj - m_vis[0]).reshape(-1)
        sims = F.normalize(p_c, p=2, dim=-1) @ F.normalize(q_c, p=2, dim=0)
        order = torch.argsort(sims, descending=True)
        best_idx = int(order[0].item())
        best_label = grid_labels[best_idx]
        best_score = float(sims[best_idx].item())
        runner_up = grid_labels[int(order[1].item())] if len(order) > 1 else None
        margin = best_score - float(sims[order[1]].item()) if len(order) > 1 else best_score

        if best_score < self.similarity_threshold:
            return base
        if best_label in self._pages_without_table_sections and _shows_pef_table_sections(image):
            return Classification(None, best_score, margin, runner_up, None, base.reject_margin)
        return Classification(best_label, best_score, margin, runner_up, None, base.reject_margin)

    # -------------------------------------------------------------------------
    # API pubblica
    # -------------------------------------------------------------------------

    def _classify_single(self, image) -> "Classification":
        """Classifica una singola inquadratura riportando margine e motivo di rifiuto."""
        empty = Classification(None, 0.0, 0.0, None, None)
        if self._disabled or self._proto_matrix is None or not self._proto_labels:
            return empty

        emb = self._compute_embedding(image)
        if emb is None:
            return empty

        torch = self._torch
        assert torch is not None

        if self._proto_matrix_centered is not None and self._proto_mean is not None:
            proto_mat = self._proto_matrix_centered
            emb = torch.nn.functional.normalize(emb - self._proto_mean, p=2, dim=0)
        else:
            proto_mat = self._proto_matrix

        sims = torch.mv(proto_mat, emb)
        order = torch.argsort(sims, descending=True)
        best_idx = int(order[0].item())
        best_label = self._proto_labels[best_idx]
        best_score = float(sims[best_idx].item())

        runner_up = self._proto_labels[int(order[1].item())] if len(order) > 1 else None
        margin = best_score - float(sims[order[1]].item()) if len(order) > 1 else best_score

        best_reject_label: Optional[str] = None
        best_reject_score: Optional[float] = None
        for idx, lbl in enumerate(self._proto_labels):
            if not lbl.startswith(REJECT_PREFIX):
                continue
            r_score = float(sims[idx].item())
            if best_reject_score is None or r_score > best_reject_score:
                best_reject_score = r_score
                best_reject_label = lbl
        reject_margin = (
            best_score - best_reject_score
            if best_reject_score is not None and not best_label.startswith(REJECT_PREFIX)
            else None
        )

        if best_label.startswith(REJECT_PREFIX):
            return Classification(None, best_score, margin, runner_up, best_label, None)

        if best_score < self.similarity_threshold:
            return Classification(None, best_score, margin, runner_up, None, reject_margin)

        if (
            self.min_reject_margin > 0.0
            and reject_margin is not None
            and reject_margin < self.min_reject_margin
        ):
            return Classification(None, best_score, margin, runner_up, best_reject_label, reject_margin)

        if best_label in self._pages_without_table_sections and _shows_pef_table_sections(image):
            return Classification(None, best_score, margin, runner_up, None, reject_margin)

        return Classification(best_label, best_score, margin, runner_up, None, reject_margin)

    def classify_detailed(self, image) -> "Classification":
        """Classifica riportando anche margine e motivo di un eventuale rifiuto."""
        result = self._classify_single(image)
        if (
            result.label is None
            and result.rejected_by is None
            and getattr(image, "height", 0) > 0
            and image.width > image.height * WIDE_ASPECT_THRESHOLD
        ):
            crop_w = round(image.height * WIDE_CROP_ASPECT)
            alt = self._classify_single(image.crop((0, 0, crop_w, image.height)))
            if alt.label is not None:
                return alt
        return result

    def classify(self, image) -> Tuple[Optional[str], float]:
        """
        Classifica una pagina BPER.

        Returns:
            (label, score):
                - label: page_type oppure None
                - score: similarità coseno [0,1] del best_match (anche in caso di None)

        Conserva il contratto storico usato dai chiamanti esistenti; per margine e
        motivo del rifiuto usare classify_detailed().
        """
        result = self.classify_detailed(image)
        return result.label, result.score

    def info(self) -> Dict:
        """
        Informazioni diagnostiche utili per log / debug.
        """
        return {
            "templates_dir": str(self.templates_dir),
            "cache_path": str(self.cache_path),
            "similarity_threshold": self.similarity_threshold,
            "min_reject_margin": self.min_reject_margin,
            "crop_roi": self.crop_roi,
            "device": str(self.device) if self.device is not None else None,
            "disabled": self._disabled,
            "import_error": self._import_error,
            "num_prototypes": len(self.prototypes),
            "prototype_counts": {
                pt: proto.count for pt, proto in self.prototypes.items()
            },
        }

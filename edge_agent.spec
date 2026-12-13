# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: pacchetto portable OEM EdgeAgent solo offline (onedir, senza console).

Pipeline supportata: build_exe.bat (build + copie top-level + modelli addestrati offline + zip datato).
Lo spec da solo produce comunque un bundle avviabile: config.ini, env.template e assets
sono nei datas e il bootstrap li semina accanto all'exe al primo avvio.
I modelli offline (DINOv3 + OCRia-nano + LiLT + PP-OCRv6_det_small.onnx) vengono
inclusi da build_exe.bat in models/ accanto a EdgeAgent.exe.
"""

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
    copy_metadata,
)


def _safe_copy_metadata(packages: list[str]) -> list[tuple[str, str]]:
    collected: list[tuple[str, str]] = []
    for pkg in packages:
        try:
            collected += copy_metadata(pkg)
        except Exception:
            pass
    return collected


# Default dentro il bundle: il bootstrap li semina/ripristina accanto all'exe.
datas = [
    ("src/edge-agent/config.ini", "defaults"),
    ("src/edge-agent/defaults/env.template", "defaults"),
    ("src/edge-agent/assets", "assets"),
]
# Solo i file di configurazione YAML di rapidocr (nessun modello extra scaricato).
datas += [
    item for item in collect_data_files("rapidocr")
    if item[0].lower().endswith((".yaml", ".yml"))
]
# Metadati richiesti a runtime da transformers/huggingface_hub (importlib.metadata).
datas += _safe_copy_metadata([
    "transformers",
    "tokenizers",
    "safetensors",
    "torch",
    "torchvision",
    "timm",
    "huggingface-hub",
    "onnxruntime",
    "numpy",
    "tqdm",
    "regex",
    "requests",
    "filelock",
    "packaging",
    "pyyaml",
])

# Librerie native di onnxruntime (CPU provider DLLs).
binaries = collect_dynamic_libs("onnxruntime")
# TorchVision carica _C_stable.pyd per percorso. Il solo hook per _C non lo include.
binaries += collect_dynamic_libs("torchvision", search_patterns=["*.pyd", "*.dll"])

# Le icone sono SVG (assets/icons, già nei datas): QtSvg e QtNetwork (single-instance) vanno nel pacchetto.
hiddenimports = [
    "PyQt6.QtSvg",
    "PyQt6.QtNetwork",
    "offline_extraction",
    "extraction",
    "extraction.fields",
    "extraction.field_definitions",
    "extraction.page_definitions",
    "extraction.normalization",
    "extraction.canonical_mapping",
    "training",
    "training.schema",
    "training.alignment",
    "training.model",
    "training.evaluation",
    "onnxruntime",
    "cv2",
    "pyclipper",
    "shapely",
    "omegaconf",
    "safetensors",
    "safetensors.torch",
    "tokenizers",
    "transformers.tokenization_utils",
    "transformers.tokenization_utils_base",
    "transformers.tokenization_utils_fast",
]
hiddenimports += collect_submodules("rapidocr")
hiddenimports += collect_submodules("transformers.models.lilt")
hiddenimports += collect_submodules("transformers.models.xlm_roberta")
hiddenimports += collect_submodules("transformers.models.auto")

a = Analysis(
    ["src/edge-agent/edge_agent.py"],
    pathex=["src/edge-agent", "src", "."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    # pyarrow: extra opzionale di pandas mai importato dal progetto (81MB).
    # langchain / openai / modal: l'Edge Agent elabora solo offline (OCRia-nano + LiLT).
    # NON escludere scipy: imagehash.phash lo importa lazy a runtime.
    excludes=[
        "tkinter",
        "matplotlib",
        "IPython",
        "streamlit",
        "pytest",
        "pyarrow",
        "modal",
        "langchain_core",
        "langchain_openai",
        "langchain_google_genai",
        "openai",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EdgeAgent",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="EdgeAgent",
)

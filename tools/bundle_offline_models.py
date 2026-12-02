"""Bundle and verify the offline OCRia-nano + LiLT + detector models for a portable EdgeAgent build.

    python tools/bundle_offline_models.py dist/EdgeAgent/models

Copies the retrained OCRia-nano Latin recognizer (`models/ocria-nano-rec/`), the
paired LiLT token classifier (`models/lilt/`), and the text-box detector ONNX
(`PP-OCRv6_det_small.onnx`), then validates every required file and SHA-256
digest so a partial, corrupted, or unpulled-LFS package can never ship.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "edge-agent"))
sys.path.insert(0, str(ROOT / "src"))

import app_paths  # noqa: E402
import offline_extraction  # noqa: E402

REC_BUNDLE_FILES: tuple[str, ...] = (
    *offline_extraction.REQUIRED_REC_FILES,
    "LICENSE",
)
LILT_BUNDLE_FILES: tuple[str, ...] = (
    *offline_extraction.REQUIRED_LILT_FILES,
    "metrics.json",
    "training_manifest.json",
)


def bundle_offline_models(
    destination: Path,
    *,
    source_models: Path | None = None,
    det_source: Path | None = None,
) -> offline_extraction.OfflineModelPaths:
    """Copy verified offline models into `destination` and fail closed on any integrity mismatch."""
    verified_src = offline_extraction.validate_offline_models(
        models_root=source_models,
        det_path=det_source,
    )

    dest = Path(destination)
    dest_rec = dest / "ocria-nano-rec"
    dest_lilt = dest / "lilt"
    dest_det = dest / "det"
    for folder in (dest_rec, dest_lilt, dest_det):
        folder.mkdir(parents=True, exist_ok=True)

    for name in REC_BUNDLE_FILES:
        src_file = verified_src.rec_dir / name
        if src_file.is_file():
            shutil.copy2(src_file, dest_rec / name)

    for name in LILT_BUNDLE_FILES:
        src_file = verified_src.lilt_dir / name
        if src_file.is_file():
            shutil.copy2(src_file, dest_lilt / name)

    shutil.copy2(verified_src.det_onnx, dest_det / offline_extraction.DET_MODEL_FILENAME)

    return offline_extraction.validate_offline_models(
        models_root=dest,
        det_path=dest_det / offline_extraction.DET_MODEL_FILENAME,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("destination", type=Path, help="Target models/ directory inside the package")
    parser.add_argument("--source-models", type=Path, default=None, help="Source models/ directory")
    parser.add_argument("--det-model", type=Path, default=None, help="Explicit path to PP-OCRv6_det_small.onnx")
    args = parser.parse_args()
    bundled = bundle_offline_models(
        args.destination,
        source_models=args.source_models,
        det_source=args.det_model,
    )
    print(f"[OK] Modelli offline nel pacchetto: {bundled.rec_run} + LiLT + {bundled.det_onnx.name}")


if __name__ == "__main__":
    main()

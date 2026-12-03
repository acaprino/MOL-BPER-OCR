"""Prepare or copy the pinned DINOv3 assets for the offline Edge Agent."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "edge-agent"))

import app_paths
from dinov3_router import BACKBONE, BACKBONE_REVISION, LICENSE_NAME, WEIGHTS_NAME, verify_weights


def bundle(destination: Path, *, download: bool = False) -> Path:
    """Use local assets by default, downloading only during explicit preparation."""
    if download:
        from huggingface_hub import hf_hub_download

        files = [
            Path(hf_hub_download(f"timm/{BACKBONE}", name, revision=BACKBONE_REVISION, token=False))
            for name in (WEIGHTS_NAME, LICENSE_NAME)
        ]
    else:
        source = app_paths.models_dir() / "dinov3"
        files = [verify_weights(source), source / LICENSE_NAME]
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as staging_path:
        staging = Path(staging_path)
        for file in files:
            shutil.copyfile(file, staging / file.name)
        verify_weights(staging)
        for file in files:
            (staging / file.name).replace(destination / file.name)
    return destination / WEIGHTS_NAME


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--download", action="store_true", help="Prepare from the pinned upstream revision.")
    args = parser.parse_args()
    print(f"[OK] DINOv3: {bundle(args.destination, download=args.download)}")


if __name__ == "__main__":
    main()

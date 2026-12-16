"""Build the examples the desktop names a whole screen by (ADR 0067).

Each screenshot is a full screen or a full application window, as the capture grabs it, and its folder says what
it shows:

    <root>/<application>/<page>/*.png   a page of an application of the process (ids of assets/workflow.json)
    <root>/<application>/*.png          a screen of that application that is none of its pages
    <root>/_altro/*.png                 any program outside the process

Usage:
    python tools/build_screen_references.py <root> [--out <file>]

It embeds every screenshot once on the CPU with the pinned DINOv3 weights (models/dinov3) and trains nothing.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "edge-agent"), str(ROOT / "src")]
from screen_recognizer import ARTIFACT_NAME, NEIGHBOURS, Identity, ScreenReferences, write_references  # noqa: E402
from screen_workflow import WorkflowDefinition, load_installed_workflow  # noqa: E402

OTHER_FOLDER = "_altro"
MIN_EXAMPLES = NEIGHBOURS // 2 + 1  # fewer can never be most of the nearest examples
SUFFIXES = (".png", ".jpg", ".jpeg")


def _name(identity: Identity) -> str:
    application, page = identity
    return f"{application or OTHER_FOLDER}{'/' + page if page else ''}"


def _identity(path: Path, root: Path, pages: Mapping[str, set[str]]) -> Identity:
    """What the folder of a screenshot says it shows; refuses a folder that names nothing of the process."""
    parts = path.relative_to(root).parts[:-1]
    if parts == (OTHER_FOLDER,):
        return None, None
    if len(parts) in (1, 2) and parts[0] in pages and (len(parts) == 1 or parts[1] in pages[parts[0]]):
        return parts[0], (parts[1] if len(parts) == 2 else None)
    raise ValueError(f"{path}: its folder names no application or page of the process, nor '{OTHER_FOLDER}'")


def build(
    root: Path, embed: Callable[[Image.Image], Any], geometry: Mapping[str, Any], workflow: WorkflowDefinition,
) -> ScreenReferences:
    """One example per screenshot under root, named by its folder."""
    pages = {application.id: {step.prototype_key for step in application.steps} for application in workflow.applications}
    embeddings: list[Any] = []
    identities: list[Identity] = []
    for path in sorted(p for p in root.rglob("*") if p.suffix.lower() in SUFFIXES):
        identity = _identity(path, root, pages)
        with Image.open(path) as image:
            embedding = embed(image.convert("RGB"))
        if embedding is None:
            raise ValueError(f"{path}: the screenshot could not be embedded")
        embeddings.append(np.asarray(embedding, dtype=np.float32))
        identities.append(identity)
    if not embeddings:
        raise ValueError(f"No screenshot under {root}")
    few = sorted(_name(identity) for identity, count in Counter(identities).items() if count < MIN_EXAMPLES)
    if few:
        raise ValueError(f"Fewer than {MIN_EXAMPLES} screenshots, too few to ever be recognized: {', '.join(few)}")
    return ScreenReferences(np.stack(embeddings), identities, geometry)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, default=None, help="default: the desktop's templates directory")
    args = parser.parse_args(argv)

    import app_paths
    from dinov3_router import DINOv3PageClassifier, screen_geometry

    classifier = DINOv3PageClassifier(app_paths.templates_dir())
    references = build(args.root, classifier.embed_screen, screen_geometry(), load_installed_workflow())
    out = args.out or app_paths.templates_dir() / ARTIFACT_NAME
    write_references(out, references)
    for name, count in sorted(Counter(map(_name, references.identities)).items()):
        print(f"{count:5d}  {name}")
    print(f"{len(references.identities)} examples written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

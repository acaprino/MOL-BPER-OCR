"""Build the window corpus on Modal and find its windows with a backbone: nothing is drawn or computed on this machine.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_window_corpus.py::build
    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_window_corpus.py::measure

`build` starts the simulator in the container of the browser tests (Chrome, Playwright, Selawik for Segoe UI),
captures its PEF pages at several window sizes (bper-emulator/capture_window_sizes.cjs) and writes the corpus to
outputs/window-corpus: the captured windows, the real frames used as backgrounds and manifest.json, the recipes of
tools/window_corpus.py. It is the whole rebuild: one command, the same result for the same arguments.

`measure` composes every recipe and looks for the window with the coarse rule of tools/benchmark_backbones.py.
The references are the nine screenshots of the reference practice, never a capture of the corpus. The rule is told
the proportion of the visible window, which a product would not know.

What travels: the simulator's own practices (role sintetica, invented data), the nine screenshots of the reference
practice (role training) and, as backgrounds, the frames of tests/fixtures/frames reviewed as another application:
real screens, sent only to this account's containers, as tools/modal_tests.py already does.
The DINOv3 weights come under the DINOv3 License, accepted by the owner on 2026-12-02 for measuring.
"""

from __future__ import annotations

import json
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import modal

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent), REPO, f"{REPO}/tools"]

import modal_browser_tests as browser  # noqa: E402  (the image that runs Chrome with the simulator)

CORPUS = ROOT / "outputs" / "window-corpus"
FRAMES = ROOT / "tests" / "fixtures" / "frames"
PAGES = ROOT / "data" / "dataset" / "pratiche" / "51350695"
REPORT = ROOT / ".scratch" / "monitor-schermo" / "misura-finestre.json"
# Not "altro-nulla": several of its reviewed frames show the PEF under a popup, a second window of the application.
BACKGROUND_CLUSTERS = ("altro-app",)
BACKBONES = ("timm:vit_small_patch16_dinov3.lvd1689m", "timm:convnext_tiny.dinov3_lvd1689m")
TOLERANCE = 0.04  # of the window's width: the tolerance of tests/test_screen_monitor.py

app = modal.App("bper-window-corpus")
measure_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "timm", "Pillow>=10.0.0", "numpy")
    .env({"OMP_NUM_THREADS": "4"})
    .add_local_dir(str(PAGES), f"{REPO}/pages", ignore=["*.csv", "*.json"])
    .add_local_file(str(ROOT / "src" / "edge-agent" / "window_finder.py"), f"{REPO}/src/edge-agent/window_finder.py")
    .add_local_dir(str(ROOT / "tools"), f"{REPO}/tools", ignore=["**/__pycache__/**"])
)
if CORPUS.is_dir():  # absent before the first build, and in the containers
    measure_image = measure_image.add_local_dir(str(CORPUS), f"{REPO}/corpus")


@app.function(image=browser.image, cpu=4.0, memory=8192, timeout=1800, retries=0)
def capture_windows(practices: int, sizes: str) -> tuple[str, dict[str, bytes]]:
    """The captures' list and their PNG files, drawn by the simulator in the container's Chrome."""
    command = ["node", "bper-emulator/capture_window_sizes.cjs", "--url", f"http://127.0.0.1:{browser.PORT}",
               "--out", "/tmp/windows", "--practices", str(practices)] + (["--sizes", sizes] if sizes else [])
    server = browser._serve(browser.PORT)
    try:
        done = subprocess.run(command, cwd=REPO, capture_output=True, text=True)
    finally:
        server.terminate()
    if done.returncode:
        raise RuntimeError((done.stdout + done.stderr)[-3000:])
    out = Path("/tmp/windows")
    return (out / "captures.json").read_text(encoding="utf-8"), {png.name: png.read_bytes() for png in out.glob("*.png")}


@app.function(image=measure_image, cpu=4.0, memory=8192, timeout=3600, retries=0)
def locate_windows(backbone: str, limit: int) -> dict[str, Any]:
    """One row per recipe: how well the coarse rule of benchmark_backbones frames the visible window."""
    import benchmark_backbones as bb
    import torch
    from PIL import Image
    from torch.nn.functional import normalize

    from tools.window_corpus import compose

    torch.set_num_threads(4)
    model, patch = bb.load_backbone(backbone)
    means = []
    for page in sorted(Path(REPO, "pages").glob("*.png")):
        grid = bb.patch_grid(model, patch, Image.open(page), 224, 224)
        means.append(grid.reshape(-1, grid.shape[-1]).mean(0))
    detector = normalize(torch.stack(means).mean(0), dim=0)

    corpus = Path(REPO, "corpus")
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for recipe in manifest[: limit or None]:
        background = Image.open(corpus / "backgrounds" / recipe["background"]) if recipe["background"] else None
        frame = compose(recipe, Image.open(corpus / "windows" / recipe["capture"]).convert("RGB"), background)
        truth = tuple(recipe["rect"])
        started = time.perf_counter()
        found = bb.localize(model, patch, detector, frame, (truth[2] - truth[0]) / (truth[3] - truth[1]))
        rows.append({
            "file": recipe["file"], "scene": recipe["scene"], "viewport": "x".join(map(str, recipe["viewport"])),
            "found": list(found), "truth": list(truth), "overlap": round(bb.iou(found, truth), 3),
            "worst_edge": round(max(abs(a - b) for a, b in zip(found, truth)) / (truth[2] - truth[0]), 3),
            "seconds": round(time.perf_counter() - started, 2),
        })
    return {"backbone": backbone, "rows": rows}


ASPECTS = (1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.3)  # width over height of the windows looked for; none is given the truth
SWEEP_WIDTH = 1120


@app.function(image=measure_image, cpu=4.0, memory=8192, timeout=3600, retries=0)
def probe_windows(backbone: str, limit: int) -> dict[str, Any]:
    """Two checks before any rule is written: is the best-matching rectangle's centre inside the window when no
    proportion is given, and is each true side among the strongest lines of pixels on its side of that centre.
    The bare backgrounds are scored too: frames with no window."""
    import benchmark_backbones as bb
    import torch
    from PIL import Image
    from torch.nn.functional import normalize

    from tools.window_corpus import compose
    from tools.window_finder import colour_steps, side_candidates

    torch.set_num_threads(4)
    model, patch = bb.load_backbone(backbone)
    means = []
    for page in sorted(Path(REPO, "pages").glob("*.png")):
        grid = bb.patch_grid(model, patch, Image.open(page), 224, 224)
        means.append(grid.reshape(-1, grid.shape[-1]).mean(0))
    detector = normalize(torch.stack(means).mean(0), dim=0)

    def best_match(frame: Any) -> tuple[float, tuple[int, int, int, int]]:
        width, height = frame.size
        sweep_height = round(SWEEP_WIDTH * height / width / patch) * patch
        grid = bb.patch_grid(model, patch, frame, SWEEP_WIDTH, sweep_height)
        rows, columns, size = grid.shape
        total = torch.zeros(rows + 1, columns + 1, size)
        total[1:, 1:] = grid.cumsum(0).cumsum(1)
        best = (-1.0, (0, 0, 1, 1))
        for wide in range(10, columns + 1, 2):
            for tall in sorted({round(wide / aspect) for aspect in ASPECTS}):
                if not 6 <= tall <= rows:
                    continue
                sums = total[tall:, wide:] - total[tall:, :-wide] - total[:-tall, wide:] + total[:-tall, :-wide]
                scores = normalize(sums, dim=-1) @ detector
                peak = float(scores.max())
                if peak > best[0]:
                    top, left = divmod(int(scores.argmax()), scores.shape[1])
                    best = (peak, (left, top, left + wide, top + tall))
        score, (left, top, right, bottom) = best
        to_x, to_y = width / columns, height / rows
        return score, (round(left * to_x), round(top * to_y), round(right * to_x), round(bottom * to_y))

    corpus = Path(REPO, "corpus")
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for recipe in manifest[: limit or None]:
        background = Image.open(corpus / "backgrounds" / recipe["background"]) if recipe["background"] else None
        frame = compose(recipe, Image.open(corpus / "windows" / recipe["capture"]).convert("RGB"), background)
        started = time.perf_counter()
        score, found = best_match(frame)
        seconds = time.perf_counter() - started
        seed = ((found[0] + found[2]) // 2, (found[1] + found[3]) // 2)
        left, top, right, bottom = truth = tuple(recipe["rect"])
        inside = left <= seed[0] < right and top <= seed[1] < bottom
        ranks: dict[str, Any] = {}
        if inside:
            lines = side_candidates(*colour_steps(frame), seed)
            for side, at, limit_at in (("left", left, 0), ("top", top, 0), ("right", right, frame.width), ("bottom", bottom, frame.height)):
                near = [rank for rank, line in enumerate(lines[side]) if abs(line - at) <= 2]
                ranks[side] = "monitor" if at == limit_at else (near[0] if near else None)
        rows.append({"file": recipe["file"], "practice": recipe["practice"], "scene": recipe["scene"],
                     "viewport": "x".join(map(str, recipe["viewport"])), "score": round(score, 4), "found": list(found),
                     "truth": list(truth), "seed_inside": inside, "ranks": ranks, "seconds": round(seconds, 2)})
    bare = [{"file": path.name, "score": round(best_match(Image.open(path).convert("RGB"))[0], 4)}
            for path in sorted((corpus / "backgrounds").glob("*"))]
    return {"backbone": backbone, "rows": rows, "bare": bare}


def summary(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    """Per value of `key`: how many windows were found (overlap at least 0.5) and how closely."""
    groups: dict[str, list[dict[str, Any]]] = {"all": rows}
    for row in rows:
        groups.setdefault(str(row[key]), []).append(row)
    return {name: {
        "frames": len(group),
        "found": sum(row["overlap"] >= 0.5 for row in group),
        "overlap_median": round(statistics.median(row["overlap"] for row in group), 3),
        "edges_within_tolerance": sum(row["worst_edge"] <= TOLERANCE for row in group),
        "seconds_median": round(statistics.median(row["seconds"] for row in group), 2),
    } for name, group in groups.items()}


@app.local_entrypoint()
def build(practices: int = 3, sizes: str = "", per_capture: int = 2, seed: int = 0) -> None:
    """Rebuild outputs/window-corpus from nothing. `--sizes` as capture_window_sizes.cjs takes them."""
    from tools.window_corpus import recipes

    listing, pngs = capture_windows.remote(practices, sizes)
    captures = sorted(json.loads(listing), key=lambda capture: capture["file"])
    registry = json.loads((FRAMES / "registry.json").read_text(encoding="utf-8"))["frames"]
    backgrounds = sorted(frame["frame"] for frame in registry
                         if frame["reviewed"] and frame["cluster"] in BACKGROUND_CLUSTERS and (FRAMES / frame["frame"]).is_file())
    names = {frame: frame.replace("/", "__") for frame in backgrounds}
    manifest = recipes(captures, sorted(names.values()), per_capture, seed)

    shutil.rmtree(CORPUS, ignore_errors=True)
    (CORPUS / "windows").mkdir(parents=True)
    (CORPUS / "backgrounds").mkdir()
    for name, content in pngs.items():
        (CORPUS / "windows" / name).write_bytes(content)
    for frame, name in names.items():
        shutil.copyfile(FRAMES / frame, CORPUS / "backgrounds" / name)
    (CORPUS / "captures.json").write_text(json.dumps(captures, indent=2), encoding="utf-8")
    (CORPUS / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    scenes = sorted({recipe["scene"] for recipe in manifest})
    sys.stdout.buffer.write(
        f"{len(captures)} windows, {len(names)} real backgrounds, {len(manifest)} recipes ({', '.join(scenes)}) -> {CORPUS}\n"
        .encode("utf-8"))


@app.local_entrypoint()
def measure(limit: int = 0, only: str = "") -> None:
    """`--limit N` reads the first N recipes only (a quick check); `--only` takes backbone names."""
    if not (CORPUS / "manifest.json").is_file():
        raise SystemExit(f"{CORPUS} is missing: run the `build` entry point first")
    chosen = [name for name in BACKBONES if not only or name in only.split(",")]
    results = list(locate_windows.starmap((name, limit) for name in chosen))
    report = [{"backbone": result["backbone"], "by_scene": summary(result["rows"], "scene"),
               "by_viewport": summary(result["rows"], "viewport"), "rows": result["rows"]} for result in results]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for entry in report:
        for table in ("by_scene", "by_viewport"):
            for name, line in entry[table].items():
                sys.stdout.buffer.write(f"{entry['backbone']} {table} {name}: {json.dumps(line)}\n".encode("utf-8"))


@app.function(image=measure_image, cpu=4.0, memory=8192, timeout=600, retries=0)
def evaluate_finder(probe_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Run tools/window_finder.frame_window over every probed recipe using its saved DINOv3 content box."""
    import benchmark_backbones as bb
    from PIL import Image

    from tools.window_corpus import compose
    from tools.window_finder import frame_window

    corpus = Path(REPO, "corpus")
    manifest = {r["file"]: r for r in json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))}
    rows = []
    for probed in probe_rows:
        recipe = manifest[probed["file"]]
        background = Image.open(corpus / "backgrounds" / recipe["background"]) if recipe["background"] else None
        frame = compose(recipe, Image.open(corpus / "windows" / recipe["capture"]).convert("RGB"), background)
        truth = tuple(recipe["rect"])
        content = tuple(probed["found"])
        started = time.perf_counter()
        found = frame_window(frame, content)
        elapsed = time.perf_counter() - started
        rows.append({
            "file": recipe["file"], "scene": recipe["scene"], "viewport": "x".join(map(str, recipe["viewport"])),
            "found": list(found), "truth": list(truth), "content": list(content),
            "overlap": round(bb.iou(found, truth), 3),
            "worst_edge": round(max(abs(a - b) for a, b in zip(found, truth)) / (truth[2] - truth[0]), 3),
            "seconds": round(elapsed, 4),
        })
    return {"rows": rows}


@app.local_entrypoint()
def probe(limit: int = 0) -> None:
    """The two checks of probe_windows for the chosen backbone (ViT-S/16), written to misura-sonda.json."""
    result = probe_windows.remote(BACKBONES[0], limit)
    (REPORT.parent / "misura-sonda.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    sys.stdout.buffer.write(f"{len(result['rows'])} frames, {len(result['bare'])} bare backgrounds\n".encode("utf-8"))


@app.local_entrypoint()
def eval_finder() -> None:
    """Measure tools/window_finder.frame_window on all 380 frames from misura-sonda.json (no model rerun)."""
    sonda_path = REPORT.parent / "misura-sonda.json"
    if not sonda_path.is_file():
        raise SystemExit(f"{sonda_path} is missing: run `probe` first")
    probe_rows = json.loads(sonda_path.read_text(encoding="utf-8"))["rows"]
    result = evaluate_finder.remote(probe_rows)
    out = {"by_scene": summary(result["rows"], "scene"), "by_viewport": summary(result["rows"], "viewport"),
           "rows": result["rows"]}
    (REPORT.parent / "misura-finder.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for table in ("by_scene", "by_viewport"):
        for name, line in out[table].items():
            sys.stdout.buffer.write(f"{table} {name}: {json.dumps(line)}\n".encode("utf-8"))

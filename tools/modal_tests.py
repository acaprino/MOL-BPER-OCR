"""Run tests on a Modal container: this PC is often short of memory, so they do not run here.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_tests.py --args "tests/test_training_dataset.py -q"

The container has what the fast lane needs, with Qt offscreen, torch and transformers for the training cases, the
practice archive (data/dataset) and tests/fixtures: the tests of the simulator and of the archive read them. Run the
fast lane (``-m "not slow"``).
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
DINO_WEIGHTS = Path("models/dinov3/model.safetensors")

app = modal.App("bper-tests")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libgl1", "libegl1", "libglib2.0-0", "libdbus-1-3", "libxkbcommon0", "libfontconfig1", "python3-tk")
    .pip_install("pytest>=8.0", "pytest-cov", "Pillow>=10.0.0", "numpy", "openpyxl>=3.1.2", "pandas", "python-dotenv",
                 "langchain-core", "langchain-openai", "langchain-google-genai", "PyQt6>=6.5.0",
                 "mss>=9.0.0", "imagehash>=4.3.0", "requests>=2.31.0", "openai>=1.51.0",
                 "onnxruntime>=1.20", "rapidocr>=3.10,<4", "opencv-python-headless", "omegaconf",
                 "pyclipper", "shapely")
    .pip_install("torch==2.12.0", "torchvision", "transformers==5.15.0", "tokenizers==0.22.2", "safetensors", "huggingface_hub")
    .pip_install("timm==1.0.31")
    .pip_install("pytest-bdd==9.0.1")
    .env({"QT_QPA_PLATFORM": "offscreen"})
    .add_local_file(str(ROOT / "pyproject.toml"), f"{REPO}/pyproject.toml")
    .add_local_file(str(ROOT / ".env.example"), f"{REPO}/.env.example")
    .add_local_file(str(ROOT / "gui_app.py"), f"{REPO}/gui_app.py")
    .add_local_file(str(ROOT / "main.py"), f"{REPO}/main.py")
    .add_local_file(str(ROOT / "build_exe.bat"), f"{REPO}/build_exe.bat")
    .add_local_file(str(ROOT / "edge_agent.spec"), f"{REPO}/edge_agent.spec")
    .add_local_file(str(ROOT / "requirements.txt"), f"{REPO}/requirements.txt")
    .add_local_file(str(ROOT / "README.md"), f"{REPO}/README.md")
    .add_local_dir(str(ROOT / "data" / "dataset"), f"{REPO}/data/dataset")
    .add_local_file(str(ROOT / "data/processo-mutui/grafo.json"), f"{REPO}/data/processo-mutui/grafo.json")
    .add_local_file(str(ROOT / "data/processo-mutui/casi.jsonl"), f"{REPO}/data/processo-mutui/casi.jsonl")
    .add_local_file(str(ROOT / "data/processo-mutui/catalogo.csv"), f"{REPO}/data/processo-mutui/catalogo.csv")
    .add_local_file(str(ROOT / "data/processo-mutui/copertura.json"), f"{REPO}/data/processo-mutui/copertura.json")
    .add_local_dir(str(ROOT / "models"), f"{REPO}/models", ignore=["**/*.safetensors"])
    .add_local_dir(str(ROOT / "prompts"), f"{REPO}/prompts")
    .add_local_dir(str(ROOT / "src"), f"{REPO}/src",
                   ignore=["edge-agent/backup/**", "edge-agent/assets/**/*.pt", "edge-agent/assets/**/*.png",
                           "**/__pycache__/**"])
    .add_local_dir(str(ROOT / "tests"), f"{REPO}/tests", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "tools"), f"{REPO}/tools", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "bper-emulator"), f"{REPO}/bper-emulator", ignore=["**/__pycache__/**"])
)
if modal.is_local() and (ROOT / DINO_WEIGHTS).is_file():
    image = image.add_local_file(ROOT / DINO_WEIGHTS, f"{REPO}/{DINO_WEIGHTS.as_posix()}")


# The per-shape router cases of tests/test_dinov3_router.py route about 2,500 window-shape screens: about 10 minutes.
@app.function(image=image, cpu=2.0, memory=4096, timeout=3600, retries=0,
              volumes={"/recvol": modal.Volume.from_name("ocria-nano-train").with_mount_options(read_only=True)})
def run_pytest(arguments: list[str]) -> tuple[int, str]:
    done = subprocess.run([sys.executable, "-m", "pytest", *arguments], cwd=REPO, capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


@app.local_entrypoint()
def main(args: str = "tests -q") -> None:
    code, output = run_pytest.remote(shlex.split(args))
    sys.stdout.buffer.write(output.encode("utf-8", "replace"))
    sys.stdout.flush()
    if code:
        raise SystemExit(code)

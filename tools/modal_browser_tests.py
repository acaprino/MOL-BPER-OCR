"""Run the browser tests of tests/browser on a Modal container: Node, Playwright and Chrome live there, not on this PC.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_browser_tests.py --args "tests/browser/bper_pef_pages.cjs"

Without --args every file of tests/browser runs. The container starts the simulator three times, as the tests expect
it: the default one at BPER_TEST_URL, one with --include-reference at BPER_REFERENCE_TEST_URL, and one with the
first generated profile set for the list-column tests.

The Elenco Pratiche is drawn in Lato, embedded in the page (bper-emulator/site/fonts.css), so it measures here as on
Windows. The other pages still ask for "Segoe UI", which a Linux container does not have: the container draws it with
Selawik, the open font Microsoft publishes with close but not identical metrics.

    ... modal run tools/modal_browser_tests.py --measure

re-measures bper-emulator/list_font_metrics.json in the container's Chrome (measure_list_font.cjs).
"""

from __future__ import annotations

import glob
import os
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
PORT, REFERENCE_PORT, NAMES_PORT = 8765, 8766, 8767
# The list-column tests need a name of 30 characters or more and one of 12-14: the first generated set has both.
# They open the reference practice too, so that server has it as well.
NAMES_PROFILES = "bper-emulator/profiles/generated-set-01.json"
NAMES_TESTS = ["tests/browser/bper_list_columns.cjs"]
SEGOE_AS_SELAWIK = (
    "<?xml version='1.0'?><!DOCTYPE fontconfig SYSTEM 'fonts.dtd'><fontconfig><alias binding='same'>"
    "<family>Segoe UI</family><prefer><family>Selawik</family></prefer></alias></fontconfig>"
)

app = modal.App("bper-browser-tests")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "ca-certificates", "unzip", "fontconfig")
    .run_commands(
        "curl -fsSL https://deb.nodesource.com/setup_22.x | bash -",
        "apt-get install -y nodejs",
        "npm install -g playwright@1.55.0",
        "npx playwright install --with-deps chrome",
        "curl -fsSL -o /tmp/selawik.zip https://github.com/microsoft/Selawik/releases/download/1.01/Selawik_Release.zip",
        "unzip -o -j /tmp/selawik.zip '*.ttf' -d /usr/share/fonts/truetype/selawik",
        f"echo \"{SEGOE_AS_SELAWIK}\" > /etc/fonts/local.conf",
        "fc-cache -f && fc-match 'Segoe UI'",
    )
    .pip_install("Pillow>=10.0.0")
    .env({"PLAYWRIGHT_MODULE": "/usr/lib/node_modules/playwright"})
    .add_local_file(str(ROOT / "README.md"), f"{REPO}/README.md")
    .add_local_dir(str(ROOT / "data" / "dataset"), f"{REPO}/data/dataset")
    .add_local_file(str(ROOT / "data/processo-mutui/grafo.json"), f"{REPO}/data/processo-mutui/grafo.json")
    .add_local_file(str(ROOT / "data/processo-mutui/casi.jsonl"), f"{REPO}/data/processo-mutui/casi.jsonl")
    .add_local_file(str(ROOT / "data/processo-mutui/catalogo.csv"), f"{REPO}/data/processo-mutui/catalogo.csv")
    .add_local_file(str(ROOT / "data/processo-mutui/copertura.json"), f"{REPO}/data/processo-mutui/copertura.json")
    .add_local_dir(str(ROOT / "src"), f"{REPO}/src",
                   ignore=["edge-agent/backup/**", "edge-agent/assets/**/*.pt", "**/__pycache__/**"])
    .add_local_dir(str(ROOT / "tests"), f"{REPO}/tests", ignore=["fixtures/frames/**", "**/__pycache__/**"])
    .add_local_dir(str(ROOT / "tools"), f"{REPO}/tools", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "bper-emulator"), f"{REPO}/bper-emulator", ignore=["**/__pycache__/**"])
)


def _serve(port: int, *extra: str) -> subprocess.Popen[bytes]:
    """The simulator on a local port, with its own database; returns once the port answers."""
    server = subprocess.Popen([sys.executable, "bper-emulator/serve_bper_simulator.py", "--db",
                               f"/tmp/pratiche-{port}.sqlite3", "--port", str(port), *extra], cwd=REPO)
    for _ in range(100):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return server
        if server.poll() is not None:
            break
        time.sleep(0.2)
    raise RuntimeError(f"the simulator did not start on port {port}")


@app.function(image=image, cpu=4.0, memory=8192, timeout=3000, retries=0)
def run_browser_tests(files: list[str]) -> tuple[int, str]:
    servers = [_serve(PORT), _serve(REFERENCE_PORT, "--include-reference"),
               _serve(NAMES_PORT, "--include-reference", "--profiles", NAMES_PROFILES)]
    environment = {**os.environ, "PYTHON": sys.executable,
                   "BPER_REFERENCE_TEST_URL": f"http://127.0.0.1:{REFERENCE_PORT}"}
    files = files or sorted(glob.glob("tests/browser/*.cjs", root_dir=REPO))
    code, output = 0, ""
    try:
        for port, group in ((PORT, [f for f in files if f not in NAMES_TESTS]),
                            (NAMES_PORT, [f for f in files if f in NAMES_TESTS])):
            if group:
                done = subprocess.run(["node", "--test", *group], cwd=REPO, capture_output=True, text=True,
                                      env={**environment, "BPER_TEST_URL": f"http://127.0.0.1:{port}"})
                code, output = code or done.returncode, output + done.stdout + done.stderr
    finally:
        for server in servers:
            server.terminate()
    return code, output


@app.function(image=image, cpu=2.0, memory=4096, timeout=900, retries=0)
def measure_list_font() -> tuple[int, str, str]:
    """bper-emulator/measure_list_font.cjs on an export of the default simulator: the new list_font_metrics.json."""
    exported = subprocess.run([sys.executable, "bper-emulator/serve_bper_simulator.py", "--db", "/tmp/measure.sqlite3",
                               "--export", "/tmp/simulatore.html"], cwd=REPO, capture_output=True, text=True)
    if exported.returncode:
        return exported.returncode, exported.stdout + exported.stderr, ""
    done = subprocess.run(["node", "bper-emulator/measure_list_font.cjs", "--html", "/tmp/simulatore.html"], cwd=REPO,
                          capture_output=True, text=True)
    metrics = Path(REPO, "bper-emulator", "list_font_metrics.json")
    return done.returncode, done.stdout + done.stderr, metrics.read_text(encoding="utf-8") if not done.returncode else ""


@app.local_entrypoint()
def main(args: str = "", measure: bool = False) -> None:
    if measure:
        # --measure: rewrite bper-emulator/list_font_metrics.json with the metrics measured in the container's Chrome.
        code, output, metrics = measure_list_font.remote()
        sys.stdout.buffer.write(output.encode("utf-8", "replace"))
        if code:
            raise SystemExit(code)
        (ROOT / "bper-emulator" / "list_font_metrics.json").write_text(metrics, encoding="utf-8")
        return
    code, output = run_browser_tests.remote(shlex.split(args))
    sys.stdout.buffer.write(output.encode("utf-8", "replace"))
    sys.stdout.flush()
    if code:
        raise SystemExit(code)

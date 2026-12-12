"""A Tkinter GUI run works on the selection made when it started.

The run is driven in a subprocess with a real Tk root (skipped where Tk or a
display is unavailable). Only the batch extraction is replaced, because it is
the LLM boundary: it holds the run open while the operator picks another
ground-truth CSV, then returns canned outputs.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
_DRIVE_RUN = r"""
import json
import sys
import threading
from pathlib import Path

work_dir, src_dir = sys.argv[1], sys.argv[2]
sys.path[:0] = [work_dir, src_dir]
import tkinter as tk
from tkinter import messagebox

import extraction.cli
import extraction.evaluation

entered = threading.Event()
release = threading.Event()
evaluated_against = []
real_load_ground_truth = extraction.evaluation.load_ground_truth


def fake_batch(image_paths, **kwargs):
    entered.set()
    release.wait(20)
    return {Path(p).stem: {"fields": {}, "soggetti": [], "fidi": [], "garanzie": [],
                           "_meta_agg": {}, "_status": "OK"} for p in image_paths}


def spy_load_ground_truth(csv_path):
    evaluated_against.append(Path(csv_path).name)
    return real_load_ground_truth(csv_path)


extraction.cli.run_extraction_batch = fake_batch
extraction.evaluation.load_ground_truth = spy_load_ground_truth
messagebox.showinfo = lambda *args, **kwargs: None
messagebox.showerror = lambda *args, **kwargs: None

import gui_app

result = {}
try:
    app = gui_app.App()
except tk.TclError as error:
    print(json.dumps({"tk_unavailable": str(error)}))
    sys.exit(0)
app.withdraw()


def selectors(widget):
    found = []
    for child in widget.winfo_children():
        if isinstance(child, tk.Button) and "Seleziona" in str(child.cget("text")):
            found.append(child)
        found.extend(selectors(child))
    return found


def selector_states():
    return sorted(str(button.cget("state")) for button in selectors(app))


work = Path(work_dir)
for name in ("truth_a.csv", "truth_b.csv"):
    (work / name).write_text(
        "Fotogramma;Denominazione da attribuire;Valore rilevato\nscreen 1;NDG;26871394\n",
        encoding="utf-8",
    )
app.api_key.set("test-key")
app.image_paths = [str(work / "screen 1.png")]
app.csv_path.set(str(work / "truth_a.csv"))
app.start_extraction()


def while_running():
    if not entered.is_set():
        app.after(20, while_running)
        return
    result["selectors_during_run"] = selector_states()
    app.csv_path.set(str(work / "truth_b.csv"))
    app.image_paths = [str(work / "screen 2.png")]
    release.set()
    app.after(20, after_run)


def after_run():
    if not evaluated_against or str(app.btn_run.cget("state")) != "normal":
        app.after(20, after_run)
        return
    app.update()
    result["selectors_after_run"] = selector_states()
    result["evaluated_against"] = evaluated_against
    app.quit()


app.after(20, while_running)
app.after(30000, app.quit)
app.mainloop()
app.destroy()
print(json.dumps(result))
"""


@pytest.fixture(scope="module")
def gui_run_result(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    directory = tmp_path_factory.mktemp("gui-run")
    shutil.copyfile(REPO_ROOT / "gui_app.py", directory / "gui_app.py")
    (directory / ".env").write_text("LLM_PROVIDER=openai\nLLM_MODEL=gpt-4o\n", encoding="utf-8")
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("LLM_", "OPENAI_", "GEMINI_", "GOOGLE_"))
        and key not in ("PROMPTS_DIR", "PYTHON_DOTENV_DISABLED")
    }
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        env[variable] = "1"
    completed = subprocess.run(
        [sys.executable, "-c", _DRIVE_RUN, str(directory), str(REPO_ROOT / "src")],
        cwd=directory, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=90,
    )
    if "No module named 'tkinter'" in completed.stderr:
        pytest.skip("tkinter is not installed")
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    if "tk_unavailable" in result:
        pytest.skip(f"Tk display unavailable: {result['tk_unavailable']}")
    return result


def test_run_evaluates_against_the_csv_selected_at_start(gui_run_result: dict[str, Any]) -> None:
    assert gui_run_result["evaluated_against"] == ["truth_a.csv"]


def test_file_selectors_are_disabled_while_the_run_is_in_progress(gui_run_result: dict[str, Any]) -> None:
    assert gui_run_result["selectors_during_run"] == ["disabled", "disabled"]


def test_file_selectors_are_enabled_again_after_the_run(gui_run_result: dict[str, Any]) -> None:
    assert gui_run_result["selectors_after_run"] == ["normal", "normal"]

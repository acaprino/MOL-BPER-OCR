"""Run the real capture worker on an isolated Xvfb monitor and the local synthetic PEF emulator."""

from __future__ import annotations

import argparse
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import signal
import subprocess
import tempfile
import time
from unittest.mock import patch

import live_test as lt

GEOMETRIES = ("wide", "reference", "maximized")


def scenario(geometry: str, *, both: bool = False, dwell: int | None = None) -> dict:
    data = json.loads((lt.HERE / "live_scenarios/careful-wide.json").read_text(encoding="utf-8"))
    if not both:
        first = data["practices"][0]
        end = next(i for i, step in enumerate(data["steps"]) if step.get("practice", first) != first)
        data.update(practices=[first], steps=data["steps"][:end])
    if dwell is not None:
        data["dwell_ms"] = dwell
    return lt.with_geometry(lt.load_scenario(data), geometry)


def stop_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=8)
    except ProcessLookupError:
        pass
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


@contextmanager
def isolated_monitor(folder: Path):
    # Never sample the current display, home, session or notifications.
    with ExitStack() as stack:
        runtime = folder / "runtime"
        runtime.mkdir(mode=0o700)
        home = folder / "home"
        panel = home / ".config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
        panel.parent.mkdir(parents=True)
        shutil.copyfile("/etc/xdg/xfce4/panel/default.xml", panel)
        log = stack.enter_context((folder / "desktop.log").open("w"))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "DBUS_"))
               and k not in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "SESSION_MANAGER")}
        env.update(HOME=str(home), XDG_RUNTIME_DIR=str(runtime), QT_QPA_PLATFORM="offscreen")
        xvfb = subprocess.Popen(["Xvfb", "-displayfd", "1", "-nolisten", "tcp", "-noreset",
                                 "-screen", "0", "1920x1080x24"], stdout=subprocess.PIPE,
                                stderr=log, text=True, env=env, start_new_session=True)
        stack.callback(stop_group, xvfb)
        display = xvfb.stdout.readline().strip()
        if not display.isdecimal() or xvfb.poll() is not None:
            raise RuntimeError("Could not start a dedicated Xvfb server")
        env["DISPLAY"] = ":" + display
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        desktop = subprocess.Popen(["dbus-run-session", "--", "sh", "-c",
                                    "xfwm4 --compositor=off & sleep 1; xfdesktop & xfce4-panel & wait"],
                                   stdout=log, stderr=log, start_new_session=True)
        stack.callback(stop_group, desktop)
        for _ in range(60):
            tree = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True)
            if "xfce4-panel" in tree and "xfdesktop" in tree and "1920x1080" in tree:
                break
            time.sleep(.25)
        else:
            raise RuntimeError("The isolated Xfce desktop is not ready")
        yield xvfb, desktop


def active_window_id(output: str) -> str | None:
    match = re.search(r"0x[0-9a-fA-F]+", output)
    return match[0] if match and int(match[0], 16) else None


def negative_counts(periods, frames, adoptions) -> dict:
    kept = [f for f in frames if f["kept"]]
    scenes = {}
    for name, start, end in periods:
        count = sum(start <= f["t"] < end for f in kept)
        if not count:
            raise RuntimeError(f"No monitor frames for {name}")
        scenes[name] = dict(frames=count, adoptions=sum(start <= a["t"] < end for a in adoptions))
    # Include launches and transitions in the totals, even if they fall outside a steady scene.
    return dict(frames=len(kept), adoptions=len(adoptions), scenes=scenes)


def distractors(app, worker, processes, errors) -> list:
    """Open unrelated local applications on the test display. Never reuse an existing session."""
    home = Path(os.environ["HOME"])
    note = home / "promemoria.txt"
    note.write_text("Riunione di lunedì\n\n1. Turni di lavoro\n2. Calendario ferie\n", encoding="utf-8")
    scenes = [
        ("desktop", None),
        ("mousepad", ["mousepad", "--disable-server", str(note)]),
        ("xfce4-terminal", ["xfce4-terminal", "--disable-server", "--maximize", "-x", "sleep", "60"]),
        ("thunar", ["thunar", str(home)]),
        ("chromium", [os.environ["CHROME_PATH"], "--no-first-run", "--disable-background-networking",
                      "--user-data-dir=" + str(home / "test-profile"), "--start-maximized", "chrome://settings/"]),
    ]
    periods = []
    worker.start()
    try:
        for name, command in scenes:
            with ExitStack() as stack:
                if command:
                    process = subprocess.Popen(["dbus-run-session", "--", *command], cwd=home, start_new_session=True,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    stack.callback(stop_group, process)
                    # Verify the active application only. No window coordinates reach the worker.
                    for _ in range(80):
                        prop = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], text=True)
                        active = active_window_id(prop)
                        if active:
                            prop = subprocess.run(["xprop", "-id", active, "WM_CLASS"], capture_output=True, text=True)
                            if name in prop.stdout.lower():
                                break
                        time.sleep(.15)
                    else:
                        raise RuntimeError(f"Missing foreground application: {name}")
                time.sleep(.5)
                start = time.time()
                for _ in range(50):
                    app.processEvents()
                    if (any(p.poll() is not None for p in processes) or errors or not worker.isRunning()
                            or worker._capture_lock or (command and process.poll() is not None)):
                        raise RuntimeError(f"Interrupted negative control: {name} {errors}")
                    time.sleep(.1)
                periods.append((name, start, time.time()))
    finally:
        worker.stop()
        worker.wait()
    return periods


def run(app, server, data: dict, out: Path, head: Path | None, processes, *, negatives=False) -> dict:
    from local_extraction_client import LocalExtractionClient
    from workers.capture.bper_capture_worker import BPERCaptureWorker

    out.mkdir(parents=True, exist_ok=False)
    lt.check_roles(json.loads(server.get("/api/practices.json"))["practices"], data["practices"])
    truth = lt.load_truth(server, data["practices"])
    probes = []
    rec = lt.Recorder()
    config = lt.harness_config(out)
    errors = []

    class MonitorWorker(BPERCaptureWorker):
        lock_at = None

        def _lock_capture(self, title, message):
            super()._lock_capture(title, message)
            if self._capture_lock and self.lock_at is None:
                self.lock_at = time.time()

        def _capture_window(self, monitor):
            return None

        def _window_rect(self, win):
            return None

        def _grab_raw(self):
            frame = rec.begin()
            image = super()._grab_raw()
            decision = self._screen_decision
            frame.update(kept=image is not None, partial=self._window_partial, rect=self._cached_window_rect,
                         clipped=self._window_clipped_sides, decision=asdict(decision) if decision else None)
            return image

        def _detect_page(self, image):
            label, confidence, fields = super()._detect_page(image)
            rec.current["routed"] = dict(label=label, score=confidence)
            return label, confidence, fields

        def _acquire(self, job, image, page, score, fields):
            t = rec.current["t"]
            image = image.copy()
            image.info[lt._ORACLE_CAPTURE_TIME] = t
            sequence = super()._acquire(job, image, page, score, fields)
            rec.adoptions.append(dict(t=t, t_acquire=time.time(), page=page.template or page.name,
                                      sequence=sequence, score=score, frame=rec.current["index"]))
            return sequence

    with ExitStack() as stack:
        pipeline = lt.OraclePipeline(lambda: probes, {k: v["screens"] for k, v in truth.items()})
        client = LocalExtractionClient(pipeline=pipeline)
        stack.callback(client.shutdown)
        job = client.start_job()
        worker = MonitorWorker(config, lambda: job, client)
        worker.error.connect(errors.append)
        worker._init_router()
        worker._load_registry()
        worker._router_ready = True
        if head:
            from dinov3_router import screen_geometry, read_head
            worker.router.classifier._screen_head = read_head(head, screen_geometry())
        if not worker.router.reads_screen_head():
            raise RuntimeError("A valid DINOv3 screen head is required")
        source = head or lt.EDGE_AGENT / "assets/templates/bper/screen-head.json"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if negatives:
            periods = distractors(app, worker, processes, errors)
            counts = negative_counts(periods, rec.frames, rec.adoptions)
            report = dict(head_sha256=digest, summary=counts, periods=periods, frames=rec.frames,
                          adoptions=rec.adoptions)
            (out / "run.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
            return counts
        driver = lt.DriverProcess(lt._driver_args(data, server.url, out, headless=False, record=False), out / "driver.log")
        stack.callback(driver.close)
        ready = driver.wait_for("ready", timeout=60)
        worker.start()
        try:
            driver.send("go")
            until = time.monotonic() + 2 * lt.estimate_seconds(data) + 60
            while time.monotonic() < until:
                app.processEvents()
                if any(p.poll() is not None for p in processes) or errors or not worker.isRunning():
                    raise RuntimeError(f"Desktop or capture stopped: {errors}")
                try:
                    event = driver.queue.get(timeout=.05)
                except queue.Empty:
                    continue
                if event["event"] == "probe":
                    probes.append(dict(t=event["t"], state=event["state"]))
                elif event["event"] == "done":
                    break
                elif event["event"] in ("error", "exit"):
                    raise RuntimeError(str(event))
            else:
                raise TimeoutError("The simulator driver did not finish")
            time.sleep(1)
            end = time.time()
        finally:
            worker.stop()
            worker.wait()
        if not probes or not rec.frames or not lt.wait_for_extractions(client, timeout=30):
            raise RuntimeError("Missing simulator probes, monitor frames or extraction results")
        adoptions = lt.with_read_views(rec.adoptions, client.get_results(job))
        score = lt.score_run(lt.truth_segments(probes, end), adoptions, rec.frames, fps=config.fps,
                             lock_at=worker.lock_at if worker._capture_lock else None)
        report = dict(geometry=data["geometry"], practices=data["practices"], reader="oracle", ready=ready,
                      head_sha256=digest, score=score,
                      lock=worker._capture_lock, lock_at=worker.lock_at, adoptions=adoptions, frames=rec.frames)
        (out / "run.json").write_text(json.dumps(report, default=str, indent=1), encoding="utf-8")
        return score["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--head", type=Path, help="Candidate for this process only")
    parser.add_argument("--geometry", choices=GEOMETRIES, nargs="+", default=GEOMETRIES)
    parser.add_argument("--both", action="store_true", help="Include the practice switch and its capture lock")
    parser.add_argument("--dwell", type=int, help="Override default dwell time in milliseconds")
    parser.add_argument("--distractors", action="store_true", help="Run a separate negative control after PEF")
    args = parser.parse_args()
    if args.dwell is not None and args.dwell < 0:
        parser.error("--dwell must be non-negative")
    if "CHROME_PATH" not in os.environ:
        os.environ["CHROME_PATH"] = shutil.which("chromium") or "chromium"
    with tempfile.TemporaryDirectory() as working, isolated_monitor(Path(working)) as processes:
        from PyQt6.QtCore import QCoreApplication

        app = QCoreApplication.instance() or QCoreApplication([])
        server = lt.EmulatorServer(Path(working) / "synthetic.sqlite3", [])
        try:
            for geometry in args.geometry:
                data = scenario(geometry, both=args.both, dwell=args.dwell)
                print(geometry, run(app, server, data, args.out / geometry, args.head, processes), flush=True)
            if args.distractors:
                result = run(app, server, scenario("reference"), args.out / "distractors", args.head,
                             processes, negatives=True)
                print("distractors", result, flush=True)
        finally:
            server.stop()


if __name__ == "__main__":
    main()

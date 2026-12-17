"""Replay a synthetic monitor up to the Edge Agent queue. No OCR, network, OS calls or wall-clock sleeps."""
from types import SimpleNamespace
from unittest.mock import patch

from tools.capture_gate import crop_complete, outcome, sample, summary
from frame_normalize import CaptureWindow


def replay(frame, bounds, router, expected, viewport, window):
    """Drive the production worker. Only the screen, source window, clock and queue are test doubles."""
    from workers.capture import bper_capture_worker as capture

    config = SimpleNamespace(fps=3, monitor_index=1, window_title_contains="", image_scale=None,
                             unsharp_amount=0.8, unsharp_radius=1.2, unsharp_threshold=2, router_mode="ml",
                             dedup_threshold=3, route_retry_seconds=1.0)
    queued = []
    client = SimpleNamespace(tracks_practice_selection=True,
                             ingest_frame=lambda **kw: queued.append(kw["page_type"]) or len(queued)-1)
    worker = capture.BPERCaptureWorker(config, lambda: "probe", api_client=client)
    worker._load_registry()
    worker.router, worker._router_ready = router, True
    monitor = dict(left=0, top=0, width=frame.width, height=frame.height)
    shot = SimpleNamespace(size=frame.size, rgb=frame.tobytes())
    worker._mss_ctx = SimpleNamespace(monitors=[monitor, monitor], grab=lambda _mon: shot)
    source = CaptureWindow(12, 999999, "Probe", tuple(bounds)) if bounds else None
    clock = SimpleNamespace(now=1000.)
    with (patch.object(capture, "capture_window", return_value=source),
          patch.object(capture, "time", SimpleNamespace(time=lambda: clock.now))):
        for tick in range(3):
            clock.now = 1000. + 5*tick
            worker._capture_once()
    if worker._consecutive_capture_errors or len(queued) > 1:
        raise RuntimeError("Capture failure or duplicate enqueue")
    admitted = None
    if queued:
        admitted = next(k for k in ("screen 1", "screen 4", "screen 5", "screen 9")
                        if worker.registry.resolve(k).name == queued[0])
    crop = worker._cached_window_rect
    after = outcome(expected, admitted)
    result = "invalid_crop" if after == "correct" and not crop_complete(crop, viewport, window) else after
    return dict(page=admitted, crop=crop, result=result, after=after, reason=worker._visit_status,
                clipped=worker._window_clipped_sides)


def measure_worker(folder, rows, route, candidate):
    from PyQt6.QtCore import QCoreApplication
    import app_paths
    from llm_router import MLPageRouter
    from tools.capture_gate import INSTALLED, read_head, screen_geometry

    app = QCoreApplication.instance() or QCoreApplication([])
    router = MLPageRouter(app_paths.templates_dir())
    if not router.reads_screen_head():
        raise RuntimeError("The shipped classifier failed to load")
    heads = {key: read_head(path, screen_geometry()) for key, path in
             (("installed", INSTALLED), ("candidate", candidate))}
    outputs = []
    for i, row in enumerate(rows):
        frame, window, viewport, meta = sample(folder, row, "monitor")
        bounds = (0, 0, *frame.size) if route == "session" else None
        if route == "window" and window:
            bounds = row.get("window_original") or window
            _, window, viewport, meta = sample(folder, row, route)
        for name, head in heads.items():
            router.classifier._screen_head = head
            meta[name] = replay(frame, bounds, router, meta["expected"], viewport, window)
        outputs.append(meta)
        if i % 10 == 0:
            print(route, i+1, "/", len(rows), flush=True)
    return dict(**summary(outputs), rows=outputs)

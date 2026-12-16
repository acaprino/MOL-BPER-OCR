"""Dev-tool shim re-exporting the production window edge finder from src/edge-agent/window_finder.py."""

from __future__ import annotations

import sys
from pathlib import Path

_EDGE_AGENT_DIR = str(Path(__file__).resolve().parents[1] / "src" / "edge-agent")
if _EDGE_AGENT_DIR not in sys.path:
    sys.path.insert(0, _EDGE_AGENT_DIR)

from window_finder import (  # noqa: E402, F401
    CANDIDATES,
    COLOUR_STEP,
    LINE_GAP,
    Rect,
    WindowVisibility,
    assess_visibility,
    colour_steps,
    edges_hold,
    frame_window,
    frame_window_in_work_area,
    side_candidates,
    work_area,
)

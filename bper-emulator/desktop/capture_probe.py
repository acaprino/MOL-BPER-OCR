"""Generate an independent synthetic capture test. No fitting or tuning on these cases."""
import argparse
import json
from pathlib import Path
import threading
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright

import capture
from desktop_cases import case
from plan import SCREENS, eligible


# Each case has a different identity, seed and application window.
PROFILES = (
    (0, "reference", (1920, 1080), 311, None),
    (5, "maximized", (1440, 1120), 412, None),
    (10, "free", (1920, 1080), 283, None),
    (3, "maximized", (1536, 1040), 274, None),
    (4, "free", (2560, 1440), 424, (345, 114, 1625, 1139)),
    (1, "free", (2880, 1620), 515, (1050, 160, 2586, 1250)),
    (2, "panel", (2160, 1200), 106, None),
    (7, "maximized", (2560, 1440), 357, None),
)


def profiles(session_check=False):
    if session_check:
        # Separate identities for fullscreen hosts. Pair each visible list
        # with an occlusion and an off-screen application on the same desktop.
        screens = ((1920, 1080), (1600, 1000), (2048, 1152), (2560, 1440))
        for i, size in enumerate(screens):
            practice = case(720 + i * 3, split="test")
            practice.update(key=f"session-pef-{i+1:02d}", number=str(87969100 + i))
            practice["name"] = practice["subjects"][0]["name"] = (
                "LEVANTI DELLAVALLE VILLALTA ALTIMARI".split()[i] + " "
                + "LARA MARCO LISA MAURO".split()[i])
            yield practice, "maximized", size, 127 + i*79, None
        return
    for i, (kind, mode, size, seed, window) in enumerate(PROFILES):
        practice = case(600 + kind, split="test")
        practice.update(key=f"verifica-pef-{i+1:02d}", number=str(87969000 + i))
        practice["name"] = practice["subjects"][0]["name"] = (
            "VALMONTE FIORAVANTI COSTAMARE SELVINI FERRANTI ROSATI ALBINI VIOLANI".split()[i] + " "
            + "ELENA LUCA DAVIDE SOFIA NICOLA GIULIA ENEA TERESA".split()[i])
        yield practice, mode, size, seed, window


def jobs(profile):
    p, mode, size, seed, window = profile
    screens = [k for k in SCREENS if k != "p9" and eligible(p, k)]
    for key in screens + ["home", "search", "instruction", "word_case", "otherhost", "qcase"]:
        job = dict(id=p["key"]+"-"+key, case=p["key"], key=key, mode=mode, seed=seed, size=list(size),
                   peer=p["key"], other="word", zoom=100)
        if window:
            job["window"] = window
        yield job
        if key == "p1":
            for state in ("overlap", "outside"):
                yield dict(job, id=job["id"]+"-"+state, mode=state)


def render(out, chromium, session_check=False):
    out.mkdir(parents=True, exist_ok=True)
    cases = [p for p, *_ in profiles(session_check)]
    capture.CASES.update({p["key"]: p for p in cases})
    capture.LocalSite.assets = capture.capture_assets(out)
    capture.LocalSite.assets["/api/mutui.json"] = (
        json.dumps(dict(capture.GRAPH_DATA, cases=cases), ensure_ascii=False).encode(), "application/json")
    server = ThreadingHTTPServer(("127.0.0.1", 0), capture.LocalSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    capture.BASE = f"http://127.0.0.1:{server.server_port}"
    rows = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chromium, headless=True,
                                         args=["--disable-dev-shm-usage", "--disable-background-networking"])
            page = browser.new_page(locale="it-IT", device_scale_factor=1)
            page.set_default_timeout(10000)
            page.goto(capture.BASE + "/?percorso=home&fermo=1")
            for profile in profiles(session_check):
                for job in jobs(profile):
                    if session_check and job["key"] != "p1":
                        continue
                    uid = job["id"]
                    row, data = capture.shoot(page, job, browser.version)
                    name = uid + ".png"
                    (out / name).write_bytes(data)
                    rows.append(dict(id=uid, file=name, group=job["case"], page=row["step"] or job["key"],
                                     label=row["classe_head"], monitor=row["dimensione"], theme=row["tema"],
                                     app=row["applicativo_esatto"], bar=row["barra"], split="test", fit=False,
                                     **{k: row[k] for k in ("window_original", "window_box", "viewport_box",
                                                            "window_state", "sha256", "container", "seed")}))
                print(profile[0]["key"], len(rows), flush=True)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    if len(set(r["sha256"] for r in rows)) != len(rows):
        raise ValueError("Repeated desktop")
    (out / "manifest.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows),
                                         encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    parser.add_argument("--session-check", action="store_true", help="Render only the independent fullscreen host checks")
    args = parser.parse_args()
    render(args.out, args.chromium, args.session_check)

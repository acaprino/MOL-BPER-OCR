"""Render paired native viewports on the current PEF site, without the archived capture patch."""
from __future__ import annotations

import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import threading
from typing import Any

from pef_layout import Row, expected, missing_fields, physical_box, profiles, shapes, supplementary, views
from capture import EVIDENCE, GRAPH_DATA, LocalSite, ROUTES
from playwright.sync_api import sync_playwright

PREPARE = """async ({key, zoom, hover}) => {
  const {node, p} = PefWorkflow.snapshot();
  if (node !== key) throw Error(node + " instead of " + key);
  const $ = s => document.querySelector(s);
  const pause = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  await document.fonts.ready;
  $("#frame").style.setProperty("--zoom", String(1.38 * zoom / 100));
  dispatchEvent(new Event("resize"));
  await pause();
  if (key === "p2") BperList.show(2);
  if (["p1","p2","p3"].includes(key)) $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
  if (hover) {
    const cell = $('.bl-results td[data-field="tipo"]'), box = cell.getBoundingClientRect();
    cell.dispatchEvent(new PointerEvent("pointerenter",{clientX:box.left+box.width/2,clientY:box.bottom-2}));
    const tip = $(".bl-hint");
    if (tip.hidden || tip.textContent !== p.typeName) throw Error("Missing type description");
    tip.dataset.field = "tooltip_descrizione_bmb";
  }
  if (["p6","p7","p8"].includes(key)) $(".pd-tooltip").scrollIntoView({block:"nearest"});
  if (key === "note_open") $("#pd-request-note").scrollIntoView({block:"nearest"});
  await pause();
  return p.key;
}"""


def render(page: Any, url: str, p: Row, shape: tuple[int,int,int], view: str, folder: Path, scale: float = 1.0) -> None:
    w,h,zoom = shape
    key = "p1" if view == "hover" else view
    uid = f'{p["key"]}-{view}-{w}x{h}-{zoom}'
    if scale != 1:
        uid += f"-dpr{scale:g}"
    page.goto(f'{url}/?caso={p["key"]}&percorso={key}&fermo=1')
    page.wait_for_selector("#frame[data-ready]", state="attached")
    selected = page.evaluate(PREPARE, dict(key=key, zoom=zoom, hover=view=="hover"))
    evidence = page.evaluate(EVIDENCE, dict(origin=[0,0], monitor=[w,h], cover=None, key=key))
    if selected != p["key"] or evidence["viewport"] != [w,h]:
        raise ValueError(uid)
    if view in ("note_open","p9") and evidence["espansa"] != str(view=="note_open").lower():
        raise ValueError(uid)
    node = GRAPH_DATA["nodes"][key]
    step = node.get("screen")
    values = expected(view, evidence["fields"], p["notes"])
    missing = missing_fields(step, evidence["fields"], p["flow"]["consap"])
    if step == 5 and shape == (1912,1012,100) and "n_fido" not in values:
        raise ValueError(f"{uid}: missing credit button")
    for item in evidence["fields"]:
        item["box"] = physical_box(item["box"],scale)
    png = page.screenshot(animations="disabled")
    name = uid+".png"
    tmp = folder/(name+".tmp")
    tmp.write_bytes(png)
    tmp.replace(folder/name)
    row = dict(id=uid, file=name, sha256=hashlib.sha256(png).hexdigest(),
               split=p["split"], practice=p["practice"], number=p["number"], context=p["context"],
               observation=p["observation"], scenario=p["scenario"], type=p["typeCode"], state=p["state"],
               phase=p["phase"], badge=p["evidence"], table_reference=p["table"], app=node["app"],
               node=key, view=view, step=step, image_size=[round(w*scale),round(h*scale)], zoom=zoom,
               pair=p["key"]+"-"+view, values=values, missing=missing,
               eligible=bool(values) and not missing, browser=page.context.browser.version,
               fields=[f for f in evidence["fields"] if f["campo"] in values or f["campo"] == "tooltip_descrizione_fido"])
    dest = folder/(uid+".json")
    dest.with_suffix(".tmp").write_text(json.dumps(row, ensure_ascii=False))
    dest.with_suffix(".tmp").replace(dest)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--chromium")
    cli.add_argument("--extra",action="store_true")
    cli.add_argument("--part", type=int, default=0)
    cli.add_argument("--parts", type=int, default=1)
    cli.add_argument("--split", choices=("val","test","train"), required=True)
    args = cli.parse_args()
    if not 0 <= args.part < args.parts:
        cli.error("--part must be between zero and --parts minus one")
    folder = args.out / args.split
    folder.mkdir(exist_ok=True, parents=True)
    cases = [p for p in profiles() if p["split"] == args.split]
    graph = {k:v for k,v in GRAPH_DATA.items() if k != "execution"}
    payload = json.dumps(dict(exerciseGraph=graph, exercises=cases), ensure_ascii=False).encode()
    LocalSite.assets = {url:(path.read_bytes(),mime) for url,(path,mime) in ROUTES.items()}
    LocalSite.assets["/api/mutui.json"] = (payload,"application/json")
    with ThreadingHTTPServer(("127.0.0.1",0), LocalSite) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=args.chromium, headless=True,
                                     args=["--disable-gpu","--disable-background-networking"])
        base = f"http://127.0.0.1:{server.server_port}"
        batches = [(1.0, i) for i in range(len(list(shapes(cases[0]))))]
        if args.extra:
            batches = [(1.0, 0), (1.25, 1)]
        for scale, i in batches:
            page = browser.new_page(locale="it-IT", device_scale_factor=scale)
            page.set_default_timeout(12000)
            page.on("pageerror", lambda exc: print(exc, flush=True))
            for position, p in enumerate(cases):
                if position % args.parts != args.part:
                    continue
                if args.extra:
                    extra = list(supplementary(p))
                    if i >= len(extra):
                        continue
                    w,h,_ = extra[i]
                    shape = (w,h,100)
                else:
                    shape = list(shapes(p))[i]
                page.set_viewport_size(dict(width=shape[0], height=shape[1]))
                for view in views(p):
                    render(page, base, p, shape, view, folder, scale)
                print(args.split,p["key"],shape,scale,flush=True)
            page.close()
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()

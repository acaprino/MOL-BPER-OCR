"""Reproducible, resumable monitor rendering. See data/desktop-multiapp/README.md."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import sys
import time
import threading
import subprocess
import tempfile
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import ImageGrab
from playwright.sync_api import sync_playwright

from plan import ACTIONS, TRANSIENT, CUSTOM, GRAPH_DATA, PARENT, ROOT, SCREENS, dossiers, plan
from shell import desktop
sys.path.insert(0,str(ROOT))
from tools.screen_head_corpus import STEP_PAGE, OTHER_PEF, EXTRANEOUS

HERE=Path(__file__).parent
ACTIONS_JS=(HERE/"actions.js").read_text()
EVIDENCE=(HERE/"evidence.js").read_text()
from serve_bper_simulator import ROUTES

def capture_assets(out):
    """Use the exact UI that produced the PNGs without altering the interactive exercise catalogue."""
    revision = "872da74c2f77ebeea4c893a388fe65424578065f"
    site = subprocess.check_output(["git","archive","--format=zip",revision,"bper-emulator/site"], cwd=ROOT)
    with tempfile.TemporaryDirectory(dir=out) as directory:
        folder = Path(directory)
        with zipfile.ZipFile(io.BytesIO(site)) as archive:
            archive.extractall(folder)
        # Keep patch handling scoped to a disposable worktree even when out is inside the project.
        subprocess.run(["git","init","-q"],cwd=folder,check=True)
        subprocess.run(["git","apply",str(HERE.resolve()/"capture.patch")],cwd=folder,check=True)
        return {url:((folder/path.relative_to(ROOT)).read_bytes(),mime)
                for url,(path,mime) in ROUTES.items() if (folder/path.relative_to(ROOT)).is_file()}


# Serve only the simulator assets and the isolated synthetic model, never archive or reference routes.
class LocalSite(BaseHTTPRequestHandler):
    assets = {}

    def do_GET(self):
        item=self.assets.get(self.path.split("?")[0])
        if not item or self.headers.get("Host","").split(":")[0]!="127.0.0.1":
            self.send_error(404)
            return
        data,mime=item
        self.send_response(200)
        self.send_header("Content-type",mime)
        self.send_header("Content-length",str(len(data)))
        self.send_header("Cache-Control","private, max-age=3600")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self,*args):
        pass

CASES={p["key"]:p for p in dossiers()}
STEPS=json.loads((ROOT/"src/edge-agent/assets/workflow.json").read_text())["applications"][0]["steps"]


def route(key):
    if key in TRANSIENT:
        return TRANSIENT[key][0]
    if key in ("note_saved","uploaded","handoff","docs_missing"):
        return "upload" if key=="docs_missing" else "noteform"
    return PARENT[key] if key in ACTIONS or key in CUSTOM else key


def app(key):
    if key in CUSTOM:
        return CUSTOM[key][0]
    return dict(outlook="Outlook",explorer="Esplora File",sticky="Note Windows",checklist="Excel").get(
        key,GRAPH_DATA["nodes"][PARENT.get(key,key)]["app"])


def rect_area(b):
    return max(0,b[2]-b[0])*max(0,b[3]-b[1])


def intersect(a,b):
    return [max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])]


def geometry(b,cover,size):
    visible=intersect(b,[0,0,*size])
    occlusion=intersect(visible,cover) if cover else [0]*4
    return visible, [occlusion] if rect_area(occlusion) else [],round((rect_area(visible)-rect_area(occlusion))/rect_area(b),5)


def context_for(browser,headed):
    ctx=browser.new_context(no_viewport=headed, locale="it-IT", **({} if headed else {"device_scale_factor":1}))

    if headed:
        for title in ("Posta in arrivo","Calendario","Intranet"):
            tab=ctx.new_page()
            tab.set_content("<title>"+title+"</title>")
    page=ctx.new_page()
    page.set_default_timeout(6000)
    if headed:
        session=ctx.new_cdp_session(page)
        win=session.send("Browser.getWindowForTarget")["windowId"]
        session.send("Browser.setWindowBounds",dict(windowId=win,bounds=dict(left=0,top=0,width=1364,height=1024)))
        page.bring_to_front()
    else:
        page.goto(BASE+"/?percorso=home&fermo=1")
    return page


def url(key,case,direct):
    return BASE+f"/?caso={case}&percorso={route(key)}&fermo=1&diretta={int(direct)}&modal={int(key=='work_modal')}"


def observe(frame,win,job,cover,zoom,primary):
    key=win["vista"]
    p=CASES[win["caso"]]
    peers=[]
    if key=="many":
        peers=[c for c in CASES.values() if c!=p and c["flow"]["split"]==p["flow"]["split"]][:13]
    frame.wait_for_selector("#frame[data-ready]",state="attached")
    if route(key)=="private":
        frame.frame_locator("#mut-sheet").locator("body[data-ready]").wait_for(state="attached")
    info=frame.evaluate(ACTIONS_JS,dict(key=key,zoom=zoom,typeHover=primary and job.get("type_hover",False),
                                       mode=job["mode"] if primary else "companion",
                                       seed=job["seed"],peers=peers))
    if info["node"]!=route(key) or info["pratica"]!=p["key"]:
        raise ValueError(info)
    view=info["view"]
    application=view["app"]
    role=view.get("role","operativo")
    title=ACTIONS.get(key,view["title"])
    if key in CUSTOM:
        application,title=CUSTOM[key]
        role="supporto" if key=="word_case" else "esterno"
        view=dict(scope="simulazione",sources=[])
    if key in ("rate","instalments","filtered"):
        view=dict(scope="contesto",sources=GRAPH_DATA["nodes"][PARENT[key]]["sources"])
    if key in ("note_saved","uploaded","handoff"):
        view=dict(scope="pagina",sources=["V01@00:42:11","V01@00:43:02","V07@00:48:12"])
    if key in ("check_error","docs_missing"):
        view=dict(scope="simulazione",sources=[])
    if key in ("warning","logout"):
        view=dict(scope="pagina",sources=["V06@00:08:22"])
    if key in ("filters","legend"):
        view=dict(scope="pagina",sources=["data/fonti/2026-11-27-referente"])
    if key in ("work_modal","transition","many","private_bottom","nextpdf"):
        view=dict(scope="contesto",sources=GRAPH_DATA["nodes"][PARENT[key]]["sources"])
    if key in TRANSIENT:
        if key in ("file_open","file_save"):
            application="Esplora File"
            role="supporto"
        view=dict(scope="pagina",sources=[TRANSIENT[key][2]])
    external=role=="esterno"
    vp=win["viewport_box"]
    obs=frame.evaluate(EVIDENCE,dict(origin=vp[:2],monitor=job["size"],cover=cover,key=key))
    if obs["viewport"]!=[vp[2]-vp[0],vp[3]-vp[1]]:
        raise ValueError((vp,obs["viewport"]))
    viewport,occlusions,ratio=geometry(vp,cover,job["size"])
    window,_,_=geometry(win["window_box"],cover,job["size"])
    keys=set() if external else {p["key"]}
    if key=="many":
        keys.update(c["key"] for c in peers)
    if key=="sheet":
        group={c["ndg"] for c in p["flow"]["portfolio"]}
        keys.update(c["key"] for c in CASES.values() if c["ndg"] in group)
    if key in ("note_open","p9") and obs["espansa"]!=str(key=="note_open").lower():
        raise ValueError("Apertura nota incoerente")
    return dict(applicativo_esatto=application, pagina=title, ruolo=role, nel_processo=not external,
        pratica_emulatore=None if external else p["key"], caso_generatore=p["key"],pratiche_visibili=sorted(keys),
        stato=None if external else p["state"], fase=None if external else p["phase"] or None,
        stato_qtask=None if external else GRAPH_DATA["nodes"]["compile" if key=="handoff" else p["flow"]["status"]]["title"],
        tipologia=None if external else p["scenario"], tipo=None if external else p["typeCode"],
        fonte_forma=view["scope"],riferimenti=view["sources"],video_scenario=None if external else p["flow"]["source"],
        step_grafo=PARENT.get(key,key),vista=key,step=GRAPH_DATA["nodes"].get(key,{}).get("screen"),
        window_box=window,viewport_box=viewport,window_original=win["window_box"],viewport_original=vp,
        occlusioni=occlusions,visibilita=ratio,dialoghi=obs["overlays"],scroll=obs["scrolls"],zoom=zoom,
        campi_leggibili=obs["fields"],container=win["container"],righe_elenco=obs["rows"],pannello=obs.get("pagina"))


def classify(row,mode):
    step=row["step"]
    pef=row["applicativo_esatto"].startswith("PEF") or row["applicativo_esatto"]=="Gestione documentale"
    reason=None
    if mode=="overlap":
        reason="finestra_coperta"
    elif mode=="outside":
        reason="fuori_monitor"
    elif row["vista"] in ("transition","loading","credit_wait","price_wait","q_wait"):
        reason="caricamento"
    elif not step:
        reason="fuori_processo" if not row["nel_processo"] else "fuori_catalogo"
    else:
        required=STEPS[step-1]["required_fields"]
        if step==6 and not CASES[row["caso_generatore"]]["flow"]["consap"]:
            required=["tooltip_descrizione_fido"]
        found={f["campo"] for f in row["campi_leggibili"]}
        missing=sorted(set(required)-found)
        if missing:
            reason="campi_non_visibili"
            row["mancanti"]=missing
    row.update(scatto_atteso=reason is None,motivo_no=reason,
               classe_head=STEP_PAGE[step] if reason is None else OTHER_PEF if pef else EXTRANEOUS)
    row["difficolta"]=("limite" if reason in ("caricamento","fuori_monitor","finestra_coperta","campi_non_visibili")
                        or row["vista"] in ("access_error","work_modal","logout","warning","empty")
                        else "pulita" if mode in ("free","maximized","reference","empty") else "operativa")


def shoot(page,job,version):
    mode,key=job["mode"],job["key"]
    w,h=job["size"]
    p=CASES[job["case"]]
    seed=job["seed"]
    direct=key in ("p4","p5","p6","p7","p8","p9","note_open","documents","viewer") and seed//11%4==0
    zoom=job.get("zoom",[90,100,100,110][seed%4]) if key not in ("private","private_bottom") else 100
    if mode=="chromium":
        titles=random.Random(seed).sample(["Posta in arrivo","Calendario","Intranet","File condivisi",
                                            "Portale del personale","Documenti","Area riservata","Agenda"],3)
        for tab,title in zip(page.context.pages[:3],titles):
            tab.evaluate("name=>document.title=name",title)
        page.goto(url(key,p["key"],direct))
        page.mouse.move(8,6)
        bounds=page.evaluate("()=>[screenX,screenY,outerWidth,outerHeight,innerWidth,innerHeight]")
        x,y,ow,oh,iw,ih=bounds
        left=x+(ow-iw)//2
        vp=[left,y+oh-ih-(ow-iw)//2,left+iw,y+oh-(ow-iw)//2]
        if x or y or w-ow not in (0,1) or h-oh not in (0,1):
            raise ValueError(bounds)
        windows=[dict(viewport_box=vp,window_box=[0,0,ow,oh],container="chromium_x11",vista=key,caso=p["key"])]
        meta=dict(tema="sistema",sfondo=None,barra="chromium")
    else:
        page.set_viewport_size(dict(width=w,height=h))
        html,windows,meta=desktop(job,app(key),app(job["other"]),p["created"])
        for i,win in enumerate(windows):
            name="mainapp" if i==0 else "companion"
            html=html.replace('src="/'+name+'"','src="'+url(win["vista"],win["caso"],direct and i==0)+'"')
        page.set_content(html,wait_until="load")
    entries=[]
    for i,win in enumerate(windows):
        cover=windows[1]["window_box"] if mode=="overlap" and not i else windows[0]["window_box"] if mode=="behind" and i else None
        frame=page.main_frame if mode=="chromium" else page.frame(name="companion" if i else "mainapp")
        entries.append(observe(frame,win,job,cover,zoom if not i else 100,not i))
    if not entries:
        entries.append(dict(applicativo_esatto="Desktop",pagina="Scrivania senza applicativi",ruolo="esterno",
            nel_processo=False,pratica_emulatore=None,caso_generatore=p["key"],pratiche_visibili=[],stato=None,
            fase=None,stato_qtask=None,tipologia=None,tipo=None,fonte_forma="simulazione",riferimenti=[],
            video_scenario=None,step_grafo=None,vista=key,step=None,window_box=None,viewport_box=None,
            window_original=None,viewport_original=None,occlusioni=[],visibilita=None,dialoghi=[],scroll=[],
            zoom=100,campi_leggibili=[],container="desktop",righe_elenco=0,pannello=None))
    row=entries[0]
    if job.get("type_hover"):
        row["tooltip_tipo"] = True
        row["riferimenti"] = [{"BMB":"V11@00:01:02.562", "BMS":"V03@00:00:33.688",
                                 "BMM":"V06@00:01:25.812"}[p["typeCode"]]]
    classify(row,mode)
    if mode in ("maximized","free","reference") and row["step"] and not row["scatto_atteso"]:
        raise ValueError(f"{key} campi mancanti {row.get('mancanti')}")
    row["pratiche_visibili"]=sorted({k for ent in entries for k in ent["pratiche_visibili"]})
    if mode=="chromium":
        page.wait_for_timeout(240)
        im=ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
        if im.size!=(w,h):
            raise ValueError(im.size)
        data=io.BytesIO()
        im.save(data,"PNG",compress_level=3)
        png=data.getvalue()
    else:
        png=page.screenshot(animations="disabled",timeout=12000)
    split=p["flow"]["split"]
    row.update(id=job["id"],file="immagini/"+job["id"]+".png",sha256=hashlib.sha256(png).hexdigest(),
        ammesso_trainer=True,dimensione=[w,h],split=split,uso="test" if split=="controllo" else split,
        provenienza="emulatore_mutui_desktop",strumento="Chromium "+version,seed=seed,
        grafo=GRAPH_DATA["id"],variante=mode,window_state="maximized" if mode in ("reference","chromium") else mode,
        ui_scale=1,diretta=direct,altre_finestre=entries[1:],**meta)
    return row,png


def main():
    global BASE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--headed",action="store_true",help="Only on a dedicated 1364x1024 X11 server")
    parser.add_argument("--shard",default="0/1")
    parser.add_argument("--after",type=int,default=0)
    parser.add_argument("--keys",nargs="*")
    parser.add_argument("--ids",nargs="*")
    args=parser.parse_args()
    idx,count=map(int,args.shard.split("/"))
    out=args.out
    for folder in ("immagini","rows"):
        (out/folder).mkdir(parents=True,exist_ok=True)
    jobs=[j for j in plan(list(CASES.values())) if int(j["id"].split("-")[1])>args.after and (j["mode"]=="chromium")==args.headed and
          (not args.keys or j["key"] in args.keys) and (not args.ids or j["id"] in args.ids)][idx::count]
    LocalSite.assets = capture_assets(out)
    html,mime=LocalSite.assets["/"]
    LocalSite.assets["/"]=(html.replace(b"<head>", b'<head><meta name="google" content="notranslate">'),mime)
    LocalSite.assets["/api/mutui.json"]=(json.dumps(dict(GRAPH_DATA,cases=list(CASES.values())),ensure_ascii=False).encode(),"application/json")
    server=ThreadingHTTPServer(("127.0.0.1",0),LocalSite)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    BASE=f"http://127.0.0.1:{server.server_port}"
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH","/usr/bin/chromium"),
            headless=not args.headed,ignore_default_args=["--enable-automation"],
            args=["--test-type","--disable-features=Translate","--lang=it","--disable-dev-shm-usage","--disable-gpu","--disable-background-networking"])
        page=context_for(browser,args.headed)
        start=time.time()
        for i,job in enumerate(jobs):
            dest=out/"rows"/(job["id"]+".json")
            if dest.exists():
                continue
            try:
                row,png=shoot(page,job,browser.version)
                (out/row["file"]).write_bytes(png)
                dest.write_text(json.dumps(row,ensure_ascii=False),encoding="utf-8")
                if i%20==0 or row.get("mancanti"):
                    print(i,len(jobs),round(time.time()-start),job["id"],job["key"],job["mode"],row.get("mancanti"),flush=True)
            except Exception as e:
                print("ERR",job["id"],job["key"],str(e)[:360],flush=True)
                errors.append(job["id"])
                if len(errors)>12:
                    break
        browser.close()
    if errors:
        raise SystemExit(errors)


if __name__=="__main__":
    main()

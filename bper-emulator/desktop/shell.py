"""Desktop shell rendered by the browser at device scale 1. No raster inputs."""
from html import escape
import random

SELF = {"word","word_case","sheet","finance","office","checklist","explorer","sticky","otherhost","shell","teams","calendar","slides","office_mail"}
PALETTES = [
    ("#123559","#2284be","#75cffe"), ("#173f40","#338383","#a1e2cd"),
    ("#181c36","#3a4487","#6d7fdb"), ("#482446","#be6977","#f5ba88"),
    ("#112939","#29435d","#518fa5"), ("#213155","#5478ae","#c6eaff"),
]
ICONS = ["#257ade","#ffc44f","#197e52","#1d6dc2","#784abe","#1999e7","#424b60","#cb4046"]


def icon(i):
    shapes = ['<path d="M3 3h8v8H3zm10 0h8v8h-8zM3 13h8v8H3zm10 0h8v8h-8z"/>',
              '<path d="M1 4h9l3 3h10v14H1z"/><path fill="#ffe080" d="M1 9h22v12H1z"/>',
              '<rect x="7" y="1" width="16" height="22" rx="2"/><rect x="1" y="5" width="15" height="15" rx="2" fill="#126642"/><text x="4" y="16" fill="white" font-size="12">X</text>',
              '<path d="M2 4h20v16H2z"/><path d="M2 5l10 8L22 5" fill="#59b9ef" stroke="white"/>',
              '<circle cx="10" cy="7" r="5"/><rect x="2" y="12" width="16" height="10" rx="5"/><circle cx="19" cy="10" r="4"/>',
              '<circle cx="12" cy="12" r="11"/><path d="M2 12Q12 -1 21 9Q13 4 9 14T22 16Q11 31 2 12" fill="#1ac7a6"/>',
              '<rect x="1" y="2" width="22" height="20" rx="3"/><path d="M5 8l4 4-4 4m7 0h6" stroke="white" fill="none"/>',
              '<rect x="3" y="1" width="18" height="22" rx="2"/><text x="4" y="15" fill="white" font-size="8">PDF</text>']
    return f'<svg width="24" height="24" viewBox="0 0 24 24" fill="{ICONS[i]}">{shapes[i]}</svg>'


def window(key, app, case, rect, rng, mode, dark, name):
    x,y,r,b=rect
    side=185 if mode=="panel" else 0
    own = key in SELF or app=="FICS" or (mode in ("free","maximized") and key in ("calc","othercalc","person","property"))
    caption = "Nuova PEF" if app.startswith("PEF") or app=="Gestione documentale" else app
    web = not own and rng.random()<.7 and app not in ("Adobe Acrobat","Calcolatrice")
    top=0 if own else 78 if web else 34
    border=0
    if mode=="reference":
        side,top,border,web=0,28,4,False
    content=[x+border+side,y+top,r-border,b]
    bar=""
    if top:
        tabs = rng.sample(["Posta in arrivo","Calendario","Intranet","Documenti","Portale servizi","OneDrive"], rng.randrange(1,4))
        bar='<div class="tabs"><span class="controls">─　　 □　　 ×</span>'
        if web:
            bar+="".join(f'<span>◉　{t}　　 ×</span>' for t in tabs)
            bar+=f'<strong>◈　{escape(caption)}　　　 ×</strong>　 ＋</div>'
            bar+='<div class="addr">←　 →　 ⟳　 <span>ⓘ　　 portale.ufficio.test/servizi/</span>　☆　 ●　 ⋮</div>'
        else:
            bar+=f'▣　 {escape(caption)}</div>'
    panel='<aside>⌕　Cerca<br>☆　Preferiti<br>▣　Schede recenti<br>＋　Nuova scheda<br>◷　Cronologia<br>◈　Raccolte</aside>' if side else ""
    hint="rdp" if mode=="reference" else "applicativo" if own else "browser" if web else "app_web"
    css=f"left:{x}px;top:{y}px;width:{r-x}px;height:{b-y}px"
    inner=f"top:{top}px;left:{side+border}px;width:{r-x-side-2*border}px;height:{b-y-top}px"
    return (f'<div class="win" style="{css}">{bar}{panel}<iframe name="{name}" style="{inner}" src="/{name}"></iframe></div>',
            dict(window_box=rect,viewport_box=content,container=hint,caso=case,vista=key))


def desktop(job, app, other_app, date):
    rng=random.Random(job["seed"])
    w,h=job["size"]
    mode=job["mode"]
    tone=rng.randrange(6)
    a,b,c=PALETTES[tone]
    night=rng.choice([True,False])
    dock=rng.randrange(4)==0 and mode!="reference"
    height=40 if mode=="reference" else rng.choice([36,40,44])
    bottom=h-height
    x=rng.randint(35,110)
    y=rng.randint(16,54)
    primary=[0,0,w,bottom]
    secondary=None
    if mode in ("free","behind","overlap"):
        primary=[x,y,w-rng.randrange(50,150),bottom-rng.randint(14,42)]
        if mode=="behind":
            primary[2]-=int(w*.15)
            secondary=[w//4,6,w-12,bottom-10]
        if mode=="overlap":
            secondary=[rng.randrange(w//4,w//2),rng.randrange(78,180),w-14,bottom-6]
    if mode=="free" and job["key"] in ("sticky","calc","othercalc","person","property"):
        width,tool_height={"sticky":(395,348),"calc":(385,642),"othercalc":(385,642),
                      "person":(1100,810),"property":(1010,690)}[job["key"]]
        tool_height=min(tool_height,bottom-40)
        left=rng.randrange(35,w-width-20)
        top=rng.randrange(12,bottom-tool_height-10)
        primary=[left,top,left+width,top+tool_height]
    if mode=="outside":
        offset=rng.randrange(w//5,w//2)
        primary=[-offset,y,w-offset,bottom-30] if rng.randrange(2) else [offset,y,w+offset,bottom-30]
    if mode=="tile":
        cut=int(w*rng.uniform(.49,.61))
        primary=[0,0,cut,bottom]
        secondary=[cut,0,w,bottom]
    if mode == "free" and "window" in job:
        primary = list(job["window"])
        if not (0 <= primary[0] < primary[2] <= w and 0 <= primary[1] < primary[3] <= bottom):
            raise ValueError("The requested free window does not fit on this desktop")
    windows=[]
    markup=[]
    if mode!="empty":
        main,info=window(job["key"],app,job["case"],primary,rng,mode,night,"mainapp")
        windows.append(info)
        markup.append(main)
        if secondary:
            extra,other=window(job["other"],other_app,job["peer"],secondary,rng,"free",night,"companion")
            markup.insert(1 if mode=="overlap" else 0,extra)
            windows.append(other)
    pins=[0,1,5,3,*rng.sample([2,4,6,7],rng.randint(2,4))]
    icons="".join(icon(i) for i in pins)
    clock=f'{rng.randint(8,17):02}:{rng.randint(0,59):02}'
    decor="".join(f'<div class="item">{icon(k)}<br>{label}</div>' for k,label in
                  [(1,"Documenti"),(5,"Browser"),(1,"Condivisa"),(7,"Manuale"),(1,"Archivio")][:rng.randrange(2,6)])
    style=f"""*{{box-sizing:border-box}} body{{margin:0;overflow:hidden;font:13px 'Noto Sans',Arial;
    --base:{'#252932' if night else '#eef3fa'};--surface:{'#35393e' if night else 'white'};
    --ink:{'#f9fafb' if night else '#182436'};color:var(--ink);height:100vh;
    background:radial-gradient(ellipse at {rng.randrange(25,92)}% {rng.randrange(20,88)}%,{c},transparent 49%),
    linear-gradient({rng.randrange(125,215)}deg,{a},{b} 45%,{a})}}
    .item{{text-align:center;width:92px;margin-top:22px;font-size:12px;color:white;text-shadow:1px 1px 2px #111}}
    .win{{position:absolute;background:var(--base);box-shadow:0 6px 22px #0006;overflow:hidden}}
    .tabs{{height:36px;padding:7px 12px;white-space:nowrap;overflow:hidden;font-size:12px}}
    .tabs span,.tabs strong{{display:inline-block;padding:6px 18px;font-weight:400}}
    .tabs strong{{background:var(--surface);border-radius:8px 8px 0 0}}
    .controls{{float:right}}.addr{{height:42px;background:var(--surface);padding:6px 14px;white-space:nowrap}}
    .addr span{{display:inline-block;width:74%;padding:5px 16px;border-radius:20px;background:var(--base)}}
    aside{{padding:14px;line-height:2.9}}iframe{{position:absolute;border:0;background:#fff}}
    .task{{position:absolute;bottom:0;height:{height}px;left:0;right:0;background:var(--base);
    display:flex;gap:17px;align-items:center;padding:0 18px;justify-content:{rng.choice(['center','start'])}}}
    .time{{position:absolute;right:16px;text-align:right;font-size:11px}}
    .dock{{left:32%;right:32%;justify-content:center;bottom:3px;border-radius:13px;box-shadow:0 4px 8px #1114}}"""
    task=f'<div class="task {"dock" if dock else ""}">{icons}'+("" if dock else f'<div class="time">⌃　 ◉　 ITA　　 {clock}<br>{date}</div>')+'</div>'
    return '<!doctype html><meta charset="utf-8"><style>'+style+'</style>'+decor+"".join(markup)+task,windows,dict(
        tema="scuro" if night else "chiaro",sfondo=tone,barra="dock" if dock else "taskbar")

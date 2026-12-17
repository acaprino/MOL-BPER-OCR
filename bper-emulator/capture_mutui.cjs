// Native, unscaled desktop captures. No video, external URL or customer archive is an input.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || "playwright");
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const digest=buf=>require("node:crypto").createHash("sha256").update(buf).digest("hex");
const base=process.env.BPER_TEST_URL || "http://127.0.0.1:8765";
const dest=process.argv[2];
if(!dest || fs.existsSync(dest)) throw Error("Indicare una directory nuova");
if(!["127.0.0.1","localhost"].includes(new URL(base).hostname)) throw Error("Serve il simulatore locale");
const dims=[[1920,1080],[1366,800],[1600,900],[1920,1200],[1536,960],[2048,1152],[1440,900],[2560,1440],[1680,1050],[1920,1080],[2560,1080],[1280,960]];
const forms=["reference","maximized","free","free","maximized","panel","free","half","panel","free","half","maximized"];
const cases=[
  "p3 portal offers price print reports matrix fund p7",
  "qsearch qlist qcase people person contacts iva result",
  "sal property viewer documents loan insurance data",
  "p3 portal documents viewer property notes matrix",
  "p7 fund sheet files calc data viewer",
  "transfer insurance notes property reports matrix pdf",
  "alerts people person contacts loan files pdf",
  "reason monitor menu archive documents p3 p6",
  "reason compile resolutions data sal contacts loan",
  "p3 p6 p8 instruction wait notes p2",
  "p2 offers price print reports wait sheet",
  "home search empty loading menu assign suspend abandon save"
];
const checks={word:".mu-word article",handbook:".mu-conditions",tariffs:".mu-conditions",p1:".bl-results tbody tr",p2:".bl-results tbody tr",p3:"#bper-evidence-tooltip:not([hidden])",
  p4:'[data-panel="subjects"]:not([hidden])',p5:'[data-panel="credit"]:not([hidden])',p6:".pd-tooltip:not([hidden])",
  p7:".pd-tooltip:not([hidden])",p8:".pd-tooltip:not([hidden])",p9:'#pd-request-note',viewer:".pv-view",documents:".gd-table",
  menu:".bl-menu:not([hidden])",reason:".bl-hint:not([hidden])",person:".mu-pop",property:".mu-pop",
  alerts:'[data-panel="segnalazioni"]:not([hidden])',resolutions:'[data-panel="delibere"]:not([hidden])',
  instruction:'[data-panel="istruttoria"]:not([hidden])',home:".hm-primary",search:"#rp-ndg"};
function plan(g) {
  const list=[];
  for(const [idx,p] of g.cases.slice(0,g.captureCount).entries()) {
    const j=idx%12,k=Math.floor(idx/12);
    const extra=["bing","google","office","othercalc","otherfiles","othersearch","manual","otherbing","private","gep","estate"];
    const host=j===11?["f11","f12","f13","f14","f15","f16","f17","f18","f19"]:[];
    const nodes=["p1","p4","p5","p9",...cases[j].split(" "),extra[(j+5*k)%11],...host];
    if (p.flow.status==="check" && j===0) nodes.push("check");
    nodes.push("note_open");
    if (nodes.includes("estate") || j===3) nodes.push("estate_detail");
    if (nodes.includes("gep") || j===4) nodes.push("gep_files");
    for(const [t,key] of [...new Set(nodes)].entries()) {
      add(p,key,t,j,k);
    }
  }
  for(const [idx,p] of g.cases.slice(0,g.captureCount).entries()) {
    const j=idx%12,k=Math.floor(idx/12);
    add(p,"word",11,j,k);
    add(p,(j+k)%2?"handbook":"tariffs",12,j,k);
    if (j===0) add(p,"private",13,j,k);
  }
  function add(p,key,t,j,k) {
    const n=g.nodes[key],seq=list.length+1;
    const shape=(7*t+5*j+3*k)%12;
    const [w,h]=dims[shape], type=forms[shape];
    const dark=(seq+k)%3===1;
    const container=type==="reference"?"rdp":type==="panel"?"browser_laterale":
      n.app==="FICS"?"terminale_5250":["Calcolatrice","Adobe Acrobat","Excel","Word","Listini","Manuale operativo"].includes(n.app)?"app_desktop":
      ["edge","chrome","citrix","app_web"][(j+t)%4];
    const l=type==="free"?60+(seq*19)%120:type==="half" && seq%2?w/2:0;
    const top=type==="free"?22+(seq*11)%52:0;
    const width=type==="free"?w-245-(seq*13)%91:type==="half"?w/2:w;
    const height=h-top-40-(type==="free"?22+(seq*7)%41:0);
    const side=type==="panel"?196:0;
    const head=type==="reference"?28:container==="terminale_5250"?0:container==="app_desktop"?32:
      container==="citrix"?51:container==="app_web"?38:78;
    const status=container==="citrix"?20:0;
    const pad=type==="reference"?4:0;
    const viewport=[l+pad+side,top+head,l+width-pad,top+height-status];
    list.push({p,key,n,seq,w,h,type,dark,container,l,top,width,height,side,head,status,viewport});
  }
  return list;
}
// Render both the host chrome and the application at the target size. The synthetic window is not a resized image.
function desktop(job,url) {
  const {p,n,seq,w,h,type,dark,container,l,top,width,height,side,head,status,viewport:b}=job;
  const title=n.app.startsWith("PEF") || n.app==="Gestione documentale"?"Nuova PEF 3.0":n.app==="Q-Task"?"Incarico "+p.flow.task:n.app;
  const colors=["#295faa","#113c78","#126690","#35646f","#292978","#3c4989"];
  return `<!doctype html><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{overflow:hidden;margin:0;font:14px Arial;background:radial-gradient(ellipse at 74% 69%,#7ed8ff 0%,#1b92ec 13%,transparent 42%),linear-gradient(142deg,${colors[seq%6]},#061b4c);color:white;height:100vh}
    .icon{width:93px;text-align:center;padding:15px 4px;font-size:12px;text-shadow:1px 1px 2px #111}.icon b{display:block;font-size:30px}
    .task{position:absolute;bottom:0;left:0;right:0;height:40px;padding:8px 18px;font:18px Arial;background:${dark?"#1e2c39":"#e7eefb"};color:${dark?"white":"#222"}}
    .task small{float:right;text-align:right;font-size:12px}.win{position:absolute;left:${l}px;top:${top}px;width:${width}px;height:${height}px;background:${dark?"#262829":"#eef2f7"};box-shadow:0 6px 21px #0007;overflow:hidden;color:${dark?"white":"#343840"};font-size:13px;border-radius:${type==="free"?8:0}px}
    .tabs{padding:7px 12px;white-space:nowrap;background:${dark?"#222326":"#dce7f8"};height:35px}.tabs b,.url b{display:inline-block;background:${dark?"#383b3c":"#fff"};padding:6px 20px;width:210px;border-radius:8px 8px 0 0;font-weight:400}.tabs span{float:right;padding-top:4px}
    .url{padding:5px 14px;font-size:15px}.url b{border-radius:24px;width:73%;font:13px Arial;padding:8px 17px}
    aside{padding:15px;line-height:2.9;width:${side}px}.status{position:absolute;bottom:0;left:0;width:100%;height:20px;background:#075994;color:white;padding-left:8px}
    iframe{position:absolute;border:0;top:${b[1]-top}px;left:${b[0]-l}px;width:${b[2]-b[0]}px;height:${b[3]-b[1]}px;background:white}
    </style>
    ${["▤　Cestino","📁　File","▣　Questo PC","☁　OneDrive","🗎　Documenti"].map(x=>`<div class="icon"><b>${x.split("　")[0]}</b>${x.split("　")[1]}</div>`).join("")}
    <div class="task"><small>　⌁　 ◉　 ITA　　 ${9+seq%8}:${String(seq%60).padStart(2,"0")}<br>${p.created}</small>▦　　　 ⌕　　 ▣　　 📁　　 🌐　　 ✉　　 <b style="color:#168756">▦</b>　　 🗎　　 ▤</div>
    <div class="win">${head?`<div class="tabs"><span> ─　　 □　　 × </span>${head>=70?" ◉　Posta in arrivo　　 ×　　 ☁　OneDrive　　 ×　　 ":""}<b>◈　${title}　　　 ×</b>　　${head>=70?"+":""}</div>`:""}
    ${head>=70?`<div class="url">←　　 →　　 ↻　　 <b>ⓘ　　 ${n.app==="Q-Task"?"qtask":"intranet"}.example.invalid/${n.app==="Q-Task"?"Incarico":"procedure"}/</b>　 ☆　　 ◉　　 ⋮</div>`:""}
    ${side?"<aside>⌕　Cerca<br>☆　Preferiti<br>▣　Schede recenti<br>☁　File condivisi<br>◷　Cronologia<br>▤　Raccolte</aside>":""}
    <iframe src="${url}"></iframe>${status?'<div class="status">Connessione attiva　　　Sessione desktop remoto</div>':""}</div>`;
}
const pef=["","elenco_pratiche","elenco_pratiche","elenco_pratiche","elenco_soggetti","gestione_fidi","gestione_fidi","gestione_fidi","gestione_fidi","note_da_richiesta"];
async function shoot(page,job,g) {
  const {key,p,n,seq,w,h,type,dark,container,l,top,width,height,viewport}=job;
  const href=`/?caso=${p.key}&percorso=${key}&fermo=1`;
  await page.setViewportSize({width:w,height:h});
  await page.setContent(desktop(job,base+href),{waitUntil:"load"});
  const sub=page.frames()[1];
  await sub.waitForSelector("#frame[data-ready]",{state:"attached",timeout:6000});
  await sub.evaluate(()=>document.fonts.ready);
  if(key==="private"){
    const child=sub.childFrames()[0];
    await child.waitForSelector("body[data-ready]",{state:"attached",timeout:8000});
    assert.equal(await child.locator('[data-bind="ndg"]').first().innerText(),p.ndg);
  }
  const dom=await sub.evaluate(({sel,key})=>{
    const v=document.querySelector(sel);
    if(!v || !v.getClientRects().length) throw Error(key+" - contenuto assente: "+sel);
    const {node,p}=window.BperMutui.snapshot();
    const box=el=>{const b=el.getBoundingClientRect();return [b.left,b.top,b.right,b.bottom].map(Math.round)};
    const bounds=box(v);
    const dialog=document.querySelector("#mut-content:not([hidden]) .mu-pop,#mut-content:not([hidden]) .mu-calc,#mut-content:not([hidden]) .mu-veil section");
    return {node,case:p.key,viewport:[innerWidth,innerHeight],bounds,dialog:dialog?box(dialog):null,
      detail:document.querySelector("#pd-tip:not([hidden])")?.textContent,
      visible:[...new Set(Array.from(document.querySelectorAll("[data-bind],[data-key],[data-field]")).filter(el=>{
        const r=el.getBoundingClientRect();
        if (!r.width || !r.height || r.right<0 || r.bottom<0 || r.left>=innerWidth || r.top>=innerHeight)return false;
        return el.contains(document.elementFromPoint(Math.min(innerWidth-1,Math.max(0,r.left+r.width/2)),Math.min(innerHeight-1,Math.max(0,r.top+r.height/2))));
      }).map(el=>el.dataset.bind || el.dataset.key || el.dataset.field))]};
  },{sel:checks[key] || (n.app.startsWith("PEF")?"#application":"#mut-content"),key});
  assert.equal(dom.node,key);assert.equal(dom.case,p.key);
  assert.deepEqual(dom.viewport,[viewport[2]-viewport[0],viewport[3]-viewport[1]]);
  if(n.screen) assert(dom.visible.length, "Empty field set for "+key);
  if(key==="p1") assert(dom.visible.includes("ndg"), "Active task outside visible table");
  if(key==="note_open") assert.equal(await sub.locator(".pd-note-toggle").getAttribute("aria-expanded"),"true");
  if(key==="p7") assert.match(dom.detail,/GAR|SOSTEGNI/);
  if(key==="p8") assert.match(dom.detail,/IPOTECA/);
  const id=String(seq).padStart(4,"0"), file="immagini/"+id+".png";
  const png=await page.screenshot({path:path.join(dest,file),animations:"disabled",timeout:12000});
  const external=n.role==="esterno";
  const label=pef[n.screen] || (n.app.startsWith("PEF") || n.app==="Gestione documentale"?"pef_altra":"estraneo");
  const fg=dom.dialog?.map((x,j)=>x+viewport[j%2]) || viewport;
  return {file,sha256:digest(png),id:"mm"+id,dimensione:[w,h],provenienza:"emulatore_mutui_v1",modalita:"N",
    applicativo:n.app.startsWith("PEF")?"pef":n.app,applicativo_esatto:n.app,pagina:pef[n.screen] || (label==="pef_altra"?"pef_altra":key),
    vista:n.screen?"s"+n.screen:key,titolo:n.title,ruolo:n.role,nel_processo:!external,step_grafo:key,grafo:g.id,
    archi_uscenti:g.edges.filter(e=>e.src===key).map(e=>e.id),applicativo_sottostante:({person:"Gestione documentale",property:"Gestione documentale",calc:"Q-Task"})[key] || null,
    caso_generatore:p.key,pratica_emulatore:external?null:p.key,tipologia:external?null:p.scenario,tipo:external?null:p.typeCode,
    stato:external?null:p.state,fase:external?null:p.phase||null,stato_qtask:external?null:g.nodes[p.flow.status].title,
    stato_vista:key==="note_open"?"nota_espansa":key==="p9"?"nota_compatta":key==="loading"?"caricamento":dom.dialog?"finestra_sovrapposta":key==="empty"?"vuota":
      [3,6,7,8].includes(n.screen)||key==="reason"?"tooltip":key==="menu"?"menu":"pronta",
    split:p.flow.split,uso:p.flow.split==="controllo"?"test":p.flow.split,classe_head:label,scatto_atteso:Boolean(n.screen),
    container,window_state:type==="reference"?"maximized":type,tema:dark?"scuro":"chiaro",ui_scale:1,
    aspect_ratio:w/h,viewport_box:viewport,window_box:[l,top,l+width,top+height],foreground_box:fg,
    campi_dom:dom.visible,fonte_forma:n.scope,riferimenti:n.sources,video_scenario:external?null:p.flow.source,
    percorso:href,accettata:true,testo_affidabile:false};
}
(async()=>{
  const g=await (await fetch(base+"/api/mutui.json")).json();
  const jobs=plan(g), rows=[], errors=[];
  fs.mkdirSync(path.join(dest,"immagini"),{recursive:true});
  const browser=await chromium.launch(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{channel:"chrome"});
  let next=0;
  try {
    async function worker() {
      const page=await browser.newPage({deviceScaleFactor:1});
      page.on("pageerror",err=>{errors.push(err.message);console.error(err.stack?.slice(0,440))});
      await page.goto(base+"/?practice=demo&loading=off");
      await page.waitForSelector("#frame[data-ready]",{state:"attached"});
      while(next<jobs.length) {
        const j=next++;
        try { rows[j]=await shoot(page,jobs[j],g); }
        catch(e){errors.push([jobs[j].seq,jobs[j].key,e.message]);console.error(errors.at(-1))}
        if(j%25===0)console.log(j,jobs.length,errors.length);
      }
    }
    await Promise.all([worker(),worker(),worker()]);
    if(errors.length) fs.writeFileSync(path.join(dest,"incomplete.json"),JSON.stringify({errors,rows}));
    assert.deepEqual(errors,[]);
    assert.equal(new Set(rows.map(r=>r.sha256)).size,rows.length);
    fs.writeFileSync(path.join(dest,"manifest.jsonl"),rows.map(r=>JSON.stringify(r)).join("\n")+"\n");
    console.log("OK",rows.length,browser.version());
  } finally { await browser.close(); }
})();

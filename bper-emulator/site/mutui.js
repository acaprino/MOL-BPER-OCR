/* Scenario controller for the opt-in multi-application workbench. F3 controls never enter a capture. */
(() => {
  "use strict";
  const $ = sel => document.querySelector(sel);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch =>
    ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[ch]));
  const params = new URLSearchParams(location.search);
  const statusNames = {null:"Assente · sola PEF",check:"Preistruttoria · Checklist", compile:"Istruttoria · Compilazione PEF",
    wait:"Istruttoria · Attesa delibera", archive:"Archiviata · Abbandonata"};
  const btn = (key, title) => `<button type="button" data-go="${esc(key)}">${esc(title)}</button>`;
  let graph, labels, native, p, root, guide, node, viewOnly, values, subject, asset;
  let trail = [], hits, pefHits;
  const sessions=new Map();
  const entry=window.DataEntry;
  const editorKeys=new Set(["editall","loan","fund","insurance","transfer","sal","notes","person","property","contacts",
    "noteform","upload","producer"]);
  const catalogue=()=>graph.cases.map(item=>item.key===p.key?p:(sessions.get(item.key)?.p || item));
  const out = key => graph.edges.filter(e => e.src === key);
  function guard(key) {
    if (["return_case","suspend","recycle","abandon"].includes(key)) {
      return p.flow.status==="check" && p.flow.issue && !p.flow.issue.handled &&
        !p.flow.disposition && entry.decision(p,graph)===key;
    }
    return ({
    reviewed:p.phase!=="VEP" || p.flow.reviewed===true,
    hit: !p.flow.miss, archived:p.flow.status==="archive",
    reviewCompile:!p.flow.miss && p.flow.status==="compile",
    reviewWait:!p.flow.miss && p.flow.status==="wait",
    reviewArchive:!p.flow.miss && p.flow.status==="archive",
    opening:p.flow.opening, searching:!p.flow.opening,
    canReport:p.flow.status==="check" && !p.flow.issue,
    canResolve:p.flow.status==="check" && Boolean(p.flow.issue),
    canComplete:p.flow.status==="check",
    bubble: ["ATT","ABB","SOS"].includes(p.state),
    editable: !p.flow.locked && !["APP","ABB"].includes(p.state), bstore: p.availableSteps.includes(3),
    checklist: p.flow.status === "check", compiled: p.flow.status === "compile",
    consap: p.flow.consap, surroga: p.flow.surroga, sal: p.flow.sal,
    })[key] ?? !key;
  }
  function eligible(key) {
    const n = graph.nodes[key];
    if (key==="pdf" && !p.flow.file && !p.flow.attachment &&
        !p.flow.documents.some(d=>d.type==="Perizia" && d.state!=="mancante")) return false;
    if (!p.flow.property && ["estate","estate_detail","gep","gep_files","property"].includes(key)) return false;
    if (!n || (n.screen && !p.availableSteps.includes(n.screen))) return false;
    if (!p.flow.status && !n.app.startsWith("PEF") && n.app!=="Gestione documentale") return false;
    if (p.flow.loggedOut && !["p1","logout"].includes(key)) return false;
    if (p.flow.issue && !p.flow.issue.handled && ["suspend","abandon"].includes(key) && !guard(key)) return false;
    const constraint = {reason:"bubble",sal:"sal",fund:"consap",transfer:"surroga",assign:"editable",
      abandon:"editable",suspend:"editable"}[key];
    return !constraint || guard(constraint);
  }
  function inspectable(key) {
    if (!eligible(key)) return false;
    const f=p.flow;
    if (["return_case","recycle"].includes(key)) return f.disposition===key;
    if (key==="complete") return f.completed;
    if (key==="pending") return f.issue && !f.issue.handled && !f.disposition;
    if (key==="resolved") return f.resolutions.length && !f.issue;
    return true;
  }
  function allowed(e) {
    if (!e || e.src!==node || !guard(e.condition) || !eligible(e.dst)) return false;
    if (p.flow.status!=="check" && (editorKeys.has(e.dst) || e.effect==="save")) return false;
    if (p.flow.issue && ["suspend","abandon"].includes(e.effect) && !guard(e.effect)) return false;
    if (node==="exit_dialog" && e.dst!=="logout" && e.dst!==(p.flow.exitSource||"p4")) return false;
    if (e.effect==="wait") return false; // only consult existing decisions
    if (node==="qlist" && p.flow.miss && e.dst!=="qsearch") return false;
    return true;
  }
  const available=()=>out(node).filter(allowed);
  function transition(key) {
    if (key===node) return go(key);
    const edge=out(node).find(e=>e.dst===key);
    if (edge) follow(edge);
  }
  const status=()=>({state:p.state,phase:p.phase,task:p.flow.status});
  function draftKey() {
    return node+":"+(node==="person"||node==="contacts"?subject:node==="property"?asset:"");
  }
  function rememberDraft(ev) {
    const field=ev.target;
    if (node==="noteform") {
      p.flow.noteDraft={text:$("#qt-text").value,type:$("#qt-type").value};
    }
    if (!field.dataset.bind) return;
    (p.flow.drafts[draftKey()]??={})[field.dataset.bind]=field.value;
  }
  function restoreDraft() {
    const draft=p.flow.drafts[draftKey()] || {};
    root.querySelectorAll("[data-bind]").forEach(el=>{
      if (Object.hasOwn(draft,el.dataset.bind)) el.value=draft[el.dataset.bind];
    });
    if (node==="noteform" && p.flow.noteDraft) {
      $("#qt-text").value=p.flow.noteDraft.text;
      $("#qt-type").value=p.flow.noteDraft.type;
    }
  }
  function updateAmounts() {
    const number = value => Number(String(value ?? "").replaceAll(".","").replace(",","."));
    const amount=number(values.da_04), price=number(values.sa_03), appraisal=number(values.sa_06);
    const format = x => x.toLocaleString("it-IT",{useGrouping:"always",minimumFractionDigits:2,maximumFractionDigits:2});
    const ratio = base => base>0 && amount>0 ? format(100*amount/base)+" %" : "";
    values.ca_10=amount>0 && p.flow.mortgagePct?format(p.flow.mortgagePct*amount/100):"";
    values.ca_05=p.flow.consap?ratio(appraisal):"";
    values.ltv=ratio(appraisal);
    values.ltc=ratio(price);
    const cost=price+number(values.sa_04);
    values.equity=cost>0 ? format(Math.max(0,cost-amount)) : "";
    if (p.flow.sal) {
      values.sa_05=price>0 ? format(price+number(values.sa_04)) : "";
      values.sa_10=ratio(appraisal);
      values.sa_11=ratio(number(values.sa_07));
    }
  }
  // Manual jumps never write drafts or change the case. A state action is applied only on its edge.
  function follow(e) {
    if (!allowed(e)) return;
    const f=p.flow;
    if (e.effect==="compile" && !window.QTask.canAdvance(root,f,entry.blockers(p,values,graph))) return;
    if (["report","resolve","finish","return_case","recycle"].includes(e.effect) &&
        !entry.apply(e.effect,p,values,graph,root)) return;
    if (e.src === "person" && e.dst === "contacts") {
      const field = id => root.querySelector('[data-bind="'+id+'"]');
      for (const id of ["pr_01","pr_04","pr_03","pr_05","pr_08","pr_10"]) {
        const input=field(id);
        input.required=true;
        if (!input.value.trim()) input.value="";
        if (!input.reportValidity()) return;
      }
      const date=field("pr_10"), [d,m,y]=date.value.split("/").map(Number);
      const parsed=new Date(y,m-1,d);
      if (!/^\d{2}\/\d{2}\/\d{4}$/.test(date.value) || parsed.getDate()!==d || parsed.getMonth()!==m-1) {
        date.setCustomValidity("Verificare la data di nascita (gg/mm/aaaa)");
        date.oninput=()=>date.setCustomValidity("");
        date.reportValidity();
        return;
      }
    }
    if (e.src==="f11" && e.dst==="f12") {
      const field=root.querySelector(".mu-term input");
      if (field.value==="30") return transition("f14");
      if (field.value && field.value!=="01") {
        field.setCustomValidity("Funzione non disponibile in questa simulazione");
        field.reportValidity();
        field.oninput=()=>field.setCustomValidity("");
        return;
      }
    }
    if (e.src==="f14" && e.dst==="f15") {
      const field=root.querySelector(".mu-term input");
      if (field.value && field.value!=="01") {
        field.setCustomValidity("La simulazione comprende la sola funzione 01 Inserimento Prestipula");
        field.oninput=()=>field.setCustomValidity("");
        field.reportValidity();
        return;
      }
    }
    if (e.src === "f13" && e.dst === "f14") {
      const field = root.querySelector(".mu-term input");
      if (field.value.trim() !== "30") {
        field.setCustomValidity("La funzione documentata per la prestipula è 30");
        field.reportValidity();
        field.oninput = () => field.setCustomValidity("");
        return;
      }
    }
    if (e.dst==="exit_dialog") f.exitSource=node;
    if (e.effect==="logout") f.loggedOut=true;
    if (e.effect==="close") f.loggedOut=false;
    if (e.effect==="reviewed" && p.phase==="VEP" && !viewOnly) p.phase="IST";
    if (e.effect === "work") {
      p.state = "LAV";
      p.flow.reason = "";
      viewOnly = false;
    } else if (e.effect === "assign") {
      p.assignee = $("#mut-assignee").value;
    } else if (["suspend","abandon"].includes(e.effect)) {
      const field = $("#mut-reason");
      if (!field.value.trim()) { field.value = ""; field.reportValidity(); return; }
      p.flow.reason = field.value.trim();
      p.state = e.effect === "suspend" ? "SOS" : "ABB";
      entry.apply(e.effect,p,values,graph,root);
      viewOnly = true;
    } else if (e.effect==="compile") {
      f.completed=true;
      p.flow.status = e.effect;
      p.flow.history.unshift(e.effect);
    } else if (e.src === "menu" && e.dst === "p4") viewOnly = true;
    if (e.effect==="save") {
      const key=draftKey();
      commit();
      delete f.drafts[key];
    }
    go(e.dst,true,e.action);
  }
  function commit() {
    const oldNote=values.no_01;
    root.querySelectorAll("[data-bind]").forEach(el => { values[el.dataset.bind] = el.value; });
    if (values.no_01!==oldNote) p.flow.checkedNote=false;
    updateAmounts();
    window.QTask.invalidate(p.flow);
    if (node === "person") {
      const row = {name:[values.pr_04,values.pr_03].join(" ").trim(),ndg:values.pr_05,role:values.pr_01};
      if (row.name && row.ndg) {
        const i = subject < p.flow.people.length ? subject : p.flow.people.findIndex(s => s.ndg === row.ndg);
        subject = i < 0 ? p.flow.people.length : i;
        p.flow.people[subject] = {...p.flow.people[subject],...row};
      }
    }
    if (["loan","sal","editall","notes"].includes(node)) {
      values.no_09=values.da_04;
      values.no_10=Number(values.da_05);
      values.no_11=Number(values.da_07 || 0);
      values.no_12=values.no_10-values.no_11;
    }
    if (node === "property") {
      const item = Object.fromEntries(Object.entries(values).filter(([k]) => k.startsWith("im_")));
      p.flow.properties[asset] = item;
    }
    if (["person","contacts"].includes(node)) {
      p.flow.contacts[subject] = Object.fromEntries(Object.entries(values).filter(([k]) => /^(co|pr)_/.test(k)));
    }
  }
  function selectRecord(person, index) {
    const prefix = person ? /^(co|pr)_/ : /^im_/;
    for (const k in values) if (prefix.test(k)) delete values[k];
    if (person) {
      subject = index;
      const s = p.flow.people[index];
      Object.assign(values, {pr_02:"Persona Fisica"}, s && {pr_01:s.role,pr_05:s.ndg,
        pr_03:s.name.split(" ").slice(1).join(" "),pr_04:s.name.split(" ")[0]}, p.flow.contacts[index]);
    } else {
      asset = index;
      Object.assign(values,{im_01:index+1,im_02:"Italia"},p.flow.properties[index]);
    }
  }
  const startNode=()=>p.flow.status?graph.entry:"p1";
  function activate(key,origin) {
    if (key===p.key) return;
    sessions.set(p.key,{p,values,subject,asset,trail,node,viewOnly,hits,pefHits});
    const saved=sessions.get(key);
    if (saved) ({p,values,subject,asset,trail,node,viewOnly,hits,pefHits}=saved);
    else choose(key);
    if (origin) {
      // A lookup changes the active dossier. Apply the result edge from the search window.
      node=origin;
      trail=[origin];
      p.flow.miss=false;
    }
  }
  function switchCase(key) {
    activate(key);
    go(node || startNode(),!node);
  }
  function choose(key) {
    const variant=graph.execution.cases.find(item=>item.key===key);
    const selected=graph.cases.find(c=>c.key===(variant?.base || key));
    if (!selected) throw Error("Caso sconosciuto");
    p=structuredClone(selected);
    if (variant) {
      const {state,phase,scenario,status,source,locked}=variant;
      Object.assign(p,{key,state,phase,scenario,variant});
      Object.assign(p.flow,{status,source,locked});
      if (locked) p.availableSteps=p.availableSteps.filter(s=>s<=4);
      if (!status) p.flow.task=null;
    }
    p.flow.journal.push({type:"Nota PEF",text:p.notes});
    Object.assign(p.flow,{attachments:[],history:[p.flow.status]});
    // Immutable source documents remain available after Q-Task edits.
    p.flow.sourceProperties=structuredClone(p.flow.properties);
    p.flow.sourceContacts=structuredClone(p.flow.contacts);
    p.flow.sourcePeople=structuredClone(p.flow.people);
    values = structuredClone(p.flow.values);
    Object.assign(p.flow,{issue:null,disposition:null,completed:false,resolutions:[],drafts:{},events:[]});
    updateAmounts();
    if (p.flow.properties.length) selectRecord(false,0);
    hits=null;
    pefHits=null;
    selectRecord(true, 0);
    asset = 0;
    node=null;
    trail = [];
    viewOnly = ["ABB","APP","SOS","ATT"].includes(p.state);
  }
  function populate() {
    const n = graph.nodes[node];
    const option = (k,title,selected) => `<option value="${k}" ${selected ? "selected" : ""}>${esc(title)}</option>`;
    guide.innerHTML = `<header>Simulatore mutui ${btn("hide","Chiudi · F3")}</header>
      <label>Filtra per numero, nome, prodotto, canale o anomalia<input type="search" id="mut-filter"></label>
      <label>Pratica sintetica<select id="mut-case">${graph.cases.map(c =>
        option(c.key,c.key+" · "+c.number+" · "+c.typeCode+" · "+c.scenario,c.key === (p.variant?.base || p.key))).join("")}</select></label>
      <p>${p.number} · NDG ${p.ndg}<br>PEF · ${p.typeCode} / ${p.state} / ${p.phase || "—"}<br>Q-Task · ${statusNames[p.flow.status]}</p>
      ${p.flow.issue?`<p>${esc(p.flow.issue.reason)} · ${p.flow.issue.handled?"gestita":"aperta"}</p>`:""}
      <label>Vai a una vista<select id="mut-page">${Object.entries(graph.nodes).filter(([k])=>inspectable(k))
        .map(([k,v])=>option(k,v.app+" · "+v.title,k===node)).join("")}</select></label>
      <label>Variante di esercitazione<select id="mut-variant"><option value="">Catalogo ordinario</option>
      ${graph.execution.cases.map(v=>option(v.key,v.scenario,v.key===p.key)).join("")}</select></label>
      ${p.variant?`<p>Variante della pratica ${p.variant.base}. ${esc(p.scenario)}.</p>`:`      <details><summary>Traccia e risultato atteso</summary>
      <p>${esc(p.flow.channel)} · ${esc(p.flow.producer?.name || "Diretto")} · ${esc(p.flow.source || "Variante di catalogo")}</p>
      <ol>${p.exercise.route.map((k,j)=>`<li>${esc(graph.nodes[k].title)}${j?" · "+esc(p.exercise.actions[j-1]):""}</li>`).join("")}</ol>
      <p><b>${esc(p.exercise.expected.result)}</b> · ${esc(p.exercise.expected.action)}</p>
      ${p.exercise.exceptions.map(x=>`<p>${esc(x.document)} · ${x.subject} · ${x.issue}</p>`).join("")}
      ${p.exercise.anomalies.map(a=>`<p>${a.code} · ${a.source} · ${esc(a.observed || "vuoto")} → ${esc(a.expected)}</p>`).join("")}
      <details><summary>Campi da trascrivere</summary>${Object.entries(p.exercise.fields).map(([k,item])=>
        `<p>${esc(labels[k])} · ${item.source.join("/")} → ${item.target}<br>${esc(item.value)}</p>`).join("")}</details></details>
`}
      <p>${esc(n.entry)}</p><p><b>${esc(n.check)}</b></p><p>${esc(n.recovery)}</p>${p.flow.locked?"<p>Fidi non accessibili · ATT. Rileggere la nota e verificare la disponibilità in PEF.</p>":""}<h4>Azioni da questa vista</h4>
      ${available().map(e=>btn(e.dst,e.action+" → "+graph.nodes[e.dst].app)).join("")}
      <h4>Riscontri · ${esc(n.scope)}</h4><small>${n.sources.map(r=>esc(graph.execution.intervals[r]?r.slice(0,3)+" "+graph.execution.intervals[r]:r)).join(" · ") || "Variante simulata"}</small>
      <details><summary>Dati, fonti e vincoli</summary>${n.sections.flatMap(s=>graph.fields[s]).map(([id,label])=>{
        const r=graph.reconciliation[id];
        return `<p><b>${esc(label)}</b> · ${esc(r.requirement)}<br>${esc(r.when)}<br>${esc(r.source.join(", "))} → ${esc(r.target.join(", "))}</p>`;
      }).join("")}
      ${Object.values(graph.execution.local_fields).filter(([,a,b])=>(a+" "+b).split(" ").includes(node))
        .map(([label,src,dst,req,check])=>`<p><b>${esc(label)}</b> · ${esc(req)}<br>${esc(check)}<br>${esc(src)} → ${esc(dst)}</p>`).join("")}</details>
      <h4>Passaggi della sessione</h4><small>${trail.slice(-12).map(k=>esc(graph.nodes[k].title)).join(" → ")}</small>
      <details><summary>Registro degli stati</summary><ol class="de-log">${p.flow.events.slice(-20).map(ev=>
        `<li>${esc(ev.action)} → ${esc(ev.node)} · PEF ${ev.state}/${ev.phase||"—"} · Q-Task ${esc(statusNames[ev.task])}</li>`).join("")}</ol></details>
      <footer>${btn("back","Indietro")}${btn("reset","Ripristina caso")}</footer>`;
  }
  function guideVisible(show) {
    guide.hidden = !show;
    if (show) populate();
  }
  function nativePage(key, n) {
    if (key==="exit_dialog" || key==="logout") {
      const under=p.flow.exitSource||"p4";
      nativePage(under,graph.nodes[under]);
      $('[data-action="exit"]').click();
      if (key==="logout") $('[data-alert="confirm"]').click();
      return;
    }
    const sub = {alerts:["VEP","segnalazioni"],resolutions:["IST","delibere"]}[key];
    const screen = n.screen || (["p9","instruction","save"].includes(key) ? 9 :
      ["p4","alerts","resolutions","documents","viewer","person","property","access_error","busy"].includes(key) ? 4 : 1);
    p.flow.opening=key==="loading" && trail.at(-2)==="menu";
    native(p,key,screen,transition,viewOnly,catalogue(),pefHits,(found,filters)=>{
      if (found.length===1 && found[0].key!==p.key) activate(found[0].key,"search");
      pefHits=found.length>1?found:null;
      p.flow.filters=filters;
    });
    if (key==="busy") {
      $(".pm-veil").hidden=false;
      return;
    }
    if (key==="access_error") {
      const area=$(".pd-window");
      area.innerHTML='<div class="pd-page pef-access"><strong class="pef-brand">BPER</strong>'+
        '<p>Accesso applicazione PEF<br>Si è verificato un errore durante l’esecuzione dell’operazione: java.lang.NullPointerException</p></div>';
      return;
    }
    if (sub) {
      const group = $('[data-group="'+sub[0]+'"]');
      if (group?.getAttribute("aria-expanded") === "false") group.click();
      $('[data-nav="'+sub.join(".")+'"]')?.click();
    }
    if (["documents","viewer","person","property"].includes(key)) {
      $("[data-docs-link]").click();
      if (key !== "documents") {
        const type=key==="property"?"Visura catastale":key==="viewer"?"Preventivo MutuiOnline":"Documento di identità";
        ($('.gd-file[aria-label*="'+type+'"]') || $(".gd-file"))?.click();
      }
    }
    if (key === "instruction" || key === "save") $('[data-page="istruttoria"]').click();
    if (key === "menu") $(".bl-kebab").click();
    if (key === "note_open") $(".pd-note-toggle").click();
    if (key === "p1" && !pefHits && p.state === "ATT") {
      $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
    }
    if (key === "reason") $(".bl-state-note").focus();
    if (n.screen >= 6 && n.screen <= 8) $(".pd-tooltip")?.scrollIntoView({block:"nearest"});
    if (key === "loading" && !params.has("fermo")) {
      const ticket = trail.length, owner=p;
      const dest = trail.at(-2) === "menu" ? "p4" : "p1";
      setTimeout(() => { if (node === key && p===owner && trail.length === ticket) transition(dest); },params.get("loading")==="off"?0:1200);
    }
  }
  function go(key, remember=true,action="Consultazione") {
    if (!eligible(key)) throw Error("Vista non disponibile per questa pratica: "+key);
    if (key!=="pdf") {
      delete p.flow.file;
      delete p.flow.attachment;
      delete p.flow.fromExplorer;
    }
    p.flow.events.push({from:node,node:key,action,...status()});
    node = key;
    if (remember) trail.push(node);
    const n = graph.nodes[node];
    const under = ["person","property","save","monitor","assign","abandon","suspend"].includes(key);
    const pef = under || n.app.startsWith("PEF") || n.app === "Gestione documentale";
    root.replaceChildren();
    root.hidden = pef && !under;
    $("#stage").hidden = !pef;
    if (pef) nativePage(key,n);
    if (!root.hidden) {
      root.className = "mut mut-"+key+(under ? " mut-over" : "");
      const ctx={n,key,p,values,graph,btn,esc,statusNames,subject,hits};
      root.innerHTML = n.app==="Simulatore" ? entry.render(ctx,available()) : window.MutuiPages.render(ctx);
      restoreDraft();
      if (p.flow.status!=="check") {
        for (const el of root.querySelectorAll("button[data-go],[data-bind],[data-qt-save]")) {
          if (!el.dataset.go || editorKeys.has(el.dataset.go) || (editorKeys.has(key) && el.textContent==="Salva")) el.disabled=true;
        }
      }
      if (key==="qsearch" && p.flow.search) window.QTask.restoreSearch(root,p.flow);
      if (key === "private") {
        const child = $("#mut-sheet");
        child.mutuiSheet = window.MutuiPages.sheet(p);
        if (window.BperOffline) child.srcdoc = window.BperOffline.schedaPage;
        else child.src = "/schede/SchedaPrivati/";
        child.onload = () => {
          child.contentDocument.querySelector(".sp-edit")?.addEventListener("click",()=>transition("private_search"));
          child.contentDocument.addEventListener("keydown",ev=>{
            if (["F3","F4"].includes(ev.key)) { ev.preventDefault(); guideVisible(guide.hidden); }
          });
        };
      }
      root.scrollTop = 0;
    }
    document.title = n.title+" – "+n.app;
    const frame = $("#frame");
    frame.classList.toggle("opening",key==="loading" && p.flow.opening);
    frame.dataset.node = key;
    frame.dataset.case = p.key;
    frame.dataset.ready = "true";
    if (!guide.hidden) populate();
    if (location.protocol !== "file:") {
      const url = new URL(location.href);
      url.searchParams.set("percorso",key);
      url.searchParams.set("caso",p.key);
      history.replaceState(null,"",url);
    }
  }
  function route(event) {
    const t = event.target.closest("button,[data-go]");
    if (!t) return;
    if (t.dataset.case && t.dataset.case!==p.key) {
      const search=p.flow.search;
      const results=hits;
      activate(t.dataset.case,"qlist");
      hits=results;
      p.flow.search=search;
    }
    if (t.dataset.record) selectRecord(t.dataset.record === "person", Number(t.dataset.index));
    const key = t.dataset.go;
    if (!key) return;
    if (key === "hide") return guideVisible(false);
    if (key === "reset") { sessions.delete(p.key); choose(p.key); go(startNode()); return; }
    if (key === "back") {
      if (node==="logout") return;
      if (trail.length>1) { trail.pop(); go(inspectable(trail.at(-1)) ? trail.at(-1) : startNode(),false); }
      return;
    }
    if (t.dataset.proposal) p.flow.viewProposal = t.dataset.proposal;
    if (key==="pdf") {
      p.flow.attachment=t.dataset.attachment || "";
      p.flow.file=p.flow.documents.find(d=>d.type===t.dataset.document && d.ndg===t.dataset.subject);
      p.flow.fromExplorer=node==="explorer" || node==="sticky";
    }
    if (key==="private" && node==="private_search") {
      const input=$("#mut-private");
      if (![p.ndg,p.name].some(v=>v.includes(input.value.trim().toUpperCase())) || !input.value.trim()) {
        input.setCustomValidity("Nessuna corrispondenza");
        input.oninput=()=>input.setCustomValidity("");
        input.reportValidity();
        return;
      }
    }
    if (t.hasAttribute("data-cancel") || (t.closest(".qt-popup") && !t.hasAttribute("data-qt-save"))) {
      delete p.flow.drafts[draftKey()];
      if (node==="noteform") delete p.flow.noteDraft;
      return go(key,true,"Annulla");
    }
    if (key === "matrix" && $("#mut-report") && $("#mut-report").value.trim() !== p.flow.task) {
      $("#mut-report").setCustomValidity("Verificare il numero di incarico");
      $("#mut-report").reportValidity();
      $("#mut-report").oninput = e=>e.target.setCustomValidity("");
      return;
    }
    if (key === "qlist" && node === "qsearch") {
      const text = $("#mut-query").value.trim();
      const client=$("#mut-client").value.trim();
      const saved=window.QTask.searchCriteria(root);
      p.flow.search=saved;
      hits=catalogue().filter(row=>{
        const [macro,state]=statusNames[row.flow.status].split(" · ");
        if ($("#qt-status").value && $("#qt-status").value!==state) return false;
        if ($("#qt-macro").value && $("#qt-macro").value!==macro) return false;
        if (row.flow.status==="archive" && !$("#mut-arch").checked) return false;
        if (client && !client.split(/[,;\s]+/).some(id=>row.flow.people.some(person=>person.ndg===id))) return false;
        if (text && ![row.number,row.flow.task,row.ndg,row.key].includes(text)) return false;
        return window.QTask.matchPerson(root,row);
      });
      p.flow.miss=hits.length===0;
    }
    if (node==="estate" && key==="estate_detail") {
      const home=p.flow.sourceProperties[0];
      for (const [id,expected] of [["foglio",home.im_08],["particella",home.im_09],["sub",home.im_10]]) {
        const input=$("#estate-"+id);
        if (input.value && input.value.trim()!==String(expected)) {
          input.closest("details").open=true;
          input.setCustomValidity("Nessuna corrispondenza");
          input.reportValidity();
          input.oninput=()=>input.setCustomValidity("");
          return;
        }
      }
    }
    if (node==="gep" && key==="gep_files") {
      const inputs=[...root.querySelectorAll("[data-criterion]")];
      const invalid=inputs.find(el=>el.value.trim() && el.value.trim()!==el.dataset.criterion);
      if (invalid || !inputs.some(el=>el.value.trim())) {
        const field=invalid || $("#mut-find");
        field.setCustomValidity(invalid?"Nessuna corrispondenza":"Indicare un criterio di ricerca");
        field.oninput=()=>field.setCustomValidity("");
        field.reportValidity();
        return;
      }
      p.flow.gepCriteria=inputs.map(el=>el.value);
    }
    if (key === "estate_detail") {
      const field = $("#mut-find");
      const code = $("#mut-ndg")?.checked ? p.ndg : p.flow.property;
      if (field && field.value.trim() !== code) {
        field.setCustomValidity("Nessuna corrispondenza");
        field.reportValidity();
        field.oninput = () => field.setCustomValidity("");
        return;
      }
    }
    if (key === "result") {
      const input = $("#mut-vat");
      if (!input.reportValidity()) return;
      values.pr_06 = input.value;
    }
    transition(key);
    if (!params.has("fermo") && params.get("loading")!=="off" && !root.hidden &&
        ["qcase","editall","person","property","upload","matrix"].includes(key) && node===key) {
      const spinner=document.createElement("div");
      spinner.className="qt-wait";
      spinner.setAttribute("role","status");
      spinner.setAttribute("aria-label","Caricamento");
      (root.querySelector(".mu-pop") || root).append(spinner);
      setTimeout(()=>spinner.remove(),450);
    }
    if (guide.contains(t) || !guide.hidden) guideVisible(false);
  }
  function nativeActions(event) {
    if (event.detail === 0 && !event.isTrusted) return; // mounting a native page
    const t = event.target.closest("button,a,[role=button]");
    if (!t || t.getAttribute("aria-disabled")==="true") return;
    let key;
    if (t.matches(".bl-kebab")) {
      if (pefHits && t.dataset.case!==p.key) activate(t.dataset.case,"p1");
      pefHits=null;
      key="menu";
    }
    if (t.matches(".bl-state-note")) key="reason";
    if (t.matches(".bl-menu button")) {
      key = {"Avvia Lavorazione":"loading","Visualizza Pratica":"p4","Assegna":"assign",
        "Sospendi":"suspend","Abbandona":"abandon","Monitoraggio Pratica":"monitor"}[t.textContent];
    }
    if (t.matches(".pd-note-toggle")) key=node==="note_open"?"p9":"note_open";
    if (t.dataset.step) key="p"+t.dataset.step;
    if (t.dataset.page==="istruttoria") key="instruction";
    if (t.matches("[data-docs-link]")) key="documents";

    if (t.matches('[aria-label="Sospendi la pratica"]')) key="suspend";
    if (t.dataset.action==="exit") key="exit_dialog";
    if (t.dataset.alert==="confirm") key="logout";
    if (t.dataset.alert==="cancel") key=p.flow.exitSource||"p4";
    if (node==="busy" && t.matches(".pm-buttons button")) key=t.matches(":last-child")?"p4":"p1";
    if (t.matches(".pd-actions .pd-bluebtn") && node==="instruction") key="save";
    if (t.matches('[data-action="next"]')) key=p.phase==="VEP" && !p.flow.reviewed?"alerts":"resolutions";
    if (t.dataset.rs==="review") {
      const current=$(".rs-page select");
      if (current) {
        (p.flow.seen ??= new Set()).add(current.selectedIndex);
        p.flow.reviewed=p.flow.seen.size===current.options.length;
      }
    }
    if (t.dataset.rs==="next") {
      if (!p.flow.reviewed && p.phase==="VEP") {
        event.preventDefault();
        event.stopPropagation();
        const review=$('[data-rs="review"]');
        review.focus();
        review.title="Completare la presa visione di tutti i soggetti";
        return;
      }
      key="p4";
    }
    if (t.dataset.nd==="next") key="p5";
    if (t.dataset.nav) key=({soggetti:"p4",fidi:"p5",delibere:"resolutions",segnalazioni:"alerts",
      documenti:"documents"})[t.dataset.nav.split(".")[1]];
    if (t.matches(".gd-print button:last-child")) key="explorer";
    if (t.dataset.doc || t.matches(".gd-indietro")) {
      // Let the document module keep its own selected subject, filters and scroll position.
      node=t.dataset.doc?"viewer":"documents";
      trail.push(node);
      p.flow.events.push({from:trail.at(-2),node,action:"Consulta documento",...status()});
      $("#frame").dataset.node=node;
      document.title=graph.nodes[node].title+" – Gestione documentale";
      if (location.protocol!=="file:") {
        const url=new URL(location.href);
        url.searchParams.set("percorso",node);
        history.replaceState(null,"",url);
      }
      if (!guide.hidden) populate();
      return;
    }
    if (!key) return;
    event.preventDefault();
    event.stopPropagation();
    transition(key);
  }
  async function start(model,showNative) {
    native=showNative;
    graph=model;
    labels=Object.fromEntries(Object.values(graph.fields).flat());
    choose(params.get("caso") || graph.cases[0].key);
    root=document.createElement("section");
    root.id="mut-content";
    guide=document.createElement("aside");
    guide.id="mut-guide";
    guide.hidden=true;
    document.body.append(root,guide);
    $("#stage").addEventListener("click",nativeActions,true);
    for (const el of [root,guide]) el.addEventListener("click",route);
    const context=()=>({p,node,values});
    root.addEventListener("input",rememberDraft);
    root.addEventListener("change",rememberDraft);
    window.MutuiPages.connect(root,transition,context);
    window.QTask.connect(root,transition,context);
    guide.oninput=e=>{
      if (e.target.id!=="mut-filter") return;
      const text=e.target.value.trim().toLocaleUpperCase("it");
      const select=$("#mut-case");
      graph.cases.forEach((c,j)=>{
        select.options[j].hidden=![c.key,c.number,c.name,c.ndg,c.scenario,c.typeCode,c.flow.task,c.flow.channel,
          c.flow.producer?.name,c.exercise.expected.result,...c.exercise.anomalies.map(a=>a.code)]
          .join(" ").toLocaleUpperCase("it").includes(text);
      });
    };
    guide.onchange=e=>{
      if (e.target.id==="mut-case") switchCase(e.target.value);
      if (e.target.id==="mut-variant") switchCase(e.target.value || p.variant.base);
      if (e.target.id==="mut-page" && !p.flow.loggedOut) go(e.target.value);
    };
    document.addEventListener("keydown",e=>{
      if (e.key==="F3" && /^f\d+$/.test(node)) { e.preventDefault(); go("f11"); return; }
      if (e.key==="F3" || e.key==="F4") { e.preventDefault(); guideVisible(guide.hidden); }
      if (e.key==="Escape" && node==="exit_dialog" && guide.hidden) {
        e.preventDefault();
        transition(p.flow.exitSource||"p4");
        return;
      }
      if (e.key==="Escape" && !e.defaultPrevented) {
        if (!guide.hidden) guideVisible(false);
        else if (node!=="logout" && trail.length>1) { trail.pop(); go(inspectable(trail.at(-1)) ? trail.at(-1) : startNode(),false); }
      }
      if (/^f\d+$/.test(node) && ["Enter","F12"].includes(e.key)) {
        e.preventDefault();
        const edge=out(node).find(x=>x.action.startsWith(e.key==="Enter" ? "Invio" : "F12"));
        if (edge) follow(edge);
      }
    });
    const requested=params.get("percorso");
    go(inspectable(requested) ? requested : startNode());
    guideVisible(params.get("guida")==="1");
    await document.fonts.ready;
  }
  window.BperMutui={start, snapshot:()=>structuredClone({node,p,values,trail})};
})();

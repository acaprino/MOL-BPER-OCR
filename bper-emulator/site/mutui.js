/* Scenario controller for the opt-in multi-application workbench. F3 controls never enter a capture. */
(() => {
  "use strict";
  const $ = sel => document.querySelector(sel);
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch =>
    ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[ch]));
  const params = new URLSearchParams(location.search);
  const statusNames = {check:"Preistruttoria · Checklist", compile:"Istruttoria · Compilazione PEF",
    wait:"Istruttoria · Attesa delibera", archive:"Archiviata · Abbandonata"};
  const btn = (key, title) => `<button type="button" data-go="${esc(key)}">${esc(title)}</button>`;
  let graph, native, p, root, guide, node, viewOnly, values, subject, asset;
  let trail = [];
  const has = flag=>Boolean(p.flow.flags?.includes(flag));
  const entry = ()=>p.flow.exercise?"p1":graph.entry;
  const catalogue = ()=>[...graph.exercises,...graph.cases];
  function promptAction(message,confirmLabel,confirm,cancel=null) {
    const dialog=document.createElement("dialog");
    dialog.className="pef-notice";
    dialog.innerHTML=`<h3>Avviso applicazione PEF</h3><p>${esc(message)}</p>
      <footer>${cancel?'<button value="cancel">Annulla</button>':""}<button value="ok">${esc(confirmLabel)}</button></footer>`;
    dialog.onclick=e=>{if(e.target.matches("button"))dialog.close(e.target.value);};
    dialog.onclose=()=>{dialog.remove();if(dialog.returnValue==="ok")confirm();else cancel?.();};
    document.body.append(dialog);
    dialog.showModal();
  }
  const out = key => graph.edges.filter(e => e.src === key);
  const guard = key => ({
    bubble: ["ATT","ABB","SOS"].includes(p.state),
    editable: !["APP","ABB","SOS"].includes(p.state) && !has("blocked"), bstore: p.availableSteps.includes(3),
    checklist: p.flow.status === "check", compiled: p.flow.status === "compile",
    consap: p.flow.consap, surroga: p.flow.surroga, sal: p.flow.sal,
  })[key] ?? !key;
  function eligible(key) {
    const n = graph.nodes[key];
    if (!n || (n.screen && !p.availableSteps.includes(n.screen))) return false;
    if (!p.flow.status && !(n.app.startsWith("PEF") || n.app==="Gestione documentale")) return false;
    if (p.flow.voucher && ["property","estate","estate_detail","pdf","gep","gep_files"].includes(key)) return false;
    if (has("blocked") && ["instruction","save"].includes(key)) return false;
    if (p.flow.exercise && key==="save" && viewOnly) return false;
    if (p.flow.exercise && key==="loading" && node==="menu" && !guard("editable")) return false;
    const constraint = {reason:"bubble",sal:"sal",fund:"consap",transfer:"surroga",assign:"editable",
      abandon:"editable",suspend:"editable"}[key];
    return !constraint || guard(constraint);
  }
  // Manual jumps never write drafts or change the case. A state action is applied only on its edge.
  function follow(e) {
    if (!e || !guard(e.condition) || !eligible(e.dst)) return;
    if (e.src === "f13" && e.dst === "f14") {
      const field = root.querySelector(".mu-term input");
      if (field.value.trim() !== "30") {
        field.setCustomValidity("La funzione documentata per la prestipula è 30");
        field.reportValidity();
        field.oninput = () => field.setCustomValidity("");
        return;
      }
    }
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
      viewOnly = true;
    } else if (["compile","wait"].includes(e.effect)) {
      p.flow.status = e.effect;
    } else if (e.src === "menu" && e.dst === "p4") viewOnly = true;
    if (p.flow.exercise && e.src==="save") {
      if (e.dst==="p5" && !viewOnly) p.flow.instruction=p.flow.draft;
      delete p.flow.draft;
    }
    if (p.flow.exercise && ["suspend","abandon"].includes(e.effect)) {
      p.flow.loggedOut=true;
      return go("p4");
    }
    if (e.action.startsWith("Salva") || e.id === "save>p5") commit();
    go(e.dst);
  }
  function commit() {
    root.querySelectorAll("[data-bind]").forEach(el => { values[el.dataset.bind] = el.value; });
    if (node === "person") {
      const row = {name:[values.pr_04,values.pr_03].join(" ").trim(),ndg:values.pr_05,role:values.pr_01};
      if (row.name && row.ndg) {
        const i = p.flow.people.findIndex(s => s.ndg === row.ndg);
        subject = i < 0 ? p.flow.people.length : i;
        p.flow.people[subject] = {...p.flow.people[subject],...row};
      }
    }
    if (node === "property") {
      const item = Object.fromEntries(Object.entries(values).filter(([k]) => k.startsWith("im_")));
      p.flow.properties[asset] = {...p.flow.properties[asset],...item};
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
  function choose(key) {
    const selected = catalogue().find(c => c.key === key);
    if (!selected) throw Error("Caso sconosciuto");
    p = structuredClone(selected);
    p.flow.people = structuredClone(p.subjects.filter(s => s.profile!=="joint" && s.profile!=="fund" && !s.name.includes("FONDO DI GARANZIA")));
    p.flow.contacts = [];
    values = window.MutuiPages.initial(p);
    p.flow.contacts[0] = Object.fromEntries(Object.entries(values).filter(([k]) => /^(co|pr)_/.test(k)));
    p.flow.properties = [Object.fromEntries(Object.entries(values).filter(([k]) => k.startsWith("im_")))];
    if (p.flow.exercise) {
      const first=p.flow.properties[0];
      p.flow.properties=p.flow.assets.map((a,j)=>({...first,category:a.category,im_01:j+1,im_10:a.sub,
        im_12:a.category.startsWith("C")?"Pertinenza":a.category==="T"?"Terreno":"Abitazione",
        im_14:a.value.toLocaleString("it-IT"),im_15:a.category==="C6"?19:75+p.flow.serial+j}));
      if (p.flow.properties.length) Object.assign(values,p.flow.properties[0]);
      p.flow.reviewed=[];
    }
    selectRecord(true, 0);
    asset = 0;
    trail = [];
    viewOnly = ["ABB","APP","SOS","ATT"].includes(p.state);
  }
  function populate() {
    const n = graph.nodes[node];
    const option = (k,title,selected) => `<option value="${k}" ${selected ? "selected" : ""}>${esc(title)}</option>`;
    const renderOption=c=>option(c.key,c.key+" · "+c.typeCode+" · "+c.state+" · "+c.scenario,c.key === p.key);
    const group=(title,rows)=>`<optgroup label="${title}">${rows.map(renderOption).join("")}</optgroup>`;
    guide.innerHTML = `<header>Simulatore mutui ${btn("hide","Chiudi · F3")}</header>
      <label>Filtra per numero, canale, variante o video<input type="search" id="mut-filter" placeholder="Es. Green, V06, surroga, ABB"></label>
      <label>Pratica sintetica<select id="mut-case">
        ${group("Dai video",graph.exercises.filter(c=>c.flow.source))}
        ${group("Varianti di catalogo",graph.exercises.filter(c=>!c.flow.source))}
        ${group("Corpus desktop",graph.cases)}
      </select></label>
      ${p.flow.exercise?`<div class="pef-card"><b>${esc(p.scenario)}</b><br>
        ${p.flow.source?esc(p.flow.source+" · "+p.flow.start+"–"+p.flow.end):"Variante sintetica di catalogo"}
        <p>${esc(p.flow.check)}</p>
        ${p.flow.outcome?`<details><summary>Esito nel video</summary>${esc(p.flow.outcome)}</details>`:""}
        ${p.flow.network?esc([p.flow.network,p.flow.agreement].filter(Boolean).join(" · "))+"<br>":""}
        ${p.flow.people.length} persone · ${p.flow.assets.length} unità · ${p.flow.term} mesi
        <br>${esc(p.flow.amount)} € · ${esc(p.flow.rateType)} · ${esc(p.flow.rateCode)}
        <br>${btn("standalone",params.get("standalone")==="1"?"Mostra cornice PEF 3.0":"Apri PEF 2.0 autonoma")}</div>`:""}
      <p>${p.number} · NDG ${p.ndg} · ${p.typeCode} / ${p.state} / ${p.phase || "—"}<br>${statusNames[p.flow.status] || "Solo PEF · nessun incarico Q-Task"}</p>
      <label>Vai a una vista<select id="mut-page">${Object.entries(graph.nodes).filter(([k])=>eligible(k))
        .map(([k,v])=>option(k,v.app+" · "+v.title,k===node)).join("")}</select></label>
      <p>${esc(n.check)}</p><h4>Azioni da questa vista</h4>
      ${out(node).filter(e=>guard(e.condition) && eligible(e.dst)).map(e=>btn(e.dst,e.action+" → "+graph.nodes[e.dst].app)).join("")}
      <h4>Riscontri · ${esc(n.scope)}</h4><small>${n.sources.map(esc).join(" · ") || "Variante simulata"}</small>
      <h4>Passaggi della sessione</h4><small>${trail.slice(-12).map(k=>esc(graph.nodes[k].title)).join(" → ")}</small>
      <footer>${btn("back","Indietro")}${btn("reset","Ripristina caso")}</footer>`;
  }
  function guideVisible(show) {
    guide.hidden = !show;
    if (show) populate();
  }
  function nativePage(key, n) {
    const sub = {alerts:["VEP","segnalazioni"],resolutions:["IST","delibere"]}[key];
    const screen = n.screen || (["p9","instruction","save"].includes(key) ? 9 :
      ["p4","alerts","resolutions","documents","viewer","person","property"].includes(key) ? 4 : 1);
    native(p, key, screen, go, viewOnly, graph.exercises, choose);
    if (sub) {
      const group = $('[data-group="'+sub[0]+'"]');
      if (group?.getAttribute("aria-expanded") === "false") group.click();
      $('[data-nav="'+sub.join(".")+'"]')?.click();
    }
    if (["documents","viewer","person","property"].includes(key)) {
      $("[data-docs-link]").click();
      if (key !== "documents") $(".gd-file")?.click();
    }
    if (key === "instruction" || key === "save") {
      $('[data-page="istruttoria"]').click();
      if (p.flow.draft!=null && $("#pef-instruction")) $("#pef-instruction").value=p.flow.draft;
    }
    if (p.flow.loggedOut) window.BperDetail.logout();
    if (key === "menu") $(".bl-kebab").click();
    if (key === "note_open") $(".pd-note-toggle").click();
    if (key === "p1" && p.state === "ATT") {
      $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
    }
    if (key === "reason") $(".bl-state-note").focus();
    if (has("warning") && screen>=4) $(".pd-identity").append("   AVVISI IN CORSO - NON BLOCCANTE: M0400 - ARROTO");
    if (key === "property") {
      const unit=p.flow.assets?.[asset];
      const sheet = $(".pv-sheet");
      if (sheet) sheet.innerHTML = `<h2>Visura attuale • Catasto fabbricati</h2><hr>
        <h3>Immobile di catasto fabbricati</h3><p>Comune di ${esc(p.flow.town)}</p>
        <p>Foglio ${12+p.flow.serial}　 Particella ${350+p.flow.serial}　 Subalterno ${unit?.sub || p.flow.serial%7+1}</p>
        <p>Via delle Vigne ${p.flow.serial}　 Superficie ${75+p.flow.serial} m²</p><hr>
        <h3>Dati di classamento</h3><p>Categoria ${unit?esc(unit.category):"A/2 • abitazione di tipo civile"}</p>`;
      const title=$(".pv-title");
      if (title) title.textContent="Visura_catastale_"+(unit?.code || p.flow.property)+".pdf";
    }
    if (n.screen >= 6 && n.screen <= 8) $(".pd-tooltip")?.scrollIntoView({block:"nearest"});
    if (key === "loading" && !params.has("fermo")) {
      const ticket = trail.length;
      const dest = trail.at(-2) === "menu" ? "p4" : "p1";
      setTimeout(() => { if (node === key && trail.length === ticket) go(dest); },1200);
    }
  }
  function go(key, remember=true) {
    if (p.flow.loggedOut && key!=="p4") return;
    if (key==="save" && $("#pef-instruction")) p.flow.draft=$("#pef-instruction").value;
    if (!eligible(key)) throw Error("Vista non disponibile per questa pratica: "+key);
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
      root.innerHTML = window.MutuiPages.render({n,key,p,values,graph,btn,esc,statusNames,subject});
      if (key === "private") {
        const child = $("#mut-sheet");
        child.mutuiSheet = window.MutuiPages.sheet(p);
        if (window.BperOffline) child.srcdoc = window.BperOffline.schedaPage;
        else child.src = "/schede/SchedaPrivati/";
        child.onload = () => {
          child.contentDocument.addEventListener("keydown",ev=>{
            if (["F3","F4"].includes(ev.key)) { ev.preventDefault(); guideVisible(guide.hidden); }
          });
        };
      }
      root.scrollTop = 0;
    }
    $("#application").classList.toggle("pef-standalone",params.get("standalone")==="1" && pef && !$("#detail-view").hidden);
    if(p.flow.exercise && !root.hidden)root.querySelectorAll("[data-go]").forEach(b=>{if(!eligible(b.dataset.go))b.disabled=true;});
    document.title = n.title+" – "+n.app;
    const frame = $("#frame");
    frame.dataset.node = key;
    frame.dataset.case = p.key;
    frame.dataset.ready = "true";
    if (!guide.hidden) populate();
    if (location.protocol !== "file:") {
      const url = new URL(location.href);
      url.searchParams.set("percorso",key);
      url.searchParams.set("caso",p.key);
      url.searchParams.delete("azione");
      if (params.get("standalone")==="1") url.searchParams.set("standalone","1");
      else url.searchParams.delete("standalone");
      history.replaceState(null,"",url);
    }
  }
  function route(event) {
    const t = event.target.closest("button,[data-go]");
    if (!t) return;
    if (t.dataset.record) selectRecord(t.dataset.record === "person", Number(t.dataset.index));
    const key = t.dataset.go;
    if (!key) return;
    if (key === "hide") return guideVisible(false);
    if (key === "reset") { choose(p.key); go(entry()); return; }
    if (key === "standalone") {
      params.set("standalone",params.get("standalone")==="1"?"0":"1");
      go(eligible("note_open")?"note_open":"p4");guideVisible(false);return;
    }
    if (node==="monitor" && key==="p4") viewOnly=true;
    if (key === "back") {
      if (trail.length>1) { trail.pop(); go(eligible(trail.at(-1)) ? trail.at(-1) : "p1",false); }
      return;
    }
    if (t.dataset.proposal) p.flow.viewProposal = t.dataset.proposal;
    if (key === "matrix" && $("#mut-report") && $("#mut-report").value.trim() !== p.flow.task) {
      $("#mut-report").setCustomValidity("Verificare il numero di incarico");
      $("#mut-report").reportValidity();
      $("#mut-report").oninput = e=>e.target.setCustomValidity("");
      return;
    }
    if (key === "qlist" && node === "qsearch") {
      const text = $("#mut-query").value.trim();
      const client = $("#mut-client").value.trim();
      p.flow.miss = Boolean(client && client !== p.ndg) || Boolean(text && ![p.number,p.flow.task,p.ndg].includes(text)) || (p.flow.status === "archive" && !$("#mut-arch").checked);
    }
    if (key === "estate_detail" || key === "gep_files") {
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
    const e = out(node).find(edge=>edge.dst === key);
    if (p.flow.exercise && node==="menu" && key==="loading" && e) selectAction("Avvia Lavorazione");
    else if (p.flow.exercise && node==="menu" && key==="p4" && e) selectAction("Visualizza Pratica");
    else if (e) follow(e);
    else if (eligible(key)) go(key);
    if (guide.contains(t) || !guide.hidden) guideVisible(false);
  }
  function selectAction(action) {
    const key = {"Avvia Lavorazione":"loading","Visualizza Pratica":"p4","Assegna":"assign",
      "Sospendi":"suspend","Abbandona":"abandon","Monitoraggio Pratica":"monitor"}[action];
    if (has("error") && key==="p4" && !p.flow.failed) {
      p.flow.failed=true;
      return promptAction("GetCopertina · java.lang.NullPointerException", "Chiudi scheda", ()=>go("p1"));
    }
    const edge=out("menu").find(e=>e.dst===key);
    if (has("lock") && key==="loading" && !p.flow.lockReleased) {
      const veil=$(".pm-veil");
      veil.hidden=false;
      const [cancel,confirm]=veil.querySelectorAll("button");
      cancel.onclick=()=>{ veil.hidden=true; go("p1"); };
      confirm.onclick=()=>{
        veil.hidden=true;
        p.flow.lockReleased=true;
        follow(edge);
      };
      cancel.focus();
      return;
    }
    if (has("confirm") && key==="loading") {
      return promptAction("Confermi la presa in carico della pratica "+p.number+"?", "Conferma",
        ()=>follow(edge), ()=>go("p1"));
    }
    follow(edge);
  }
  function nativeActions(event) {
    if (event.detail === 0 && !event.isTrusted) return; // mounting a native page
    if (node==="search" && event.target.closest("#list-view")) return;
    const t = event.target.closest("button,a,[role=button]");
    if (!t || t.getAttribute("aria-disabled")==="true") return;
    if (p.flow.exercise) {
      const stop=()=>{ event.preventDefault(); event.stopPropagation(); };
      if (t.matches("#practice-tab") && event.target.closest("i")) {
        stop();
        return promptAction("Conferma di voler chiudere il tab?", "Conferma", ()=>{
          p.flow.loggedOut=false;
          trail=[];
          go("p1");
        }, ()=>{});
      }
      if (p.flow.loggedOut) return stop();
      if (t.dataset.tool) {
        stop();
        const key=["p4","suspend","abandon",node][Number(t.dataset.tool)];
        if (eligible(key)) return go(key, key!==node);
        return;
      }
      if (t.matches(".pd-save")) {
        stop();
        if (!viewOnly) {
          p.flow.policyNote=$(".pd-policy-notes textarea").value;
          t.textContent="Salvata";
        }
        return;
      }
      if (t.dataset.action==="exit") return; // the native logout confirmation
      if (t.matches(".pd-subjects .pd-bluebtn") && t.textContent==="Refresh") {
        stop();
        p.flow.refreshed=true;
        return go("p4",false);
      }
      if (t.dataset.action==="next") {
        stop();
        return go(p.phase==="VEP"?"alerts":"resolutions");
      }
      if (t.dataset.rs==="review") {
        stop();
        if (viewOnly) return;
        const ids=p.subjects.map(s=>s.ndg);
        if (has("engine")) {
          return promptAction("Prova Motore · confermare la verifica del profilo?", "Test Profilo", ()=>{
            p.flow.reviewed=ids;
            go("alerts",false);
          }, ()=>{});
        }
        const index=$("#rs-soggetto").selectedIndex;
        if (!p.flow.reviewed.includes(ids[index])) p.flow.reviewed.push(ids[index]);
        const next=ids.findIndex(id=>!p.flow.reviewed.includes(id));
        p.flow.currentSubject=next<0?index:next;
        return go("alerts",false);
      }
      if (t.dataset.rs==="next") {
        stop();
        if (viewOnly || p.flow.reviewed.length<p.subjects.length) return;
        p.phase="IST";
        return go("p4");
      }
      if (t.dataset.nd==="next" || t.dataset.nav==="IST.fidi") {
        stop();
        if (has("blocked")) return promptAction("Lavorazione bloccata. Fidi e Note non disponibili.", "Chiudi", ()=>{});
        if (!viewOnly && p.phase==="VEP") return go("alerts");
        return go("p5");
      }
    }
    let key;
    if (t.matches(".bl-kebab")) key="menu";
    if (t.matches(".bl-state-note")) key="reason";
    if (t.matches(".bl-menu button")) {
      event.preventDefault();
      event.stopPropagation();
      return selectAction(t.textContent);
    }
    if (t.matches(".pd-note-toggle")) key=node==="note_open"?"p9":"note_open";
    if (t.dataset.step) key="p"+t.dataset.step;
    if (t.dataset.page==="istruttoria") key="instruction";
    if (t.matches("[data-docs-link]")) key="documents";
    if (t.matches(".gd-indietro")) key="documents";
    if (t.matches('[data-action="exit"]')) key="p1";
    if (t.matches(".pd-actions .pd-bluebtn") && node==="instruction") key="save";
    if (t.dataset.nav) key=({soggetti:"p4",fidi:"p5",delibere:"resolutions",segnalazioni:"alerts",
      documenti:"documents"})[t.dataset.nav.split(".")[1]];
    if (t.dataset.doc) {
      node="viewer"; trail.push(node); $("#frame").dataset.node=node;
      if (!guide.hidden) populate();
    }
    if (!key) return;
    event.preventDefault();
    event.stopPropagation();
    const edge = out(node).find(e=>e.dst===key);
    if (edge) follow(edge);
    else if (eligible(key)) go(key);
  }
  async function start(model,showNative) {
    native=showNative;
    graph=model;
    choose(params.get("caso") || graph.cases[0].key);
    root=document.createElement("section");
    root.id="mut-content";
    guide=document.createElement("aside");
    guide.id="mut-guide";
    guide.hidden=true;
    document.body.append(root,guide);
    $("#stage").addEventListener("click",nativeActions,true);
    for (const el of [root,guide]) el.addEventListener("click",route);
    window.MutuiPages.connect(root,go,()=>({p,node,values}));
    guide.oninput=e=>{
      if(e.target.id!=="mut-filter")return;
      const query=e.target.value.trim().toLocaleLowerCase("it");
      const list=catalogue();
      const options=$("#mut-case");
      for(const item of options.options){
        const c=list.find(c=>c.key===item.value);
        item.hidden=![item.text,c.number,c.ndg,c.flow.source,c.phase,c.flow.check,c.flow.rateCode,c.flow.creditCode,c.flow.network,c.flow.agreement,c.flow.outcome,
          ...c.subjects.map(s=>[s.profile,s.profession,s.name].join(" "))].join(" ").toLocaleLowerCase("it").includes(query);
      }
      for(const group of options.querySelectorAll("optgroup"))group.hidden=![...group.children].some(el=>!el.hidden);
      if(options.selectedOptions[0]?.hidden) options.selectedIndex=-1;
    };
    guide.onchange=e=>{
      if (e.target.id==="mut-case") { choose(e.target.value); go(entry()); }
      if (e.target.id==="mut-page") go(e.target.value);
    };
    document.addEventListener("keydown",e=>{
      if(e.defaultPrevented || document.querySelector("dialog[open]") || !$(".pm-veil").hidden)return;
      if (e.key==="F3" && /^f\d+$/.test(node)) { e.preventDefault(); go("f11"); return; }
      if (e.key==="F3" || e.key==="F4") { e.preventDefault(); guideVisible(guide.hidden); }
      if (e.key==="Escape") {
        if (!guide.hidden) guideVisible(false);
        else if (trail.length>1 && !p.flow.loggedOut) { trail.pop(); go(eligible(trail.at(-1)) ? trail.at(-1) : "p1",false); }
      }
      if (/^f\d+$/.test(node) && ["Enter","F12"].includes(e.key)) {
        e.preventDefault();
        const edge=out(node).find(x=>x.action.startsWith(e.key==="Enter" ? "Invio" : "F12"));
        if (edge) follow(edge);
      }
    });
    const request=params.get("percorso");
    go(eligible(request)?request:entry());
    if (request==="menu" && p.flow.exercise && params.has("azione")) {
      const item=[...document.querySelectorAll(".bl-menu button")].find(b=>!b.hidden && b.textContent===params.get("azione"));
      if (item) selectAction(item.textContent);
    }
    guideVisible(params.get("guida")==="1");
    await document.fonts.ready;
  }
  // Native subviews belong to their parent graph node and carry no new capture label.
  function snapshot() {
    const detail=!$("#stage").hidden && !$("#detail-view").hidden;
    const page=detail ? $(".pd-window")?.dataset.page : null;
    const subview=page==="docs" ? $('[data-panel="docs"]')?.dataset.phase : page;
    return structuredClone({node,p,values,trail,subview});
  }
  window.BperMutui={start, snapshot};
})();

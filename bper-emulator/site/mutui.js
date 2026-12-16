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
  const out = key => graph.edges.filter(e => e.src === key);
  const guard = key => ({
    bubble: ["ATT","ABB","SOS"].includes(p.state),
    editable: !["APP","ABB"].includes(p.state), bstore: p.availableSteps.includes(3),
    checklist: p.flow.status === "check", compiled: p.flow.status === "compile",
    consap: p.flow.consap, surroga: p.flow.surroga, sal: p.flow.sal,
  })[key] ?? !key;
  function eligible(key) {
    const n = graph.nodes[key];
    if (!n || (n.screen && !p.availableSteps.includes(n.screen))) return false;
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
        p.flow.people[subject] = row;
      }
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
  function choose(key) {
    const selected = graph.cases.find(c => c.key === key);
    if (!selected) throw Error("Caso sconosciuto");
    p = structuredClone(selected);
    p.flow.people = structuredClone(p.subjects.filter(s => !s.name.includes("FONDO DI GARANZIA")));
    p.flow.contacts = [];
    values = window.MutuiPages.initial(p);
    p.flow.contacts[0] = Object.fromEntries(Object.entries(values).filter(([k]) => /^(co|pr)_/.test(k)));
    p.flow.properties = [Object.fromEntries(Object.entries(values).filter(([k]) => k.startsWith("im_")))];
    selectRecord(true, 0);
    asset = 0;
    trail = [];
    viewOnly = ["ABB","APP","SOS","ATT"].includes(p.state);
  }
  function populate() {
    const n = graph.nodes[node];
    const option = (k,title,selected) => `<option value="${k}" ${selected ? "selected" : ""}>${esc(title)}</option>`;
    guide.innerHTML = `<header>Simulatore mutui ${btn("hide","Chiudi · F3")}</header>
      <label>Pratica sintetica<select id="mut-case">${graph.cases.map(c =>
        option(c.key,c.key+" · "+c.typeCode+" · "+c.scenario,c.key === p.key)).join("")}</select></label>
      <p>${p.number} · NDG ${p.ndg} · ${p.typeCode} / ${p.state} / ${p.phase || "—"}<br>${statusNames[p.flow.status]}</p>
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
    native(p, key, screen, go, viewOnly);
    if (sub) {
      const group = $('[data-group="'+sub[0]+'"]');
      if (group?.getAttribute("aria-expanded") === "false") group.click();
      $('[data-nav="'+sub.join(".")+'"]')?.click();
    }
    if (["documents","viewer","person","property"].includes(key)) {
      $("[data-docs-link]").click();
      if (key !== "documents") $(".gd-file")?.click();
    }
    if (key === "instruction" || key === "save") $('[data-page="istruttoria"]').click();
    if (key === "menu") $(".bl-kebab").click();
    if (key === "note_open") $(".pd-note-toggle").click();
    if (key === "p1" && p.state === "ATT") {
      $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
    }
    if (key === "reason") $(".bl-state-note").focus();
    if (key === "property") {
      const sheet = $(".pv-sheet");
      if (sheet) sheet.innerHTML = `<h2>Visura attuale • Catasto fabbricati</h2><hr>
        <h3>Immobile di catasto fabbricati</h3><p>Comune di ${esc(p.flow.town)}</p>
        <p>Foglio ${12+p.flow.serial}　 Particella ${350+p.flow.serial}　 Subalterno ${p.flow.serial%7+1}</p>
        <p>Via delle Vigne ${p.flow.serial}　 Superficie ${75+p.flow.serial} m²</p><hr>
        <h3>Dati di classamento</h3><p>Categoria A/2 • abitazione di tipo civile</p>`;
      const title=$(".pv-title");
      if (title) title.textContent="Visura_catastale_"+p.flow.property+".pdf";
    }
    if (n.screen >= 6 && n.screen <= 8) $(".pd-tooltip")?.scrollIntoView({block:"nearest"});
    if (key === "loading" && !params.has("fermo")) {
      const ticket = trail.length;
      const dest = trail.at(-2) === "menu" ? "p4" : "p1";
      setTimeout(() => { if (node === key && trail.length === ticket) go(dest); },1200);
    }
  }
  function go(key, remember=true) {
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
    if (key === "reset") { choose(p.key); go(graph.entry); return; }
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
    if (e) follow(e);
    else if (eligible(key)) go(key);
    if (guide.contains(t) || !guide.hidden) guideVisible(false);
  }
  function nativeActions(event) {
    if (event.detail === 0 && !event.isTrusted) return; // mounting a native page
    const t = event.target.closest("button,a,[role=button]");
    if (!t || t.getAttribute("aria-disabled")==="true") return;
    let key;
    if (t.matches(".bl-kebab")) key="menu";
    if (t.matches(".bl-state-note")) key="reason";
    if (t.matches(".bl-menu button")) {
      key = {"Avvia Lavorazione":"loading","Visualizza Pratica":"p4","Assegna":"assign",
        "Sospendi":"suspend","Abbandona":"abandon","Monitoraggio Pratica":"monitor"}[t.textContent];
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
    guide.onchange=e=>{
      if (e.target.id==="mut-case") { choose(e.target.value); go(graph.entry); }
      if (e.target.id==="mut-page") go(e.target.value);
    };
    document.addEventListener("keydown",e=>{
      if (e.key==="F3" && /^f\d+$/.test(node)) { e.preventDefault(); go("f11"); return; }
      if (e.key==="F3" || e.key==="F4") { e.preventDefault(); guideVisible(guide.hidden); }
      if (e.key==="Escape") {
        if (!guide.hidden) guideVisible(false);
        else if (trail.length>1) { trail.pop(); go(eligible(trail.at(-1)) ? trail.at(-1) : "p1",false); }
      }
      if (/^f\d+$/.test(node) && ["Enter","F12"].includes(e.key)) {
        e.preventDefault();
        const edge=out(node).find(x=>x.action.startsWith(e.key==="Enter" ? "Invio" : "F12"));
        if (edge) follow(edge);
      }
    });
    go(params.get("percorso") || graph.entry);
    guideVisible(params.get("guida")==="1");
    await document.fonts.ready;
  }
  window.BperMutui={start, snapshot:()=>structuredClone({node,p,values,trail})};
})();

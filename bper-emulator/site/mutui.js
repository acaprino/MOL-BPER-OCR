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
  function updateAmounts() {
    const number = value => Number(String(value ?? "").replaceAll(".","").replace(",","."));
    const amount=number(values.da_04), price=number(values.sa_03), appraisal=number(values.sa_06);
    const format = x => x.toLocaleString("it-IT",{minimumFractionDigits:2,maximumFractionDigits:2});
    const ratio = base => base>0 && amount>0 ? format(100*amount/base)+" %" : "";
    values.ca_10=amount>0?format(1.8*amount):"";
    values.ca_05=p.flow.consap?ratio(appraisal):"";
    values.ltv=ratio(appraisal);
    values.ltc=ratio(price);
    if (p.flow.sal) {
      values.sa_05=price>0 ? format(price+number(values.sa_04)) : "";
      values.sa_10=ratio(appraisal);
      values.sa_11=ratio(number(values.sa_07));
    }
  }
  // Manual jumps never write drafts or change the case. A state action is applied only on its edge.
  function follow(e) {
    if (!e || !guard(e.condition) || !eligible(e.dst)) return;
    if (e.effect==="compile" && !window.QTask.canAdvance(root,p.flow)) return;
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
      if (field.value==="30") return go("f14");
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
      p.flow.history.unshift(e.effect);
    } else if (e.src === "menu" && e.dst === "p4") viewOnly = true;
    if (e.action.startsWith("Salva") || e.id === "save>p5") commit();
    go(e.dst);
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
    Object.assign(p.flow,{
      contacts:[], journal:[{type:"Nota PEF",text:p.notes}], attachments:[], history:[p.flow.status],
      producer:p.flow.broker?{name:"Rete Casa "+p.flow.serial,code:String(89770000+p.flow.serial)}:null
    });
    for (const person of p.flow.people) person.role=person.role==="Richiedente"?"Mutuatario":"Fideiussore";
    values = window.MutuiPages.initial(p);
    updateAmounts();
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
      ["p4","alerts","resolutions","documents","viewer","person","property","access_error"].includes(key) ? 4 : 1);
    p.flow.opening=key==="loading" && trail.at(-2)==="menu";
    native(p, key, screen, go, viewOnly);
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
    if (key === "p1" && p.state === "ATT") {
      $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
    }
    if (key === "reason") $(".bl-state-note").focus();
    if (n.screen >= 6 && n.screen <= 8) $(".pd-tooltip")?.scrollIntoView({block:"nearest"});
    if (key === "loading" && !params.has("fermo")) {
      const ticket = trail.length, owner=p;
      const dest = trail.at(-2) === "menu" ? "p4" : "p1";
      setTimeout(() => { if (node === key && p===owner && trail.length === ticket) go(dest); },params.get("loading")==="off"?0:1200);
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
      if (key==="qsearch" && p.flow.search) window.QTask.restoreSearch(root,p.flow);
      if (key === "private") {
        const child = $("#mut-sheet");
        child.mutuiSheet = window.MutuiPages.sheet(p);
        if (window.BperOffline) child.srcdoc = window.BperOffline.schedaPage;
        else child.src = "/schede/SchedaPrivati/";
        child.onload = () => {
          child.contentDocument.querySelector(".sp-edit")?.addEventListener("click",()=>go("private_search"));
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
    if (key==="pdf") {
      p.flow.attachment=t.dataset.attachment || "";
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
    if (key==="data" && node==="editall" && !t.hasAttribute("data-cancel")) commit();
    if (key === "matrix" && $("#mut-report") && $("#mut-report").value.trim() !== p.flow.task) {
      $("#mut-report").setCustomValidity("Verificare il numero di incarico");
      $("#mut-report").reportValidity();
      $("#mut-report").oninput = e=>e.target.setCustomValidity("");
      return;
    }
    if (key === "qlist" && node === "qsearch") {
      const text = $("#mut-query").value.trim();
      const [macro,state]=statusNames[p.flow.status].split(" · ");
      const byStatus=($("#qt-status").value && $("#qt-status").value!==state) ||
        ($("#qt-macro").value && $("#qt-macro").value!==macro);
      const client = $("#mut-client").value.trim();
      const match = window.QTask.matchPerson(root,p);
      p.flow.miss = !match || Boolean(byStatus || (client && !client.split(/[,;\s]+/).includes(p.ndg))) || Boolean(text && ![p.number,p.flow.task,p.ndg].includes(text)) || (p.flow.status === "archive" && !$("#mut-arch").checked);
    }
    if (node==="estate" && key==="estate_detail") {
      for (const [id,expected] of [["foglio",12+p.flow.serial],["particella",350+p.flow.serial],["sub",p.flow.serial%7+1]]) {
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
    const source = key==="compile" && ["compile","archive","wait"].includes(node) ? "check" : node;
    const e = out(source).find(edge=>edge.dst === key);
    if (e) follow(e);
    else if (eligible(key)) go(key);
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

    // The PEF module owns Avvertenza, its cancel button and the logout page.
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
    const edge = out(node).find(e=>e.dst===key);
    if (edge) follow(edge);
    else if (eligible(key)) go(key);
  }
  async function start(model,showNative) {
    native=showNative;
    graph=model;
    window.QTask.register(graph);
    for (const [k,app,title,sources] of [
      ["access_error","PEF 2.0","Errore accesso applicazione",["V06@00:38:39"]],
      ["private_search","Scheda Privati","Ricerca per NDG o ragione sociale",graph.nodes.private.sources.slice(0,1)],
      ["outlook","Outlook","Posta in arrivo",["V05@00:46:24","V07@00:43:14"]],
      ["explorer","Esplora File","Allegati estratti",["V04@00:08:27"]],
      ["sticky","Note Windows","Appunti operatore",["V04@00:08:32"]],
      ["checklist","Excel","CHECK LIST Documenti Obbligatori",["V11@00:28:18"]]
    ]) graph.nodes[k]={app,title,sources,scope:"pagina",check:"Contenuti e passaggi simulati.",sections:[]};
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
    window.MutuiPages.connect(root,go,context);
    window.QTask.connect(root,go,context);
    guide.onchange=e=>{
      if (e.target.id==="mut-case") { choose(e.target.value); go(graph.entry); }
      if (e.target.id==="mut-page") go(e.target.value);
    };
    document.addEventListener("keydown",e=>{
      if (e.key==="F3" && /^f\d+$/.test(node)) { e.preventDefault(); go("f11"); return; }
      if (e.key==="F3" || e.key==="F4") { e.preventDefault(); guideVisible(guide.hidden); }
      if (e.key==="Escape" && !e.defaultPrevented) {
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

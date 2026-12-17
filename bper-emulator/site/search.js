/* Ricerca Pratica of Nuova PEF (frame 01m39s and the 1 fps samples 01:38-01:42, 18:07-18:09): the form, its
   grey state while the search runs, and the match against the practices of the catalogue. The video shows the
   form closed and submitted with Enter. The unit and registry panels are simulated from catalogue fields. */
(() => {
  "use strict";

  // In the video the other criteria stay grey for two 1 fps samples before the list appears.
  const LATENCY = 1500;
  // The STATO list as frame 01m39s shows it, with the codes of the list's Stato column. LAV, ATT and SOSP were seen
  // as codes; ABB as a code only in the MOL lists, and RESP is a guess. "Ab..." is cut in the video: its full label
  // is assumed. The list goes on past "Ab...", unseen: every other state of the catalogue follows, in code order.
  const STATES = [["In Lavorazione", "LAV"], ["In Attesa", "ATT"], ["Sospesa", "SOSP"], ["Respinta", "RESP"],
                  ["Abbandonata", "ABB"]];
  // shortcut: labels of the states the form was never seen with (APP: the approved practices of the MOL 05/06
  // lists), invented; any other code shows as itself. Replace them if a recording shows the list open.
  const OTHER_LABELS = { APP: "Approvata", SOS: "Sospesa (SOS)" };

  function stateOptions(practices) {
    const known = new Set(STATES.map(([, code]) => code));
    const others = [...new Set(practices.map(p => p.state).filter(code => code && !known.has(code)))].sort();
    return [...STATES, ...others.map(code => [OTHER_LABELS[code] ?? code, code])];
  }

  function searchText(value) {
    return String(value ?? "").normalize("NFD").replace(/\p{M}/gu, "")
      .toLocaleLowerCase("it").replace(/['’\s-]+/g, " ").trim();
  }
  // Identifiers compare as typed, without leading zeros; an operator's matricola also without its "U".
  const identifier = value => String(value ?? "").trim().replace(/^0+(?=.)/, "");
  const matricola = value => identifier(String(value ?? "").trim().replace(/^u/i, ""));

  const origin = p => ({B:"BStore",BM:"BStore Mediatore"})[p.evidence] ||
    ({BMM:"Mediatore", BMS:"Sportello"})[p.typeCode] || "";
  const isoDate = (p, key="created") => (p[key] || "").split("/").reverse().join("-");
  function match(practices, criteria) {
    return practices.filter(p =>
      String(p.abi ?? "").padStart(5, "0") === criteria.abi &&
      (!criteria.ndg || identifier(p.ndg) === identifier(criteria.ndg)) &&
      (!criteria.number || identifier(p.number) === identifier(criteria.number)) &&
      (!criteria.origin || origin(p) === criteria.origin) &&
      (!criteria.branch || identifier(p.branch) === identifier(criteria.branch)) &&
      (!criteria.unit || identifier(p.officeCode) === identifier(criteria.unit)) &&
      (!criteria.client || searchText(p.name).includes(searchText(criteria.client))) &&
      (!criteria.vat || identifier(p.vat) === identifier(criteria.vat)) &&
      (!criteria.decisionFrom || isoDate(p,"decision") >= criteria.decisionFrom) &&
      (!criteria.decisionTo || (p.decision && isoDate(p,"decision") <= criteria.decisionTo)) &&
      (!criteria.from || isoDate(p) >= criteria.from) &&
      (!criteria.to || (isoDate(p) && isoDate(p) <= criteria.to)) &&
      (!criteria.matricola || matricola(p.operatorId) === matricola(criteria.matricola)) &&
      (!criteria.nome || searchText(p.operatorName).includes(searchText(criteria.nome))) &&
      (!criteria.states.length || criteria.states.includes(p.state)) &&
      (!criteria.evidence || p.evidence === criteria.evidence) &&
      (!criteria.type || (p.typeCode ?? p.type) === criteria.type) &&
      (!criteria.phase || p.phase === criteria.phase));
  }

  function options(practices, read) {
    const seen = new Map();
    for (const p of practices) {
      const [value, label] = read(p);
      if (value && !seen.has(value)) seen.set(value, label);
    }
    return [...seen].sort(([a], [b]) => a.localeCompare(b));
  }

  const escape = value => String(value).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const optionTags = list => list.map(([value, label]) => `<option value="${escape(value)}">${escape(label)}</option>`).join("");

  function render(root, practices, { onSubmit }) {
    const evidences = options(practices, p => [p.evidence, p.evidence + (p.evidenceTooltip ? " - " + p.evidenceTooltip : "")]);
    const types = options(practices, p => [p.typeCode ?? p.type, p.typeName ?? p.type ?? p.typeCode]);
    const origins = options(practices, p => [origin(p),origin(p)]);
    const phases = options(practices, p => [p.phase, p.phase]);
    root.innerHTML = `
      <form class="rp-form" novalidate>
        <label class="rp-label" for="rp-abi" style="top:41.7px">ABI</label>
        <select id="rp-abi" class="rp-control rp-select" style="top:58.4px"><option value="05387">05387-BPER</option></select>
        <div class="rp-tabs" role="tablist">
          <button type="button" role="tab" aria-selected="true">NDG / Numero Pratica</button>
          <button type="button" role="tab" aria-selected="false" tabindex="-1">Unità Organizzativa</button>
        </div>
        <label class="rp-label" for="rp-ndg" style="top:170.2px">NDG RICHIEDENTE</label>
        <input id="rp-ndg" class="rp-control rp-ndg" autocomplete="off" style="top:187.6px">
        <button type="button" class="rp-registry" style="top:187.6px">RICERCA ANAGRAFICA</button>
        <label class="rp-label" for="rp-number" style="top:224.4px">N° PRATICA</label>
        <input id="rp-number" class="rp-control" autocomplete="off" style="top:241.8px">
        <hr class="rp-rule">
        <h3 class="rp-heading" style="top:313.1px">OPERATORE</h3>
        <label class="rp-label" for="rp-matricola" style="top:345.3px">MATRICOLA</label>
        <input id="rp-matricola" class="rp-control" autocomplete="off" style="top:362.7px">
        <label class="rp-label rp-col2" for="rp-nome" style="top:345.3px">NOME</label>
        <input id="rp-nome" class="rp-control rp-col2" autocomplete="off" style="top:362.7px">
        <h3 class="rp-heading" style="top:410.7px">DATI PRATICA</h3>
        <span class="rp-label" id="rp-state-label" style="top:442.2px">STATO</span>
        <button type="button" id="rp-state" class="rp-control rp-select rp-multi" aria-haspopup="true" aria-expanded="false"
          aria-labelledby="rp-state-label" style="top:458.9px"><span class="rp-value"></span></button>
        <div class="rp-options" role="group" aria-label="Stati" hidden>${stateOptions(practices)
          .map(([label, code]) => `<label><input type="checkbox" value="${escape(code)}" checked> ${escape(label)}</label>`).join("")}</div>
        <label class="rp-label rp-col2" for="rp-evidence" style="top:442.2px">EVIDENZE</label>
        <select id="rp-evidence" class="rp-control rp-select rp-col2" style="top:458.9px"><option value="">Seleziona</option>${optionTags(evidences)}</select>
        <label class="rp-label" for="rp-type" style="top:496.5px">TIPO PRATICA</label>
        <select id="rp-type" class="rp-control rp-select" style="top:513.2px"><option value="">Tutte</option>${optionTags(types)}</select>
        <label class="rp-label rp-col2" for="rp-origin" style="top:496.5px">PROVENIENZA</label>
        <select id="rp-origin" class="rp-control rp-select rp-col2" style="top:513.2px"><option value="">Tutte</option>${optionTags(origins)}</select>
        <label class="rp-label rp-col3" for="rp-phase" style="top:496.5px">FASE</label>
        <select id="rp-phase" class="rp-control rp-select rp-col3" style="top:513.2px"><option value="">Tutte</option>${optionTags(phases)}</select>
        <button type="button" class="rp-more" aria-expanded="false">Ricerca Avanzata</button>
        <button type="reset" class="rp-clean">PULISCI</button>
        <button type="submit" class="rp-submit">RICERCA</button>
      </form>`;
    const form = root.querySelector("form");
    const get = id => root.querySelector("#rp-" + id);
    const state = get("state");
    const stateValue = state.firstElementChild;
    const panel = root.querySelector(".rp-options");
    const boxes = [...panel.querySelectorAll("input")];
    // The criteria greyed while the search runs (01:40-01:41 and 18:08): all but ABI and N° PRATICA.
    const greyed = ["ndg", "matricola", "nome", "state", "evidence", "type", "origin", "phase"].map(get);
    const submit = root.querySelector(".rp-submit");
    let busy = false;

    const number = get("number");
    const more = form.querySelector(".rp-more");
    const registry = form.querySelector(".rp-registry");
    const tabs = [...form.querySelectorAll(".rp-tabs button")];
    const main = [get("ndg"),number,registry,...form.querySelectorAll('[for="rp-ndg"],[for="rp-number"]')];
    const field = (id,label,top,col="",type="text") => `<label class="rp-label ${col}" for="rp-${id}" style="top:${top}px">${label}</label>
      <input id="rp-${id}" class="rp-control ${col}" type="${type}" style="top:${top+17.4}px">`;
    function sync() {
      const byNumber = !number.hidden && Boolean(number.value.trim());
      for (const control of [...greyed,registry,more,...form.querySelectorAll(".rp-advanced")]) control.disabled = busy || byNumber;
      if (byNumber) toggle(false);
    }
    function advanced(open) {
      more.setAttribute("aria-expanded",String(open));
      more.textContent=open?"Chiudi Ricerca Avanzata":"Ricerca Avanzata";
      form.classList.toggle("rp-expanded",open);
      form.querySelectorAll(".rp-advanced").forEach(el => el.remove());
      if (!open) return;
      const before = form.children.length;
      form.insertAdjacentHTML("beforeend",field("client","DENOMINAZIONE",170.2,"rp-col2")+
        field("vat","CF / PARTITA IVA",170.2,"rp-col3")+
        field("from","DATA CREAZIONE DA",556,"","date")+field("to","DATA CREAZIONE A",556,"rp-col2","date")+
        field("decision-from","DATA ABBANDONO / DELIBERA DA",610,"","date")+
        field("decision-to","DATA ABBANDONO / DELIBERA A",610,"rp-col2","date")+
        '<label for="rp-archive" class="rp-label rp-col3" style="top:556px">RICERCA SU - ARCHIVIO</label>'+
        '<select id="rp-archive" class="rp-control rp-col3" style="top:573px"><option>Archivio Corrente (Ultimi 36 mesi)</option></select>');
      if (number.hidden) for (const id of ["client","vat"]) {
        get(id).hidden=true;
        get(id).labels[0].hidden=true;
      }
      [...form.children].slice(before).forEach(el=>el.classList.add("rp-advanced"));
      sync();
    }
    function unitTab(on) {
      tabs.forEach((tab,i)=>{
        tab.setAttribute("aria-selected",String(Boolean(i) === on));
        tab.tabIndex=0;
      });
      main.forEach(el=>el.hidden=on);
      if (get("client")) advanced(true);
      if (on && !get("branch")) form.insertAdjacentHTML("beforeend",field("branch","CODICE FILIALE",170.2)+field("unit","UNITÀ ORGANIZZATIVA",170.2,"rp-col2"));
      if (!on) form.querySelectorAll('#rp-unit,#rp-branch,[for="rp-unit"],[for="rp-branch"]').forEach(el=>el.remove());
      sync();
    }
    tabs.forEach((tab,i)=>{tab.tabIndex=0;tab.onclick=()=>unitTab(Boolean(i));});
    registry.onclick=()=>{if (get("ndg").value.trim()) form.requestSubmit(); else get("ndg").focus();};
    more.onclick=()=>advanced(!get("client"));
    number.oninput=sync;
    form.onreset=()=>{
      if (busy) return;
      advanced(false);
      unitTab(false);
      toggle(false);
      queueMicrotask(()=>{showStates();placeholder();sync();});
    };
    const chosen = () => boxes.filter(box => box.checked);
    const showStates = () => { stateValue.textContent = chosen().map(box => box.parentElement.textContent.trim()).join("; "); };
    function toggle(open) {
      panel.hidden = !open;
      state.setAttribute("aria-expanded", String(open));
    }
    showStates();
    state.addEventListener("click", () => toggle(panel.hidden));
    panel.addEventListener("change", showStates);
    form.addEventListener("keydown", event => {
      if (event.key === "Escape" && !panel.hidden) {
        event.preventDefault();
        toggle(false);
        state.focus();
      }
    });
    form.addEventListener("pointerdown", event => {
      if (!panel.hidden && !panel.contains(event.target) && event.target !== state) toggle(false);
    });
    const placeholder = () => get("evidence").classList.toggle("rp-placeholder", !get("evidence").value);
    get("evidence").addEventListener("change", placeholder);
    placeholder();

    function selected(id) {
      const select = get(id);
      return [select.value, select.selectedOptions[0]?.text ?? ""];
    }

    form.addEventListener("submit", event => {
      event.preventDefault();
      if (busy) return;
      toggle(false);
      const byNumber = !number.hidden && Boolean(number.value.trim());
      const text = id => (byNumber && id!=="number") || get(id)?.hidden ? "" : get(id)?.value.trim() || "";
      const states = byNumber ? boxes : chosen();
      for (const prefix of ["","decision-"]) {
        const to=get(prefix+"to");
        if (!to) continue;
        to.setCustomValidity("");
        if (text(prefix+"from") && text(prefix+"to") && text(prefix+"from")>text(prefix+"to")) {
          to.setCustomValidity("La data finale precede quella iniziale");
          to.reportValidity();
          return;
        }
      }
      // Every state chosen is no state criterion: a practice without a state (two of the archive) is found too.
      const criteria = {
        abi: get("abi").value, ndg: text("ndg"), number: text("number"), matricola: text("matricola"),
        nome: text("nome"), states: states.length < boxes.length ? states.map(box => box.value) : [],
        evidence: text("evidence"), origin: text("origin"), type: text("type"), phase: text("phase"),
        vat: text("vat"), decisionFrom:text("decision-from"), decisionTo:text("decision-to"),
        client: text("client"), branch: text("branch"), unit: text("unit"), from: text("from"), to: text("to"),
      };
      // "Filtri Attivi" of the list: what the operator set, in the order of the form. Its real content was never
      // seen expanded; the one line the references carry is "NDG <ndg>".
      const filters = [["NDG", criteria.ndg], ["N° Pratica", criteria.number], ["Matricola", criteria.matricola],
        ["Nome", criteria.nome], ["Filiale",criteria.branch], ["Unità",criteria.unit],
        ["Denominazione",criteria.client], ["CF / Partita IVA",criteria.vat],
        ["Abbandono / delibera dal",criteria.decisionFrom], ["Al",criteria.decisionTo], ["Dal",criteria.from], ["Al",criteria.to], ["Provenienza",criteria.origin],
        ["Stato", states.length < boxes.length ? stateValue.textContent : ""],
        ["Evidenze", criteria.evidence && selected("evidence")[1]], ["Tipo Pratica", criteria.type && selected("type")[1]],
        ["Fase", criteria.phase && selected("phase")[1]]].filter(([, value]) => value);
      busy = true;
      submit.disabled = true;
      sync();
      const answer = () => {
        busy = false;
        for (const control of [...greyed, submit, registry, more,...form.querySelectorAll(".rp-advanced")]) control.disabled = false;
        onSubmit(match(practices, criteria), filters);
      };
      // ?capture=1 and ?loading=off answer at once (loading.js).
      if (window.BperLoading) window.BperLoading.sequence([[LATENCY, answer]]);
      else setTimeout(answer, LATENCY);
    });
  }

  window.BperSearch = { render, match };
})();

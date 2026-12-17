/* The recording of 26 November 2026 shows the dashboard initially loading at 00:13 and ready by 00:21. */
(() => {
  "use strict";

  const chips = ["CREDITO INTENZIONALE", "DELIBERA AUTOMATICA", "DELIBERA SEMPLIFICATA", "RESTITUITE", "IN ATTESA", "SOSPESE"];
  const DASHBOARD_DELAY = 7000;
  const WORK_TO_DO = [["LAV", "In lavorazione"], ["ATT", "In attesa"], ["SOSP", "Sospese"]];
  const WORK_DONE = [["ABB", "Abbandonate"], ["APP", "Approvate"], ["RESP", "Respinte"]];

  function summary(id, title, states, practices) {
    const rows = states.map(([code, label]) => [label, practices.filter(practice => practice.state === code || (code === "SOSP" && practice.state === "SOS")).length]);
    const total = rows.reduce((count, [, value]) => count + value, 0);
    return `<section class="hm-summary" aria-labelledby="${id}">
        <h3 id="${id}">${title}</h3>
        <p><strong>${total}</strong> pratiche di prova</p>
        <dl>${rows.map(([label, count]) => `<div><dt>${label}</dt><dd>${count}</dd></div>`).join("")}</dl>
      </section>`;
  }

  function showOperator(root, practices, operatorId) {
    const assigned = practices.filter(practice => operatorId && practice.role === "sintetica" && practice.assignee === operatorId);
    root.querySelector(".hm-summaries").innerHTML =
      summary("hm-todo", "Da lavorare", WORK_TO_DO, assigned) + summary("hm-done", "Lavorate", WORK_DONE, assigned);
  }

  function render(root, { onSearch, onQuick }) {
    root.innerHTML = `
      <div class="hm-content">
        <div class="hm-actions">
          <button type="button" class="hm-outline">RIEPILOGO RICHIESTA STAMPE</button>
          <button type="button" class="hm-primary">RICERCA</button>
        </div>
        <section class="hm-panel" aria-labelledby="hm-title" aria-busy="true">
          <h2 id="hm-title">Cruscotto Pratiche</h2>
          <div class="hm-filters">
            <div>
              <label class="hm-label" for="hm-origin">PROVENIENZA</label>
              <select id="hm-origin" class="hm-select" disabled><option>Tutte</option></select>
            </div>
            <div>
              <label class="hm-label" for="hm-odl">ODL</label>
              <select id="hm-odl" class="hm-select" disabled><option>Le mie pratiche</option></select>
            </div>
          </div>
          <div class="hm-chips" role="group" aria-label="Filtri rapidi">${chips
            .map(chip => `<button type="button" disabled>${chip}</button>`).join("")}</div>
          <div class="hm-skeletons" role="status" aria-label="Caricamento delle pratiche"><div></div><div></div></div>
          <div class="hm-summaries" hidden></div>
        </section>
      </div>`;
    root.querySelector(".hm-outline").onclick=()=>window.BperList.printDialog();
    for (const button of root.querySelectorAll(".hm-chips button")) {
      const states={"IN ATTESA":["ATT"],"SOSPESE":["SOS","SOSP"]}[button.textContent];
      if (!states || !onQuick) continue;
      button.disabled=false;
      button.onclick=()=>onQuick(states);
    }
    root.querySelector(".hm-primary").addEventListener("click", () => onSearch());
    window.BperLoading.sequence([[DASHBOARD_DELAY, () => {
      root.querySelector(".hm-skeletons").hidden = true;
      root.querySelector(".hm-summaries").hidden = false;
      root.querySelector(".hm-panel").setAttribute("aria-busy", "false");
    }]]);
  }

  window.BperHome = { render, showOperator };
})();

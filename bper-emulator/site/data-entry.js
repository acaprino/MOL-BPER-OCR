/* Operator checks. Dispositions are local outcomes, never inferred bank status codes. */
(() => {
  "use strict";
  const channel=p=>p.typeCode==="BMB" && p.evidence==="BM" ? "BM" : p.typeCode;
  const decision=(p,g)=>g.execution.channels[channel(p)]?.[p.flow.issue?.kind];
  function comparisons(p,values,g) {
    return Object.entries(g.execution.checks).map(([id,[path,label,source]])=>{
      const expected=String(path.split(".").reduce((o,k)=>o[k],p));
      const actual=String(values[id]??"").trim();
      const cents=s=>/^([0-9]+|[0-9]{1,3}(\.\d{3})+)(,\d{1,2})?$/.test(s) ?
        Math.round(Number(s.replaceAll(".","").replace(",","."))*100) : NaN;
      const ok=id==="da_04"?cents(expected)===cents(actual):expected===actual;
      return {id,label,source,actual,expected,ok};
    });
  }
  function blockers(p,values,g) {
    const f=p.flow, errors=[];
    if (f.status!=="check") errors.push("Incarico già lavorato.");
    if (Object.keys(f.drafts).length || f.noteDraft) errors.push("Salvare o annullare le bozze aperte.");
    if (f.issue && !f.issue.handled) errors.push("Verifica aperta: "+f.issue.reason);
    if (f.disposition==="return_case") errors.push("Pratica restituita. Documentare la ripresa.");
    for (const c of comparisons(p,values,g)) {
      if (!c.ok) errors.push(c.label+" da riconciliare con "+g.nodes[c.source].title+".");
    }
    if (!f.documentationComplete && !f.allowMissing) {
      errors.push("Integrare la documentazione indicata nella checklist.");
    }
    if (!f.checkedNote) errors.push("Inserire la Nota Checklister in Note.");
    if (!f.currentMatrix) errors.push("Imbarcare la matrice corrente in Documenti.");
    return errors;
  }
  function apply(action,p,values,g,root) {
    const f=p.flow;
    const required=id=>{
      const el=root.querySelector(id);
      if (!el) return "";
      el.value=el.value.trim();
      return el.reportValidity()?el.value:"";
    };
    if (action==="report") {
      const reason=required("#de-reason");
      if (!reason) return false;
      const kind=root.querySelector("#de-kind").value;
      f.issue={kind,reason,handled:false,channel:channel(p)};
      f.disposition=null;
    } else if (action==="resolve") {
      const resolution=required("#de-resolution");
      if (!resolution || !f.issue) return false;
      f.resolutions.push({...f.issue,resolution});
      f.issue=null;
      f.disposition=null;
      values.no_01+="\nIntegrazione verificata: "+resolution;
    } else if (action==="finish") {
      const errors=blockers(p,values,g);
      if (errors.length) {
        const warning=root.querySelector('[role="alert"]');
        warning.textContent=errors.join(" ");
        warning.hidden=false;
        return false;
      }
      f.completed=true;
      return true;
    } else {
      const reason=["suspend","abandon"].includes(action) ? f.reason : f.issue.reason;
      f.disposition=action;
      if (f.issue) f.issue.handled=action!=="return_case";
      const names={recycle:"PEF riciclata per integrazione",return_case:"Restituzione",
        suspend:"PEF sospesa per integrazione",abandon:"PEF abbandonata"};
      values.no_01+="\n"+names[action]+": "+reason;
    }
    f.checkedNote=false;
    window.QTask.invalidate(f);
    return true;
  }
  function render({p,key,values,graph:g,btn,esc:e,statusNames},edges) {
    const f=p.flow, issue=f.issue;
    const link=(target,label)=>edges.some(x=>x.dst===target)?btn(target,label):"";
    const primary=decision(p,g);
    const check=key==="review";
    const lines=comparisons(p,values,g).map(c=>`<tr><td>${e(c.label)} · ${e(c.id)}</td>
      <td>${e(g.nodes[c.source].title)}<br><b>${e(c.expected)}</b></td><td>${e(c.actual)||"—"}</td>
      <td>${c.ok?"Concorde":"Da correggere"}</td></tr>`).join("");
    const list=blockers(p,values,g);
    return `<article class="de-panel"><small>ESERCITAZIONE　 /　 PRATICA ${p.number}　 /　 INCARICO ${f.task}</small>
      <h1>${e(g.nodes[key].title)}</h1>
      <p>PEF　<b>${e(p.state)} · ${e(p.phase||"—")}</b>　　　 Q-Task　<b>${e(statusNames[f.status])}</b></p>
      <p>${e(g.nodes[key].check)}</p>
      ${!f.documentationComplete?`<section><b>Documentazione da verificare</b>
        ${p.exercise.exceptions.map(x=>`<p>${e(x.document)} · ${e(x.subject)} · ${e(x.issue)}</p>`).join("")}
        ${f.allowMissing?"Eccezione prevista dall’esercizio SAL. Annotare la carenza.":"L’inoltro richiede un fascicolo completo."}</section>`:""}
      ${issue?`<section><b>${e(g.execution.problems[issue.kind])} · ${e(issue.channel)}</b>
        <p>${e(issue.reason)}</p><p>${issue.handled?"Gestita": "Aperta"} · ${e(g.nodes[f.disposition||primary]?.title)}</p></section>`:""}
      ${check?`<table><thead><tr><th>Dato</th><th>Fonte del caso</th><th>Q-Task</th><th>Verifica</th></tr></thead><tbody>${lines}</tbody></table>
        <p>${list.map(e).join(" ")||"Nota e matrice verificate."}</p>
        <div role="alert" hidden></div>
        ${link("loan","Rivedi finanziamento")}${link("documents","Controlla documenti PEF")}${link("complete","Completa data entry")}
        ${!issue && f.status==="check"?`<section><label>Problema <select id="de-kind">${Object.entries(g.execution.problems).map(([id,label])=>`<option value="${id}">${e(label)}</option>`).join("")}</select></label>
          <label>Fonte, documento o dato e motivazione<textarea id="de-reason" required></textarea></label>
          ${link("pending","Registra anomalia")}</section>`:""}
        ${issue && f.status==="check"?`<label>Riscontro dopo la rilettura<textarea id="de-resolution" required></textarea></label>${link("resolved","Conferma riscontro")}`:""}`:""}
      ${primary?link(primary,g.nodes[primary].title):""}
      ${link("review","Torna alla verifica")}${link("data","Rivedi i dati")}${link("qcase","Incarico")}${link("check","Workflow")}
      ${f.resolutions.map(r=>`<p>${e(r.reason)} → ${e(r.resolution)}</p>`).join("")}
      <p><small>Gli esiti di esercitazione non inviano dati alla banca. Il passaggio di Q-Task richiede una conferma distinta in Workflow.</small></p></article>`;
  }
  window.DataEntry={apply,render,blockers,decision};
})();

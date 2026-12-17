/* Local editing and manual decisions for PEF exercises only. No credit scoring or external calls. */
(() => {
  "use strict";
  const euro=n=>n.toLocaleString("it-IT",{useGrouping:"always",maximumFractionDigits:2});
  const amount=s=>Number(s.replaceAll(".",""));
  const sum=rows=>rows.reduce((n,r)=>n+amount(r.amount),0);
  const esc=s=>String(s??"").replace(/[&<>"']/g,k=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[k]));
  const button=(key,title,disabled=false)=>`<button type="button" data-pef="${key}" ${disabled?"disabled":""}>${esc(title)}</button>`;
  const table=(headers,rows)=>`<table><thead><tr>${headers.map(x=>`<th>${esc(x)}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(r=>`<tr>${r.map(x=>`<td>${esc(x)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  const title={
    "RIC.cliente":"Richiesta Cliente","RIC.stampe":"Stampe","RIC.controlli":"Controlli di Fine Fase",
    "IST.restituzione":"Note alla Restituzione","IST.analisi":"Analisi Soggetti","IST.banche":"Situazione Banche",
    "IST.controlli":"Controlli di Fine Fase","IST.iter":"Iter e Chiusura","PRO.riepilogo":"Dati Riepilogo",
    "PRO.controlli":"Controlli di Fine Fase","PRO.iter":"Iter e Proposta","PAR.parere":"Parere",
    "DEL.controlli":"Controlli di Fine Fase","DEL.delibera":"Delibera Pratica",
  };
  const phases={
    IST:["IST.iter","Trasmetti proposta","PRO"],
    PRO:["PRO.iter","Richiedi parere","PAR"],
    PAR:["PAR.parere","Esprimi parere","DEL"],
    DEL:["DEL.delibera","Approva","APP"],
  };
  const fundCodes={"456":"CONSAP L. BIL. 2024","457":"CONSAP DR BIS","458":"FONDO PRIMA CASA"};
  const log=(p,text)=>(p.flow.history??=[]).push({text,phase:p.phase,state:p.state,operator:p.operatorId});
  const editable=ctx=>!ctx.viewOnly && ctx.p.state==="LAV" && !ctx.p.flow.flags.includes("blocked");
  const canEdit=ctx=>editable(ctx) && ctx.p.phase==="IST";
  function checks(p) {
    // Re-evaluate the actual entries. The scenario answer and historical result never decide a transition.
    const f=p.flow, result=[];
    const issue=(code,text)=>result.push({code,text});
    if (f.flags.includes("blocked"))issue("BLOCCO","Gestione Fidi non disponibile.");
    if (p.phase==="VEP")issue("VEP","Completare la verifica preliminare per tutti i soggetti.");
    if(f.generated) {
      const documents=window.BperDocs.documentsOf(p);
      const failures=new Set();
      for(const s of documents)for(const g of s.groups)for(const r of g.rows) {
        if(r.unsigned) failures.add("FIRMA");
        if(r.code==="O" && !r.acquired)failures.add(r.type);
      }
      for(const type of failures) {
        if(type==="FIRMA")issue("FIRMA","Richiesta di perizia senza firma.");
        else issue("DOCUMENTO","Da integrare · "+type);
      }
    } else if(!f.integrated) {
      if(f.flags.includes("unsigned"))issue("FIRMA","Richiesta di perizia senza firma.");
      if(f.flags.includes("missing"))issue("DOCUMENTO",f.sal?"Stato avanzamento lavori assente.":"Conteggio estintivo assente.");
    }
    const lines=f.proposalLines;
    if(sum(p.fidi)!==amount(f.amount) || (lines && (Object.keys(lines).length!==p.fidi.length ||
       p.fidi.some(c=>lines[c.id]!==c.amount))))issue("CAPITALE","Fidi proposti diversi dalla richiesta.");
    const mortgages=p.guarantees.filter(g=>g.description.startsWith("IPOTECA"));
    if(f.mortgage) {
      const linked=p.fidi.length>0 && mortgages.length===p.fidi.length &&
        new Set(p.fidi.map(c=>c.id)).size===p.fidi.length &&
        p.fidi.every(c=>c.id && mortgages.filter(g=>g.creditId===c.id).length===1);
      if(!linked)issue("LEGAME","Verificare il collegamento tra ogni fido e la sua ipoteca.");
      else if(p.fidi.some(c=>amount(mortgages.find(g=>g.creditId===c.id).amount)!==
          Math.floor(amount(lines?.[c.id]||c.amount)*f.mortgage/100)))
        issue("IPOTECA","Importo ipotecario incoerente con la percentuale richiesta.");
    }
    if(f.consap) {
      const funds=p.guarantees.filter(g=>g.fundCode), g=funds[0];
      if(funds.length!==1 || g.fundCode!==f.expectedFund || g.creditId!=="F1" || amount(g.amount)!==Math.floor(amount(f.amount)*f.fundShare/100))
        issue("CONSAP","Verificare codice, fido e importo della garanzia Fondo Prima Casa.");
    }
    if(!result.some(r=>r.code==="LEGAME") &&
       p.guarantees.some(g=>!g.creditId || p.fidi.filter(c=>c.id===g.creditId).length!==1))
      issue("LEGAME","Verificare manualmente il fido associato alla garanzia.");
    return result;
  }

  function show(ctx,key) {
    const {p}=ctx, f=p.flow, phase=phases[p.phase];
    const issues=checks(p);
    const summary=table(["Prodotto","Finalità","Richiesti €","Proposti €","Durata","Tasso"],
      [[f.productName,f.purpose,f.amount,p.creditTotal,f.term+" mesi",[f.rateType,f.rateCode].filter(Boolean).join(" · ")]]);
    let html=summary;
    if(key==="IST.analisi") {
      const members=p.subjects.filter(s=>s.profession);
      html=table(["Soggetto","Ruolo","Nascita","Attività","Netto €","Impegni €"],
        members.map(s=>[s.name,s.role,s.birth||"—",s.profession,euro(s.income),euro(s.instalments||0)]));
      if(f.generated)html+=`<h3>Capacità di rimborso</h3>${table(
        ["Netto richiedenti €","A carico","Impegni €","Rata a regime €","Rapporto","Disponibile €"],
        [[euro(f.income),f.dependants,euro(f.debt),euro(f.payment),euro(f.burden)+"%",euro(f.income-f.payment-f.debt)]])}
        <p>Impegni al netto delle estinzioni. Esclusi garanti e terzi datori. TAN indicativo ${euro(f.tan/100)}%${f.spread?" con indice al 2,25%":""}.</p>`;
    } else if(key==="IST.banche") {
      html=table(["Istituto / rapporto","NDG","Forma tecnica","Residuo €","Scadenza"],p.existingCredits
        .map(c=>[c.account,c.ndg,c.product,c.amount,c.due]))+
        `<p>${p.existingCredits.length?"Totale in essere € "+esc(p.existingTotal):"Nessun rapporto in essere censito."}</p>`+
        (f.generated?`<p>Altri impegni mensili, esclusi i rapporti da estinguere · € ${euro(f.debt)}</p>`:"");
    } else if(key==="IST.restituzione")html=`<p>${esc(f.returnNote)}</p>`;
    else if(key==="RIC.stampe")html+=`<pre>${esc(p.notes)}</pre>${button("export","Esporta riepilogo")}`;
    else if(key==="RIC.cliente" || key==="PRO.riepilogo") {
      html+=table(["Fido","Rapporto","Descrizione","Importo €"],p.fidi.map(c=>[c.id,c.account,c.description,c.amount]))+
        table(["Garanzia","Fido","Tipo","Importo €"],p.guarantees.map(g=>[g.id,g.creditId,g.description,g.amount]))+
        `<pre>${esc(key==="RIC.cliente"?p.notes:f.instruction || "Nessuna nota a istruttoria.")}</pre>`;
    } else {
      html+=`<h3>Esito controlli</h3>${issues.length ? issues.map(r=>`<p class="pef-error" data-problem="${r.code}">${esc(r.text)}</p>`).join("")
        :'<p class="pef-ok">Nessuna anomalia rilevata nei controlli disponibili.</p>'}`;
      if(issues.some(r=>["DOCUMENTO","FIRMA"].includes(r.code)))
        html+=button("integrate","Registra integrazione documentale",!canEdit(ctx));
      if(key.endsWith(".controlli")) {
        html+=button("documents","Elenco Documenti")+button("credit","Gestione Fidi",f.flags.includes("blocked"));
        if(p.phase==="VEP")html+=button("review","Recupero Segnalazioni");
        if(phase)html+=button(phase[0],title[phase[0]]);
      } else if(phase?.[0]===key && editable(ctx)) {
        html+=`<label>Motivazione / parere<textarea id="pef-reason" maxlength="1200" rows="3"></textarea></label>`+
          button("next",phase[1],!!issues.length);
        if(p.phase==="DEL")html+=button("reject","Respingi",!!issues.length);
        if(p.phase!=="IST")html+=button("return","Restituisci a Istruttoria");
      } else html+="<p>Operazione non disponibile nella fase o modalità corrente.</p>";
    }
    const history=f.history||[];
    if(f.reason)html+=`<p>${esc(f.reason)}</p>`;
    if(history.length)html+=`<h3>Storico lavorazione</h3>${table(["Stato","Fase","Operatore","Operazione"],
      history.map(h=>[h.state,h.phase,h.operator,h.text]))}`;
    window.BperDetail.showOperation(key,`<h2 class="pd-bar">${title[key]}</h2><p>${esc(p.number)}　${esc(p.name)}　${esc(p.state)} / ${esc(p.phase || "—")}</p>${html}`);
  }

  function transition(ctx,action,active) {
    const {p,go}=ctx;
    const phase=phases[p.phase];
    if(!editable(ctx) || !phase || phase[0]!==active)return;
    const back=action==="return";
    if(back && p.phase==="IST" || action==="reject" && p.phase!=="DEL" || !back && checks(p).length)return;
    const text=document.querySelector("#pef-reason");
    if(!text)return;
    const reason=text.value.trim();
    if(!reason && (back || ["PAR","DEL"].includes(p.phase))) {
      text.setCustomValidity("Inserire una motivazione.");
      text.reportValidity();
      text.oninput=()=>text.setCustomValidity("");
      return;
    }
    const next=back?"IST":action==="reject"?"RESP":phase[2];
    log(p,(back?"Restituzione":action==="reject"?"Respinta":phase[1])+(reason?" · "+reason:""));
    if(back)p.flow.returnNote=reason;
    if(["APP","RESP"].includes(next)) {
      p.state=next;
      p.phase="";
      p.flow.reason=reason;
      p.decision=p.flow.decisionDate || p.assigned;
      for(const row of [...p.fidi,...p.guarantees])row.operation=next==="APP"?"Attivo":"Respinta";
      ctx.finish();
      return go("p1");
    }
    p.phase=next;
    go("p4");
    show(ctx,back?"IST.restituzione":next==="PRO"?"PRO.riepilogo":phases[next][0]);
  }


  function update(ctx,message) {
    const {p}=ctx;
    p.creditTotal=euro(sum(p.fidi));
    p.guaranteeTotal=euro(sum(p.guarantees));
    const fund=p.guarantees.find(r=>r.fundCode);
    if(fund)p.flow.fundCode=fund.fundCode;
    p.availableSteps=p.availableSteps.filter(k=>k!==7 && k!==8);
    p.availableSteps.push(...window.BperDetail.guaranteeSteps(p).values());
    p.availableSteps.sort((a,b)=>a-b);
    log(p,message);
    ctx.go("p5",false);
  }
  function editor(ctx,kind,id) {
    const {p}=ctx, credit=kind==="credit";
    const records=credit?p.fidi:p.guarantees;
    const prefix=credit?"F":"G";
    let i=1;
    while(records.some(r=>r.id===prefix+i))i++;
    const current=records.find(r=>r.id===id);
    const lineId=current?.id || prefix+i;
    const row=current || {id:lineId,added:true,amount:"",creditId:p.fidi[0].id,
      operation:"Nuova / In Lavoraz.",description:credit?"FINANZIAMENTO":"OMNIBUS",
      ...(credit?{due:p.fidi[0].due,account:"Da assegnare"}:{ndgName:p.ndg+" "+p.name})};
    const dialog=document.createElement("dialog");
    dialog.className="pef-notice pef-editor";
    const options=(pairs,chosen)=>pairs.map(([value,name])=>`<option value="${esc(value)}" ${value===chosen?"selected":""}>${esc(name)}</option>`).join("");
    const disabled=!canEdit(ctx);
    const linked=credit && p.guarantees.some(g=>g.creditId===row.id);
    dialog.innerHTML=`<form><h3>${credit?"Fido":"Garanzia"} ${lineId}</h3>
      <fieldset ${disabled?"disabled":""}>
      ${row.added && credit?'<label>Descrizione <input name="description" maxlength="35" required></label>':`<strong>${esc(row.description)}</strong>`}
      ${credit?"":`<label>Fido <select name="credit">${options(p.fidi.map(c=>[c.id,c.id+" · "+c.description]),row.creditId)}</select></label>`}
      ${row.fundCode?`<label>Linea Fondo <select name="fund">${options(Object.entries(fundCodes).map(([v,n])=>[v,v+" · "+n]),row.fundCode)}</select></label>`:""}
      <label>Importo in euro interi <input name="amount" inputmode="decimal" value="${esc(row.amount)}" maxlength="15" required></label>
      </fieldset>
      ${row.added && linked?"<p>Rimuovere prima le garanzie associate.</p>":""}
      <footer>${row.added && !disabled?`<button type="button" value="remove" ${linked?"disabled":""}>Elimina</button>`:""}
      <button type="button" value="cancel">Chiudi</button>${disabled?"":'<button type="submit">Salva</button>'}</footer></form>`;
    const form=dialog.querySelector("form"), fields=form.elements;
    if(fields.description)fields.description.value=row.description;
    dialog.onclose=()=>dialog.remove();
    form.onclick=e=>{
      if(e.target.value==="cancel")dialog.close();
      if(e.target.value==="remove" && current?.added && !linked && canEdit(ctx)) {
        records.splice(records.indexOf(current),1);
        dialog.close();
        update(ctx,"Eliminazione "+lineId);
      }
    };
    form.oninput=e=>e.target.setCustomValidity("");
    form.onsubmit=e=>{
      e.preventDefault();
      if(!canEdit(ctx))return;
      const raw=fields.amount.value.trim();
      const value=amount(raw.replace(/,00$/,""));
      if(!/^(?:[1-9]\d{0,7}|[1-9]\d{0,2}(?:\.\d{3}){1,2})(?:,00)?$/.test(raw) || value>99999999) {
        fields.amount.setCustomValidity("Inserire euro interi da 1 a 99.999.999.");
        return fields.amount.reportValidity();
      }
      if(fields.description) {
        if(!fields.description.value.trim()) {
          fields.description.setCustomValidity("Descrizione obbligatoria.");
          return fields.description.reportValidity();
        }
        row.description=fields.description.value.trim();
      }
      if(!credit)row.creditId=fields.credit.value;
      if(row.fundCode) {
        row.fundCode=fields.fund.value;
        row.description=fundCodes[row.fundCode];
        row.tooltip=row.fundCode+" - "+row.description;
        row.tooltipField=row.fundCode==="457"?"tooltip_descrizione_consap_dr_bis":null;
      }
      row.amount=euro(value);
      if(!current)records.push(row);
      dialog.close();
      update(ctx,(current?"Modifica ":"Inserimento ")+lineId+" · € "+row.amount);
    };
    document.body.append(dialog);
    dialog.showModal();
  }
  function handle(t,ctx) {
    const {p,go,promptAction,source}=ctx;
    const {nav,pef,credit,guarantee,finance}=t.dataset;
    const active=document.querySelector(".pd-window")?.dataset.operation;
    if(title[nav] || title[pef])show(ctx,nav||pef);
    else if(credit || guarantee)editor(ctx,credit?"credit":"guarantee",credit||guarantee);
    else if(finance && canEdit(ctx)) {
      if(finance==="Aggiungi Fido")editor(ctx,"credit");
      else if(finance==="Aggiungi Omnibus")editor(ctx,"guarantee");
      else if(finance.startsWith("Ripristina"))promptAction("Ripristinare i fidi e le garanzie iniziali della pratica?","Ripristina",()=>{
        p.fidi=structuredClone(source.fidi);
        p.guarantees=structuredClone(source.guarantees);
        update(ctx,"Ripristino dei fidi e delle garanzie");
      },()=>{});
      else {
        const assets=finance==="Refresh Immobili";
        const detail=assets?p.flow.assets.map(r=>r.code+" · "+r.category+" · € "+euro(r.value)):
          p.existingCredits.map(c=>c.account+" · € "+c.amount);
        promptAction(finance+" · "+(detail.join(" / ") || "Nessun elemento in archivio"),"Chiudi",()=>log(p,finance));
      }
    } else if(pef==="integrate" && canEdit(ctx)) {
      promptAction("Confermare la ricezione e il controllo della nuova documentazione?","Conferma",()=>{
        p.flow.integrated=true;
        log(p,"Integrazione documentale");
        go("p4",false);
        show(ctx,active);
      },()=>{});
    } else if(pef==="export") {
      const a=document.createElement("a");
      a.href=URL.createObjectURL(new Blob([p.number+" · "+p.name+"\n"+p.notes],{type:"text/plain;charset=utf-8"}));
      a.download="Richiesta-"+p.number+".txt";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    } else if(pef==="review")go("alerts");
    else if(pef==="credit")go("p5");
    else if(pef==="documents")go("documents");
    else if(["next","reject","return"].includes(pef))transition(ctx,pef,active);
    else return false;
    return true;
  }
  window.PefOperations={handle,checks,show,log};
})();

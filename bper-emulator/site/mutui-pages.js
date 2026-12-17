/* Synthetic facsimiles based on the visual references in recordings-index and processes/bper-p1. */
(() => {
  "use strict";
  const euro = n => n == null ? "" : n.toLocaleString("it-IT");
  const fee=f=>f.fees ?? 750+10*f.serial;
  const percent = v => v.slice(0,1)+","+v.slice(1);
  function initial(p) {
    const f=p.flow, i=f.serial;
    const fields = {
      pr_06:String(99000000000+i), pr_10:`12/09/${1978+i%22}`,pr_12:"ITALIANA",pr_13:"ITALIA",
      co_01:"Carta di identità", co_02:p.created,co_03:"Residenza",co_04:"Via del Parco "+i,
      co_06:"", co_10:`cliente.${i}@example.invalid`,
      im_01:1,im_02:"Italia",im_04:f.town,im_05:"Via delle Vigne "+i,im_06:"Fabbricati",im_08:12+i,
      im_09:350+i,im_10:i%7+1,im_12:"Abitazione",im_13:"Residenziale",im_14:euro(f.value),im_15:75+i,
      da_04:p.creditTotal,da_05:f.term,da_06:f.sal?"Sì":"No",da_07:f.sal?6:"",da_10:p.branchName,da_11:p.branch,
      da_12:f.broker?"Rete Casa "+i:"",da_14:f.broker?89770000+i:"",da_15:f.broker?p.scenario:"",
      da_18:p.scenario,da_20:"F1",da_23:f.proposal,da_24:p.created,ta_01:p.scenario,ta_02:"FISSO",
      ta_03:"T"+(201+i),ta_04:percent(f.rate),ta_07:fee(f),ta_08:"2,75",ta_09:"Sì",
      ca_01:f.consap?"Sì":"No",ca_02:f.consap?"80%":"",ca_03:f.consap?"Da verificare":"",ca_10:"Sì",
      sa_01:f.property,sa_03:f.surroga || ["Ristrutturazione","Liquidità ipotecaria"].includes(p.scenario)?"":euro(f.value-4000),sa_04:euro(f.works),sa_06:euro(f.value),
      sa_07:f.sal?euro(f.value+f.works):"",sa_08:euro(f.value-12000),
      su_01:f.surroga?"Istituto di origine "+i:"",su_02:f.surroga?"14/04/2017":"",
      su_03:f.surroga?euro(f.value-13000):"",su_04:f.surroga?f.town:"",su_05:f.surroga?"No":"",
      as_01:"Protezione abitazione",as_02:190+i,as_03:230+i,rd_01:p.ndg,rd_02:"Richiedente",
      rd_05:f.people.length,rd_06:0,rd_07:1880+13*i,no_01:p.notes,no_04:p.created,no_05:p.created,
      no_06:p.notes,no_07:f.fics,no_09:p.creditTotal,no_10:f.term,no_11:f.sal?6:0,no_12:f.term-(f.sal?6:0),
      no_13:f.property,no_14:euro(f.value),no_15:euro(f.value),no_16:euro(f.works)
    };
    if (f.exercise) {
      const flags=f.flags;
      const person=f.people[0];
      Object.assign(fields,{
        pr_10:person.birth || fields.pr_10,da_04:f.amount,da_07:f.pre||"",da_12:f.network || fields.da_12,da_13:f.agreement,
        da_15:f.broker?f.productName:"",da_18:f.purpose,da_19:!f.generated && flags.includes("wrongFund")?"94":"",
        da_20:f.creditCode,ta_02:f.rateType,ta_03:f.rateCode,ta_05:flags.includes("cap")?"6,50%":"",
        ta_09:flags.includes("nonLand")?"No":"Sì",ca_02:f.fundShare?f.fundShare+"%":"",
        ca_10:f.mortgage===180?"Sì":"No",sa_02:f.assets[1]?.code||"",sa_03:f.purchase?euro(f.value-4000):"",
        sa_08:f.voucher?"":fields.sa_08,su_03:f.surroga?(f.originalPrincipal || f.amount):"",su_05:flags.includes("assigned")?"Sì":fields.su_05,
        su_15:flags.includes("assigned")?"06/08/2021":"",su_16:flags.includes("assigned")?"01/09/2021":"",
        as_05:flags.includes("cpi")?"1.950":"",as_08:flags.includes("donation")?"520":"",
        rd_01:person.ndg,rd_07:person.income,rd_06:f.dependants||0,
        rd_05:f.people.filter(r=>r.role==="Richiedente").length+(f.dependants||0),
        no_01:"",no_09:f.amount,no_11:f.pre,no_12:f.term-f.pre,no_17:flags.includes("green")?"A2":"",
      });
      if(f.generated) {
        const purpose=f.surroga?"Surroga":flags.includes("construction")?"Costruzione":
          f.works?"Ristrutturazione":flags.includes("consolidate")?"Consolidamento":
          f.purpose==="24"?"Liquidità":f.purpose==="21"?"Acquisto (Uso non residenziale)":"Acquisto";
        Object.assign(fields,{im_15:f.size,ta_01:purpose,ta_07:euro(f.fees)});
        if(f.residency==="Extra UE")Object.assign(fields,{pr_12:"ALBANESE",pr_13:"ALBANIA",pr_15:"ALBANESE"});
        if(f.residency==="AIRE")Object.assign(fields,{co_03:"Residenza estera",co_04:"Via della Stazione 12, Lugano"});
      }
      if(f.voucher)for(const id in fields)if(/^(im|ca|as|sa)_/.test(id))fields[id]="";
    }
    return fields;
  }
  function render(ctx) {
    const {n,key,p,values:v,graph:g,btn,esc:e,statusNames,subject}=ctx;
    const f=p.flow, i=f.serial;
    const [macro,state]=(p.state==="RESP" && f.status==="archive"?"Archiviata · Respinta":
      statusNames[f.status]||"PEF · Consultazione").split(" · ");
    const name=e(p.name), town=e(f.town);
    const bar = title=>`<div class="mu-bar">▾　${e(title)}</div>`;
    const grid=(titles,rows)=>`<table><thead><tr>${titles.split("|").map(h=>`<th>${e(h)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    // Ordinary mortgages also need a purchase price, an appraisal and a mortgage.
    // Specialized variants have their own editor so the same key never occurs twice.
    const sectionsFor=k=>g.nodes[k].sections.filter(s=>k!=="loan" ||
      !(f.sal && g.nodes.sal.sections.includes(s) || f.consap && g.nodes.fund.sections.includes(s)));
    const form=(section,edit=true)=>g.fields[section].map(([id,label])=>{
      if (id.startsWith("sa_") && !f.works && !["sa_01","sa_02","sa_03","sa_06","sa_08"].includes(id)) return "";
      if (f.voucher && /^(ca|sa|as)_/.test(id)) return "";
      if (id==="sa_03" && (f.purchase===false || f.surroga || ["Ristrutturazione","Liquidità ipotecaria"].includes(p.scenario))) return "";
      if (id.startsWith("ca_") && !f.consap && ["ca_02","ca_03","ca_04","ca_05"].includes(id)) return "";
      const value=e(v[id]);
      const input=/^no_0[1236]$/.test(id) ? `<textarea data-bind="${id}" rows="5">${value}</textarea>` :
        `<input data-bind="${id}" value="${value}">`;
      return `<label data-key="${id}"><span>${e(label)}</span>${edit?input:`<b>${value}</b>`}</label>`;
    }).join("");
    const popup=(title,body,save,cancel,cls="")=>`<section class="mu-pop ${cls}" role="dialog" aria-label="${e(title)}">
      <div class="mu-window">▣　${e(title)} - Lavoro - Microsoft Edge <span>─　　 □　　 ×</span></div>
      <div class="mu-address">◀　↻　　 ▣　https://qtask.example.invalid/Popup/${key}</div>
      <strong class="mu-title">${e(title.toUpperCase())}</strong>
      <div class="mu-scroll">${body}</div>
      <footer>${btn(save,"🟢 Salva")} ${btn(cancel,"🔴 Annulla")}</footer></section>`;
    const input=(s,content="")=>`<label>${e(s)} <input value="${e(content)}"></label>`;
    const item=(target,text,type,index)=>`<button data-record="${type}" data-index="${index}" data-go="${target}">${e(text)}</button>`;
    const tools=`<div class="mu-tools">▣　${btn("qsearch","Incarichi")}　　　Documenti ⌄　　　 Ufficio ⌄　　　 Cambio gruppo ⌄　　　Sicurezza ⌄<span>♟　${e(p.operatorName)}</span></div>`;
    if (key==="qsearch") {
      const blocks=[["Persone","Ruolo|Tipologia|Cognome|Nome|Ragione sociale|Codice fiscale|Partita IVA|Email|Telefono|Cellulare|Chiave cliente|Chiave banca"],
        ["Dati aggiuntivi","Tipo"],["Attività pianificate","Tipo|Ufficio|Responsabile|Stato|Create da|a|Sollecito|Urgente"],
        ["Operatore","Ruolo operatore|Operatore|Data assegnamento|Non assegnati|Operatore inserimento"]];
      return tools+bar("Parametri ricerca")+`<div class="mu-search"><label>ID incarico <input id="mut-query" value="${f.task}"></label>
        <label>Chiave cliente <input id="mut-client"></label><label>Includi archiviati <input id="mut-arch" type="checkbox" ${f.status==="archive"?"checked":""}></label>${input("Area","Mutui BPER")}
        ${input("Macrostato",macro)}${input("Stato",state)}${input("Urgente")}${input("Attributo")}</div>`+
        blocks.map(([title,list])=>bar(title)+`<div class="mu-search">${list.split("|").map(s=>input(s)).join("")}</div>`).join("")+
        `<footer>${btn("qlist","⌕ Cerca")} <button data-clear>Pulisci</button></footer>`;
    }
    const contactsFor=j=> {
      const row=f.contacts[j];
      return row?[[row.co_07,row.co_08,row.co_09,"",row.co_10,row.co_11,"",row.co_12].map(e)]:[];
    };
    const taskRow=()=>grid("ID incarico|Area|Chiave cliente|Numero PEF|Macrostato|Stato|Assegnazione|Operatore",
      f.miss?[]:[[btn("qcase",f.task),"Mutui BPER",p.ndg,p.number,macro,state,p.assigned,e(p.operatorName)]]);
    if (key==="qlist") return tools+bar("Risultati ricerca incarichi")+taskRow()+(f.miss?"Nessun risultato":"")+btn("qsearch","‹ Modifica parametri");
    if (key==="person" || key==="property") {
      const person=key==="person";
      const fields=form(n.sections[0]);
      const parts=fields.split("</label>");
      return popup(n.title,(person?bar("Dati rapporto")+`<div class="mu-form">${parts.shift()}</label></div>`+bar("Dati anagrafici"):"")+
        `<div class="mu-form">${parts.join("</label>")}</div>`,person?"contacts":"qcase",person?"people":"viewer",person?"mu-person":"mu-property");
    }
    const tabs=[["qcase","Incarico"],["people","Persone"],["reports","Report Server"],["data","Dati aggiuntivi"],
      ["check","Workflow"],["notes","Note"],["documents","Documenti"],["contacts","Comunicazioni"],["qlist","Attività"]];
    const heading=`<strong class="mu-title">INCARICO ${f.task} - PRATICA MUTUO BPER (${p.number})</strong>
      <div class="mu-meta">Area:　Mutui BPER　　　 Macrostato:　${macro}　　　　 Stato:　${state}　　　
      ${f.voucher?"Attributo: VOUCHER　　　 ":f.consap?"Attributo:　CONSAP　　　 ":""}Pre-delibera - Checklist:　${e(p.operatorName)}<br>
      ${f.broker || f.network?`Produttore:　　 Codice:　${e(v.da_14)}　　　 Ragione sociale:　${e(v.da_12)}`:""}</div>
      <div class="mu-tools">${btn("qsearch","🔎 Ricerca operatore")}　　 ${btn("portal","🔑 Chiave cliente")}　　 ${btn("search","▣ Produttore")}　　 ${btn("qlist","▤ Archivio incarichi collegati")} <span>↻ Ricarica</span></div>
      <div class="mu-tabs">${tabs.map(([k,label])=>`<button data-go="${k}" aria-current="${k===key}">${label}</button>`).join("")}</div>`;
    if (key==="qcase" && f.voucher) return heading+bar("VOUCHER · Immobile da individuare");
    if (key==="qcase") return heading+bar("Immobili")+item("property","⊕ Aggiungi","asset",f.properties.length)+
      grid("Prog.|Indirizzo|Cod. catast.|Tipo catasto|Foglio|Particella|Subalterno|Sezione cens.|Graffature|Tipo immobile|Destinazione d’uso|Valore stimato",
        f.properties.map((r,j)=>[item("property",r.im_01,"asset",j),r.im_05,r.category||"",r.im_06,r.im_08,r.im_09,r.im_10,r.im_07,r.im_11,r.im_12,r.im_13,r.im_14].map((s,k)=>k?e(s):s)));
    if (key==="people") return heading+item("person","⊕ Aggiungi","person",f.people.length)+item("contacts","Associa","person",subject)+
      f.people.map((s,j)=>bar((j+1)+"　"+s.role)+`<div class="mu-meta">Chiave cliente:　${item("person",s.ndg,"person",j)}　　　　　　 Nominativo:　${e(s.name)}　　　
        ${item("contacts","Modifica contatti","person",j)}　　 ${btn("iva","Verifica partita IVA")}</div>`+
        bar("Documenti della persona")+grid("Documento|Data inserimento",f.contacts[j]?[[e(f.contacts[j].co_01),e(f.contacts[j].co_02)]]:[])+
        bar("Indirizzi")+grid("Tipo|Indirizzo|Data inizio|Data fine",f.contacts[j]?[[e(f.contacts[j].co_03),e(f.contacts[j].co_04),e(f.contacts[j].co_05),e(f.contacts[j].co_06)]]:[])+
        bar("Contatti")+grid("Referente|Telefono|Cellulare|Fax|Email|Email alternativa|PEC|Descrizione",contactsFor(j))).join("");
    if (key==="contacts") return heading+bar("Documenti, indirizzi e contatti · "+v.pr_05)+
      `<div class="mu-form">${form(n.sections[0])}</div><footer>${btn("people","Salva")}${btn("person","Modifica persona")}</footer>`;
    if (key==="data" || key==="calc" || key==="othercalc") {
      const options=["loan","fund","sal","transfer","insurance","notes"].filter(k=>
        !["sal","transfer","fund"].includes(k) || ({sal:f.sal,transfer:f.surroga,fund:f.consap})[k]);
      const back=key==="othercalc"?`<div class="mu-idle"></div>`:heading+bar("Dati aggiuntivi")+
        `<div class="mu-tools">${options.map(k=>btn(k,"✎ "+g.nodes[k].title)).join("　  ")}　　 ${btn("calc","Calcolatrice")}</div>
        <div class="mu-dataview">${options.flatMap(sectionsFor).map(s=>form(s,false)).join("")}</div>`;
      return back+(key==="data"?"":`<div class="mu-calc"><div>▣　Calcolatrice　　${btn(key==="calc"?"data":"othercalc","×")}</div>
        <h2>☰　Standard　　　　◷</h2><output>${key==="calc"?p.creditTotal:String(125+i)}</output>
        <div>MC　　 MR　　 M+　　 M−　　 MS　　 M⌄</div><section>${"% CE C ⌫ 1/x x² √ ÷ 7 8 9 × 4 5 6 − 1 2 3 + ± 0 , =".split(" ").map(k=>`<button data-calc="${k}">${k}</button>`).join("")}</section></div>`);
    }
    if (["loan","sal","fund","transfer","insurance","notes"].includes(key)) {
      return (key==="notes"?"":heading)+popup("Dati aggiuntivi",
        sectionsFor(key).map(s=>bar(s)+`<div class="mu-edit">${form(s)}</div>`).join(""),"data","qcase",key==="notes"?"mu-full":"mu-wide");
    }
    if (key==="matrix" || key==="reports") {
      const first=f.properties[0] || {};
      const report=[f.task,p.number,p.branch,p.ndg,v.da_12,p.created,v.da_14,v.no_07,v.da_13,v.da_20,v.da_23,
        v.da_18,v.da_05,v.ta_04,v.no_11,v.da_04,v.ta_08,v.ta_07,f.people[0].name,f.people[0].role,v.rd_03,v.rd_07,
        first.im_05,v.no_13,[first.im_08,first.im_09,first.im_10].filter(Boolean).join(" / "),v.sa_04,v.sa_03,first.im_14,""];
      const fields=g.fields[n.sections[0]], start=[0,11,18,22,29];
      return heading+`<div class="mu-tools">IdIncarico　<input id="mut-report" value="${f.task}"><span>${btn("matrix","View Report")}</span></div>
        <div class="mu-tools">◀　　 <input size="1" value="1">　of 2　　▶　　 ⟳　　　　100%　　⌕ Find | Next　　 <button data-download>💾 Esporta CSV</button></div>`+
        (key==="reports"?"":`<div class="mu-matrix">${["DATI PRATICA","DETTAGLIO OPERAZIONE","1° RICHIEDENTE",f.voucher?"VOUCHER · Nessun immobile individuato":"IMMOBILE OGGETTO DI PERIZIA"].map((title,j)=>
          `<strong>${title}</strong>${fields.slice(start[j],start[j+1]).map(([id,label],k)=>`<div data-key="${id}">${e(label)}<span>${e(report[start[j]+k])}</span></div>`).join("")}`).join("")}
          ${f.people.slice(1).map(s=>`<strong>${e(s.role)}　${e(s.name)}　${e(s.ndg)}</strong>`).join("")}
          ${f.properties.slice(1).map(r=>`<strong>${e(r.im_01)}　${e(r.im_05)}　${e(r.im_14)}</strong>`).join("")}</div>`);
    }
    if (n.app==="Q-Task") return heading+bar("Workflow")+taskRow()+bar("Attività")+
      `<div class="mu-meta">${e(p.scenario)}　　 ${e(p.ndg)}　　 ${e(p.assigned)}</div>`+
      g.edges.filter(s=>s.src===key && (!s.condition || (s.condition==="compiled" ? f.status==="compile" : f.status==="check")))
        .map(s=>btn(s.dst,s.action)).join("　　 ");
    if (["assign","monitor","abandon","suspend","save"].includes(key)) {
      const content=key==="assign"?'<select id="mut-assignee"><option>901500</option><option>901501</option><option>901502</option></select>':
        key==="monitor"?`${p.state}　 ${p.phase}　 ${p.assignee}　 ${p.assigned}`:
        key==="save"?"PROCEDENDO, verranno registrate le modifiche apportate. Confermare?":'<label>Motivazione <input id="mut-reason" required></label>';
      return `<div class="mu-veil"><section><div>${e(n.title)}</div><p>${p.number}　${name}　　 ${content}</p>
        ${key==="monitor" && f.exercise?btn("p4","Visualizza dettaglio"):""}${g.edges.filter(s=>s.src===key).map(s=>btn(s.dst,s.action)).join("")}</section></div>`;
    }
    return support(ctx,grid,bar,form);
  }

  function support({key,p,n,values:v,btn,esc:e,graph:g},grid,bar,form) {
    const f=p.flow, i=f.serial, amount=f.amount || p.creditTotal, name=e(p.name), town=e(f.town);
    const external=n.role==="esterno";
    if (key==="portal") return `<nav><b>BSpace</b> Clienti e Mercato　　 Servizi per il personale　　　 Brand e Comunicazione　　　 Progetti e iniziative　　　 Altre voci　　 ●　　♙　　Aₐ</nav>
      <aside>〈<br><br> Assistenza <br><br> Mail</aside><article>Azienda　　　 BPER　　　　　　　　Filiale　　 ${p.branch} - ${p.branchName}</article>
      <article>♙<h2>Contatti</h2>✉　${e(p.operatorName)}@example.invalid</article>
      <section><input placeholder="Cerca procedure..."><h3>Le mie procedure</h3><div>${[["home","PEF 3.0 - PRATICA ELETTRONICA DI FIDO"],["offers","PRICELAB - DESKWORKFLOW"],
        ["gep","GEP - GESTIONE PERIZIE"],["estate","SCHEDA IMMOBILI"],["private","SCHEDA PRIVATI"],["qcase","Q-TASK"]]
        .map(([k,t])=>btn(k,"♥　 "+t)).join("")}</div></section>`;
    if (key==="offers" || key==="price") {
      const offer=key==="offers";
      return `<div class="mu-desk"><h2>DeskWorkflow <span>PriceLab</span></h2>
        <div>Operatore　${e(p.operatorName)}　 ${p.branch} - BPER　　　　${p.created}</div><h3>${offer?"Ricerca Proposte":"Raccoglitore "+f.proposal+" - Proposta "+(f.viewProposal || f.proposal)+" - Rev. 1.0　　　1 Proposta　 2 Cliente　 3 Rapporto　 4 Note"}</h3>
        <main><aside>${offer?"Ricerca":"Sintesi proposta"}<section>${offer?
          ["Stato","Modello condizioni","Ente","Prodotto","Gruppo","Inserita da","In carico a","Deliberante"].map(x=>`<details><summary>■　${x}</summary><input aria-label="${x}"></details>`).join("") :
          `Proposta　${f.viewProposal || f.proposal}<br>Modello　MUTUI CASA<br>Banca　BPER<br>Data　${p.created}<hr>Cliente<br>${name}<br>NDG ${p.ndg}<hr>Per delibera<br>${p.branchName}`}</section>
          ${offer?`Chiavi di ricerca <input id="mut-price" value="${f.proposal}"><button data-filter>Salva - Cerca</button>`:
          `Gruppi condizioni proposta<br>${["ISTRUTTORIA E INCASSO","RATA",f.rateType || "TASSO FISSO"].map((x,j)=>`<button data-price="${j}">■　${x}</button>`).join("")}`}</aside>
        <article>${offer?`<h4>Risultati</h4> Proposte in elenco　　Ordinamento　　　　　　Numero proposta ↓
        ${Array.from({length:6},(_,j)=>`<button data-proposal="${+f.proposal-j}" data-go="price"><div>Proposta ${+f.proposal-j} - Rev. 1.0<br>DESCRIZIONE　${e(p.scenario)}<br>MODELLO　MUTUI CASA<br>Data immissione　${p.created}<br>Stato　${j?"DELIBERATA":"IN VALUTAZIONE"}</div><div>NDG ${p.ndg}<br>${name}<br>Codice cliente　${p.ndg}<br>GRUPPO CONDIZIONI<br>ISTRUTTORIA E INCASSO</div><div>Inserita da ${e(p.operatorName)}<br>Unità　${p.branchName}<br>In carico a BPI MUTUI<br>Tipo proposta　Mutuo<br>Importo　${amount},00</div></button>`).join("")}`:
        `<h4 id="mut-price-title">ISTRUTTORIA E INCASSO</h4><div class="mu-offer">${["Dati contratto in essere","Dati contratto in proposta"].map((s,j)=>
          `<article>${s}<br>Data decorrenza　${p.created}<br><h3>SPESE ISTRUTTORIA　MASSIMO</h3>IMPORTO　　 <b>${j?fee(f):"1.800"},00</b><h3>SPESE INCASSO RATA</h3><b>${j?"2,75":"3,00"}</b></article>`).join("")}</div>`}</article></main>
        <footer>${offer?"":btn("print","Stampa")}　　 ${btn(offer?"portal":"offers","Chiudi")}</footer></div>`;
    }
    if (["pdf","print","manual"].includes(key)) {
      const title=external?"Manutenzione ordinaria degli impianti":key==="pdf"?"Relazione di stima immobiliare":"Proposta di finanziamento";
      return `<div class="mu-reader"><nav>☰　　 ${title}.pdf　　　　　　　1 / 1　　　　　 −　100%　 +　　　　　⟳　　 ⤓　　　　 ${btn(key==="print"?"price":external?"otherfiles":"viewer","Chiudi")}</nav>
        <article><h2>${external?"Servizi generali":"BPER Banca"}</h2><hr><h1>${title}</h1>
          <p>Riferimento　${external?"SG-"+i:(f.viewProposal || f.proposal)}　　　　　　　　　　　　　　　　　　　${p.created}</p>
          <h3>${external?"Scheda di intervento":"Dati identificativi"}</h3><p>${external?"Sede di "+town+" · edificio "+i:name+"　　NDG "+p.ndg+"　　"+e(p.scenario)}</p>
          <h3>${external?"Scadenze programmate":"Dati di dettaglio"}</h3>
          ${grid("Voce|Descrizione|Riferimento",external?["Filtri","Quadri","Ascensori","Rilevatori","Uscite"].map((k,j)=>[k,"Controllo periodico","A-"+(i+j)]):
            key==="print"?[["Prodotto",e(p.scenario),p.number],["Importo",amount,"€"],[f.rateType || "Tasso fisso",percent(f.rate),"%"],["Istruttoria",fee(f),"€"],["Incasso","2,75","€"]]:
            [["Comune",town,"Via delle Vigne "+i],["Catasto fabbricati",12+i,"Foglio"],["Particella",350+i,"Sub. "+(f.assets?.[0]?.sub || i%7+1)],["Superficie",f.size || 75+i,"mq"],["Valore attuale",euro(f.value),"€"],["Valore a lavori ultimati",f.works?euro(f.value+f.works):"—","€"]])}
          <p>Il presente prospetto riepiloga gli elementi disponibili alla data indicata, secondo la documentazione acquisita. Eventuali rettifiche sono riportate nella scheda allegata.</p>
          <hr><p>${town}, ${p.created}　　　　　　　　　　　　　　　　　　Firma del responsabile</p></article></div>`;
    }
    if (key==="word") {
      const topics=["Trasferimento degli uffici","Revisione del contratto di manutenzione","Calendario delle visite alle sedi","Piano di formazione interna","Acquisti per le sale riunioni","Organizzazione degli archivi"];
      const title=topics[i%topics.length];
      const doc=["Verbale di riunione","Relazione tecnica","Circolare interna","Piano di intervento"][Math.floor(i/6)%4];
      const status=["In revisione","Da pianificare","In attesa di conferma"];
      return `<div class="mu-word"><header>▣　 Salvataggio automatico　◉　　 💾　　 ↶　　 ↷　　　${doc} ${i}.docx - Word
        <span>　⌕　Cerca　　　　　　　　　　 </span>　　 ●　　　　　　　 ─　　 □　　 ×</header>
        <nav>File　　 <b>Home</b>　　 Inserisci　　 Disegno　　 Progettazione　　 Layout　　 Riferimenti　　 Lettere　　 Revisione　　 Visualizza　　 Guida</nav>
        <section><div>📋　 ✂　 ⧉　　　<br>Incolla　　 <small>Appunti</small></div>
        <div><span>Calibri (Corpo)　　 ﹀</span>　 <span>11 ﹀</span><br><b>G</b>　<i>C</i>　<u>S</u>　 ab　 x₂　 x²　　 A　🖍</div>
        <div>☷　　 1. ≡　　 ≪　 ≫　　 A↓　 ¶ <br>≡　　 ≣　　 ≡　　 ☰　 ↕　 ▧　　 ⊞</div>
        <div><span> Normale　</span>　 Nessuna spaz.　　 <strong>Titolo 1</strong>　　 <b>Titolo 2</b><br><small>　　　　　　　　　　　 Stili</small></div><div>⌕　 Trova<br>⇄　 Sostituisci</div></section>
        <main><article contenteditable="true" spellcheck="false"><p style="text-align:right">${town}, ${p.created}</p>
          <h1>${doc} n. ${i}</h1><h2>${title}</h2>
          <p>La presente comunicazione riguarda la sede di ${town}. Il gruppo di lavoro si è riunito alle ore ${8+i%6}.30 per definire le attività del prossimo trimestre.</p>
          <p>Per ciascuna attività è stato individuato un referente. Gli uffici interessati comunicheranno eventuali variazioni entro il giorno ${15+i%13} del mese corrente.</p>
          ${i%2?grid("Attività|Ufficio|Avanzamento",["Ricognizione iniziale","Definizione delle priorità","Verifica del piano"].map((x,j)=>[x,"Unità "+(1+(j+i)%7),status[(i+j)%3]])):
            "<h2>Ordine del giorno</h2><ol><li>Raccolta delle richieste dalle sedi.</li><li>Analisi delle disponibilità e dei tempi di consegna.</li><li>Assegnazione dei compiti e comunicazione delle scadenze.</li></ol>"}
          <h2>Prossima riunione</h2><p>Il coordinamento si riunirà nella sala ${i+2}, al termine della prima fase. La segreteria invierà ai partecipanti l’ordine del giorno aggiornato.</p></article></main>
        <footer>Pagina 1 di 1　　　 Italiano (Italia)　　　 Accessibilità　　　　　　　　　　　　　−　 ───●──────　 +　　 100%</footer></div>`;
    }
    if (key==="handbook" || key==="tariffs") {
      const book=key==="handbook";
      const head=book?"Mutui privati · Verifiche preliminari":"Condizioni economiche · Mutui ipotecari";
      const menu=book?["Pratica Standard","Canali di origine","Documentazione","Surroga","Garanzia pubblica"]:["Prima casa","Altri acquisti","Ristrutturazione","Mediatori","Surroghe"];
      return `<div class="mu-reader"><nav>☰　　 ${book?"Manuale operativo":"Listino Mutui"}_${p.created.slice(-4)}.pdf　　　　　 ${i%9+2} / 47　　　　 −　100%　 +　　　　　⟳　　 ${btn("files","Chiudi")}</nav>
        <article class="mu-conditions"><b>BPER Banca</b>　　　　　　　　　 Ufficio Mutui　　　　　　　　　　　${p.created}<hr>
        <h2>${head}</h2><p>${book?"Schema di consultazione per il controllo della richiesta e degli allegati ricevuti.":"Riepilogo delle condizioni di riferimento per i finanziamenti in euro. Confrontare la proposta e la data di applicazione."}</p>
        <h3>${book?"Verifica del fascicolo":"Offerta a tasso fisso"}</h3>
        ${book?grid("Ambito|Riscontro|In caso di difformità",menu.map((t,j)=>[t,["Numero pratica, filiale e soggetti","Tipo, evidenze, mandato","Intestazione, data e validità","Mutuo originario e quietanza","Linea e documenti del Fondo"][j],["Controllare la ricerca","Confrontare la testata","Verificare il gruppo alternativo","Riscontrare le annotazioni","Verificare le garanzie"][j]])):
          grid("Destinazione|Durata mesi|Tasso|Istruttoria|Incasso rata",menu.map((t,j)=>[t,f.term,percent(String(+f.rate+j*4))+" %",fee(f)+j*20+",00","2,75"]))}
        <h3>${book?"Verifica della documentazione":"Condizioni di applicazione"}</h3>
        <p>${book?"Per ogni soggetto confrontare i dati anagrafici con i documenti del fascicolo. Verificare la corrispondenza tra richiesta, contratto e perizia.":"Consultare la versione in vigore alla data della proposta. Le spese sono indicate in euro. Controllare separatamente premi e costi delle coperture assicurative."}</p>
        <hr>Versione ${i%4+1}.${i%7}　　　　Documento a uso interno　　　　　　　　　${i%9+2}</article></div>`;
    }
    if (n.app==="Excel") {
      const rows=Array.from({length:35},(_,j)=>external?[j+1,"Reparto "+(3+j%5),["Mattina","Pomeriggio","Riposo"][j%3],(i+j)%28+1+"/09","Sede "+i,"","",""]:
        [j+1,j?p.ndg.slice(0,6)+String(10+j):p.ndg,e(p.scenario),f.broker?"Mediatori":"Filiale",200+i+j,(j%3+1)+",00 %",amount,town,""]);
      rows.unshift(external?["","Ufficio","Turno","Data","Presidio","","",""]:["","NDG","Tipologia prodotto","Canale","Cod. provvigione","Spese %","Importo","Comune","Provincia"]);
      return `<div class="mu-sheet"><nav>▩　Salvataggio automatico 　 ●　  💾　　↶　　↷　　　 ${e(n.title)}.xlsx - Excel</nav><div>File　　 <b>Home</b>　　 Inserisci　　 Layout di pagina　　 Formule　　 Dati　　 Revisione　　 Visualizza　　 Automazione　　 Guida</div>
        <section>📋 Incolla　✂　　　 Calibri　　　11　　　 <b>G</b>　<i>C</i>　<u>S</u>　　　 ▤　　　Testo a capo　　　　 Generale　　 %　　 €　　　　 Formattazione condizionale　　　Stili cella　　 Σ　　Ordina e filtra</section>
        <div> B${i+1}　　　　 ×　 ✓　 ƒx　 │ ${external?"Turni del personale":e(p.scenario)}</div>
        ${grid("|A|B|C|D|E|F|G|H",rows)}<footer> ◂　▸　　　 ${e(n.title)}　　　 +　　　　　　　　　　 ${btn(external?"otherfiles":"files","Chiudi")}</footer></div>`;
    }
    if (n.app==="OneDrive / SharePoint") {
      return `<div class="mu-drive"><header>▦　　 OneDrive　　　　　　　　　　 <input placeholder="⌕ Cerca"></header>
        <aside>＋　Aggiungi<br>⌂　Home<br>▱　I miei file<br>♧　Condivisi<br>☆　Preferiti<br>▦　Cestino</aside>
        <article><h2>I miei file　›　${external?"Ufficio":"Mutui BPER"}　›　${p.created.slice(-4)}</h2>${grid("Nome ↓|Modifica|Modificato da|Dimensioni|Condivisione",
          (external?["Orari","Presenze","Manuale","Interventi","Turni","Servizi"]:["Listino","NOTE QTASK","Perizia","Condizioni","Provvigioni","Manuale operativo"])
          .map((x,j)=>[btn(external?(j%3===2?"manual":"office"):["tariffs","sheet","pdf","tariffs","sheet","handbook"][j],x+"_"+(i+j)+(j%3===2||(!external&&j%3===0)?".pdf":".xlsx")),p.created,e(p.operatorName),(100+j*11)+" KB","Condiviso"]))}</article></div>`;
    }
    if (["iva","result"].includes(key)) return `<div class="mu-iva"><nav>Agenzia delle Entrate　　　Servizi telematici　　　　　　　　　　　　　　　　　　　　　　Area riservata</nav>
      <h1>Verifica partita IVA</h1><p>Il servizio permette di verificare la validità di una partita IVA e le informazioni anagrafiche registrate.</p>
      ${key==="iva"?`<label>Partita IVA　<input id="mut-vat" required pattern="[0-9]{11}" value="${e(v.pr_06)}"></label>　${btn("result","Verifica") }`:
        `<h2>Esito della verifica</h2>${grid("Partita IVA|Stato|Denominazione|Data inizio attività",[[e(v.pr_06),v.pr_06===String(99000000000+i)?"ATTIVA":"DATO NON PRESENTE",v.pr_06===String(99000000000+i)?name:"—",p.created]])}${btn("iva","Nuova verifica")} ${btn("people","Torna") }`}</div>`;
    if (["Bing","Google"].includes(n.app)) {
      const term=external?"Orari collegamenti "+town:"Agenzia delle Entrate verifica partita IVA";
      return `<div class="mu-web"><h1>${e(n.app)}</h1> <input value="${term}"><hr>Tutti　　 Immagini　　 Video　　 Notizie　　 Strumenti<br>
       ${["Servizi online","Informazioni e assistenza","Orari degli uffici","Domande frequenti"].map((t,j)=>`<p>Portale servizi · area ${i+j}</p>${btn(external?"otherfiles":"iva",t+" | "+term)}<p>Consulta i servizi disponibili nella sede di ${town} e le informazioni di contatto degli uffici.</p>`).join("")}</div>`;
    }
    if (n.app==="FICS") {
      const menu=["01 Ins. Richiesta di Finanziamento","02 Var. Dati del Richiedente","03 Var. Dati di Riconoscimento","04 Var. Dati di altri soggetti",
        "05 Var. Dati finanziamento","06 Var. Dati finanziari","07 Var. Dati assicurativi","08 Var. Dati garanzie","09 Var. Dati condizioni",
        "10 Var. Dati immobile","11 Gestione provvigioni","12 Foglio informativo","13 Simula finanziamento","14 Gestione spese","15 Gestione perizia","16 Gestione mutui"];
      const rate=f.generated?String(f.tan).padStart(3,"0"):f.rate;
      const rateType=f.generated?f.rateType.toUpperCase():"FISSO";
      const lines={
        f11:menu.map((s,j)=>s.padEnd(38)+["17 Ins./Var. Dati Perizia","18 Gestione condizioni","19 Variazione finanziamento","20 Variazione stipula","21 Estinzione","22 Recupero conteggi","23 Gestione scadenze","24 Gestione tassi","25 Estinzione anticipata","26 Gestione accredito","27 Gestione commissioni","28 Gestione costi","29 Gestione ipoteche","30 Gestione Prestipula","31 Gestione erogazione","32 Conto di addebito"][j]),
        f12:["N. Finanziamento "+f.fics+"                DIV. EUR","Finanziamento ORIGINARIO             Tipo FILIALE","Codice Mutuo   "+p.number+"           IMPORTO EURO "+amount+",00",
          "N.D.G.   "+p.ndg+"    "+p.name,"Prodotto    "+(f.generated?f.productName.toUpperCase():"MUTUO FONDIARIO ABITAZIONE"),"Perizia     "+f.property+"             Filiale "+p.branch,
          "Durata mesi "+f.term+"        Tipo rata COSTANTE    PERIODICITA MENSILE","Tasso annuo "+percent(rate)+"         Tipo tasso "+rateType,"Operatore "+p.operatorId,"Convenzione       1108    AZIENDA     Cod. CASH TASSO FISSO"],
        f14:["01 Inserimento Prestipula","02 Variazione Prestipula","03 Lettura Prestipula","","","Nr. Finanziamento "+f.fics+"                   Tipo inserimento  01"],
        f15:["N. Fin. "+f.fics+"   "+p.name,"Durata "+f.term+"    Tipo rata COSTANTE   Importo "+amount+",00","Perizia  "+f.property+" DEL "+p.created+"    Imp. "+euro(f.value)+",00",
          "Rimborso   MENSILE      Rate "+f.term,(f.generated?"Ultima rata        Scadenza ":"Prima rata         Scadenza ")+p.fidi[0].due,"Banca "+p.abi+"    Filiale "+p.branch,"Tipo tasso "+rateType+"      Periodo MESI","Tassi   Primo       %  "+percent(rate),"        Regime      %  "+percent(rate),"        Ammortamento%  "+percent(rate)],
        f16:["TEG     "+percent(rate)+"        TAEG   "+percent(String(Number(rate)+28)),"Soglia di periodo       01","Condizioni TASSO "+rateType,"Oneri connessi all'operazione","Imposta sostitutiva     0,25 %","Spese istruttoria       "+fee(f)+",00       Incasso rata   2,75","Commissioni   0,00      Altre spese 0,00","Oneri accessori     NESSUNO"],
        f17:["Cod.  Descrizione                                         Importo"," PG   POLIZZA INCENDIO SCOPPIO                            "+(190+i)+",00"," PP   POLIZZA INFORTUNI                                       0,00"," PB   POLIZZA CPI                                          "+(f.flags?.includes("cpi")?"1.950,00":"    0,00")," ME   MEDIATORI CREDITIZI                               "+(f.broker?"1.500,00":"    0,00")," CE   COMMISSIONI DI GARANZIA                                 0,00"],
        f19:["Importo applicazione imposta    "+amount+",00","Cod.     Descrizione              Quota        Aliquota        Imposta","       CLIENTE AGEVOLATO          100,00          0,250     "+(Number(amount.replaceAll(".",""))*.0025).toFixed(2).replace(".",","),"","","Imposta totale a carico   Banca   0,00"]
      };
      lines.f13=lines.f11;
      lines.f18=[...lines.f16,"Netto erogato        Da verificare","Data valuta         "+p.created];
      return `<div class="mu-host"><nav>▣　Sessione A - [24 x 80]　　　　　　　　　　　─　　 □　　 ×<br>File　 Modifica　 Visualizza　 Comunicazioni　 Azioni　 Finestra　 ?<br>▣　▤　 ◨　▧　 ↻　▣　⏎　⌕　▲　◆　▼</nav>
        <div class="mu-term"><strong>　　　　　　 BPER BANCA S.P.A.　　　　　　　　　　</strong>　　${p.created}
        <div>F.I.C.S.　　 Gestione Concessione Finanziamento　　　 DIV. EUR</div>
        <div>　　　　　${key==="f11"||key==="f13"?"Scegliere la funzione desiderata":e(n.title).toUpperCase()}</div>
        <pre>${lines[key].map(e).join("\n")}</pre><div>Funzione　<input size="3" maxlength="2" value="${key==="f13"?"30":""}">　Finanziamento　${f.fics}　　 ${name}</div>
        <footer>${g.edges.filter(s=>s.src===key).map(s=>btn(s.dst,s.action)).join("　")}　　 F4 Guida</footer></div>
        <div>　●　　 24/80　　A　　 Sistema connesso　　　　　　　　　　　　　　INS</div></div>`;
    }
    if (key==="private") return '<iframe id="mut-sheet" title="Scheda Privati"></iframe>';
    if (n.app==="Scheda Immobile") {
      const rail=`<aside><h2>BPER</h2>　${p.operatorId} <br>　${e(p.operatorName)}<hr>
        ⓘ　Consulta documentazione<br>⚙　Gestione amministrazione<br>${btn("estate","▤　Scheda immobile")}
        <p>　Situazione immobile<br>　Valutazione immobile<br>　Certificazione energetica<br>　Dati finanziamenti edilizi<br>　Rischio fisico<br>　Garanzie in essere</p>
        <hr>${btn("portal","↩　Torna a BSpace")}</aside>`;
      return `<div class="mu-house">${rail}<section>${key==="estate"?`<article>
        <h1>⌂ BPER</h1><h2>Scheda immobili</h2><p>⌕ Stai cercando in　　 BPER BANCA　　⌄</p>
        <label>Cerca per codice immobile o NDG<input value="${f.property}" id="mut-find"></label>${btn("estate_detail","⌕")}
        <p>CODICE IMMOBILE　<input type="checkbox" id="mut-ndg" aria-label="Cerca per NDG">　NDG / RAGIONE SOCIALE</p>
        <p>Opzioni ricerca per immobili catastali</p></article>`:
        `<h2>Scheda immobile　 ${f.property}</h2><p>${town}　 ·　 Via delle Vigne ${i}　　　Catasto fabbricati　　　Foglio　${i+12}　 Particella　${350+i}　 Sub.　${f.assets?.[0]?.sub || i%7+1}</p>
         ${grid("NDG|Anagrafica|Tipo|Quota (%)|ATV",[[p.ndg,name,"PERSONA FISICA","100","ADERENTE"]])}
         <h3>CERTIFICAZIONE ENERGETICA</h3>${grid("Edificio|Punteggio|Data rilascio certificato",[["Intero edificio","—","—"],["Singola unità","—","—"]])}
         <h3>DATI AGGIUNTIVI PER FINANZIAMENTI EDILIZI</h3><p>Valore area　 ${euro(f.value)}　　Costo di costruzione　 ${euro(f.works)||"—"}</p>
         <h3>RISCHIO FISICO</h3>${["Score sintetico di rischio acuto","Score sintetico di rischio cronico","Score sintetico di rischio fisico","Ambito ambientale"].map(s=>`<details><summary>${s}　　　　　　　　　　Non disponibile</summary>Dati di valutazione assenti</details>`).join("")}
         <h3>GARANZIE IN ESSERE</h3>${btn("estate","Indietro")}`}</section></div>`;
    }
    if(n.app==="Gestione GEP"){
      return `<div class="mu-gep"><header>BPER　　　　　　　　　　　 <span>Profilo　Inquiry　　 Operatore　${p.operatorId}　　 Filiale　${p.branch}　　 Tipo operatore　NQ</span></header>
        ${key==="gep"?`<p>Cruscotto richieste　　　 <u>Cruscotto Perizie</u></p>
         <h2>Filtri di selezione</h2><div class="mu-search">${["Stato perizia","ID richiesta","ABI","Sub richiedente","NDG proprietario","Codice immobile","ID perizia","ID perizia precedente","Da","A","Perizia massiva","Preso in carico"].map((s,j)=>`<label>${s}<input ${j===5?'id="mut-find"':""} value="${j===5?f.property:j===0?"Tutti":""}"></label>`).join("")}</div>
         ${btn("gep_files","CERCA")} <button data-clear>PULISCI</button><h2>Cruscotto Perizie</h2>
         ${grid("ABI|ID Rich.|ID Perizia|Richiedente|NDG|Codice immobile|Stato Perizia|Tipo Perizia|Data Modifica|Azione",
         [[p.abi,f.task,80000+i,name,p.ndg,f.property,"Conclusa","Residenziale",p.created,btn("gep_files","Allegati")]])}`:
         `<section><aside>Gestione perizia　${80000+i}<br>1　Immobile<br>2　Dati anagrafici<br>3　Valori assicurabili<br>4　Valutazione e consistenza<br>5　Note<br>6　Allegati<br>${btn("gep","INDIETRO")}</aside>
         ${grid("Nome|Azione",["Scheda_immobile","Documentazione","Foto_complementari","Visura_catastale","Planimetria","Perizia"].map(s=>[s+"_"+f.property+".pdf",btn("pdf","CONSULTA")]))}</section>`}</div>`;
    }
    throw Error("Vista non gestita "+key);
  }
  function sheet(p) {
    const f=p.flow;
    const primary=f.people[0];
    const freelance=["socio","autonomo","agricolo","forfettario"].includes(primary.profile);
    const pension=primary.profile==="pensione";
    const months=freelance?12:13;
    const office={user:p.operatorId+" "+p.operatorName,branch:p.branch+" "+p.branchName,bank:"05387 BPER Banca"};
    const others=f.people.slice(1).filter(s=>s.role==="Richiedente");
    return {ndg:f.generated?primary.ndg:p.ndg,name:f.generated?primary.name:p.name,schedaId:"00"+p.number,operator:{code:p.operatorId+" - "+p.officeCode,name:p.operatorName},
      lastChange:{...office,when:p.created},lastValidation:office,
      fields:{professione_principale:primary.profession?.toUpperCase() || "IMPIEGATO IMPRESE PRIVATE",dal:"MARZO 2021",numero_mensilita:String(months),
        retribuzione_annua_netta:euro(months*(primary.income || 1880+13*f.serial)),
        tipo_contratto:freelance?"AUTONOMO":pension?"PENSIONE":"TEMPO INDETERMINATO",
        datore_di_lavoro_anagrafica:freelance?"":pension?"INPS":primary.profile==="pubblico"?"Comune di "+f.town:"Officine "+f.town+" Srl",rating_ufficiale:"N/D",score_cgs:"N/D",
        nr_altri_componenti_nucleo:String(f.generated?others.length+f.dependants:f.people.length-1),
        di_cui_percepiscono_reddito:f.generated?String(others.length):"0",
        importo_totale_annuo_nucleo:f.generated?euro(others.reduce((sum,r)=>sum+r.income*(
          ["socio","autonomo","agricolo","forfettario"].includes(r.profile)?12:13),0)):"0",note_scheda_privati:p.scenario+" – "+p.creditTotal+" EUR, "+f.term+" mesi.",
        ultima_validazione_scheda:p.created},
      details:{employerNdg:"0",employerFrom:"MARZO 2021",employerTo:"--------- ----",employerRegistered:false,
        incomeChanneled:"SI",creditCardBalance:"NO",housing:"LOCAZIONE",housingFrom:"2021",outgoings:[]}};
  }
  function connect(root,go,context) {
    let a=0,op="",fresh=true;
    root.addEventListener("change",ev=>{
      if (ev.target.id==="mut-ndg") {
        const {p}=context();
        root.querySelector("#mut-find").value=ev.target.checked?p.ndg:p.flow.property;
      }
    });
    root.addEventListener("input",ev=>{
      if (ev.target.matches(".mut-portal section input")) {
        for (const b of root.querySelectorAll("section button")) b.hidden=!b.textContent.toLowerCase().includes(ev.target.value.toLowerCase());
      }
    });
    root.addEventListener("click",ev=>{
      const t=ev.target.closest("button");
      if (!t) return;
      const {p,values}=context();
      if (t.hasAttribute("data-clear")) root.querySelectorAll("input").forEach(i=>{i.value="";i.checked=false;});
      if (t.hasAttribute("data-filter")) {
        const value=root.querySelector("#mut-price").value;
        root.querySelectorAll("[data-proposal]").forEach(b=>b.hidden=!b.dataset.proposal.includes(value));
      }
      if (t.dataset.price) {
        const k=Number(t.dataset.price);
        root.querySelector("#mut-price-title").textContent=t.textContent;
        root.querySelector(".mu-offer").innerHTML=["Dati contratto in essere","Dati contratto in proposta"].map((title,j)=>
          `<article>${title}<h3>${["SPESE ISTRUTTORIA E INCASSO","PERIODICITÀ",p.flow.rateType || "TASSO FISSO"][k]}</h3>
          ${[j?fee(p.flow)+",00 / 2,75":"1.800,00 / 3,00","MENSILE　"+p.flow.term+" mesi",percent(p.flow.rate)+" %"][k]}</article>`).join("");
      }
      if (t.hasAttribute("data-download")) {
        if (!root.querySelector(".mu-matrix")) {go("matrix");return;}
        const cell=s=>'"'+(/^[=+\-@]/.test(s)?"'":"")+s.replaceAll('"','""')+'"';
        const rows=Array.from(root.querySelectorAll(".mu-matrix [data-key]"),el=>[el.firstChild.textContent,el.lastChild.textContent].map(cell).join(","));
        const a=document.createElement("a");
        a.href=URL.createObjectURL(new Blob(["\ufeffCampo,Valore\n",rows.join("\n")],{type:"text/csv"}));
        a.download="matrice-"+p.number+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
      }
      if (t.dataset.calc) {
        const out=root.querySelector("output"), k=t.dataset.calc;
        let s=out.value.replaceAll(".","").replace(",",".");
        const b=Number(s);
        if (/^[0-9,]$/.test(k)) {
          if (fresh || s==="0") s="";
          if (k!=="," || !s.includes(".")) s+=k===","?(s?".":"0."):k;
          fresh=false;
        } else if (k==="⌫") s=s.slice(0,-1)||"0";
        else if (k==="C" || k==="CE") {s="0";fresh=true;if(k==="C") op="";}
        else if (["+","−","×","÷","="].includes(k)) {
          a=({"+":a+b,"−":a-b,"×":a*b,"÷":a/b})[op]??b;
          op=k==="="?"":k;s=String(a);fresh=true;
        } else {s=String(({"%":b/100,"±":-b,"√":Math.sqrt(b),"x²":b*b,"1/x":1/b})[k]);fresh=true;}
        out.value=Number.isFinite(Number(s))?s.replace(".",","):"Errore";
      }
    });
  }
  window.MutuiPages={initial,render,connect,sheet};
})();

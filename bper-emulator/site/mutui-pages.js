/* Synthetic facsimiles based on the visual references in recordings-index and processes/bper-p1. */
(() => {
  "use strict";
  const euro = n => n == null ? "" : n.toLocaleString("it-IT");
  const percent = v => v.slice(0,1)+","+v.slice(1);
  function initial(p) {
    const f=p.flow, i=f.serial;
    return {
      pr_08:"0",pr_06:String(99000000000+i), pr_10:`12/09/${1978+i%22}`,pr_12:"ITALIANA",pr_13:"ITALIA",
      co_01:"Carta di identità", co_02:p.created,co_03:"Residenza",co_04:"Via del Parco "+i,
      co_06:"", co_10:`cliente.${i}@example.invalid`,
      im_01:1,im_02:"Italia",im_04:f.town,im_05:"Via delle Vigne "+i,im_06:"Fabbricati",im_08:12+i,
      im_09:350+i,im_10:i%7+1,im_12:"Abitazione",im_13:"Residenziale",im_14:euro(f.value),im_15:75+i,
      da_04:p.creditTotal,da_05:f.term,da_06:f.sal?"Sì":"No",da_07:f.sal?6:"",da_10:p.branchName,da_11:p.branch,
      da_12:f.broker?"Rete Casa "+i:"",da_14:f.broker?89770000+i:"",da_15:f.broker?p.scenario:"",
      da_18:p.scenario,da_20:f.consap?"F.do prima casa 80% - 340176":f.surroga?"Surroghe - 340173":"Standard - 340170",da_23:f.proposal,da_24:p.created,ta_01:p.scenario,ta_02:"Fisso",
      ta_03:"T"+(201+i),ta_04:percent(f.rate),ta_07:750+10*i,ta_08:"2,75",ta_09:"Sì",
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
  }
  function render(ctx) {
    const {n,key,p,values:v,graph:g,btn,esc:e,statusNames,subject}=ctx;
    const f=p.flow, i=f.serial;
    const [macro,state]=statusNames[f.status].split(" · ");
    const name=e(p.name), town=e(f.town);
    const bar = title=>`<div class="mu-bar">▾　${e(title)}</div>`;
    const grid=(titles,rows)=>`<table><thead><tr>${titles.split("|").map(h=>`<th>${e(h)}</th>`).join("")}</tr></thead>
      <tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    // Ordinary mortgages also need a purchase price, an appraisal and a mortgage.
    // Specialized variants have their own editor so the same key never occurs twice.
    const sectionsFor=k=>g.nodes[k].sections.filter(s=>k!=="loan" ||
      !(f.sal && g.nodes.sal.sections.includes(s) || f.consap && g.nodes.fund.sections.includes(s)));
    const choices={
      pr_01:["Mutuatario","Fideiussore","Terzo datore","Coobbligato","Cointestatario"],
      pr_02:["Persona Fisica","Persona Giuridica"],pr_11:["M","F"],
      im_06:["Fabbricati","Terreni"],im_12:["A2","A3","A4","A7","C2","C6"],
      im_13:["Residenziale","Commerciale","Pertinenza"],
      da_06:["Sì","No"],da_20:["F.do prima casa 50% - 340174","F.do prima casa 80% - 340176",
        "Mutui frontalieri - 340175","Non fondiari - 340110","Standard - 340170","Surroga Mutui Consap - 340177","Surroghe - 340173"],
      da_21:["CRIF","Altro"],ta_02:["Fisso","Fisso+Opzione","Misto","Variabile","Variabile Bce","Variabile DF + Opzione","Variabile Protetto"],
      ta_01:["Acquisto (Uso non residenziale)","Acquisto (Uso residenziale)","Consap Under 36","Costruzione e Ristrutturazione",
        "Frontalieri","Green Sal","Liquidità","Mutui Green","Mutui Green Under 36","Mutuo Assicurato","Surroga",
        "Surroga Consap Under 36","Surroga Consap Under 36 Green","Surroga green"],
      rd_02:["Garante","Mutuatario","Mutuatario datore","Terzo datore"],
      rd_03:["Celibe/Nubile","Coniugato in comunione di beni","Coniugato in separazione dei beni","Separato/Divorziato","Vedovo"],
      ca_01:["Sì","No"],ca_02:["50%","80%"],ta_09:["Sì","No"]
    };
    const field=([id,label],edit=true)=>{
      if (id.startsWith("sa_") && !f.sal && !["sa_01","sa_02","sa_03","sa_06","sa_08"].includes(id)) return "";
      if (id==="sa_03" && (f.surroga || ["Ristrutturazione","Liquidità ipotecaria"].includes(p.scenario))) return "";
      if (id.startsWith("ca_") && !f.consap && ["ca_02","ca_03","ca_04","ca_05"].includes(id)) return "";
      const value=e(v[id]);
      const options=choices[id];
      let input=`<input data-bind="${id}" value="${value}" ${["ca_10","ca_05","sa_05","sa_10","sa_11"].includes(id)?"readonly":""}>`;
      if (options) input=`<select data-bind="${id}">${[...new Set(["",v[id],...options])].filter(x=>x!=null)
        .map(x=>`<option ${v[id]===x?"selected":""}>${e(x)}</option>`).join("")}</select>`;
      if (/^no_0[1236]$/.test(id) || id==="im_16") input=`<textarea data-bind="${id}" rows="5">${value}</textarea>`;
      return `<label data-key="${id}"><span>${e(label)}</span>${edit?input:`<b title="${value}">${value}</b>`}</label>`;
    };
    const form=(section,edit=true)=>g.fields[section].map(pair=>field(pair,edit)).join("");
    const popup=(title,body,save,cancel,cls="")=>`<section class="mu-pop ${cls}" role="dialog" aria-label="${e(title)}">
      <div class="mu-window">▣　${e(title)} - Lavoro - Microsoft Edge <span>─　　 □　　 <button data-go="${cancel}" data-cancel aria-label="Chiudi">×</button></span></div>
      <div class="mu-address">◀　↻　　 ▣　https://qtask.example.invalid/Popup/${key}</div>
      <strong class="mu-title">${e(title.toUpperCase())}</strong>
      <div class="mu-scroll">${body}</div>
      <footer>${btn(save,"Salva")} <button data-go="${cancel}" data-cancel>Annulla</button></footer></section>`;
    const input=(s,content="",code="")=>`<label>${e(s)} <input value="${e(content)}" ${code?'data-person-search="'+code+'"':""}></label>`;
    const filter=(label,id,items,current)=>`<label>${label} <select id="${id}"><option></option>${items.map(x=>`<option ${x===current?"selected":""}>${x}</option>`).join("")}</select></label>`;
    const item=(target,text,type,index)=>`<button data-record="${type}" data-index="${index}" data-go="${target}">${e(text)}</button>`;
    const tools=`<div class="mu-tools">▣　${btn("qsearch","Incarichi")}　　　Documenti ⌄　　　 Ufficio ⌄　　　 Cambio gruppo ⌄　　　Sicurezza ⌄<span>♟　${e(p.operatorName)}</span></div>`;
    if (key==="qsearch") {
      const personKeys=["pr_01","pr_02","pr_04","pr_03","company","pr_08","pr_06","co_10","co_08","co_09","pr_05","bank"];
      const blocks=[["Persone","Ruolo|Tipologia|Cognome|Nome|Ragione sociale|Codice fiscale|Partita IVA|Email|Telefono|Cellulare|Chiave cliente|Chiave banca"],
        ["Dati aggiuntivi","Tipo"],["Attività pianificate","Tipo|Ufficio|Responsabile|Stato|Create da|a|Sollecito|Urgente"],
        ["Operatore","Ruolo operatore|Operatore|Data assegnamento|Non assegnati|Operatore inserimento"]];
      const fold=label=>`<button class="mu-bar" data-fold aria-expanded="true">▾　${label}</button>`;
      return tools+fold("Parametri ricerca")+`<div class="mu-search"><label>ID incarico <textarea id="mut-query">${f.task}</textarea></label>
        <label>Chiave cliente <textarea id="mut-client"></textarea></label><label>Includi archiviati <input id="mut-arch" type="checkbox" ${f.status==="archive"?"checked":""}></label>${input("Area","Mutui BPER")}
        ${filter("Macrostato","qt-macro",["Preistruttoria","Istruttoria","Archiviata"],macro)}
        ${filter("Stato","qt-status",["Checklist","Compilazione PEF","Attesa delibera","Abbandonata"],state)}
        ${input("Attività")}${input("Attributo")}<label>Urgente <input type="checkbox"></label><label>Attesa <input type="checkbox"></label></div>`+
        blocks.map(([title,list],index)=>fold(title)+`<div class="mu-search">${list.split("|").map((s,j)=>input(s,"",index===0?personKeys[j]:"")).join("")}</div>`).join("")+
        `<footer>${btn("qlist","⌕ Cerca")} <button data-clear>Pulisci</button></footer>`;
    }
    const contactsFor=j=> {
      const row=f.contacts[j];
      return row?[[row.co_07,row.co_08,row.co_09,"",row.co_10,row.co_11,"",row.co_12].map(e)]:[];
    };
    if (key==="qlist") return tools+bar("Parametri ricerca")+`<div class="mu-tools">${btn("qsearch","‹ Modifica parametri")}　　 Pagina 1　　 Risultati: ${f.miss?0:1}</div>`+
      grid("Incarico|ID|U|A|Area|Macrostato|Stato|Attributo|Creazione|Modifica|Transizione|Pre-delibera - Checklist",
        f.miss?[]:[[btn("qcase","BP-"+f.task)+"<br>"+p.number,f.task,"","","Mutui BPER",macro,state,f.consap?"CONSAP":"",p.created,p.assigned,"",e(p.operatorName)]])+
      (f.miss?"Nessun risultato · No data to display":"");
    if (key==="person" || key==="property") {
      const person=key==="person";
      const fields=g.fields[n.sections[0]];
      const group=ids=>ids.map(id=>id?field(fields[id-1]):"<i></i>").join("");
      const body=person ? bar("Dati rapporto")+`<div class="mu-form">${group([1])}</div>`+bar("Dati anagrafici")+
        `<div class="mu-form">${group([2,0,0,4,0,3,5,6,7,0,8,9,10,11,12,13,14,15,17,0,16])}</div>` :
        `<div class="mu-form"><div>${group([1,6,8,9,10,7,11,12,13,14,15])}</div>
          <div>${group([2,3,4])}<label><span>CAP</span><input data-bind="im_cap" value="${e(v.im_cap)}"></label>${group([5,16])}</div></div>`;
      return popup(n.title,body,person?"contacts":"qcase",person?"people":"viewer",person?"mu-person":"mu-property");
    }
    const heading=window.QTask.heading(ctx);
    if (key==="qcase") return heading+bar("Immobili")+item("property","⊕ Aggiungi","asset",f.properties.length)+
      grid("Prog.|Indirizzo|Comune|Cod. catast.|Tipo catasto|Foglio|Particella|Subalterno|Sezione cens.|Graffature|Tipo immobile|Destinazione d’uso|Valore stimato",
        f.properties.map((r,j)=>[item("property",r.im_01,"asset",j),r.im_05,r.im_04,"",r.im_06,r.im_08,r.im_09,r.im_10,r.im_07,r.im_11,r.im_12,r.im_13,r.im_14].map((s,k)=>k?e(s):s)));
    if (key==="people") return heading+item("person","⊕ Aggiungi","person",f.people.length)+item("contacts","Associa","person",subject)+
      f.people.map((s,j)=>bar((j+1)+"　"+s.role)+`<div class="mu-meta">Chiave cliente:　${item("person",s.ndg,"person",j)}　　　　　　 Nominativo:　${e(s.name)}　　　
        ${item("contacts","Modifica contatti","person",j)}　　 ${btn("iva","Verifica partita IVA")}</div>`+
        bar("Documenti data entry")+grid("Documento|Data inserimento",f.contacts[j]?[[e(f.contacts[j].co_01),e(f.contacts[j].co_02)]]:[])+
        bar("Indirizzi")+grid("Tipo|Indirizzo|Data inizio|Data fine",f.contacts[j]?[[e(f.contacts[j].co_03),e(f.contacts[j].co_04),e(f.contacts[j].co_05),e(f.contacts[j].co_06)]]:[])+
        bar("Contatti")+grid("Referente|Telefono|Cellulare|Fax|Email|Email alternativa|PEC|Descrizione",contactsFor(j))).join("");
    if (key==="contacts") return heading+bar("Documenti, indirizzi e contatti · "+v.pr_05)+
      `<div class="mu-form">${form(n.sections[0])}</div><footer>${btn("people","Salva")}${btn("person","Modifica persona")}</footer>`;
    if (key==="data" || key==="calc" || key==="othercalc") {
      const options=["loan","fund","sal","transfer","insurance","notes"].filter(k=>
        !["sal","transfer","fund"].includes(k) || ({sal:f.sal,transfer:f.surroga,fund:f.consap})[k]);
      const back=key==="othercalc"?`<div class="mu-idle"></div>`:heading+
        `<div class="mu-tools">${btn("editall","Modifica")}　　 ${options.map(k=>btn(k,"✎ "+g.nodes[k].title)).join("　  ")}　　 ${btn("calc","Calcolatrice")}</div>
        <div class="mu-dataview">${options.flatMap(sectionsFor).map(s=>form(s,false)).join("")}${field(["ltv","LTV"],false)}${field(["ltc","LTC"],false)}</div>`;
      return back+(key==="data"?"":`<div class="mu-calc"><div>▣　Calcolatrice　　${btn(key==="calc"?"data":"othercalc","×")}</div>
        <h2>☰　Standard　　　　◷</h2><output>${key==="calc"?p.creditTotal:String(125+i)}</output>
        <div>MC　　 MR　　 M+　　 M−　　 MS　　 M⌄</div><section>${"% CE C ⌫ 1/x x² √ ÷ 7 8 9 × 4 5 6 − 1 2 3 + ± 0 , =".split(" ").map(k=>`<button data-calc="${k}">${k}</button>`).join("")}</section></div>`);
    }
    if (["loan","sal","fund","transfer","insurance","notes","editall"].includes(key)) {
      const sections=key==="editall"?n.sections.filter(s=>f.surroga || !g.nodes.transfer.sections.includes(s)):sectionsFor(key);
      return (key==="notes"?"":heading)+popup("Dati aggiuntivi",
        `<div class="mu-edit">${sections.map(s=>form(s)).join("")}</div>`,"data",key==="editall"?"data":"qcase",key==="notes"?"mu-full":"mu-wide");
    }
    if (key==="matrix" || key==="reports") {
      const report=[f.task,p.number,p.branch,p.ndg,v.da_12,p.created,v.da_14,v.no_07,v.da_13,v.da_20,v.da_23,
        v.da_18,v.da_05,v.ta_04,v.da_07 || 0,v.da_04,v.ta_08,v.ta_07,f.people[0].name,f.people[0].role,v.rd_03,v.rd_07,
        f.properties[0].im_05,v.no_13,[f.properties[0].im_08,f.properties[0].im_09,f.properties[0].im_10].join(" / "),v.sa_04,v.sa_03,f.properties[0].im_14,""];
      const fields=g.fields[n.sections[0]], start=[0,11,18,22,29];
      return heading+`<div class="mu-tools">IdIncarico　<input id="mut-report" value="${f.task}"><span>${btn("matrix","View Report")}</span></div>
        <div class="mu-tools">◀　　 <input size="1" value="1">　of 2　　▶　　 ⟳　　　　100%　　⌕ Find | Next　　 ${key==="matrix"?'<button data-excel title="Esporta in Excel">Excel</button><button data-download>CSV</button>':""}</div>`+
        (key==="reports"?"":`<div class="mu-matrix">${["DATI PRATICA","DETTAGLIO OPERAZIONE","1° RICHIEDENTE","IMMOBILE OGGETTO DI PERIZIA"].map((title,j)=>
          `<strong>${title}</strong>${fields.slice(start[j],start[j+1]).map(([id,label],k)=>`<div data-key="${id}">${e(label)}<span>${e(report[start[j]+k])}</span></div>`).join("")}`).join("")}
          ${f.people.slice(1).map(s=>`<strong>${e(s.role)}　${e(s.name)}　${e(s.ndg)}</strong>`).join("")}
          ${f.properties.slice(1).map(r=>`<strong>${e(r.im_01)}　${e(r.im_05)}　${e(r.im_14)}</strong>`).join("")}</div>`);
    }
    if (n.app==="Q-Task") return heading+window.QTask.panel(ctx,grid);
    if (["assign","monitor","abandon","suspend","save"].includes(key)) {
      const content=key==="assign"?'<select id="mut-assignee"><option>901500</option><option>901501</option><option>901502</option></select>':
        key==="monitor"?`${p.state}　 ${p.phase}　 ${p.assignee}　 ${p.assigned}`:
        key==="save"?"PROCEDENDO, verranno registrate le modifiche apportate. Confermare?":'<label>Motivazione <input id="mut-reason" required></label>';
      return `<div class="mu-veil"><section><div>${e(n.title)}</div><p>${p.number}　${name}　　 ${content}</p>
        ${g.edges.filter(s=>s.src===key).map(s=>btn(s.dst,s.action)).join("")}</section></div>`;
    }
    return support(ctx,grid,bar,form);
  }

  function support({key,p,n,values:v,btn,esc:e,graph:g},grid,bar,form) {
    const f=p.flow, i=f.serial, amount=p.creditTotal, name=e(p.name), town=e(f.town);
    const external=n.role==="esterno";
    if (key==="portal") return `<nav><b>BSpace</b> Clienti e Mercato　　 Servizi per il personale　　　 Brand e Comunicazione　　　 Progetti e iniziative　　　 Altre voci　　 ●　　♙　　Aₐ</nav>
      <aside>〈<br><br> Assistenza <br><br> Mail</aside><article>Azienda　　　 BPER　　　　　　　　Filiale　　 ${p.branch} - ${p.branchName}</article>
      <article>♙<h2>Contatti</h2>✉　${e(p.operatorName)}@example.invalid</article>
      <section><input placeholder="Cerca procedure..."><h3>Le mie procedure</h3><div>${[["home","PEF 3.0 - PRATICA ELETTRONICA DI FIDO"],["offers","PRICELAB - DESKWORKFLOW"],
        ["gep","GEP - GESTIONE PERIZIE"],["estate","SCHEDA IMMOBILI"],["private_search","SCHEDA PRIVATI"],["qcase","Q-TASK"],["outlook","POSTA ELETTRONICA"]]
        .map(([k,t])=>btn(k,"♥　 "+t)).join("")}</div></section>`;
    if (key==="offers" || key==="price") {
      const offer=key==="offers";
      return `<div class="mu-desk"><h2>DeskWorkflow <span>PriceLab</span></h2>
        <div>Operatore　${e(p.operatorName)}　 ${p.branch} - BPER　　　　${p.created}</div><h3>${offer?"Ricerca Proposte":"Raccoglitore "+f.proposal+" - Proposta "+(f.viewProposal || f.proposal)+" - Rev. 1.0　　　1 Proposta　 2 Cliente　 3 Rapporto　 4 Note"}</h3>
        <main><aside>${offer?"Ricerca":"Sintesi proposta"}<section>${offer?
          ["Stato","Modello condizioni","Ente","Prodotto","Gruppo","Inserita da","In carico a","Deliberante"].map(x=>`<details><summary>■　${x}</summary><input aria-label="${x}"></details>`).join("") :
          `Proposta　${f.viewProposal || f.proposal}<br>Modello　MUTUI CASA<br>Banca　BPER<br>Data　${p.created}<hr>Cliente<br>${name}<br>NDG ${p.ndg}<hr>Per delibera<br>${p.branchName}`}</section>
          ${offer?`Chiavi di ricerca <input id="mut-price" value="${e(f.priceQuery??f.proposal)}"><button data-filter>Salva - Cerca</button><button data-unfilter>Reset</button>`:
          `Gruppi condizioni proposta<br>${["ISTRUTTORIA E INCASSO","RATA","TASSO FISSO"].map((x,j)=>`<button data-price="${j}" aria-pressed="${j===0}">■　${x}</button>`).join("")}`}</aside>
        <article>${offer?`<h4>Risultati</h4> Proposte in elenco　　Ordinamento　　　　　　Numero proposta ↓
        ${Array.from({length:6},(_,j)=>`<button ${f.priceQuery && !String(+f.proposal-j).includes(f.priceQuery)?"hidden":""} data-proposal="${+f.proposal-j}" data-go="price"><div>Proposta ${+f.proposal-j} - Rev. 1.0<br>DESCRIZIONE　${e(p.scenario)}<br>MODELLO　MUTUI CASA<br>Data immissione　${p.created}<br>Stato　${j?"DELIBERATA":"IN VALUTAZIONE"}</div><div>NDG ${p.ndg}<br>${name}<br>Codice cliente　${p.ndg}<br>GRUPPO CONDIZIONI<br>ISTRUTTORIA E INCASSO</div><div>Inserita da ${e(p.operatorName)}<br>Unità　${p.branchName}<br>In carico a BPI MUTUI<br>Tipo proposta　Mutuo<br>Importo　${amount},00</div></button>`).join("")}`:
        `<h4 id="mut-price-title">ISTRUTTORIA E INCASSO</h4><div class="mu-offer">${["Dati contratto in essere","Dati contratto in proposta"].map((s,j)=>
          `<article>${s}<br>Data decorrenza　${p.created}<br><h3>SPESE ISTRUTTORIA　MASSIMO</h3>IMPORTO　　 <b>${j?750+10*i:"1.800"},00</b><h3>SPESE INCASSO RATA</h3><b>${j?"2,75":"3,00"}</b></article>`).join("")}</div>`}</article></main>
        <footer>${offer?"":btn("print","Stampa")}　　 ${btn(offer?"portal":"offers","Chiudi")}</footer></div>`;
    }
    // In-browser facsimiles. Page count reflects the synthetic content.
    function reader(title,back,pages) {
      const book=key==="handbook";
      return `<div class="mu-reader"><nav>
        <button data-reader="menu" aria-label="Menu" aria-expanded="${book}">☰</button>
        <strong>${title}.pdf</strong>
        <button data-reader="prev" title="Pagina precedente" disabled>‹</button>
        <input aria-label="Numero di pagina" size="2" value="1"> / ${pages.length}
        <button data-reader="next" title="Pagina successiva" ${pages.length<2?"disabled":""}>›</button>
        <button data-reader="minus" title="Riduci">−</button><output>100%</output>
        <button data-reader="plus" title="Ingrandisci">+</button>
        <button data-reader="print" title="Stampa">▣ Stampa</button>${btn(back,"Chiudi")}</nav>
        <main><aside ${book?"":"hidden"}>${book?"<b>Tutti gli strumenti</b><p>Esporta un PDF</p><p>Crea un PDF</p><p>Modifica un PDF</p><p>Organizza pagine</p>":""}
        ${pages.map((_,j)=>`<button data-reader="${j+1}">Pagina ${j+1}</button>`).join("")}</aside>
        <section>${pages.map((html,j)=>`<article ${j?"hidden":""}>${html}</article>`).join("")}</section></main></div>`;
    }
    if (key==="print") {
      const id=f.viewProposal || f.proposal;
      const block=(title,rows)=>`<h3>${title}</h3>`+grid("Voce|Dato|Riferimento",rows);
      return reader("PROPOSTA_"+id,"price",[
        `<h1>MUTUI E FINANZIAMENTI</h1>`+block("DATI PROPOSTA",[
          ["Gruppo","MUTUI E FINANZIAMENTI","Codice Proposta "+id],
          ["Data immissione",p.created,"Filiale "+p.branch],["Stato",String(id)===String(f.proposal)?"IN VALUTAZIONE":"DELIBERATA","Rev. 1.0"]])+
        block("DATI CLIENTE",[["NDG",p.ndg,"Intestazione "+name],["Residenza",town,"Segmento PRIVATI"],["Tipologia",e(p.scenario),"BPER Banca"]])+
        block("DATI RAPPORTO RADICATO",[["Banca",p.abi,"Filiale "+p.branch],["Numero rapporto",f.fics,p.number]])+
        block("GERARCHIA ENTE",[["Filiale",p.branch,p.branchName]])+block("FORMA TECNICA",[["Mutuo",e(p.scenario),"EUR"]]),
        `<h1>CONDIZIONI PROPOSTE</h1><p>Proposta ${id}　　　 NDG ${p.ndg}</p>`+
        block("MUTUO",[["Importo",amount,"€"],["Durata",f.term,"mesi"],["Tasso fisso",percent(f.rate),"%"]])+
        block("ISTRUTTORIA E INCASSO",[["Istruttoria",750+10*i,"€"],["Incasso","2,75","€"]])]);
    }
    if (["pdf","manual"].includes(key)) {
      const title=external?"Manutenzione ordinaria degli impianti":e(f.attachment || "Relazione di stima immobiliare");
      const back=external?"otherfiles":f.attachment?"gep_files":f.fromExplorer?"explorer":"viewer";
      return reader(title,back,[`<h2>${external?"Servizi generali":"BPER Banca"}</h2><hr><h1>${title}</h1>
          <p>Riferimento　${external?"SG-"+i:(f.viewProposal || f.proposal)}　　　　　　　　　　　　　　　　　　　${p.created}</p>
          <h3>${external?"Scheda di intervento":"Dati identificativi"}</h3><p>${external?"Sede di "+town+" · edificio "+i:name+"　　NDG "+p.ndg+"　　"+e(p.scenario)}</p>
          <h3>${external?"Scadenze programmate":"Dati di dettaglio"}</h3>
          ${grid("Voce|Descrizione|Riferimento",external?["Filtri","Quadri","Ascensori","Rilevatori","Uscite"].map((k,j)=>[k,"Controllo periodico","A-"+(i+j)]):
            [["Comune",town,"Via delle Vigne "+i],["Catasto fabbricati",12+i,"Foglio"],["Particella",350+i,"Sub. "+(i%7+1)],["Superficie",75+i,"mq"],["Valore attuale",euro(f.value),"€"],["Valore a lavori ultimati",f.works?euro(f.value+f.works):"—","€"]])}
          <p>Il presente prospetto riepiloga gli elementi disponibili alla data indicata, secondo la documentazione acquisita. Eventuali rettifiche sono riportate nella scheda allegata.</p>
          <hr><p>${town}, ${p.created}　　　　　　　　　　　　　　　　　　Firma del responsabile</p>`]);
    }
    if (key==="outlook") return `<div class="mu-mail">
      <nav><button data-launcher aria-expanded="false" aria-label="App Microsoft 365">⠿</button>　BPER:　　 Outlook　　 <input placeholder="Cerca"></nav>
      <section hidden>${btn("files","OneDrive")}${btn("sheet","Excel")}${btn("portal","BSpace")}</section>
      <aside><b>Preferiti</b><p>Posta in arrivo</p>Bozze<p>Posta inviata</p>Posta eliminata<p>Archivio</p></aside>
      <main>In evidenza　　 Altra${["Pratiche da lavorare","Nuovo incarico","Checklist"].map(x=>`<button data-email>${x}<br>Mutui BPER · ${p.created}</button>`).join("")}</main>
      <article><h2>Pratiche da lavorare</h2><p>Ufficio mutui</p><p>Pratica ${p.number}　　　 ${e(p.scenario)}</p>${btn("qcase","Apri incarico "+f.task)}</article></div>`;
    if (key==="explorer" || key==="sticky") return `<div class="mu-explorer">
      <header>▱　 ${p.number}-stampa_checkList</header>
      <nav>File　　　 Home　　　 Condividi　　　 Visualizza</nav><p>　←　　 ↑　　 Desktop　 ›　 ${p.number}-stampa_checkList</p>
      <aside>Accesso rapido<p>Desktop</p>Download<p>Documenti</p>Immagini<p>Questo PC</p>${btn("sticky","Note")}</aside>
      <section>${grid("Nome|Data modifica|Tipo|Dimensione",["Visura","Perizia","Documento identità","Atto","Dichiarazione","Preventivo","Planimetria"].map((x,j)=>[btn("pdf",p.number+"_"+x+".pdf"),p.created,"Documento PDF",100+j*43+" KB"]))}</section></div>
      ${key==="sticky"?`<div class="mu-sticky">Note ${btn("explorer","×")}<textarea id="qt-stick" aria-label="Appunti">${e(f.memo)}</textarea></div>`:""}`;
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
      const pages=book?[`<div class="mu-cover">Manuale di processo<h1>BPER:</h1><h2>Banca</h2></div>
        ${grid("Redatto da|Ufficio mutui",[["Revisione","Preistruttoria"],["Prima emissione","10/07/2023"],["Ultimo aggiornamento",p.created]])}`]:[];
      pages.push(`<div class="mu-conditions"><b>BPER Banca</b>　　　　　　　　　 Ufficio Mutui　　　　　　　　　　　${p.created}<hr>
        <h2>${head}</h2><p>${book?"Schema di consultazione per il controllo della richiesta e degli allegati ricevuti.":"Riepilogo delle condizioni di riferimento per i finanziamenti in euro. Confrontare la proposta e la data di applicazione."}</p>
        <h3>${book?"Verifica del fascicolo":"Offerta a tasso fisso"}</h3>
        ${book?grid("Ambito|Riscontro|In caso di difformità",menu.map((t,j)=>[t,["Numero pratica, filiale e soggetti","Tipo, evidenze, mandato","Intestazione, data e validità","Mutuo originario e quietanza","Linea e documenti del Fondo"][j],["Controllare la ricerca","Confrontare la testata","Verificare il gruppo alternativo","Riscontrare le annotazioni","Verificare le garanzie"][j]])):
          grid("Destinazione|Durata mesi|Tasso|Istruttoria|Incasso rata",menu.map((t,j)=>[t,f.term,percent(String(+f.rate+j*4))+" %",750+10*i+j*20+",00","2,75"]))}
        <h3>${book?"Verifica della documentazione":"Condizioni di applicazione"}</h3>
        <p>${book?"Per ogni soggetto confrontare i dati anagrafici con i documenti del fascicolo. Verificare la corrispondenza tra richiesta, contratto e perizia.":"Consultare la versione in vigore alla data della proposta. Le spese sono indicate in euro. Controllare separatamente premi e costi delle coperture assicurative."}</p>
        <hr>Versione ${i%4+1}.${i%7}　　　　Documento a uso interno　　　　　　　　　${pages.length+1}</div>`);
      return reader((book?"Manuale operativo":"Listino Mutui")+"_"+p.created.slice(-4),"files",pages);
    }
    if (n.app==="Excel") {
      const rows=Array.from({length:35},(_,j)=>external?[j+1,"Reparto "+(3+j%5),["Mattina","Pomeriggio","Riposo"][j%3],(i+j)%28+1+"/09","Sede "+i,"","",""]:
        [j+1,j?p.ndg.slice(0,6)+String(10+j):p.ndg,e(p.scenario),f.broker?"Mediatori":"Filiale",200+i+j,(j%3+1)+",00 %",amount,town,""]);
      if (key==="checklist") {
        rows.splice(0,rows.length,...["Documenti di identità","Domanda di mutuo","Redditi","Stato di famiglia",
          "Visura catastale","Preventivo notarile","ISEE","Domanda Fondo prima casa","Atto di surroga","Atto di accollo","SAL"].map((text,j)=>
          [j+1,text,`<input type="checkbox" aria-label="${text}" data-list="${j}" ${f.list?.[j]?"checked":""}>`,"","","","","",""]));
      }
      rows.unshift(key==="checklist"?["","CHECK LIST Documenti Obbligatori","Verificato","","","","","",""]:external?["","Ufficio","Turno","Data","Presidio","","",""]:["","NDG","Tipologia prodotto","Canale","Cod. provvigione","Spese %","Importo","Comune","Provincia"]);
      return `<div class="mu-sheet"><nav>▩　Salvataggio automatico 　 ●　  💾　　↶　　↷　　　 ${e(n.title)}.xlsx - Excel</nav><div>File　　 <b>Home</b>　　 Inserisci　　 Layout di pagina　　 Formule　　 Dati　　 Revisione　　 Visualizza　　 Automazione　　 Guida</div>
        <section>📋 Incolla　✂　　　 Calibri　　　11　　　 <b>G</b>　<i>C</i>　<u>S</u>　　　 ▤　　　Testo a capo　　　　 Generale　　 %　　 €　　　　 Formattazione condizionale　　　Stili cella　　 Σ　　Ordina e filtra</section>
        <div> B${i+1}　　　　 ×　 ✓　 ƒx　 │ ${external?"Turni del personale":e(p.scenario)}</div>
        ${grid("|A|B|C|D|E|F|G|H",rows)}<footer> ◂　▸　　　 ${e(n.title)}　　　 ${external?"":btn(key==="checklist"?"sheet":"checklist",key==="checklist"?"NOTE QTASK":"Checklist")}　　　 +　　　　　　　　　　 ${btn(external?"otherfiles":"files","Chiudi")}</footer></div>`;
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
      const lines={
        f11:menu.map((s,j)=>s.padEnd(38)+["17 Ins./Var. Dati Perizia","18 Gestione condizioni","19 Variazione finanziamento","20 Variazione stipula","21 Estinzione","22 Recupero conteggi","23 Gestione scadenze","24 Gestione tassi","25 Estinzione anticipata","26 Gestione accredito","27 Gestione commissioni","28 Gestione costi","29 Gestione ipoteche","30 Gestione Prestipula","31 Gestione erogazione","32 Conto di addebito"][j]),
        f12:["N. Finanziamento "+f.fics+"                DIV. EUR","Finanziamento ORIGINARIO             Tipo FILIALE","Codice Mutuo   "+p.number+"           IMPORTO EURO "+amount+",00",
          "N.D.G.   "+p.ndg+"    "+p.name,"Prodotto    MUTUO FONDIARIO ABITAZIONE","Perizia     "+f.property+"             Filiale "+p.branch,
          "Durata mesi "+f.term+"        Tipo rata COSTANTE    PERIODICITA MENSILE","Tasso annuo "+percent(f.rate)+"         Tipo tasso FISSO","Operatore "+p.operatorId,"Convenzione       1108    AZIENDA     Cod. CASH TASSO FISSO"],
        f14:["01 Inserimento Prestipula","02 Variazione Prestipula","03 Annullamento Prestipula","04 Lettura Prestipula",...Array(9).fill(""),"Nr. Finanziamento "+f.fics+"                   Tipo inserimento  01"],
        f15:["N. Fin. "+f.fics+"   "+p.name,"Durata "+f.term+"    Tipo rata COSTANTE   Importo "+amount+",00","Perizia  "+f.property+" DEL "+p.created+"    Imp. "+euro(f.value)+",00",
          "Rimborso   MENSILE      Rate "+f.term,"Prima rata         Scadenza "+p.fidi[0].due,"Banca "+p.abi+"    Filiale "+p.branch,"Tipo tasso FISSO      Periodo MESI","Tassi   Primo       %  "+percent(f.rate),"        Regime      %  "+percent(f.rate),"        Ammortamento%  "+percent(f.rate)],
        f16:["TEG     "+percent(f.rate)+"        TAEG   "+percent(String(Number(f.rate)+28)),"Soglia di periodo       01","Condizioni TASSO FISSO","Oneri connessi all'operazione","Imposta sostitutiva     0,25 %","Spese istruttoria       "+(750+10*i)+",00       Incasso rata   2,75","Commissioni   0,00      Altre spese 0,00","Oneri accessori     NESSUNO"],
        f17:["Cod.  Descrizione                                         Importo"," PG   POLIZZA INCENDIO SCOPPIO                            "+(190+i)+",00"," PP   POLIZZA INFORTUNI                                       0,00"," PB   POLIZZA CPI                                              0,00"," ME   MEDIATORI CREDITIZI                               "+(f.broker?"1.500,00":"    0,00")," CE   COMMISSIONI DI GARANZIA                                 0,00"],
        f19:["Importo applicazione imposta    "+amount+",00","Cod.     Descrizione              Quota        Aliquota        Imposta","       CLIENTE AGEVOLATO          100,00          0,250     "+(Number(amount.replaceAll(".",""))*.0025).toFixed(2).replace(".",","),"","","Imposta totale a carico   Banca   0,00"]
      };
      lines.f13=lines.f11;
      lines.f18=[...lines.f16,"Netto erogato        Da verificare","Data valuta         "+p.created];
      const menuPage=["f11","f13","f14"].includes(key);
      const pick=`<input aria-label="Funzione" size="2" maxlength="2" value="${key==="f13"?"30":""}">`;
      const line=text=>e(text).replace(/(\d[\d.,/]*|EUR|MENSILE|COSTANTE|FISSO)/g,"<b>$1</b>");
      return `<div class="mu-host"><nav>▣　Sessione A - [24 x 80]　　　　　　　　　　　─　　 □　　 ×<br>File　 Modifica　 Visualizza　 Comunicazioni　 Azioni　 Finestra　 ?<br>▣　▤　 ◨　▧　 ↻　▣　⏎　⌕　▲　◆　▼</nav>
        <div class="mu-term"><strong>*** BPER BANCA S.P.A. ***　　　　　　　　　***INQUIRY***</strong>
        <div>F.I.C.S.　　 ${key==="f14"?"Gestione Prestipula del Finanziamento":key==="f19"?"Gestione Imposta Sostitutiva":"Gestione Concessione Finanziamento"}　　 <b>${p.created}</b></div>
        <div>　　　　　${menuPage?"Scegliere la Funzione Desiderata "+pick:e(n.title).toUpperCase()}</div>
        <pre>${lines[key].map(line).join("\n")}</pre>
        ${key==="f11"||key==="f13"?`<div>Numero Finanziamento <b>${f.fics}</b>　　　　 Gruppo <b>PREFIMP</b></div>`:""}
        <footer>${g.edges.filter(s=>s.src===key).map(s=>btn(s.dst,s.action)).join("　")}</footer>
        <div class="mu-status">Op　 ${p.operatorId}　 Dip ${p.branch}　　PL §V21 §V2P　　 ${p.created}</div></div>
        <div>　●　　 24/80　　A　　 Sistema connesso　　　　　　　　　　　　　　INS</div></div>`;
    }
    if (key==="private_search") return `<div class="mu-house"><aside><h2>BPER:</h2>Scheda privati<hr>Consulta documentazione<br>Scheda privati</aside>
      <section><article><h1>BPER:</h1><h2>Scheda privati</h2>
      <label>Cerca per NDG, Ragione sociale <input id="mut-private" value="${p.ndg}"></label>
      ${btn("private","⌕")}</article></section></div>`;
    if (key==="private") return '<iframe id="mut-sheet" title="Scheda Privati"></iframe>';
    if (n.app==="Scheda Immobile") {
      const rail=`<aside><h2>BPER</h2>　${p.operatorId} <br>　${e(p.operatorName)}<hr>
        ⓘ　Consulta documentazione<br>⚙　Gestione amministrazione<br>${btn("estate","▤　Scheda immobile")}
        ${key==="estate_detail"?["Situazione immobile","Valutazione immobile","Certificazione energetica","Dati finanziamenti edilizi","Rischio fisico","Garanzie in essere"].map((name,j)=>
          `<button data-estate="${["estate-top","valuation","energy","finance","risk","guarantees"][j]}">${name}</button>`).join(""):""}
        <hr>${btn("portal","↩　Torna a BSpace")}</aside>`;
      return `<div class="mu-house">${rail}<section>${key==="estate"?`<article>
        <h1>⌂ BPER</h1><h2>Scheda immobili</h2><p>⌕ Stai cercando in　　 BPER BANCA　　⌄</p>
        <label>Cerca per codice immobile o NDG<input value="${f.property}" id="mut-find"></label>${btn("estate_detail","⌕")}
        <p>CODICE IMMOBILE　<input type="checkbox" id="mut-ndg" aria-label="Cerca per NDG">　NDG / RAGIONE SOCIALE</p>
        <details><summary>Opzioni ricerca per immobili catastali</summary>
          <label>Foglio <input id="estate-foglio"></label><label>Particella <input id="estate-particella"></label>
          <label>Subalterno <input id="estate-sub"></label></details></article>`:
        `<h2 id="estate-top">Scheda immobile　 ${f.property}</h2><p>${town}　 ·　 Via delle Vigne ${i}　　　Catasto fabbricati　　　Foglio　${i+12}　 Particella　${350+i}　 Sub.　${i%7+1}</p>
         ${grid("NDG|Anagrafica|Tipo|Quota (%)|ATV",[[p.ndg,name,"PERSONA FISICA","100","ADERENTE"]])}
         <h3 id="valuation">VALUTAZIONE IMMOBILE</h3>
         <p>Valore attuale　　 ${euro(f.value)} €　　　 Valore finale　　 ${euro(f.value+(f.works || 0))} €　　 ${btn("gep","Richiesta Perizia")}</p>
         <h3 id="energy">CERTIFICAZIONE ENERGETICA</h3>${grid("Edificio|Punteggio|Data rilascio certificato",[["Intero edificio","—","—"],["Singola unità","—","—"]])}
         <h3 id="finance">DATI AGGIUNTIVI PER FINANZIAMENTI EDILIZI</h3><p>Valore area　 ${euro(f.value)}　　Costo di costruzione　 ${euro(f.works)||"—"}</p>
         <h3 id="risk">RISCHIO FISICO</h3>${["Score sintetico di rischio acuto","Score sintetico di rischio cronico","Score sintetico di rischio fisico","Ambito ambientale"].map(s=>`<details><summary>${s}　　　　　　　　　　Non disponibile</summary>Dati di valutazione assenti</details>`).join("")}
         <h3 id="guarantees">GARANZIE IN ESSERE</h3>
         ${grid("N. garanzia|Descrizione|Importo",p.guarantees.map(row=>[row.id,e(row.description),e(row.amount)]))}${btn("estate","Indietro")}`}</section></div>`;
    }
    if(n.app==="Gestione GEP"){
      const criteria={1:f.task,2:p.abi,4:p.ndg,5:f.property,6:80000+i};
      const searchControl=j=>{
        if (j===0) return "<select><option>TUTTE</option><option>Conclusa</option></select>";
        if (j===10) return '<input type="checkbox">';
        if (j===11) return "<select><option>Tutte</option></select>";
        const value=f.gepCriteria?.[Object.keys(criteria).indexOf(String(j))] ?? (j===5?f.property:"");
        return `<input ${j===5?'id="mut-find"':""} ${j===8 || j===9?'type="date"':""}
          ${j in criteria?'data-criterion="'+e(criteria[j])+'"':""} value="${e(value)}">`;
      };
      return `<div class="mu-gep"><header>BPER　　　　　　　　　　　 <span>Profilo　Inquiry　　 Operatore　${p.operatorId}　　 Filiale　${p.branch}　　 Tipo operatore　NQ</span></header>
        ${key==="gep"?`<p>Cruscotto richieste　　　 <u>Cruscotto Perizie</u></p>
         <h2>Filtri di selezione</h2><div class="mu-search">${["Stato perizia","ID richiesta","ABI","Sub richiedente","NDG proprietario","Codice immobile","ID perizia","ID perizia precedente","Da","A","Perizia massiva","Preso in carico"].map((s,j)=>`<label>${s}${searchControl(j)}</label>`).join("")}</div>
         ${btn("gep_files","CERCA")} <button data-clear>PULISCI</button><h2>Cruscotto Perizie</h2>
         ${grid("ABI|ID Rich.|ID Perizia|Richiedente|NDG|Codice immobile|Stato Perizia|Tipo Perizia|Data Modifica|Azione",
         [[p.abi,f.task,80000+i,name,p.ndg,f.property,"Conclusa","Residenziale",p.created,btn("gep_files","Allegati")]])}`:
         `<p>Cruscotto richieste　　　 <u>Cruscotto Perizie</u></p>
         <section><aside><h2>Alberatura Perizia</h2><p>⌃　Codice Perizia　${80000+i}</p>
         <p>⌄　1 - Immobili</p><p>2 - Dati anagrafici</p><p>3 - Valori assicurabili</p><p>4 - Valutazione e consistenza</p><p>⌄　5 - Note</p><b>6 - Allegati</b><br>${btn("gep","INDIETRO")}</aside>
         <div><h2>Allegati</h2>${grid("Nome|Azione",["Scheda_immobile","Documentazione","Foto_complementari","Visura_catastale","Planimetria","Perizia"].map(s=>[s+"_"+f.property+".pdf",`<button data-go="pdf" data-attachment="${s}">DOWNLOAD</button>`]))}</div></section>`}</div>`;
    }
    throw Error("Vista non gestita "+key);
  }
  function sheet(p) {
    const f=p.flow;
    const office={user:p.operatorId+" "+p.operatorName,branch:p.branch+" "+p.branchName,bank:"05387 BPER Banca"};
    return {ndg:p.ndg,name:p.name,schedaId:"00"+p.number,operator:{code:p.operatorId+" - "+p.officeCode,name:p.operatorName},
      lastChange:{...office,when:p.created},lastValidation:office,
      fields:{professione_principale:"IMPIEGATO IMPRESE PRIVATE",dal:"MARZO 2021",numero_mensilita:"13",
        retribuzione_annua_netta:euro(13*(1880+13*f.serial)),tipo_contratto:"TEMPO INDETERMINATO",
        datore_di_lavoro_anagrafica:"Officine "+f.town+" Srl",rating_ufficiale:"N/D",score_cgs:"N/D",
        nr_altri_componenti_nucleo:String(f.people.length-1),di_cui_percepiscono_reddito:"0",
        importo_totale_annuo_nucleo:"0",note_scheda_privati:p.scenario+" – "+p.creditTotal+" EUR, "+f.term+" mesi.",
        ultima_validazione_scheda:p.created},
      details:{employerNdg:"0",employerFrom:"MARZO 2021",employerTo:"--------- ----",employerRegistered:false,
        incomeChanneled:"SI",creditCardBalance:"NO",housing:"LOCAZIONE",housingFrom:"2021",outgoings:[]}};
  }
  function connect(root,go,context) {
    let a=0,op="",fresh=true;
    root.addEventListener("pointerdown",ev=>{
      if (!ev.target.matches(".mu-window") || ev.button!==0) return;
      const bar=ev.target, pop=bar.closest(".mu-pop"), box=pop.getBoundingClientRect();
      const dx=ev.clientX-box.x, dy=ev.clientY-box.y;
      bar.setPointerCapture(ev.pointerId);
      bar.onpointermove=pointer=>{
        pop.style.left=Math.max(0,Math.min(innerWidth-box.width,pointer.clientX-dx))+root.scrollLeft+"px";
        pop.style.top=Math.max(0,Math.min(innerHeight-bar.offsetHeight,pointer.clientY-dy))+root.scrollTop+"px";
      };
      bar.onlostpointercapture=()=>{ bar.onpointermove=null; };
    });
    function readerPage(number) {
      const reader=root.querySelector(".mu-reader"), pages=reader.querySelectorAll("article");
      const selected=Math.min(pages.length,Math.max(1,Math.trunc(number) || 1));
      pages.forEach((page,j)=>page.hidden=j!==selected-1);
      reader.querySelector("input").value=selected;
      reader.querySelector('[data-reader="prev"]').disabled=selected===1;
      reader.querySelector('[data-reader="next"]').disabled=selected===pages.length;
      root.scrollTop=0;
    }
    root.addEventListener("keydown",ev=>{
      if (ev.target.matches(".mu-reader input") && ev.key==="Enter") readerPage(ev.target.value);
    });
    root.addEventListener("change",ev=>{
      if (ev.target.matches(".mu-reader input")) readerPage(ev.target.value);
      if (ev.target.hasAttribute("data-list")) (context().p.flow.list ??= {})[ev.target.dataset.list]=ev.target.checked;
      if (ev.target.id==="mut-ndg") {
        const {p}=context();
        root.querySelector("#mut-find").value=ev.target.checked?p.ndg:p.flow.property;
      }
    });
    root.addEventListener("input",ev=>{
      if (ev.target.id==="qt-stick") context().p.flow.memo=ev.target.value;
      if (ev.target.matches(".mut-portal section input")) {
        for (const b of root.querySelectorAll("section button")) b.hidden=!b.textContent.toLowerCase().includes(ev.target.value.toLowerCase());
      }
    });
    root.addEventListener("click",ev=>{
      const t=ev.target.closest("button");
      if (!t) return;
      const {p,values}=context();
      if (t.dataset.reader) {
        const action=t.dataset.reader, reader=t.closest(".mu-reader");
        if (action==="menu") {
          const menu=reader.querySelector("aside");
          menu.hidden=!menu.hidden;
          t.setAttribute("aria-expanded",String(!menu.hidden));
        } else if (action==="print") window.print();
        else if (action==="plus" || action==="minus") {
          const zoom=reader.querySelector("output");
          const level=Math.min(500,Math.max(25,parseInt(zoom.value)+(action==="plus"?25:-25)));
          reader.querySelector("section").style.zoom=level/100;
          zoom.value=level+"%";
        } else {
          const current=Number(reader.querySelector("input").value);
          readerPage(action==="next"?current+1:action==="prev"?current-1:Number(action));
        }
      }
      if (t.dataset.estate) root.querySelector("#"+t.dataset.estate).scrollIntoView();
      if (t.hasAttribute("data-launcher")) {
        const panel=root.querySelector(".mu-mail section");
        panel.hidden=!panel.hidden;
        t.setAttribute("aria-expanded",String(!panel.hidden));
      }
      if (t.hasAttribute("data-email")) root.querySelector(".mu-mail h2").textContent=t.firstChild.textContent;
      if (t.hasAttribute("data-clear")) root.querySelectorAll("input,textarea,select").forEach(i=>{if(i.tagName==="SELECT") i.selectedIndex=0; else i.value=""; i.checked=false; i.setCustomValidity("");});
      if (t.hasAttribute("data-fold")) {
        const panel=t.nextElementSibling;
        panel.hidden=!panel.hidden;
        t.setAttribute("aria-expanded",String(!panel.hidden));
        t.textContent=(panel.hidden?"▸":"▾")+t.textContent.slice(1);
      }
      if (t.hasAttribute("data-filter")) {
        const value=root.querySelector("#mut-price").value.trim();
        p.flow.priceQuery=value;
        root.querySelectorAll("[data-proposal]").forEach(b=>b.hidden=!b.dataset.proposal.includes(value));
      }
      if (t.hasAttribute("data-unfilter")) {
        root.querySelector("#mut-price").value="";
        root.querySelector("[data-filter]").click();
      }
      if (t.dataset.price) {
        const k=Number(t.dataset.price);
        for (const b of root.querySelectorAll("[data-price]")) b.setAttribute("aria-pressed",String(b===t));
        root.querySelector("#mut-price-title").textContent=t.textContent;
        root.querySelector(".mu-offer").innerHTML=["Dati contratto in essere","Dati contratto in proposta"].map((title,j)=>
          `<article>${title}<h3>${["SPESE ISTRUTTORIA E INCASSO","PERIODICITÀ","TASSO FISSO"][k]}</h3>
          ${[j?(750+10*p.flow.serial)+",00 / 2,75":"1.800,00 / 3,00","MENSILE　"+p.flow.term+" mesi",percent(p.flow.rate)+" %"][k]}</article>`).join("");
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

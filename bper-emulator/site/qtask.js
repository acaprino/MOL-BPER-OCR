/* Q-Task windows within one assignment. These UI states are not new OCR targets. */
(() => {
  "use strict";
  const tabs = {qcase:"Incarico", people:"Persone", reports:"Report Server", data:"Dati aggiuntivi",
    check:"Workflow", qnotes:"Note", qdocs:"Documenti", comms:"Comunicazioni", tasks:"Attività"};
  const subviews = {
    qnotes:["Note incarico","V01@00:42:19"], noteform:["Inserisci nota","V01@00:42:11","V08@00:03:18"],
    qdocs:["Documenti incarico","V01@00:43:02"], upload:["Imbarco documento","V07@00:48:12","V02@00:33:11"],
    producer:["Associa produttore","V02@00:06:49"], comms:["Comunicazioni","V09@00:24:47"],
    tasks:["Attività","V09@00:24:46"], editall:["Modifica dati aggiuntivi","V10@00:41:08"],
  };
  function register(graph) {
    for (const [k,[title,...sources]] of Object.entries(subviews)) {
      graph.nodes[k]={title,sources,app:"Q-Task",scope:"pagina",sections:[],
        check:"Dati, controlli ed effetti simulati nella pratica corrente."};
    }
    graph.nodes.editall.sections = graph.nodes.data.sections;
  }
  function heading({key,p,statusNames,btn,esc:e}) {
    const f=p.flow, [macro,state]=statusNames[f.status].split(" · ");
    const active=({contacts:"people",matrix:"reports",noteform:"qnotes",upload:"qdocs",producer:"qcase",
      compile:"check",wait:"check",archive:"check",loan:"data",insurance:"data",sal:"data",transfer:"data",
      fund:"data",editall:"data",calc:"data"})[key] || key;
    return `<header class="qt-header"><strong class="mu-title">INCARICO ${f.task} - PRATICA MUTUO (BPER ${p.number})</strong>
      <div class="mu-meta"><span>Area: <b>Mutui BPER</b></span><span>Macrostato: <b>${macro}</b></span>
      <span>Stato: <b>${state}</b></span>${f.attribute?`<span>Attributo: <b>${e(f.attribute)}</b></span>`:""}
      <span>Pre-delibera - Checklist: <b>${e(p.operatorName)}</b></span>
      ${f.producer?`<div>Produttore　　 Codice: <b>${e(f.producer.code)}</b>　　 Ragione sociale: <b>${e(f.producer.name)}</b></div>`:""}</div>
      <div class="mu-tools">${btn("qsearch","Ricerca operatore")} ${btn("portal","Chiave cliente")}
      ${btn("producer","Produttore")} ${btn("qlist","Archivio incarichi collegati")}
      <span>${btn(active,"↻ Ricarica")}</span></div>
      <div class="mu-tabs">${Object.entries(tabs).map(([k,label])=>`<button data-go="${k}" aria-current="${k===active}">${label}</button>`).join("")}</div></header>`;
  }
  function select(id,options) {
    return `<select id="${id}">${options.map(x=>`<option>${x}</option>`).join("")}</select>`;
  }
  const alertBox='<div class="qt-error" role="alert" hidden></div>';
  function panel({key,p,values:v,btn,esc:e,statusNames},grid) {
    const f=p.flow;
    const windowBox=(title,body,back,kind="")=>`<section class="mu-pop qt-popup ${kind}" role="dialog" aria-label="${title}">
      <div class="mu-window">${title} - Lavoro - Microsoft Edge <button data-go="${back}" aria-label="Chiudi">×</button></div>
      <strong class="mu-title">${title.toUpperCase()}</strong>
      <div class="mu-scroll">${body}${alertBox}</div>
      <footer><button data-qt-save>Salva</button> ${btn(back,"Annulla")}</footer></section>`;
    if (key==="producer") {
      const rows=Array.from({length:8},(_,j)=>[String(89770000+f.serial+j),"Rete Casa "+(f.serial+j)]);
      if (f.producer && !rows.some(([code])=>code===f.producer.code))
        rows.unshift([f.producer.code,f.producer.name]);
      return windowBox("Associa produttore",`<label>Ragione sociale <input id="qt-company"></label>
        <label>Codice <input id="qt-code"></label><button data-qt-find>Cerca</button>`+
        grid(" |Codice|Ragione sociale|Indirizzo",rows.map(([code,name])=>[
          `<input type="radio" name="qt-producer" aria-label="${name}" value="${code}">`,code,name,e(f.town)])),"qcase","qt-producer");
    }
    if (key==="qnotes" || key==="noteform") {
      return '<div class="mu-tools">'+btn("noteform","Inserisci")+'</div>'+
        grid("Data inserimento|Tipo|Testo",f.journal.map(note=>[p.created,e(note.type),`<div class="qt-text">${e(note.text)}</div>`]))+
        (key==="qnotes"?"":windowBox("Inserisci nota",`
          <label>Tipo ${select("qt-type",["Note Arad","Nota Anal","Note PEF","Note al deliberante","Richiesta istruttoria","Nota RNP","Mail inviata","Mail ricevuta"])}</label>
          <label>Testo <textarea id="qt-text" rows="9" required></textarea></label>`,"qnotes"));
    }
    if (key==="qdocs" || key==="upload") {
      return '<div class="mu-tools">'+btn("upload","Imbarca")+btn("upload","Inserisci")+
        btn("documents","Gestione documentale")+btn("qdocs","Aggiorna")+'</div>'+
        grid("Categoria|Tipo|File|Note|Operatore inserimento|Data inserimento|Data Trasferimento",
          f.attachments.map(a=>[e(a.category),e(a.type),e(a.name),e(a.notes),e(p.operatorName),p.created,""]))+
        (key==="qdocs"?"":windowBox("Inserisci documento",`
          <label>Categoria ${select("qt-category",["Pratica","Richiedente","Immobile","Altro"])}</label>
          <label>Tipo ${select("qt-kind",["Altro doc richiedenti","Altro"])}</label>
          <label>File <input type="file" id="qt-file" required accept=".xlsx"></label>
          <div class="qt-flags"><label><input type="checkbox"> Originale</label><label><input id="qt-incomplete" type="checkbox"> Incompleto</label><label><input id="qt-expired" type="checkbox"> Scaduto</label></div>
          <label>Note <textarea id="qt-caption" rows="4"></textarea></label>`,"qdocs","qt-upload"));
    }
    if (key==="comms") return '<div class="mu-tools">Nuova　　 Templati　　 Copia</div>'+
      grid("Tipo|Mittente|Destinatario|Oggetto|All.|Data|Esito",[]);
    if (key==="tasks") return '<div class="mu-tools">Stato '+select("qt-filter",["Tutti","Da fare","Chiusi"])+"</div>"+
      grid("Tipo attività|Data scad.|Stato|Ufficio|Note",[["Lavorazione checklist",p.created,f.status==="check"?"Aperto":"Chiuso","Ufficio FED",""]]);
    if (["check","compile","wait","archive"].includes(key)) {
      const history=grid("Data|Stato|Attributo|Operatore",f.history.map(k=>[p.created,statusNames[k],f.attribute,e(p.operatorName)]));
      if (f.status!=="check") return '<div class="mu-tools">'+statusNames[f.status]+'</div>'+history;
      return `<div class="mu-tools">Imposta urgente　　　 In attesa　　　 Transizione forzata</div>
        <div class="qt-workflow"><label>Macrostato ${select("qt-macro",["Istruttoria","Archivia"])}</label>
        <label>Stato <span><input type="radio" checked name="qt-state"> Compilazione PEF</span></label>
        <label>Attributo ${select("qt-attribute",[...new Set([f.attribute,"","CONSAP","VOUCHER"])])}</label></div>
        <div class="mu-tools">${btn("compile","Esegui transizione")} ${btn("check","Reimposta")}</div>${alertBox}${history}`;
    }
    return "";
  }
  function warn(root,text) {
    const el=root.querySelector(".qt-error");
    if (el) {el.hidden=false; el.textContent=text; el.scrollIntoView({block:"nearest"});}
    else window.alert(text);
  }
  function canAdvance(root,f) {
    const errors=[];
    if (!f.documentationComplete && !f.allowMissing) errors.push("Integrare la documentazione indicata nella checklist.");
    if (!f.checkedNote) errors.push("Inserire la Nota Checklister in Note.");
    if (!f.currentMatrix) errors.push("Imbarcare la matrice corrente in Documenti.");
    if (root.querySelector("#qt-macro")?.value!=="Istruttoria") errors.push("Selezionare Istruttoria.");
    if (root.querySelector("#qt-attribute")?.value!==f.attribute) errors.push("Verificare l’attributo del prodotto.");
    if (errors.length) warn(root,errors.join(" "));
    return errors.length===0;
  }
  function invalidate(f) {
    delete f.exported;
    f.currentMatrix=false;
  }
  const searchControls=root=>[...root.querySelectorAll(".mu-search input,.mu-search select,.mu-search textarea")];
  function restoreSearch(root,f) {
    searchControls(root).forEach((el,i)=>{
      if(el.type==="checkbox") el.checked=f.search[i];
      else el.value=f.search[i];
    });
  }
  function searchCriteria(root) {
    return searchControls(root).map(el=>el.type==="checkbox"?el.checked:el.value);
  }
  function matchPerson(root,p) {
    const f=p.flow, inputs=searchControls(root);

    const filters=inputs.filter(el=>el.dataset.personSearch && el.value.trim());
    if(!filters.length) return true;
    return f.people.some((record,j)=>{
      const [surname,...given]=record.name.split(" ");
      const fields={pr_01:record.role,pr_02:"Persona Fisica",pr_04:surname,pr_03:given.join(" "),
        bank:p.abi,company:record.name,...f.contacts[j],pr_05:record.ndg};
      return filters.every(el=>String(fields[el.dataset.personSearch]??"").toUpperCase().includes(el.value.trim().toUpperCase()));
    });
  }
  function connect(root,go,context) {
    const get=sel=>root.querySelector(sel);
    root.addEventListener("change",ev=>{
      if (ev.target.id==="qt-filter") {
        const closed=context().p.flow.status!=="check";
        get("tbody").hidden=ev.target.selectedIndex>0 && closed!==(ev.target.selectedIndex===2);
      }
    });
    root.addEventListener("click",async ev=>{
      const t=ev.target.closest("button");
      if (!t) return;
      const {p,values:v,node}=context(), f=p.flow;
      if (t.hasAttribute("data-qt-find")) {
        for (const row of root.querySelectorAll(".qt-producer tbody tr"))
          row.hidden=!row.cells[1].textContent.includes(get("#qt-code").value.trim()) ||
            !row.cells[2].textContent.toLowerCase().includes(get("#qt-company").value.trim().toLowerCase());
      }
      if (t.hasAttribute("data-excel")) {
        const rows=Array.from(root.querySelectorAll(".mu-matrix > *"),el=>el.matches("strong")?
          [el.textContent]:[el.firstChild.textContent,el.lastChild.textContent]);
        f.exported=window.checklistWorkbook(rows);
        const a=document.createElement("a");
        a.href=URL.createObjectURL(f.exported);
        a.download="BPER Matrice Dati Checklist.xlsx";
        a.click();
        setTimeout(()=>URL.revokeObjectURL(a.href),1000);
      }
      if (!t.hasAttribute("data-qt-save")) return;
      if (node==="producer") {
        const radio=get("tr:not([hidden]) input:checked");
        if (!radio) return warn(root,"Selezionare un produttore.");
        f.producer={code:radio.value,name:radio.getAttribute("aria-label")};
        v.da_12=f.producer.name;
        v.da_14=f.producer.code;
        invalidate(f);
        go("qcase");
      }
      if (node==="noteform") {
        const field=get("#qt-text"), text=field.value.trim(), type=get("#qt-type").value;
        if (!text || /[<>]/.test(text)) {
          field.title=text?"Presenti caratteri non permessi":"This field is required";
          return warn(root,"Alcuni campi in formato non corretto o non compilato. "+field.title);
        }
        f.journal.push({text,type});
        if (["Note Arad","Nota Anal"].includes(type) && text===v.no_01.trim()) f.checkedNote=true;
        go("qnotes");
      }
      if (node==="upload") {
        const file=get("#qt-file").files[0], matrix=f.exported;
        if (!file) return warn(root,"This field is required");
        if (!matrix || file.size!==matrix.size || !/\.xlsx$/i.test(file.name))
          return warn(root,"Selezionare l’Excel esportato da Report Server per questo incarico.");
        const category=get("#qt-category").value, type=get("#qt-kind").value;
        const notes=get("#qt-caption").value, incomplete=get("#qt-incomplete").checked, expired=get("#qt-expired").checked;
        t.disabled=true;
        try {
          const [original,chosen]=await Promise.all([matrix.arrayBuffer(),file.arrayBuffer()]);
          if (!t.isConnected || matrix!==f.exported) return;
          const bytes=new Uint8Array(chosen);
          if (!new Uint8Array(original).every((x,i)=>bytes[i]===x))
            return warn(root,"La matrice non corrisponde all’incarico corrente.");
          f.attachments.push({name:file.name,category,type,notes,incomplete,expired});
          if (category==="Pratica" && type==="Altro doc richiedenti" && !incomplete && !expired) f.currentMatrix=true;
          go("qdocs");
        } catch { if (t.isConnected) warn(root,"File non leggibile."); }
        finally { t.disabled=false; }
      }
    });
  }
  window.QTask={register,heading,panel,connect,canAdvance,invalidate,matchPerson,restoreSearch,searchCriteria};
})();

async ({key,zoom,mode,seed,peers,typeHover})=>{
  const $=s=>document.querySelector(s);
  const {p,node}=BperMutui.snapshot();
  const view=BperMutui.view();
  const pause=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  await document.fonts.ready;
  if(zoom!==100) {
    // Relayout text and controls in Chromium, without scaling the output bitmap.
    $("#frame").style.setProperty("--zoom",String(1.38*zoom/100));
    $("#mut-content").style.zoom=zoom+"%";
    dispatchEvent(new Event("resize"));
  }
  await pause();
  const click=s=>{const el=$(s);if(!el || el.disabled) throw Error(key+" "+s);el.click()};
  const popups={legend:".bl-legend",filters:'[data-filter="Stato"]',warning:'[data-action="exit"]',
                logout:'[data-action="exit"]',nextpdf:'[data-reader="next"]'};
  if(popups[key]) click(popups[key]);
  if(key==="logout")click('[data-alert="confirm"]');
  if(key==="rate") click('[data-price="2"]');
  if(key==="instalments") click('[data-price="1"]');
  if(key==="filtered") click(".mu-desk [data-filter]");
  if(key==="check_error") click('#mut-content [data-go="compile"]');
  if(key==="docs_missing") click("[data-qt-save]");
  if(["note_saved","uploaded","handoff"].includes(key)){
    $("#qt-text").value=p.notes;
    click("[data-qt-save]");
    if(!BperMutui.snapshot().p.flow.checkedNote) throw Error("Nota non registrata");
    if(key!=="note_saved"){
      click('.mu-tabs [data-go="reports"]');
      click('[data-go="matrix"]');
      click("[data-excel]");
      const file=new File([BperMutui.snapshot().p.flow.exported],"BPER Matrice Dati Checklist.xlsx");
      click('.mu-tabs [data-go="qdocs"]');
      click('[data-go="upload"]');
      const dt=new DataTransfer();dt.items.add(file);$("#qt-file").files=dt.files;
      click("[data-qt-save]");
      for(let i=0;i<10&&!BperMutui.snapshot().p.flow.currentMatrix;i++)await pause();
      if(!BperMutui.snapshot().p.flow.currentMatrix) throw Error("Matrice non registrata");
      if(key==="handoff"){
        click('.mu-tabs [data-go="check"]');click('#mut-content [data-go="compile"]');
        if(BperMutui.snapshot().p.flow.status!=="compile") throw Error("Transizione assente");
      }
    }
  }
  if(key==="transition"){
    $("#application").dataset.loading="washed";
    $("#shell-cover").hidden=false;
  }
  if(key==="many"){
    BperList.render($("#list-view"),p,{results:[p,...peers],filters:[],onState:()=>{},openPractice:()=>{}});
    if(seed%2) $("#list-view").scrollTop=160;
  }
  if(key==="word_case") {
    const body=$(".mu-word article");
    body.replaceChildren();
    for(const [tag,text] of [["p",p.flow.town+", "+p.created],["h2","Integrazione documentale"],
      ["p","Pratica "+p.number+" · "+p.scenario],["p","Gentile cliente,"],
      ["p","per proseguire con la richiesta di finanziamento di € "+p.creditTotal+",00, chiediamo di integrare la documentazione relativa all’immobile in "+p.flow.town+", via delle Vigne "+p.flow.serial+"."],
      ["p",p.flow.sal?"Alleghi il computo metrico e il preventivo dei lavori.":p.flow.surroga?"Alleghi il conteggio estintivo aggiornato.":"Alleghi copia della planimetria e della visura catastale aggiornata."],
      ["p","Le chiediamo di riportare il numero di pratica nella risposta."],["p","Cordiali saluti"],["p","Ufficio mutui"]]) {
      const el=document.createElement(tag); el.textContent=text; body.append(el);
    }
    $(".mu-word header").firstChild.textContent="　Salvataggio automatico　　↶　 ↷　　　 Integrazione "+p.number+".docx - Word";
  }
  if(key==="finance"){
    const rows=$(".mu-sheet table").rows;
    const labels=["Conto","Centro","Budget","Consuntivo","Scostamento","Periodo","Stato","Referente"];
    for(let i=1;i<rows.length;i++){
      const n=p.flow.serial+i,v=9000+n*177, diff=n%7*128-300;
      const data=i===1?labels:[7000+n,["Logistica","Acquisti","Servizi","Immobili"][n%4],v,v-diff,diff,"09/"+p.created.slice(-4),diff<0?"In verifica":"Chiuso","Unità "+n%9];
      while(rows[i].cells.length<9)rows[i].insertCell();
      data.forEach((v,j)=>{rows[i].cells[j+1].textContent=String(v)});
    }
    $(".mu-sheet nav").textContent="　Salvataggio automatico　　↶　　 ↷　　　Budget trimestrale.xlsx - Excel";
    $(".mu-sheet footer").textContent="◂　▸　　　 Centri di costo　　 Proiezioni　　　 ＋";
    $(".mu-sheet table").previousElementSibling.textContent="　 A2　　　 ×　 ✓　 ƒx　 │ Conto";
  }
  if(key==="otherhost"){
    const term=$(".mu-term");
    term.innerHTML='<strong>GESTIONE LOGISTICA　　　　INTERROGAZIONE GIACENZE</strong><div>Deposito　<input value="03">　　　　　 '+p.created+'</div><pre></pre><footer>F3=Fine　　　 F5=Aggiorna　　　 F12=Ritorno</footer>';
    const fill=()=>{term.querySelector("pre").textContent="Articolo   Descrizione                 Giacenza     Impegnato\n\n"+
      Array.from({length:12},(_,i)=>{const n=i+p.flow.serial+Number(term.querySelector("input").value);
        return (312000+n)+"     "+["Raccoglitore A4","Carta per stampanti","Etichette adesive","Cartellina archivio"][n%4].padEnd(28)+
          String(3*n).padStart(8)+String(n%19).padStart(13)}).join("\n")};
    term.querySelector("input").onchange=fill;fill();
  }
  if(["teams","calendar","slides","office_mail"].includes(key)){
    const root=$("#mut-content"), i=p.flow.serial;
    const subjects=["Turni e sostituzioni","Aggiornamento delle sedi","Riunione area operativa","Organizzazione degli spazi","Formazione del personale","Consegna dei materiali"];
    const messages=["Confermate la disponibilità per la prossima settimana?","La sala al piano terra è disponibile dalle ore 10.","Grazie, ho aggiornato il calendario della sede.","Possiamo anticipare la riunione di mezz’ora?","Il nuovo programma è disponibile nella cartella condivisa."];
    const topic=subjects[i%6],month=p.created.slice(3);
    const color={office_mail:"#1363a4",teams:"#535390",slides:"#ae4029",calendar:"#3267a9"}[key];
    const name={office_mail:"Outlook",teams:"Microsoft Teams",slides:"PowerPoint",calendar:"Calendario"}[key];
    root.style.font="14px 'Noto Sans',sans-serif";
    root.innerHTML='<header style="padding:12px 25px;color:white;background:'+color+'"><b>'+name+'</b>　　　 ‹　 ›　　　　 <input type="search" placeholder="Cerca" style="border-radius:5px;width:40%"> <span style="float:right">⋯　　　 ─　　 □　　 ×</span></header>'+
      '<div style="background:#f5f6fa;padding:14px;border-bottom:1px solid #ccc"></div><section style="height:calc(100% - 110px);display:flex"><aside style="background:#eef1f7;padding:15px;width:24%;min-width:215px;overflow:auto"></aside><article style="flex:1;padding:20px 4%;overflow:auto"></article></section>';
    root.querySelector("header+div").textContent=key==="slides"?"File　　 Home　　 Inserisci　　 Progettazione　　 Transizioni　　 Presentazione　　 Revisione　　 Visualizza":
      key==="teams"?"Attività　　　 Chat　　　 Team　　　 Calendario　　　 File　　　 Applicazioni":"File　　 Home　　 Invia e ricevi　　 Visualizza　　 Guida";
    const aside=root.querySelector("aside"), body=root.querySelector("article");
    const render=j=>{
      const title=subjects[j];
      body.innerHTML="<h2>"+title+"</h2><hr><p>Sede di "+p.flow.town+"　 ·　 "+p.created+"</p>";
      if(key==="teams"){
        for(let l=0;l<6;l++){
          const side=l%2;
          body.innerHTML+='<div style="width:60%;margin:22px '+(side?'0 22px auto':'auto 22px 0')+';padding:14px;background:'+(side?'#e7e9fc':'#f5f6f7')+';border-radius:8px"><small>'+
            (side?"Ufficio operativo":"Servizi generali")+"　　 "+(8+l)+":1"+(i+l)%10+'</small><p>'+messages[(l+j)%messages.length]+'</p></div>';
        }
        body.innerHTML+='<textarea placeholder="Scrivi un messaggio" style="width:100%;height:65px"></textarea>';
      }else if(key==="calendar"){
        const offset=new Date(+p.created.slice(-4),8,1).getDay()-1;
        body.innerHTML="<h2>Settembre "+p.created.slice(-4)+"　　　 Mese　　 ▾</h2><table></table>";
        const t=body.querySelector("table");
        const header=t.insertRow();
        for(const day of ["Lun","Mar","Mer","Gio","Ven","Sab","Dom"])header.insertCell().textContent=day;
        for(let k=0;k<5;k++){
          const tr=t.insertRow();
          for(let l=0;l<7;l++){
            const d=7*k+l+1-offset,c=tr.insertCell();
            c.style.cssText="height:105px;width:14.28%;border:1px solid #dfe3e9;vertical-align:top";
            if(d>0&&d<=30)c.innerHTML=d+(l<5&&(d+i+j)%3===0?'<p style="background:#deecfc;color:#143593;padding:5px">10:30　'+subjects[(d+i)%6]+'</p>':"");
          }
        }
      }else if(key==="slides"){
        body.style.background="#e6e7ea";
        body.innerHTML='<div style="margin:5% auto;background:white;box-shadow:0 2px 6px #0003;padding:6%;max-width:1080px"><h1 style="font-size:32px;color:#23435c">'+title+'</h1><p>Volumi mensili　 ·　 '+p.flow.town+'　　 '+month+'</p><div style="display:flex;gap:4%;align-items:end;height:290px;border-bottom:1px solid #999">'+
          ["Gen","Feb","Mar","Apr","Mag","Giu","Lug","Ago","Set"].map((m,z)=>{
            const v=55+(i+z*13+j*7)%96;
            return '<div style="width:8%;text-align:center">'+v+'<div style="background:'+(z===8?color:"#315e86")+';height:'+v*1.5+'px"></div>'+m+'</div>'}).join("")+'</div></div>';
      }else{
        body.innerHTML+='<h3>Servizi generali</h3><p>A　 Ufficio di zona　　　 Cc　 Segreteria</p><hr><p>Buongiorno,</p><p>'+messages[j%messages.length]+'</p><p>Il dettaglio per la sede di '+p.flow.town+' è allegato alla comunicazione di settembre. Vi chiediamo di confermare la ricezione.</p><p>Grazie per la collaborazione.</p><hr><p>↶　 Rispondi　　　　 →　 Inoltra</p>';
      }
    };
    aside.innerHTML="<h3>"+(key==="calendar"?"I miei calendari":key==="teams"?"Chat recenti":key==="slides"?"Diapositive":"Posta in arrivo")+"</h3>";
    subjects.forEach((s,j)=>{
      const b=document.createElement("button");b.style.cssText="width:100%;padding:16px 9px;border-bottom:1px solid #ddd;text-align:left";
      b.textContent=(j+1)+"　"+s;b.onclick=()=>render(j);aside.append(b);
    });
    root.querySelector("input").oninput=ev=>aside.querySelectorAll("button").forEach(b=>b.hidden=!b.textContent.toLowerCase().includes(ev.target.value.toLowerCase()));
    render(i%6);
  }
  if(key==="shell"){
    const root=$("#mut-content");
    root.style.cssText+=";background:#101622;color:#e3e7ed;font:16px/1.5 monospace;padding:16px";
    root.innerHTML="<div>Terminale　　　Inventario postazioni　　 ×　　　 ＋</div><hr><pre></pre>";
    root.querySelector("pre").textContent="servizi@filiale-"+p.branch+" ~ $ inventario --sede "+p.flow.town+"\n\n"+
      Array.from({length:12+seed%14},(_,j)=>"PC-"+(p.flow.serial*20+j)+"      "+["uffici","sportello","servizi"][j%3].padEnd(22)+
        (j%7?"sincronizzato":"in manutenzione")).join("\n")+"\n\nservizi@filiale-"+p.branch+" ~ $ ▋";
  }
  if(["bank","portal_hr"].includes(key)){
    const finance=key==="bank",root=$("#mut-content");
    root.innerHTML='<div class="mu-tools">　'+(finance?"Tesoreria imprese　　 Rapporti　　 Portafoglio　　 Incassi　　 Flussi":"Area personale　　 Presenze　　 Trasferte　　 Documenti　　 Rimborsi")+
      '</div><div style="padding:24px 4%"><h2>'+(finance?"Effetti in scadenza":"Presenze e ferie")+'</h2><p>Filiale '+p.branch+'　　 '+p.flow.town+
      '　　　　 Aggiornamento '+p.created+'</p>Filtro　<input type="search">　 <button>Aggiorna</button><hr><table><thead><tr></tr></thead><tbody></tbody></table></div>';
    const cols=finance?"Rapporto|Codice|Importo €|Scadenza|Stato|Esito|Filiale":"Giorno|Ingresso|Uscita|Ore|Causale|Esito";
    for(const s of cols.split("|"))root.querySelector("tr").append(Object.assign(document.createElement("th"),{textContent:s}));
    const update=()=>{
      const table=root.querySelector("tbody");table.replaceChildren();
      for(let j=0;j<20;j++){
        const d=(j+1)+"/09/"+p.created.slice(-4),n=p.flow.serial+j;
        const row=finance?["03/"+(670800+n),450000+n,(n*117).toLocaleString("it-IT")+",00",d,j%3?"Presentato":"In verifica",j%3?"Salvo buon fine":"Insoluto",p.branch]:
          [d,"08:"+String(n%30).padStart(2,"0"),"17:"+String(n%30).padStart(2,"0"),"8,00",j%7?"Presenza":"Trasferta","Validato"];
        if(row.join(" ").toLowerCase().includes(root.querySelector("input").value.toLowerCase())){
          const tr=table.insertRow();row.forEach(s=>tr.insertCell().textContent=s);
        }
      }
    };
    root.querySelector("button").onclick=update;update();
  }
  if(key==="private_bottom"){
    const area=$("#mut-sheet").contentDocument.querySelector(".sp-main");
    area.scrollTop=area.scrollHeight;
  }
  if(key==="p3"){
    BperList.show(3);
    const tip=document.querySelector('[data-field="tooltip_evidenze_b"]');
    if(!tip?.getClientRects().length || tip.getBoundingClientRect().right>innerWidth) {
      $(".bl-evidence").focus({preventScroll:true});
    }
  }
  if(["free","maximized"].includes(mode) && ["person","property","sticky","calc","othercalc"].includes(key)){
    // Standalone windows use the actual popup controls without the usual document under them.
    const root=$("#mut-content");
    const app=root.querySelector(".mu-pop,.mu-sticky,.mu-calc");
    $("#stage").hidden=true;
    root.replaceChildren(app);root.classList.remove("mut-over");
    app.style.cssText="inset:0;width:100%;height:100%;max-height:none;box-shadow:none;border-radius:0";
    if(app.matches(".mu-sticky")){
      const note=app.querySelector("textarea");
      note.style.cssText="width:100%;height:calc(100% - 35px)";
    }
    if(app.matches(".mu-calc")){
      app.style.display="flex";app.style.flexDirection="column";
      app.querySelector("section").style.flex="1";
      app.querySelectorAll("button[data-calc]").forEach(b=>b.style.height="auto");
    }
  }
  if(key==="credit_wait"){
    const area=$("#detail-view"),frame=$(".pd-window");
    area.insertAdjacentHTML("beforeend",BperPefExtra.NOTICE);
    const notice=area.lastElementChild;
    notice.style.left=frame.offsetLeft+frame.clientWidth/2+"px";
    notice.style.top=frame.offsetTop+frame.clientHeight/2+"px";
    BperLoading.run(area,0,()=>{},true);
  }
  if(key==="price_wait"||key==="q_wait"){
    const area=$("#mut-content"), div=document.createElement("section");
    div.className="pending-data";
    div.style.cssText="position:absolute;inset:50px 0 0;background:#ffffffed;text-align:center;padding-top:22vh;font:14px Arial;z-index:25";
    div.innerHTML="<progress style='width:180px'></progress><p>Attendere, caricamento in corso…</p>";
    area.append(div);
  }
  if(key==="management"){
    const root=$("#list-view");
    root.innerHTML='<section style="margin:22px;font:14px Arial"><h2 style="border-bottom:3px solid #197a79;padding:10px">Document management</h2><p></p><label>Filtra documenti　<input type="search"></label><table style="width:100%;margin-top:22px;text-align:left"><thead style="height:34px;background:#1f605f;color:white"><tr><th>Tipologia documento</th><th>Soggetto</th><th>Obbligatorio</th><th>Stato</th><th>Data</th></tr></thead><tbody></tbody></table></section>';
    root.querySelector("p").textContent="Pratica "+p.number+"　　　 NDG "+p.ndg+"　　　"+p.name;
    const docs=["Domanda di mutuo","Documento di identità","Codice fiscale","Certificato di residenza","Modello 730","Busta paga","Estratto conto","Visura catastale","Planimetria","Perizia","Preventivo notarile"];
    if(p.flow.consap)docs.push("Domanda Fondo prima casa");
    if(p.flow.sal)docs.push("Computo metrico");
    const table=root.querySelector("tbody");
    const paint=()=>{
      table.replaceChildren();
      for(const [j,label] of docs.entries()){
        if(!label.toLowerCase().includes(root.querySelector("input").value.toLowerCase()))continue;
        const row=table.insertRow();row.style.cssText="height:32px;background:"+(j%2?"#eff3f2":"white");
        const done=(j+seed)%7!==0;
        for(const v of [label,j<7?p.name:"Immobile",j===6?"No":"Sì",done?"Acquisito":"Da integrare",done?p.created:""])row.insertCell().textContent=v;
      }
    };
    root.querySelector("input").oninput=paint;paint();
  }
  if(key==="file_open"||key==="file_save"){
    const open=key==="file_open",panel=document.createElement("section");
    const filename=open?"BPER Matrice Dati Checklist.xlsx":"PROPOSTA_"+p.flow.proposal+".pdf";
    panel.className="file-dialog";
    panel.style.cssText="position:fixed;left:8%;top:9%;width:min(840px,85vw);height:min(540px,82vh);padding:12px 16px;display:flex;flex-direction:column;background:#fff;z-index:210;border:1px solid #8e9ba8;border-radius:6px;box-shadow:0 12px 30px #18283a55;color:#232931;font:14px/2 system-ui";
    panel.innerHTML='<div style="font-weight:600"><span style="float:right">×</span>'+(open?"Apri":"Salva con nome")+'</div><div style="padding:8px 0">←　 →　 ↑　 <span style="border:1px solid #dfe2e4;padding:5px 15px">Questo PC　 ›　 Documenti　 ›　 Pratiche　 ›　 '+p.number+'</span></div><div>Organizza ⌄　　　 Nuova cartella</div><div style="display:flex;flex:1;overflow:auto"><aside style="width:23%;border-right:1px solid #eee">Accesso rapido<br>Desktop<br>Download<br>Documenti<br>Immagini<br>Questo PC<br>Rete</aside><article style="flex:1;padding-left:9px">Nome　　　　　　　　　　　　 Data modifica　　　　 Tipo<hr></article></div><label>Nome file　<input style="width:75%;padding:5px"></label><footer style="text-align:right;padding-top:8px"><button style="width:110px;border:1px solid #327aba">'+(open?"Apri":"Salva")+'</button>　 <button style="width:110px">Annulla</button></footer>';
    panel.querySelector("input").value=filename;
    for(const file of ["Allegati","Perizia","Checklist",...(open?[filename]:[])]){
      const line=document.createElement("div");line.style.cssText="display:grid;grid-template-columns:52% 25% 23%;padding-left:6px;background:"+(file===filename?"#cfe8ff":"white");
      line.innerHTML="<span>"+file+"</span><span>"+p.created+"</span><span>"+(file===filename?"Foglio Excel":"Cartella")+"</span>";
      line.onclick=()=>panel.querySelector("input").value=file;
      panel.querySelector("article").append(line);
    }
    panel.querySelectorAll("button").forEach(el=>el.onclick=()=>panel.remove());
    document.body.append(panel);
  }
  if(key==="p2" && $(".bl-results-bar").getAttribute("aria-valuenow")==="0")
    BperList.show(2);
  if(["p1","p2","p3","reason","menu"].includes(key)) $(".bl-results tbody tr").scrollIntoView({block:"nearest"});
  if(typeHover) {
    await pause();
    const cell=$('.bl-results td[data-field="tipo"]'), box=cell.getBoundingClientRect();
    cell.dispatchEvent(new PointerEvent("pointerenter",{clientX:box.left+box.width/2,clientY:box.bottom-2}));
    const tip=$(".bl-hint");
    if(tip.hidden || tip.textContent!==p.typeName) throw Error("Tooltip Tipo assente");
    if(cell.textContent.trim()==="BMB") tip.dataset.field="tooltip_descrizione_bmb";
  }
  if(p.flow.beta && p.fidi.length>1 && ["p7","p8"].includes(key)){
    const buttons=[...document.querySelectorAll(`[data-tooltip-step="${key.slice(1)}"]`)]
      .filter(el=>el.closest("tr").cells[2].textContent.trim()===p.fidi[0].id);
    if(buttons.length!==1)throw Error("Legame garanzia ambiguo");
    BperDetail.show(Number(key.slice(1)),buttons[0]);
  }
  if(["p6","p7","p8"].includes(key)) $(".pd-tooltip").scrollIntoView({block:"nearest"});
  if(key==="note_open") $("#pd-request-note").scrollIntoView({block:"nearest"});
  if(["tile","behind"].includes(mode) && seed%2){
    const box=$(".mu-pop .mu-scroll")||$(".mu-dataview")?.parentElement||$(".mu-reader main section")||$(".pd-window");
    if(box && box.scrollHeight>box.clientHeight) box.scrollTop=Math.min(170,box.scrollHeight-box.clientHeight);
  }
  if(key==="p9" && mode==="behind")$("#pd-request-note").scrollTop=28;
  if(mode==="chromium"){
    // Browser title and URL must never disclose renderer switches, IDs or the answer.
    document.title=view.app.startsWith("PEF")?"Nuova PEF":view.app;
    history.replaceState(null,"","/servizi/");
  }
  await pause();
  return {node,view,pratica:p.key};
}

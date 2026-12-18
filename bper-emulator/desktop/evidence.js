({origin,monitor,cover,key})=>{
  const [ox,oy]=origin, [mw,mh]=monitor;
  const fields=[],scrolls=[], overlays=[];
  const box=(r,x=ox,y=oy)=>[Math.floor(r.left+x),Math.floor(r.top+y),Math.ceil(r.right+x),Math.ceil(r.bottom+y)];
  const overlap=(a,b)=>a[2]>b[0]&&b[2]>a[0]&&a[3]>b[1]&&b[3]>a[1];
  const selectors=".pd-tooltip,.bl-tooltip,.pm-dialog,.pd-alert,.bl-modal,.mu-pop,.mu-calc,.mu-veil section,.bl-menu,.mu-sticky,.ld-cover,.ld-spinner,.nd-notice,.file-dialog,.pending-data";
  function visit(doc,x,y,w,h){
    const $=s=>doc.querySelector(s);
    const win=doc.defaultView;
    const visible=el=>el.checkVisibility({opacityProperty:true,visibilityProperty:true}) && el.getClientRects().length;
    const dialogs=[...doc.querySelectorAll(selectors)].filter(visible);
    for(const el of dialogs) overlays.push({tipo:el.className,box:box(el.getBoundingClientRect(),x,y)});
    const hiddenBehind=el=>dialogs.some(dialog=>!dialog.contains(el)&&
      dialog.matches(".ld-cover,.file-dialog,.pending-data,.pm-dialog,.bl-modal,.mu-veil section"));
    const accept=(rect,el)=>{
      if(rect.width<1 || rect.height<5 || rect.left<-.25 || rect.top<-.25 || rect.right>w+.25 || rect.bottom>h+.25) return false;
      const b=box(rect,x,y);
      if(b[0]<0 || b[1]<0 || b[2]>mw || b[3]>mh || (cover && overlap(b,cover)))return false;
      for(const dialog of dialogs)if(!dialog.contains(el)&&overlap(b,box(dialog.getBoundingClientRect(),x,y)))return false;
      if(el.closest(".pd-tooltip,.bl-tooltip"))return true;
      for(const dx of [.04,.48,.96])for(const dy of [.24,.76]){
        const top=doc.elementFromPoint(rect.left+dx*rect.width,rect.top+dy*rect.height);
        if(!el.contains(top))return false;
      }
      return true;
    };
    function record(el,k,value,rect,partial=false){
      if(!value.trim() || !accept(rect,el))return;
      const row=el.closest("tr");
      const label=el.closest("label")?.querySelector("span")?.innerText || el.getAttribute("aria-label");
      const item={campo:k,valore:value.trim(),box:box(rect,x,y)};
      if(row)item.riga=row.rowIndex;
      if(label)item.etichetta=label.trim();
      if(partial)item.parziale=true;
      fields.push(item);
    }
    const walker=doc.createTreeWalker(doc.body,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()){
      const text=walker.currentNode,el=text.parentElement,value=text.nodeValue;
      if(!value.trim() || el.closest("script,style,select,textarea,button:not([data-field],[data-credit],.pd-description,[data-record],[data-proposal],[data-price]),#controls,#mut-guide,svg") ||
         !visible(el) || hiddenBehind(el))continue;
      const near=el.closest("[data-bind],[data-field],[data-key]"),cell=el.closest("td");
      let field=near?.dataset.field||near?.dataset.bind||near?.dataset.key;
      if(el.matches(".pd-tooltip"))field=el.previousElementSibling?.dataset.tooltipField || "tooltip_descrizione_fido";
      if(el.closest("label[data-key]>span:first-child")||el.matches(".mu-matrix [data-key]"))field=null;
      if(!field && cell)field=cell.closest("table")?.rows[0]?.cells[cell.cellIndex]?.innerText || "cella";
      field=field || (el.closest("pre")?"riga_terminale":"testo");
      const range=doc.createRange();range.selectNodeContents(text);
      const rect=range.getBoundingClientRect();
      if(!rect.width || !rect.height) continue;
      if(el.closest(".bl-cut") && el.scrollWidth>el.clientWidth)continue;
      if(field==="ndg denominazione"){
        const m=value.match(/^NDG: (\d+) - (.+)$/);
        if(m){
          range.setStart(text,5);range.setEnd(text,5+m[1].length);record(el,"ndg",m[1],range.getBoundingClientRect());
          range.setEnd(text,value.length);range.setStart(text,value.length-m[2].length);
          record(el,"denominazione",m[2],range.getBoundingClientRect());continue;
        }
      }
      if(range.getClientRects().length===1)record(el,field,value,rect);
      else {
        // Bound each rendered line separately, including the two-line collapsed preview.
        let line=null;
        const flush=()=>{if(!line)return;
          range.setStart(text,line.from);range.setEnd(text,line.to);
          record(el,field,value.slice(line.from,line.to),range.getBoundingClientRect(),true);
        };
        for(const m of value.matchAll(/\S+/gu)){
          range.setStart(text,m.index);range.setEnd(text,m.index+m[0].length);
          const r=range.getBoundingClientRect();
          if(!line||Math.abs(r.top-line.y)>1){flush();line={from:m.index,y:r.top}}
          line.to=m.index+m[0].length;
        }
        flush();
      }
    }
    for(const el of doc.querySelectorAll("input,textarea,select")){
      if(!visible(el)||hiddenBehind(el)||["range","hidden","file","radio","checkbox"].includes(el.type))continue;
      if(el.scrollWidth>el.clientWidth+1 || el.scrollHeight>el.clientHeight+1)continue;
      const val=el.tagName==="SELECT"?el.selectedOptions[0]?.textContent:el.value;
      if(!val)continue;
      const style=win.getComputedStyle(el);
      const measure=doc.createElement("canvas").getContext("2d");measure.font=style.font;
      if(el.tagName!=="TEXTAREA" && measure.measureText(val).width>el.clientWidth-(el.tagName==="SELECT"?18:2))continue;
      record(el,el.dataset.bind||el.id||el.getAttribute("aria-label")||"valore",val,el.getBoundingClientRect());
    }
    for(const el of doc.querySelectorAll("*")){
      if(el.scrollTop || el.scrollLeft)scrolls.push({area:el.id||el.className||el.tagName,x:el.scrollLeft,y:el.scrollTop});
    }
    const child=$("#mut-sheet");
    if(child){
      const b=child.getBoundingClientRect();
      visit(child.contentDocument,x+b.left,y+b.top,b.width,b.height);
    }
  }
  visit(document,ox,oy,innerWidth,innerHeight);
  return {fields,scrolls,overlays,viewport:[innerWidth,innerHeight],rows:document.querySelectorAll(".bl-results tbody tr").length,
    espansa:document.querySelector(".pd-note-toggle")?.getAttribute("aria-expanded"),
    pagina:document.querySelector(".pd-window")?.dataset.page};
}

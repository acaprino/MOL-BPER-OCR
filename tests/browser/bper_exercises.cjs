// End-to-end checks against the local PEF simulator.
const {test,before,after}=require("node:test");
const assert=require("node:assert/strict");
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || "playwright");
const base=process.env.BPER_TEST_URL || "http://127.0.0.1:8765";
let browser;
before(async()=>{browser=await chromium.launch(process.env.CHROME_PATH ?
  {executablePath:process.env.CHROME_PATH} : {channel:"chrome"});});
after(async()=>browser?.close());

async function open(t,id,key,extra="") {
  const page=await browser.newPage({viewport:{width:1440,height:940}});
  page.setDefaultTimeout(6500);
  const errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  t.after(async()=>{await page.close();assert.deepEqual(errors,[]);});
  await page.goto(base+"/?loading=off"+(id?"&percorso="+key+"&caso=pef-"+id:"")+extra);
  await page.waitForSelector("#frame[data-ready]",{state:"attached"});
  return page;
}
const state=p=>p.evaluate(()=>window.BperMutui.snapshot());
const menu=(p,name)=>p.getByRole("menuitem",{name}).click();

test("search a synthetic case directly from PEF by number",async t=>{
  const p=await open(t,null,null,"#ricerca");
  await p.fill("#rp-number","89000014");
  assert.ok(await p.isDisabled("#rp-phase"));
  await p.click(".rp-submit");
  await p.waitForSelector(".bl-kebab");
  await p.click(".bl-kebab");
  await menu(p,"Visualizza Pratica");
  await p.waitForSelector('#frame[data-node="p4"]');
  const current=(await state(p)).p;
  assert.equal(current.flow.status,"wait");
  assert.equal(current.state,"ABB");
  assert.equal(await p.getAttribute("#detail-view","data-mode"),"visualizzazione");
});
test("V12 standalone outside the wrapper, without a Q-Task",async t=>{
  const p=await open(t,"024","note_open","&standalone=1");
  assert.ok(!await p.isVisible(".pef-header"));
  assert.ok(await p.isVisible(".pd-mast"));
  await p.click('[data-page="bpi"]');
  assert.equal((await state(p)).subview,"bpi");
  assert.match(await p.innerText(".pd-bpi"),/Mutuo sostituzione \+ liquidità tasso fisso/i);
  await p.keyboard.press("F4");
  assert.equal(await p.locator('#mut-page option[value="qcase"]').count(),0);
  assert.equal((await state(p)).p.flow.task,null);
});
test("V01 review is required for every subject",async t=>{
  const p=await open(t,"001","p4");
  await p.click('[data-action="next"]');
  assert.equal((await state(p)).node,"alerts");
  assert.ok(await p.isDisabled('[data-rs="next"]'));
  const count=await p.locator("#rs-soggetto option").count();
  for(let i=0;i<count;i++)await p.click('[data-rs="review"]');
  assert.ok(await p.isDisabled('[data-rs="review"]'));
  await p.click('[data-rs="next"]');
  assert.equal((await state(p)).p.phase,"IST");
});
test("V04 test profile requires confirmation",async t=>{
  const p=await open(t,"004","alerts");
  await p.getByRole("button",{name:/Prova Motore/}).click();
  await p.getByRole("button",{name:/Test Profilo/}).click();
  await p.waitForSelector('[data-rs="next"]:enabled');
});
test("V06 blocked credit cannot be reopened from the navigator",async t=>{
  const p=await open(t,"017","p4");
  if (await p.getAttribute('[data-group="IST"]','aria-expanded')==="false") await p.click('[data-group="IST"]');
  await p.click('[data-nav="IST.fidi"]');
  assert.equal((await state(p)).node,"p4");
  assert.ok(!await p.isVisible('[data-panel="credit"]'));
  assert.match(await p.innerText("dialog[open]"),/bloccata/i);
});
test("V06 GetCopertina recovery through monitoring",async t=>{
  const p=await open(t,"018","menu");
  await menu(p,"Visualizza Pratica");
  assert.match(await p.innerText("dialog[open]"),/GetCopertina/);
  await p.click("dialog[open] button");
  await p.click(".bl-kebab");await menu(p,"Monitoraggio Pratica");
  await p.click('[data-go="p4"]');
  assert.equal(await p.getAttribute("#detail-view","data-mode"),"visualizzazione");
});
test("V10 includes the original loan and the third-party mortgagor",async t=>{
  const p=await open(t,"022","p5");
  assert.match(await p.innerText('[data-panel="credit"]'),/Mutuo in estinzione/);
  assert.ok((await state(p)).p.flow.people.some(r=>r.role.includes("Terzo datore")));
});
test("voucher has no imaginary property or price in the matrix",async t=>{
  const p=await open(t,"029","matrix");
  const x=await state(p);
  assert.deepEqual(x.p.flow.properties,[]);
  assert.equal(x.values.sa_03,"");
  assert.match(await p.innerText(".mu-matrix"),/VOUCHER/);
});
test("a 50 percent guarantee is not treated as an 80 percent line",async t=>{
  const p=await open(t,"026","fund");
  assert.equal(await p.inputValue('[data-bind="ca_02"]'),"50%");
  assert.equal((await state(p)).values.da_20,"340174");
});
test("closing the PEF tab respects the user's choice",async t=>{
  const p=await open(t,"002","p4");
  await p.click("#practice-tab i");await p.getByRole("button",{name:"Annulla",exact:true}).click();
  assert.equal((await state(p)).node,"p4");
  await p.click("#practice-tab i");await p.getByRole("button",{name:"Conferma",exact:true}).click();
  await p.waitForSelector('#frame[data-node="p1"]');
  assert.equal((await state(p)).node,"p1");
});

test("real search includes every exercise and number bypasses dormant filters",async t=>{
  const p=await open(t,null,null,"#ricerca");
  await p.click(".rp-more");
  await p.fill("#rp-decision-from","2025-01-01");
  await p.selectOption("#rp-origin","BStore");
  await p.fill("#rp-number","89000029");
  assert.ok(await p.isDisabled("#rp-decision-from"));
  await p.click(".rp-submit");
  assert.match(await p.innerText(".bl-results"),/89000029/);
  await p.click("#search-tab");
  await p.click(".rp-clean");
  await p.click(".rp-submit");
  const numbers=await p.locator(".bl-kebab").evaluateAll(items=>items.map(i=>i.getAttribute("aria-label")));
  assert.equal(numbers.filter(n=>/89000\d{3}/.test(n)).length,288);
});
test("confirmation of work and suspension keep the task independent",async t=>{
  const p=await open(t,"019","menu");
  await menu(p,"Avvia Lavorazione");
  await p.click("dialog[open] [value=ok]");
  await p.waitForSelector('#frame[data-node="p4"]');
  assert.equal((await state(p)).p.state,"LAV");
  await p.getByRole("button",{name:"Sospendi la pratica"}).click();
  await p.fill("#mut-reason","Richiesta integrazione documenti");
  await p.click('[data-go="p2"]');
  await p.waitForSelector('.pd-window[data-page="logout"]');
  const current=(await state(p)).p;
  assert.equal(current.state,"SOS");
  assert.equal(current.flow.status,"check");
  assert.equal(current.flow.reason,"Richiesta integrazione documenti");
  await p.click("#practice-tab i");
  await p.click("dialog[open] [value=ok]");
  await p.waitForSelector('#frame[data-node="p1"]');
});
test("V11 refresh unlocks the review before processing",async t=>{
  const p=await open(t,"023","p4");
  assert.ok(await p.isDisabled('[data-action="next"]'));
  await p.getByRole("button",{name:"Refresh",exact:true}).click();
  await p.click('[data-action="next"]');
  assert.equal((await state(p)).node,"alerts");
});
test("V09 distinguishes a missing signature from an absent document",async t=>{
  const p=await open(t,"021","documents");
  const row=p.locator(".gd-subject tr").filter({hasText:"Richiesta di perizia"}).first();
  assert.match(await row.innerText(),/Firma mancante/);
  await row.locator(".gd-file").click();
  await p.waitForSelector(".pv-sheet");
  assert.equal(await p.locator(".pv-signature").count(),0);
});
test("editing Note a Istruttoria requires confirmation and leaves the request unchanged",async t=>{
  const p=await open(t,"040","instruction");
  const before=(await state(p)).p.notes;
  await p.fill("#pef-instruction","Verificati due fidi distinti");
  await p.getByRole("button",{name:"Procedi",exact:true}).click();
  await p.click('[data-go="p5"]');
  await p.click('[data-page="istruttoria"]');
  assert.equal(await p.inputValue("#pef-instruction"),"Verificati due fidi distinti");
  assert.equal((await state(p)).p.notes,before);
});

test("home quick filters and the local print queue follow the visible rows",async t=>{
  const p=await open(t,null);
  await p.getByRole("button",{name:"IN ATTESA",exact:true}).click();
  assert.match(await p.innerText(".bl-results"),/89000019/);
  assert.doesNotMatch(await p.innerText(".bl-results"),/89000014/);
  await p.click("#search-tab");
  await p.click(".rp-clean");
  await p.fill("#rp-number","89000007");
  await p.click(".rp-submit");
  await p.locator(".bl-select").check();
  await p.click(".bl-prints");
  await p.click("dialog[open] [value=ok]");
  await p.click("#home-tab");
  await p.click(".hm-outline");
  assert.match(await p.innerText("dialog[open]"),/89000007/);
  await p.keyboard.press("Escape");
  await p.click("#list-tab");
  const pending=p.waitForEvent("download");
  await p.click(".bl-export");
  const file=await pending;
  const xml=require("node:fs").readFileSync(await file.path(),"utf8");
  assert.match(xml,/89000007/);
  assert.doesNotMatch(xml,/89000014/);
});

test("BM has a broker tooltip distinct from BStore B",async t=>{
  const p=await open(t,"004","p3");
  const hint=p.locator("#bper-evidence-tooltip");
  assert.ok(await hint.isVisible());
  assert.match(await hint.innerText(),/Mediatori/);
  assert.equal(await hint.getAttribute("data-field"),null);
});

test("V08 lock warning can be dismissed before taking charge",async t=>{
  const p=await open(t,"020","menu");
  await menu(p,"Avvia Lavorazione");
  assert.match(await p.innerText(".pm-dialog"),/PDCGPC0002A/);
  await p.click(".pm-buttons button:first-child");
  assert.equal((await state(p)).p.state,"ATT");
  await p.click(".bl-kebab");
  await menu(p,"Avvia Lavorazione");
  await p.click(".pm-buttons button:last-child");
  await p.waitForSelector('#frame[data-node="p4"]');
  assert.equal((await state(p)).p.state,"LAV");
  assert.ok(!await p.isVisible(".pm-veil"));
});
test("V07 opens the tabular CaReN report and returns to the list",async t=>{
  const p=await open(t,"019","documents");
  await p.getByRole("button",{name:/Visualizza.*CaReN/}).first().click();
  assert.match(await p.innerText(".gd-caren"),/Quadro RG/);
  assert.equal((await state(p)).subview,"caren");
  assert.match(await p.innerText(".gd-caren"),/TESI DI VERIFICA INDIPENDENTI/);
  assert.ok(!await p.isVisible(".pv-frame"));
  await p.click(".gd-indietro");
  assert.ok(await p.isVisible(".gd-subject"));
});
test("policy notes survive a tab change only after saving",async t=>{
  const p=await open(t,"040","p5");
  await p.click(".pd-identity");
  assert.ok(!await p.isVisible(".pd-identity-details"));
  await p.click(".pd-identity");
  await p.fill(".pd-policy-notes textarea","Due linee di credito");
  await p.click(".pd-save");
  await p.click('[data-step="9"]');
  await p.click('[data-step="5"]');
  assert.equal(await p.inputValue(".pd-policy-notes textarea"),"Due linee di credito");
});

test("each exercise renders its available PEF screens and its applicable data entry views",async t=>{
  const p=await open(t,"001","p1","&guida=1");
  const report=await p.evaluate(async()=>{
    function choose(selector,key) {
      const field=document.querySelector(selector);
      field.value=key;
      if (field.value!==key) throw Error("Missing option "+key);
      field.dispatchEvent(new Event("change",{bubbles:true}));
    }
    const ids=Array.from(document.querySelector("#mut-case").options,o=>o.value).filter(k=>k.startsWith("pef-"));
    let count=0;
    for (const id of ids) {
      // Let pending resize and cleanup callbacks drain between cases.
      if(count)await new Promise(resolve=>setTimeout(resolve,0));
      choose("#mut-case",id);
      const x=window.BperMutui.snapshot().p;
      const views=[...x.availableSteps.map(i=>"p"+i),"alerts","documents","viewer","resolutions"];
      if (x.availableSteps.includes(5)) views.push("instruction","note_open");
      if (x.flow.task) views.push("matrix","people","qcase","loan");
      for (const key of views) {
        choose("#mut-page",key);
        const frame=document.querySelector("#frame");
        if (frame.dataset.node!==key || frame.dataset.case!==id) throw Error("Wrong screen "+id+" "+key);
        const stage=document.querySelector("#stage");
        const visible=stage.hidden ? document.querySelector("#mut-content") : stage;
        const text=visible.innerText.trim();
        if (!text || /\b(undefined|NaN|null)\b/.test(text)) throw Error("Incomplete content "+id+" "+key);
        if (["p6","p7","p8"].includes(key) && document.querySelector(".pd-tooltip").hidden)
          throw Error("Missing detail tooltip "+id+" "+key);
        if (key==="p3" && document.querySelector("#bper-evidence-tooltip").hidden)
          throw Error("Missing evidence tooltip "+id);
        count++;
      }
    }
    return {cases:ids.length,views:count};
  });
  assert.equal(report.cases,288);
  t.diagnostic(report.views+" combinations checked");
});

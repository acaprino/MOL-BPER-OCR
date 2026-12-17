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

test("only BMB labels the product hint in Elenco",async t=>{
  for(const [id,field] of [["016","tooltip_descrizione_bmb"],["002",null]]) {
    const p=await open(t,id,"p1");
    const cell=p.locator('.bl-results td[data-field="tipo"]').first();
    await cell.hover();
    const hint=p.locator(".bl-hint");
    await hint.waitFor({state:"visible"});
    assert.equal(await hint.getAttribute("data-field"),field);
  }
});
test("Dettaglio distinguishes the relationship branch from the practice branch",async t=>{
  const p=await open(t,"022","p4");
  const {relationshipBranch,branch}=(await state(p)).p;
  assert.notEqual(relationshipBranch,branch);
  assert.equal(await p.locator('[data-field="filiale_relazione"]').innerText(),relationshipBranch);
});

async function nav(page,key) {
  const section='[data-group="'+key.split(".")[0]+'"]';
  if(await page.getAttribute(section,"aria-expanded")==="false") await page.click(section);
  await page.click('[data-nav="'+key+'"]');
}
const action=(p,key)=>p.click('[data-pef="'+key+'"]');
const issues=p=>p.evaluate(()=>window.PefOperations.checks(window.BperMutui.snapshot().p).map(r=>r.code));
const confirm=p=>p.click('dialog[open] [value="ok"]');

test("the 240 test oracles agree with independent checks of the initial dossiers",async t=>{
  const p=await open(t,"049","p1");
  const results=await p.evaluate(async()=>{
    const list=(await (await fetch("/api/mutui.json")).json()).exercises.filter(c=>c.flow.generated);
    return list.map(c=>[c.key,c.flow.testCode,c.phase,window.PefOperations.checks(c).map(r=>r.code)]);
  });
  assert.equal(results.length,240);
  for(const [id,code,phase,actual] of results) {
    const expected=["FIRMA","DOCUMENTO","IPOTECA","CAPITALE","LEGAME","CONSAP"].includes(code)?[code]:
      phase==="VEP"?["VEP"]:[];
    assert.deepEqual(actual,expected,id);
  }
});
test("manual proposal, return, opinion and decision, with mandatory reasons and history",async t=>{
  const p=await open(t,"053","p4");
  await nav(p,"IST.analisi");
  assert.match(await p.innerText(".pef-operation"),/Capacità di rimborso/);
  await nav(p,"DEL.delibera");
  assert.equal(await p.locator('[data-pef="next"]').count(),0);
  await nav(p,"IST.controlli");
  await action(p,"IST.iter");
  await action(p,"next");
  assert.equal((await state(p)).p.phase,"PRO");
  await nav(p,"PRO.iter");
  await action(p,"return");
  assert.equal((await state(p)).p.phase,"PRO");
  await p.fill("#pef-reason","Verificare il secondo reddito");
  await action(p,"return");
  assert.equal((await state(p)).subview,"IST.restituzione");
  await nav(p,"IST.iter");
  await action(p,"next");
  await nav(p,"PRO.iter");
  await action(p,"next");
  assert.equal((await state(p)).p.phase,"PAR");
  await action(p,"next");
  assert.equal((await state(p)).p.phase,"PAR");
  await p.fill("#pef-reason","Parere favorevole motivato");
  await action(p,"next");
  assert.equal((await state(p)).p.phase,"DEL");
  await p.fill("#pef-reason","Delibera di collaudo");
  await action(p,"next");
  const {p:result}=await state(p);
  assert.equal(result.state,"APP");
  assert.equal(result.flow.status,"check");
  assert.equal(result.flow.history.length,6);
  await p.click(".bl-kebab");
  assert.equal(await p.getByRole("menuitem",{name:"Avvia Lavorazione"}).count(),0);
});
test("a negative decision becomes read-only and switching case does not erase it",async t=>{
  const p=await open(t,"060","p4");
  await nav(p,"DEL.delibera");
  await p.fill("#pef-reason","Esito negativo motivato");
  await action(p,"reject");
  assert.equal((await state(p)).p.state,"RESP");
  await p.keyboard.press("F3");
  await p.selectOption("#mut-case","pef-051");
  await p.selectOption("#mut-case","pef-060");
  assert.equal((await state(p)).p.state,"RESP");
  await p.selectOption("#mut-page","p5");
  await p.keyboard.press("F3");
  await p.click('[data-credit="F1"]');
  assert.ok(await p.isDisabled('dialog [name="amount"]'));
  await p.click('dialog [value="cancel"]');
  await p.keyboard.press("F3");
  await p.click('[data-go="reset"]');
  assert.equal((await state(p)).p.phase,"DEL");
});
test("the guide hides the expected answer and supports multi-term filtering",async t=>{
  const p=await open(t,"051","p1","&guida=1");
  assert.equal(await p.locator("#pef-solution").evaluate(el=>el.open),false);
  await p.fill("#mut-filter","legame lavori");
  assert.equal(await p.locator("#mut-case option:not([hidden])").count(),2);
  await p.click('[data-go="sample"]');
  assert.equal((await state(p)).p.flow.testCode,"LEGAME");
  assert.ok(!await p.isVisible("#mut-guide"));
});
test("a wrong CONSAP line blocks submission until it is corrected",async t=>{
  const p=await open(t,"051","p5");
  await nav(p,"IST.iter");
  assert.ok(await p.isDisabled('[data-pef="next"]'));
  await nav(p,"IST.fidi");
  await p.click('[data-guarantee="G1"]');
  await p.selectOption('dialog [name="fund"]',"457");
  await p.click('dialog [type="submit"]');
  assert.deepEqual(await issues(p),[]);
  assert.ok((await state(p)).p.availableSteps.includes(7));
  await nav(p,"IST.iter");
  assert.ok(!await p.isDisabled('[data-pef="next"]'));
});
test("dual lines must each have their own mortgage",async t=>{
  const p=await open(t,"175","p5");
  assert.deepEqual(await issues(p),["LEGAME"]);
  assert.ok(!(await state(p)).p.availableSteps.includes(8));
  assert.equal(await p.locator('[data-tooltip-step="8"]').count(),0);
  await p.click('[data-guarantee="G2"]');
  await p.selectOption('dialog [name="credit"]',"F2");
  await p.click('dialog [type="submit"]');
  assert.deepEqual(await issues(p),[]);
  assert.ok((await state(p)).p.availableSteps.includes(8));
  assert.equal(await p.locator('[data-tooltip-step="8"]').count(),1);
  assert.equal(await p.locator('tr:has([data-tooltip-step="8"]) [data-guarantee]').innerText(),"G1");
});
test("correcting a proposal leaves the request unchanged, and restore is explicit",async t=>{
  const p=await open(t,"059","p5");
  const before=(await state(p)).p;
  await p.click('[data-credit="F1"]');
  await p.fill('dialog [name="amount"]',"12.34");
  await p.click('dialog [type="submit"]');
  assert.equal((await state(p)).p.creditTotal,before.creditTotal);
  await p.fill('dialog [name="amount"]',before.flow.amount+",00");
  await p.click('dialog [type="submit"]');
  assert.deepEqual(await issues(p),[]);
  assert.equal((await state(p)).p.notes,before.notes);
  await p.click('[data-finance^="Ripristina"]');
  await confirm(p);
  await p.waitForFunction(()=>window.BperMutui.snapshot().p.flow.history.length===2);
  assert.deepEqual(await issues(p),["CAPITALE"]);
});
test("a new credit cannot be deleted while it secures an added guarantee",async t=>{
  const p=await open(t,"053","p5");
  for(const label of ["Aggiungi Fido","Aggiungi Omnibus"]) {
    await p.click('[data-finance="'+label+'"]');
    if(label.includes("Omnibus"))await p.selectOption('dialog [name="credit"]',"F2");
    await p.fill('dialog [name="amount"]',"12000");
    await p.click('dialog [type="submit"]');
  }
  await p.click('[data-credit="F2"]');
  assert.ok(await p.isDisabled('dialog [value="remove"]'));
  await p.click('dialog [value="cancel"]');
  await p.click('[data-guarantee="G2"]');
  await p.click('dialog [value="remove"]');
  await p.click('[data-credit="F2"]');
  await p.click('dialog [value="remove"]');
  assert.deepEqual(await issues(p),[]);
});
test("a missing SAL document needs a takeover and explicit integration",async t=>{
  const p=await open(t,"058","menu");
  await p.getByRole("menuitem",{name:"Avvia Lavorazione"}).click();
  await confirm(p);
  await p.waitForSelector("#frame[data-node=p4]");
  await nav(p,"IST.controlli");
  assert.match(await p.innerText(".pef-operation"),/Stato avanzamento lavori/);
  await action(p,"integrate");
  await confirm(p);
  await p.waitForSelector(".pef-ok");
  assert.deepEqual(await issues(p),[]);
  await action(p,"documents");
  assert.doesNotMatch(await p.innerText(".gd-page"),/Da integrare/);
});

test("the single-payment quote is mandatory at 30,000, and SAL begins above it",async t=>{
  const p=await open(t,"282","documents","&guida=1");
  const document=await p.evaluate(()=>window.BperDocs.documentsOf(window.BperMutui.snapshot().p)
    .flatMap(s=>s.groups.flatMap(g=>g.rows)).find(d=>d.type.startsWith("Preventivo dei lavori")));
  assert.equal(document.code,"O");
  assert.equal(document.acquired,false);
  assert.equal((await state(p)).values.da_06,"No");
  assert.equal((await state(p)).p.flow.works,30000);
  assert.equal(await p.locator('#mut-page option[value="sal"]').count(),0);
  await p.selectOption("#mut-case","pef-285");
  assert.equal((await state(p)).p.flow.works,30001);
  assert.equal((await state(p)).values.da_06,"Sì");
  await p.selectOption("#mut-page","sal");
  assert.match(await p.inputValue('[data-bind="sa_04"]'),/30\.001/);
});
test("FICS, Q-Task and PriceLab share the rate type, loan ID, and fee",async t=>{
  const p=await open(t,"261","f12","&guida=1");
  const {p:record,values}=await state(p);
  assert.equal(values.ta_02,"Variabile + Opzione");
  assert.equal(Number(values.ta_04.replace(",","")),record.flow.spread);
  assert.ok((await p.innerText(".mu-term")).includes(values.ta_02.toUpperCase()));
  assert.ok((await p.innerText(".mu-term")).includes(record.flow.fics));
  await p.selectOption("#mut-page","f16");
  assert.ok((await p.innerText(".mu-term")).includes(record.flow.fees+",00"));
  await p.selectOption("#mut-page","price");
  assert.ok((await p.innerText(".mu-offer")).includes(record.flow.fees+",00"));
});
test("multiple results in the workbench open the chosen record without losing local corrections",async t=>{
  const p=await open(t,"059","p5");
  const {p:record}=await state(p);
  await p.click('[data-credit="F1"]');
  await p.fill('dialog [name="amount"]',record.flow.amount);
  await p.click('dialog [type="submit"]');
  await p.keyboard.press("F3");
  await p.selectOption("#mut-page","search");
  await p.keyboard.press("F3");
  await p.click(".rp-submit");
  await p.click('.bl-kebab[aria-label*="89000053"]');
  await p.getByRole("menuitem",{name:"Visualizza Pratica"}).click();
  assert.equal((await state(p)).p.key,"pef-053");
  await p.keyboard.press("F3");
  await p.selectOption("#mut-case","pef-059");
  assert.equal((await state(p)).p.creditTotal,record.flow.amount);
});


test("Q-Task trial scores saved fields and can restore the prior answers",async t=>{
  const p=await open(t,"053","p1","&guida=1");
  const original=await state(p);
  await p.click('[data-go="trial"]');
  assert.equal((await state(p)).node,"loan");
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"");
  await p.fill('[data-bind="da_04"]',original.p.flow.amount.replaceAll(".","")+",00");
  await p.fill('[data-bind="da_05"]',"11");
  await p.fill('[data-bind="ta_02"]',"Fisso");
  await p.click('.mu-pop [data-go="data"]');
  await p.keyboard.press("F3");
  assert.match(await p.innerText("#pef-score summary"),/2 \/ 10/);
  await p.click("#pef-score summary");
  assert.match(await p.innerText("#pef-score"),/Durata · 11/);
  await p.click('[data-go="end-trial"]');
  const current=await state(p);
  assert.equal(current.p.notes,original.p.notes);
  for(const field of ["da_04","da_05","ta_02","no_07"])assert.equal(current.values[field],original.values[field]);
});

test("subrogation keeps the original principal separate from the transferred balance",async t=>{
  const p=await open(t,"077","transfer");
  const {p:record}=await state(p);
  assert.equal(await p.inputValue('[data-bind="su_03"]'),record.flow.originalPrincipal);
  assert.equal(record.existingTotal,record.flow.amount);
  assert.notEqual(record.flow.originalPrincipal,record.flow.amount);
  assert.ok(record.notes.includes(record.flow.originalPrincipal));
});

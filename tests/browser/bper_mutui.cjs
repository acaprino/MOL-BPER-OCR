// Against the local, synthetic simulator. No production service or recording is opened.
const {test,before,after}=require("node:test");
const assert=require("node:assert/strict");
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || "playwright");
const base=process.env.BPER_TEST_URL || "http://127.0.0.1:8765";
let browser;
before(async()=>{browser=await chromium.launch(process.env.CHROME_PATH ?
  {executablePath:process.env.CHROME_PATH} : {channel:"chrome"});});
after(async()=>browser?.close());

async function open(t,node,id="001") {
  const page=await browser.newPage({viewport:{width:1440,height:940}});
  page.setDefaultTimeout(4500);
  const errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  t.after(async()=>{await page.close();assert.deepEqual(errors,[]);});
  await page.goto(base+"/?percorso="+node+"&caso=mutui-"+id);
  await page.waitForSelector("#frame[data-ready]",{state:"attached"});
  return page;
}
const state=p=>p.evaluate(()=>window.BperMutui.snapshot());
const go=async(p,key)=>{
  const scope=await p.locator(".mu-pop").count()?".mu-pop":"#mut-content";
  await p.locator(scope+' [data-go="'+key+'"]').first().click();
};
async function guide(p,key) {
  await p.keyboard.press("F4");
  await p.locator('#mut-guide [data-go="'+key+'"]').click();
}
test("a second-table match moves to the first on Avvia, phase and Q-Task stay put",async t=>{
  const p=await open(t,"p1","005");
  assert.ok(await p.locator(".mut-queue").count());
  await p.locator(".bl-kebab").click();
  await p.getByRole("menuitem",{name:"Avvia Lavorazione"}).click();
  await p.waitForSelector('#frame[data-node="p4"]');
  const current=(await state(p)).p;
  assert.deepEqual([current.state,current.phase,current.flow.status],["LAV","IST","check"]);
  await p.locator("#list-tab").click();
  assert.equal(await p.locator(".mut-queue").count(),0);
});
test("abandoned practice is view-only, no launch action",async t=>{
  const p=await open(t,"menu","008");
  assert.equal(await p.getByRole("menuitem").count(),2);
  await p.getByRole("menuitem",{name:"Visualizza Pratica"}).click();
  assert.equal(await p.locator("#detail-view").getAttribute("data-mode"),"visualizzazione");
});
test("nonempty reason required, with effect only on confirmation",async t=>{
  const p=await open(t,"suspend");
  await go(p,"p2");
  assert.equal((await state(p)).p.state,"LAV");
  await p.fill("#mut-reason","Integrazione della perizia");
  await go(p,"p2");
  assert.equal((await state(p)).p.state,"SOS");
  await guide(p,"p1");
  await guide(p,"reason");
  assert.match(await p.locator(".bl-hint").innerText(),/perizia/);
});
test("CONSAP points to the fund even below the mortgage",async t=>{
  for(const id of ["001","013"]) {
    const p=await open(t,"p7",id);
    assert.match(await p.locator("#pd-tip").innerText(),/SOSTEGNI/);
    const rows=(await state(p)).p.guarantees;
    assert.equal(rows.findIndex(r=>r.description==="CONSAP DR BIS"),id==="001"?0:1);
  }
});
test("property on top of the original, save and review in the report",async t=>{
  const p=await open(t,"property","003");
  assert.ok(await p.locator(".pv-view").isVisible());
  await p.fill('[data-bind="im_08"]',"123");
  await go(p,"qcase");
  assert.match(await p.locator(".mut-qcase table").innerText(),/123/);
  await go(p,"reports");await go(p,"matrix");
  assert.match(await p.locator(".mu-matrix").innerText(),/123/);
  assert.equal((await state(p)).p.flow.status,"check");
  // V07 48:05–49:08. A report alone does not complete the operator's work.
  await go(p,"qnotes");
  await go(p,"noteform");
  await p.fill("#qt-text",(await state(p)).values.no_01);
  await p.click("[data-qt-save]");
  await go(p,"reports");await go(p,"matrix");
  const download=p.waitForEvent("download");
  await p.click("[data-excel]");
  const xlsx=await download;
  assert.equal(xlsx.suggestedFilename(),"BPER Matrice Dati Checklist.xlsx");
  await go(p,"qdocs");await go(p,"upload");
  await p.click("[data-qt-save]");
  assert.match(await p.getByRole("alert").innerText(),/required/);
  const bytes=require("node:fs").readFileSync(await xlsx.path());
  assert.ok(bytes.includes(Buffer.from("xl/worksheets/sheet1.xml")));
  assert.ok(bytes.includes(Buffer.from("123 / ")));
  await p.setInputFiles("#qt-file",{name:xlsx.suggestedFilename(),mimeType:"application/octet-stream",buffer:bytes});
  await p.click("[data-qt-save]");
  await p.waitForSelector(".mut-qdocs");
  assert.match(await p.locator("#mut-content tbody").innerText(),/Matrice Dati Checklist/);
  await go(p,"check");await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"compile");
  assert.equal((await state(p)).p.state,"ATT");
});
test("editing a field is local to the selected case, cancel discards changes",async t=>{
  const p=await open(t,"loan");
  await p.fill('[data-bind="da_04"]',"175.000");
  await go(p,"data");
  assert.equal((await state(p)).values.da_04,"175.000");
  await go(p,"loan");
  await p.fill('[data-bind="da_04"]',"0");
  await go(p,"qcase");
  assert.equal((await state(p)).values.da_04,"175.000");
  await p.keyboard.press("F4");await p.selectOption("#mut-case","mutui-002");
  assert.notEqual((await state(p)).values.da_04,"175.000");
});
test("FICS keyboard path and guide coexist",async t=>{
  const p=await open(t,"f11");
  for(let n=12;n<=19;n++) {await p.keyboard.press("Enter");assert.equal((await state(p)).node,"f"+n);}
  await p.keyboard.press("F12");assert.equal((await state(p)).node,"f18");
  await p.keyboard.press("F3");assert.equal((await state(p)).node,"f11");
});

test("expanded note and private sheet keep the same customer",async t=>{
  const p=await open(t,"note_open");
  assert.equal(await p.locator(".pd-note-toggle").getAttribute("aria-expanded"),"true");
  await p.locator(".pd-note-toggle").click();
  assert.equal((await state(p)).node,"p9");
  await p.keyboard.press("F4");await p.selectOption("#mut-page","private");
  const child=p.frameLocator("#mut-sheet");
  assert.equal(await child.locator('[data-bind="ndg"]').first().innerText(),"87000010");
});
test("search by property or by customer and open the appraisal files",async t=>{
  const p=await open(t,"estate");
  await p.fill("#mut-find","000");
  await go(p,"estate_detail");
  assert.equal((await state(p)).node,"estate");
  await p.check("#mut-ndg");
  assert.equal(await p.inputValue("#mut-find"),"87000010");
  await go(p,"estate_detail");
  assert.equal((await state(p)).node,"estate_detail");
  await p.keyboard.press("F4");await p.selectOption("#mut-page","gep");
  await p.keyboard.press("F4");await go(p,"gep_files");
  assert.match(await p.locator("#mut-content").innerText(),/Visura/);
});
test("contacts are stored per person, including after a subject switch",async t=>{
  const p=await open(t,"contacts","003");
  await p.fill('[data-bind="co_10"]',"test@example.invalid");
  await go(p,"people");
  await p.locator('[data-go="contacts"][data-index="1"]').first().click();
  assert.equal(await p.inputValue('[data-bind="co_10"]'),"");
  await p.fill('[data-bind="co_10"]',"second@example.invalid");
  await go(p,"people");
  assert.match(await p.locator("#mut-content").innerText(),/test@example.invalid[\s\S]+second@example.invalid/);
});
test("Q-Task filters and three distinct reference documents",async t=>{
  const p=await open(t,"qsearch");
  await p.fill("#mut-client","999");
  await go(p,"qlist");
  assert.match(await p.locator("#mut-content").innerText(),/Nessun risultato/);
  await go(p,"qsearch");await p.fill("#mut-client","87000010");
  await go(p,"qlist");await go(p,"qcase");await guide(p,"files");
  for(const key of ["tariffs","handbook","sheet"]) {
    await go(p,key);assert.equal((await state(p)).node,key);
    await go(p,"files");
  }
});
test("no purchase price for renovations, subrogation and equity loans",async t=>{
  for(const id of ["006","009","010"]) {
    const p=await open(t,"data",id);
    assert.equal((await state(p)).values.sa_03,"");
  }
});
test("edit a purchase without SAL, leaving the SAL-only fields out",async t=>{
  const p=await open(t,"loan","002");
  const price=p.locator('[data-bind="sa_03"]');
  assert.equal(await price.count(),1);
  assert.equal(await p.locator('[data-bind="sa_04"]').count(),0);
  assert.equal(await price.inputValue(),"180.000");
  await price.fill("181.000");
  await go(p,"data");await go(p,"reports");await go(p,"matrix");
  assert.match(await p.locator(".mu-matrix").innerText(),/181.000/);
});
test("the documented FICS choice 30 cannot be reached with an unrelated code",async t=>{
  const p=await open(t,"f13");
  await p.fill(".mu-term input","09");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f13");
  await p.fill(".mu-term input","30");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f14");
});

test("the matrix alone cannot advance Checklist, even from the guide",async t=>{
  const p=await open(t,"matrix");
  await go(p,"check");
  await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"check");
  assert.match(await p.getByRole("alert").innerText(),/Documenti/);
  await guide(p,"compile");
  assert.equal((await state(p)).p.flow.status,"check");
});
test("Q-Task tabs stay on the assignment and preserve a separate typed note",async t=>{
  const p=await open(t,"qcase");
  await p.getByRole("button",{name:"Note",exact:true}).click();
  await p.getByRole("button",{name:"Inserisci",exact:true}).click();
  await p.fill("#qt-text","Verifica <testo>");
  await p.click("[data-qt-save]");
  assert.match(await p.getByRole("alert").innerText(),/caratteri non permessi/);
  await p.fill("#qt-text","Riesame pratica");
  await p.click("[data-qt-save]");
  await p.getByRole("button",{name:"Documenti",exact:true}).click();
  assert.equal(await p.locator(".gd-file:visible").count(),0);
  await p.getByRole("button",{name:"Note",exact:true}).click();
  assert.match(await p.locator("#mut-content tbody").innerText(),/Riesame pratica/);
  assert.notEqual((await state(p)).values.no_01,"Riesame pratica");
});
test("a rejected person remains editable and a valid one retains the role",async t=>{
  const p=await open(t,"person");
  assert.equal(await p.locator('[data-bind="pr_01"] option:text-is("Mutuatario datore")').count(),0);
  await p.fill('[data-bind="pr_08"]',"");
  await go(p,"contacts");
  assert.equal((await state(p)).node,"person");
  await p.fill('[data-bind="pr_08"]',"0");
  await p.selectOption('[data-bind="pr_01"]',"Mutuatario");
  await go(p,"contacts");
  assert.equal((await state(p)).p.flow.people[0].role,"Mutuatario");
});
test("PEF document preview supports zoom and return without losing filters",async t=>{
  const p=await open(t,"documents");
  await p.locator(".gd-file").first().click();
  await p.getByRole("button",{name:"Ingrandisci",exact:true}).click();
  assert.match(await p.locator(".pv-zoom").innerText(),/125%/);
  assert.equal(new URL(p.url()).searchParams.get("percorso"),"viewer");
  await p.locator(".gd-indietro").click();
  assert.equal((await state(p)).node,"documents");
});
test("DeskWorkflow filters, compares and prints the selected proposal",async t=>{
  const p=await open(t,"offers");
  await p.fill("#mut-price","8807100");
  await p.click("[data-filter]");
  assert.equal(await p.locator("[data-proposal]:visible").count(),1);
  await p.click("[data-proposal]:visible");
  await p.click('[data-price="2"]');
  assert.match(await p.locator(".mu-offer").innerText(),/2,83/);
  await go(p,"print");
  assert.match(await p.locator(".mu-reader").innerText(),/8807100/);
  await go(p,"price");await go(p,"offers");
  assert.equal(await p.inputValue("#mut-price"),"8807100");
});
test("GEP returns from a selected attachment to the same appraisal",async t=>{
  const p=await open(t,"gep_files");
  await p.locator("tr",{hasText:"Visura"}).getByRole("button").click();
  assert.match(await p.locator(".mu-reader").innerText(),/Visura/);
  await go(p,"gep_files");
  assert.equal((await state(p)).node,"gep_files");
});
test("loan entries recalculate the visible mortgage and preserve entered data",async t=>{
  const p=await open(t,"loan");
  await p.fill('[data-bind="da_04"]',"100.000,00");
  await go(p,"data");
  assert.match(await p.locator('[data-key="ca_10"]').innerText(),/180\.000/);
  await go(p,"loan");
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"100.000,00");
});

test("PEF standalone keeps the scrollable PEF 2.0 page without the outer shell",async t=>{
  const p=await open(t,"note_open");
  await p.goto(base+"/?percorso=note_open&diretta=1");
  await p.waitForSelector("#pd-request-note");
  assert.equal(await p.locator(".pef-nav").isVisible(),false);
  assert.ok((await p.locator(".pd-window").boundingBox()).x<5);
});
test("compact PEF navigation keeps the active tab accessible at high zoom",async t=>{
  const p=await open(t,"p1");
  await p.setViewportSize({width:430,height:475});
  await p.locator("#pef-compact").click();
  assert.ok(await p.locator("#search-tab").evaluate(el=>el.getBoundingClientRect().right<=innerWidth));
  await p.locator("#search-tab").click();
  assert.equal((await state(p)).node,"search");
});
test("Q-Task filters archived tasks and searches by operator-entered status",async t=>{
  const p=await open(t,"qsearch");
  await p.selectOption("#qt-status","Abbandonata");
  await go(p,"qlist");
  assert.match(await p.locator(".mut-qlist").innerText(),/Nessun risultato/);
});
test("an estate search can open the cadastral criteria and navigate the long record",async t=>{
  const p=await open(t,"estate");
  await p.locator(".mu-house summary").click();
  await p.fill("#estate-foglio","13");
  await go(p,"estate_detail");
  await p.locator('[data-estate="risk"]').click();
  assert.ok(await p.locator("#risk").evaluate(el=>el.getBoundingClientRect().top<innerHeight));
});
test("FICS accepts function 30 on the opening menu and rejects unknown functions",async t=>{
  const p=await open(t,"f11");
  await p.fill(".mu-term input","99");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f11");
  await p.fill(".mu-term input","30");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f14");
});

test("FICS prestipula shows four choices but only simulates insertion",async t=>{
  const p=await open(t,"f14");
  assert.match(await p.locator(".mu-term").innerText(),/04 Lettura/);
  await p.fill(".mu-term input","03");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f14");
  await p.fill(".mu-term input","01");
  await p.keyboard.press("Enter");
  assert.equal((await state(p)).node,"f15");
});
test("GEP checks the property owner and resets search criteria",async t=>{
  const p=await open(t,"gep");
  await p.getByLabel("NDG proprietario").fill("12345");
  await go(p,"gep_files");
  assert.equal((await state(p)).node,"gep");
  await p.click("[data-clear]");
  await p.getByLabel("NDG proprietario").fill((await state(p)).p.ndg);
  await go(p,"gep_files");
  assert.equal((await state(p)).node,"gep_files");
});
test("the proposal and the manual have separate, paginated viewers",async t=>{
  const p=await open(t,"print");
  assert.match(await p.locator(".mu-reader").innerText(),/MUTUI E FINANZIAMENTI/);
  await p.click('[data-reader="plus"]');
  assert.equal(await p.locator(".mu-reader output").textContent(),"125%");
  await p.click('[data-reader="next"]');
  assert.equal(await p.locator("article:visible").count(),1);
  assert.match(await p.locator("article:visible").innerText(),/CONDIZIONI/);
  await p.goto(base+"/?percorso=handbook");
  assert.match(await p.locator("article:visible").innerText(),/Manuale di processo/);
});
test("document pages reset on return and show a loading phase on interactive open",async t=>{
  const p=await open(t,"documents");
  await p.locator(".gd-file").first().click();
  assert.ok(await p.locator(".pv-view[data-empty]").count());
  await p.waitForSelector(".pv-view:not([data-empty])");
  await p.fill(".pv-pages input","2");
  await p.press(".pv-pages input","Enter");
  assert.match(await p.locator(".pv-sheet").innerText(),/Pagina 2/);
  await p.click(".gd-indietro");
  await p.locator(".gd-file").first().click();
  assert.equal(await p.inputValue(".pv-pages input"),"1");
});
test("VEP requires review of each subject before the next step",async t=>{
  const p=await open(t,"alerts");
  assert.equal((await state(p)).p.phase,"VEP");
  await p.click('[data-rs="next"]');
  assert.equal((await state(p)).node,"alerts");
  const count=await p.locator("#rs-soggetto option").count();
  for(let index=0;index<count;index++){
    await p.selectOption("#rs-soggetto",{index});
    await p.click('[data-rs="review"]');
  }
  assert.equal((await state(p)).p.flow.reviewed,true);
  await p.click('[data-rs="next"]');
  assert.equal((await state(p)).node,"p4");
});

test("the viewer offers different synthetic CaReN, quote and cadastral sheets for the same case",async t=>{
  const p=await open(t,"viewer");
  assert.match(await p.locator(".pv-sheet").innerText(),/PREVENTIVO MUTUIONLINE/);
  assert.match(await p.locator(".pv-pages").innerText(),/4/);
  await p.click(".gd-indietro");
  for (const [type,text] of [["CaReN","Redditi"],["Visura catastale","Foglio"],["Simulazione della rata","Rapporto rata"]]) {
    const file=p.locator(".gd-file[aria-label*='"+type+"']").first();
    assert.equal(await file.count(),1);
    await file.click();
    await p.waitForSelector(".pv-view:not([data-empty])");
    assert.ok((await p.locator(".pv-sheet").innerText()).includes(text));
    await p.click(".gd-indietro");
  }
});
test("changes to the assignment invalidate the uploaded matrix and altered workbooks are refused",async t=>{
  const p=await open(t,"matrix");
  const download=p.waitForEvent("download");
  await p.click("[data-excel]");
  const xlsx=await download;
  const bytes=require("node:fs").readFileSync(await xlsx.path());
  await go(p,"qdocs");await go(p,"upload");
  const upload=async buffer=>{
    await p.setInputFiles("#qt-file",{name:xlsx.suggestedFilename(),mimeType:"application/octet-stream",buffer});
    await p.click("[data-qt-save]");
  };
  const altered=Buffer.from(bytes);
  altered[0]^=1;
  await upload(altered);
  assert.match(await p.getByRole("alert").innerText(),/non corrisponde/);
  await upload(bytes);
  await p.waitForSelector(".mut-qdocs");
  assert.equal((await state(p)).p.flow.currentMatrix,true);
  await go(p,"data");await go(p,"editall");
  await p.fill('[data-bind="da_04"]',"180.000");
  await p.getByRole("button",{name:"Salva",exact:true}).click();
  assert.equal((await state(p)).values.da_04,"180.000");
  assert.equal((await state(p)).p.flow.currentMatrix,false);
});

test("F3 acknowledges the PDCGPC0002A dialog before opening the dossier",async t=>{
  const p=await open(t,"p4");
  await p.goto(base+"/?percorso=p4&modal=1");
  await p.locator(".pm-buttons button").last().click();
  assert.equal(await p.locator(".pm-veil").isVisible(),false);
  assert.equal((await state(p)).node,"p4");
});
test("the access error in V06 can be dismissed by closing the practice tab",async t=>{
  const p=await open(t,"p1");
  await p.goto(base+"/?percorso=access_error");
  assert.match(await p.locator("#stage").innerText(),/java\.lang\.NullPointerException/);
  await p.click("#practice-tab i");
  assert.equal((await state(p)).node,"p1");
});
test("the native exit dialog supports cancellation and logout from the workflow",async t=>{
  const p=await open(t,"documents");
  await p.click('[data-action="exit"]');
  await p.click('[data-alert="cancel"]');
  assert.equal(await p.locator(".pd-logout").isVisible(),false);
  await p.click('[data-action="exit"]');
  await p.click('[data-alert="confirm"]');
  assert.ok(await p.locator(".pd-logout").isVisible());
  await p.click("#practice-tab i");
  assert.equal((await state(p)).node,"p1");
});

test("producer selection carries the new code into the report",async t=>{
  const p=await open(t,"producer");
  await p.fill("#qt-code","89770006");
  await p.click("[data-qt-find]");
  await p.locator(".qt-producer tr:visible input[type=radio]").check();
  await p.click("[data-qt-save]");
  await go(p,"reports");await go(p,"matrix");
  assert.match(await p.locator(".mu-matrix").innerText(),/89770006/);
});
test("person search keeps the criteria until the operator clears them",async t=>{
  const p=await open(t,"qsearch");
  await p.getByLabel("Cognome",{exact:true}).fill("ASSENTE");
  await go(p,"qlist");
  assert.match(await p.locator(".mut-qlist").innerText(),/Nessun risultato/);
  await p.getByRole("button",{name:/Modifica parametri/}).click();
  assert.equal(await p.getByLabel("Cognome",{exact:true}).inputValue(),"ASSENTE");
  await p.click("[data-clear]");
  await p.getByLabel("Cognome",{exact:true}).fill("lucenti");
  await go(p,"qlist");
  assert.ok(await p.locator('tbody [data-go="qcase"]').count());
});

test("search the whole catalogue from a different assignment",async t=>{
  const p=await open(t,"qsearch");
  await p.fill("#mut-query","7810366");
  await p.selectOption("#qt-status","");
  await p.selectOption("#qt-macro","");
  await p.check("#mut-arch");
  await go(p,"qlist");
  await go(p,"qcase");
  assert.equal((await state(p)).p.key,"mutui-366");
  await p.keyboard.press("F4");
  assert.equal(await p.locator("#mut-case option").count(),366);
});
test("a declared SAL term conflict is visible in the proposal",async t=>{
  const p=await open(t,"print","057");
  const x=await state(p);
  assert.equal(x.values.no_12,354);
  await p.click('[data-reader="next"]');
  assert.match(await p.locator(".mu-reader").innerText(),/360/);
});
test("the source and export agree for a fractional subrogation",async t=>{
  const p=await open(t,"matrix","061");
  const {p:current,values}=await state(p);
  assert.match(current.creditTotal,/,\d\d$/);
  assert.equal(values.da_04,current.creditTotal);
  assert.equal(await p.locator('[data-key="ma_16"] span').innerText(),current.creditTotal);
  await p.keyboard.press("F4");await p.selectOption("#mut-page","f12");
  assert.ok((await p.locator(".mu-term").innerText()).includes(current.creditTotal));
});
test("an exact practice number changes the active PEF case",async t=>{
  const p=await open(t,"search");
  await p.fill("#rp-number","88000366");
  await p.click(".rp-submit");
  await p.waitForSelector('#frame[data-node="p1"]');
  assert.equal((await state(p)).p.key,"mutui-366");
  assert.match(await p.locator(".bl-results").innerText(),/88000366/);
});
test("all exercise answers match the rendered matrix",async t=>{
  const page=await open(t,"qcase");
  await page.keyboard.press("F4");
  const mismatches=await page.evaluate(()=>{
    const failures=[];
    function select(id,key) {
      const field=document.getElementById(id);
      field.value=key;
      field.dispatchEvent(new Event("change",{bubbles:true}));
    }
    const ids=Array.from(document.querySelectorAll("#mut-case option"),o=>o.value);
    for(const key of ids) {
      select("mut-case",key);
      select("mut-page","matrix");
      const {p,values}=window.BperMutui.snapshot();
      const observed=Object.fromEntries(Array.from(document.querySelectorAll(".mu-matrix [data-key]"),
        el=>[el.dataset.key,el.lastChild.textContent]));
      for(const [k,value] of Object.entries(p.exercise.expected.matrix))
        if (value!==observed[k]) failures.push([key,k,value,observed[k]]);
      for(const [k,value] of Object.entries(p.flow.values))
        if(String(value)!==String(values[k])) failures.push([key,k,value,values[k]]);
    }
    return failures;
  });
  assert.deepEqual(mismatches,[]);
});
test("a change to the purchase price recalculates the equity in the report",async t=>{
  const p=await open(t,"loan","002");
  await p.fill('[data-bind="sa_03"]',"181.000,35");
  await go(p,"data");await go(p,"reports");await go(p,"matrix");
  assert.equal(await p.locator('[data-key="ma_29"] span').innerText(),"59.000,35");
});
test("lookup includes the producer already associated with the case",async t=>{
  const p=await open(t,"producer","002");
  const {p:current}=await state(p);
  assert.ok((await p.locator(".qt-producer").innerText()).includes(current.flow.producer.code));
});
test("an unlocated voucher cannot open an appraisal from the portal or guide",async t=>{
  const p=await open(t,"portal","063");
  assert.equal(await p.locator('#mut-content [data-go="gep"],#mut-content [data-go="estate"]').count(),0);
  await p.keyboard.press("F4");
  assert.equal(await p.locator('#mut-page option[value="pdf"]').count(),0);
});
test("the property lists the third party pledging its share",async t=>{
  const p=await open(t,"estate_detail","020");
  const owner=(await state(p)).p.flow.people.find(s=>s.role==="Terzo datore");
  assert.ok((await p.locator(".mu-house table").nth(1).innerText()).includes(owner.ndg));
});
test("a missing statement is reported when trying to hand over the checklist",async t=>{
  const p=await open(t,"check","092");
  await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"check");
  assert.match(await p.getByRole("alert").innerText(),/Integrare la documentazione/);
});
test("the extracted files use the corresponding subject's evidence",async t=>{
  const p=await open(t,"explorer","058");
  const guarantor=(await state(p)).p.flow.people[1];
  await p.getByRole("button",{name:new RegExp("CaReN_"+guarantor.ndg)}).click();
  assert.ok((await p.locator(".mu-reader").innerText()).includes(guarantor.name));
  await go(p,"explorer");
  assert.equal((await state(p)).node,"explorer");
});
test("an existing first mortgage remains separate from the new second mortgage",async t=>{
  const p=await open(t,"p5","059");
  assert.match(await p.locator('table[aria-label="Fidi in essere"]').innerText(),/Mutuo I grado BPER/);
  assert.match(await p.locator('table[aria-label="Garanzie in essere"]').innerText(),/IPOTECA I GR/);
  assert.match(await p.locator('table[aria-label="Garanzie proposte"]').innerText(),/IPOTECA II GR/);
});
test("the instruction distinguishes pre-amortization from the number of payments",async t=>{
  const p=await open(t,"instruction","057");
  assert.match(await p.locator(".ni-body").innerText(),/354 rate mensili/);
});

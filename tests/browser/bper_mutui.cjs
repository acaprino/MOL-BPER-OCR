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

async function openTask(p) {
  await go(p,"qlist");
  await go(p,"qcase");
}
async function signOff(p) {
  await go(p,"data");
  await go(p,"notes");
  const text=await p.inputValue('[data-bind="no_01"]');
  await go(p,"data");
  await go(p,"qnotes");
  await go(p,"noteform");
  await p.fill("#qt-text",text);
  await p.click("[data-qt-save]");
  await go(p,"reports");
  await go(p,"matrix");
  const file=p.waitForEvent("download");
  await p.click("[data-excel]");
  await go(p,"qdocs");
  await go(p,"upload");
  await p.setInputFiles("#qt-file",{name:"Matrice.xlsx",mimeType:"application/octet-stream",
    buffer:require("node:fs").readFileSync(await (await file).path())});
  await p.click("[data-qt-save]");
  await p.waitForSelector(".mut-qdocs");
}
async function reportGap(p,kind,reason) {
  await go(p,"review");
  await p.selectOption("#de-kind",kind);
  await p.fill("#de-reason",reason);
  await go(p,"pending");
}
test("a full new assignment crosses BSpace, PEF, the source documents and Q-Task exactly once",async t=>{
  const p=await open(t,"qsearch","005");
  await openTask(p);
  await go(p,"portal");await go(p,"home");await guide(p,"search");
  await p.fill("#rp-ndg","");
  await p.fill("#rp-number","88000005");
  await p.click(".rp-submit");
  await p.waitForSelector('.bl-kebab',{timeout:10000});
  await p.click(".bl-kebab");
  await p.getByRole("menuitem",{name:"Avvia Lavorazione"}).click();
  await p.waitForSelector('#frame[data-node="p4"]');
  await guide(p,"p5");await guide(p,"p7");await guide(p,"p5");
  await guide(p,"p9");await guide(p,"note_open");await guide(p,"p9");
  await guide(p,"documents");await p.locator(".gd-file").first().click();
  await p.click(".gd-indietro");await guide(p,"people");
  await signOff(p);
  await go(p,"review");await go(p,"complete");
  assert.equal((await state(p)).p.flow.status,"check");
  await go(p,"check");await go(p,"compile");
  await go(p,"check");
  const {p:dossier}=await state(p);
  assert.deepEqual([dossier.state,dossier.phase,dossier.flow.status],["LAV","IST","compile"]);
  assert.deepEqual(dossier.flow.history,["compile","check"]);
  assert.equal(await p.locator('#mut-content [data-go="compile"]').count(),0);
});
test("a missing document blocks completion until suspension, without submitting Q-Task",async t=>{
  const p=await open(t,"qsearch","002");
  await openTask(p);
  await reportGap(p,"missing","Preventivo assente");
  assert.equal((await state(p)).node,"pending");
  await go(p,"check");await go(p,"compile");
  assert.match(await p.getByRole("alert").innerText(),/Preventivo assente/);
  await go(p,"review");await go(p,"suspend");
  await p.fill("#mut-reason","Preventivo assente");await go(p,"p2");
  const {p:s}=await state(p);
  assert.deepEqual([s.state,s.phase,s.flow.status],["SOS","IST","check"]);
  await guide(p,"p1");await guide(p,"qcase");
  await signOff(p);await go(p,"check");await go(p,"compile");
  const end=(await state(p)).p;
  assert.deepEqual([end.state,end.flow.status],["SOS","compile"]);
});
test("BStore recycling preserves both bank codes and records the reason",async t=>{
  const p=await open(t,"qcase");
  await reportGap(p,"missing","Manca la domanda");
  await go(p,"recycle");
  const {p:s}=await state(p);
  assert.deepEqual([s.state,s.flow.status,s.flow.disposition],["LAV","check","recycle"]);
  assert.match((await state(p)).values.no_01,/Manca la domanda/);
});
test("returning an unresolved case does not abandon the loan or close the assignment",async t=>{
  const p=await open(t,"qcase","003");
  await reportGap(p,"conflict","Prima erogazione da chiarire");
  await go(p,"return_case");
  const {p:d}=await state(p);
  assert.equal(d.flow.disposition,"return_case");
  assert.deepEqual([d.state,d.flow.status],["ATT","check"]);
  await go(p,"check");await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"check");
  await go(p,"review");await p.fill("#de-resolution","Riletta la richiesta firmata");
  await go(p,"resolved");await go(p,"qcase");
  assert.equal((await state(p)).p.flow.issue,null);
});
test("a discrepant amount must be reconciled with the fido even with a current workbook",async t=>{
  const p=await open(t,"loan","012");
  const amount=await p.inputValue('[data-bind="da_04"]');
  await p.fill('[data-bind="da_04"]',"175.001");await go(p,"data");
  await signOff(p);await go(p,"check");await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"check");
  assert.match(await p.getByRole("alert").innerText(),/Importo/);
  await go(p,"data");await go(p,"loan");
  await p.fill('[data-bind="da_04"]',amount);await go(p,"data");
  await signOff(p);await go(p,"check");await go(p,"compile");
  assert.equal((await state(p)).p.flow.status,"compile");
});
test("draft survives a source consultation, case switch and return, without committing",async t=>{
  const p=await open(t,"loan","003");
  await p.fill('[data-bind="da_04"]',"123.456");
  await guide(p,"documents");await p.keyboard.press("Escape");
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"123.456");
  assert.notEqual((await state(p)).values.da_04,"123.456");
  const change=async key=>{
    await p.keyboard.press("F4");await p.selectOption("#mut-case","mutui-"+key);
    await p.keyboard.press("F4");
  };
  await change("002");await change("003");
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"123.456");
  await go(p,"qcase");await go(p,"data");await go(p,"loan");
  assert.notEqual(await p.inputValue('[data-bind="da_04"]'),"123.456");
});
test("a workflow review cannot enter a fresh checklist or write an existing assignment",async t=>{
  const p=await open(t,"qsearch","008");
  await openTask(p);await go(p,"data");
  assert.equal(await p.locator('#mut-content [data-go="editall"]:enabled').count(),0);
  await go(p,"check");
  assert.equal(await p.locator('#mut-content [data-go="compile"]').count(),0);
  assert.deepEqual((await state(p)).p.flow.history,["archive"]);
});
test("an exit is not a suspension and a logged out tab must be closed",async t=>{
  const p=await open(t,"documents","006");
  await p.click('[data-action="exit"]');
  assert.equal((await state(p)).node,"exit_dialog");
  await p.click('[data-alert="confirm"]');
  await p.waitForSelector(".pd-logout");
  assert.equal((await state(p)).node,"logout");
  await p.keyboard.press("Escape");
  assert.equal((await state(p)).node,"logout");
  await p.click("#practice-tab i");
  const {p:d,node}=await state(p);
  assert.deepEqual([node,d.state,d.flow.status],["p1","ATT","check"]);
});
test("the native suspension control requires explicit confirmation",async t=>{
  const p=await open(t,"documents","012");
  await p.getByRole("button",{name:"Sospendi la pratica"}).click();
  assert.equal((await state(p)).node,"suspend");
  await p.fill("#mut-reason","Verifica del SAL");
  await go(p,"p2");
  const {p:d}=await state(p);
  assert.deepEqual([d.state,d.flow.status],["SOS","check"]);
});
test("BStore with a broker needs an explicit abandonment for missing mandatory documents",async t=>{
  const p=await open(t,"qcase","bm-check");
  await reportGap(p,"missing","Mandato non acquisito");
  await go(p,"abandon");
  await p.fill("#mut-reason","Mandato non acquisito");await go(p,"p2");
  const {p:d}=await state(p);
  assert.deepEqual([d.state,d.flow.status],["ABB","check"]);
});
test("V06 blocked ATT does not expose fidi just because Q-Task advanced",async t=>{
  const p=await open(t,"p4","att-review");
  await p.keyboard.press("F4");
  assert.equal(await p.locator('#mut-guide [data-go="p5"]').count(),0);
  const {p:d}=await state(p);
  assert.deepEqual([d.state,d.flow.status],["ATT","compile"]);
});
test("a draft cannot be handed off using an earlier Excel file",async t=>{
  const p=await open(t,"qcase","006");
  await signOff(p);await go(p,"data");await go(p,"transfer");
  await p.fill('[data-bind="su_03"]',"180.000");
  await guide(p,"check");await go(p,"compile");
  assert.match(await p.getByRole("alert").innerText(),/bozz/i);
  assert.equal((await state(p)).p.flow.status,"check");
});
test("the verification action on the Notes tab has a real route and a return",async t=>{
  const p=await open(t,"qnotes");
  await go(p,"review");
  assert.equal((await state(p)).node,"review");
  await p.keyboard.press("Escape");
  assert.equal((await state(p)).node,"qnotes");
});
test("manual navigation cannot override the disposition of an open issue",async t=>{
  const p=await open(t,"qcase","002");
  await reportGap(p,"missing","Manca domanda");
  await p.keyboard.press("F4");
  assert.equal(await p.locator('#mut-page option[value=abandon]').count(),0);
  assert.equal(await p.locator('#mut-page option[value=suspend]').count(),1);
  assert.equal(await p.locator('#mut-page option[value=complete]').count(),0);
  await p.keyboard.press("F4");
  await go(p,"suspend");await p.fill("#mut-reason","Integrazione della domanda");
  await go(p,"p2");
  assert.match((await state(p)).values.no_01,/Integrazione della domanda/);
});
test("a consultation without a Q-Task assignment has no checklist or synthetic outcome",async t=>{
  const p=await open(t,"qsearch","pef-only");
  await p.keyboard.press("F4");
  assert.equal(await p.locator('#mut-page option[value=check]').count(),0);
  const c=await state(p);
  assert.deepEqual([c.node,c.p.state,c.p.flow.status,c.p.flow.task],["p1","ABB",null,null]);
});
test("an operator can alternate between the PEF attachment, Excel and Q-Task without saving",async t=>{
  const p=await open(t,"editall","003");
  const original=(await state(p)).values.da_04;
  await p.fill('[data-bind="da_04"]',"135.900");
  for (const next of ["viewer","checklist","viewer","editall","note_open","editall"]) {
    await guide(p,next);
    assert.equal((await state(p)).node,next);
  }
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"135.900");
  const c=await state(p);
  assert.equal(c.values.da_04,original);
  assert.ok(c.p.flow.events.every(ev=>ev.state==="ATT" && ev.task==="check"));
  await p.locator(".mu-pop").getByRole("button",{name:"Salva",exact:true}).click();
  assert.equal((await state(p)).values.da_04,"135.900");
});
test("an outstanding document in the catalogue blocks local completion too",async t=>{
  const p=await open(t,"qcase","092");
  await go(p,"review");
  await go(p,"complete");
  assert.match(await p.getByRole("alert").innerText(),/Integrare la documentazione/);
  assert.match(await p.locator(".de-panel").innerText(),/Simulazione della rata/);
  assert.equal((await state(p)).p.flow.completed,false);
});
test("the PEF-only variant does not change the underlying catalogue assignment",async t=>{
  const p=await open(t,"qcase","064");
  await p.keyboard.press("F4");
  await p.selectOption("#mut-variant","mutui-pef-only");
  assert.equal((await state(p)).p.flow.task,null);
  await p.selectOption("#mut-variant","");
  const current=(await state(p)).p;
  assert.deepEqual([current.key,current.flow.status,current.flow.task],["mutui-064","archive","7810064"]);
});
test("finding a different assignment and coming back restores the original unsaved loan",async t=>{
  const p=await open(t,"loan","002");
  await p.fill('[data-bind="da_04"]',"135.900");
  await guide(p,"qsearch");
  await p.fill("#mut-query","7810005");
  await openTask(p);
  assert.equal((await state(p)).p.key,"mutui-005");
  await go(p,"qsearch");
  await p.fill("#mut-query","7810002");
  await openTask(p);
  await go(p,"data");await go(p,"loan");
  assert.equal(await p.inputValue('[data-bind="da_04"]'),"135.900");
  assert.equal((await state(p)).values.da_04,"122.000");
});

test("document-specific previews separate identity, income and mortgage figures",async t=>{
  const page=await open(t,"documents","001");
  const x=(await state(page)).p;
  for (const [name,needle] of [["Documento di identità","Codice fiscale"],["Redditi PF","Reddito annuo netto"],
      ["Domanda Fondo prima casa","Quota richiesta"],["ISEE","Componenti nucleo"]]) {
    await page.locator(".gd-file[aria-label*='"+name+"']").first().click();
    await page.waitForSelector(".pv-view:not([data-empty])");
    const text=await page.locator(".pv-sheet").innerText();
    assert.ok(text.includes(needle),name);
    assert.ok(text.includes(x.flow.sourcePeople[0].ndg));
    assert.doesNotMatch(text,/undefined|NaN|\bnull\b/);
    if(name==="Documento di identità")assert.doesNotMatch(text,/Tasso|Istruttoria|Rata/);
    await page.click(".gd-indietro");
  }
});

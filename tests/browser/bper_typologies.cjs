// One practice per real typology (tests/test_bper_typologies.py): its list row shows the Tipo code with its long name
// beside the pointer, the evidence codes, the state and the phase; its detail header shows the practice type.
// Run like bper_simulator.cjs: a server at BPER_TEST_URL, Playwright from PLAYWRIGHT_MODULE.
const { before, after, test } = require('node:test');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const base = process.env.BPER_TEST_URL || 'http://127.0.0.1:8765';
const BROKER = 'BPI Mutui / Med. Creditizi';
// key: [code, long name, header type, evidence, state, phase]
const OBSERVED = {
    'tip-01': ['BMB', 'BPI Mutui Origination Bstore', 'BPI Mutui', 'B', 'LAV', 'VEP'],
    'tip-05': ['BMB', 'BPI Mutui Origination Bstore', 'BPI Mutui', 'B V', 'APP', ''],
    'tip-08': ['BMB', 'BPI Mutui Origination Bstore', 'BPI Mutui', 'BC', 'ABB', 'IST'],
    'tip-09': ['BMB', 'BPI Mutui Origination Bstore', BROKER, 'BM', 'ABB', 'IST'],
    'tip-10': ['BMM', 'BPI Mutui Mediatori Creditizi', BROKER, '', 'APP', ''],
    'tip-12': ['BMS', 'BPI Mutui Standard', 'BPI Mutui', '', 'LAV', 'PRO'],
};
let browser;

before(async () => { browser = await chromium.launch({ channel: 'chrome' }); });
after(async () => { await browser?.close(); });

async function open(t, key, step) {
    const page = await browser.newPage({ viewport: { width: 1283, height: 897 } });
    t.after(() => page.close());
    const url = new URL(base);
    url.search = `?practice=${encodeURIComponent(key)}`;
    url.hash = String(step);
    await page.goto(url.href);
    await page.locator('#frame[data-ready]').waitFor({ timeout: 8000 });
    return page;
}

for (const [key, [code, name, kind, evidence, state, phase]] of Object.entries(OBSERVED)) {
    test(`${key}: the list row shows ${code} ${evidence || '(no evidence)'} ${state} ${phase || '(no phase)'}`, async t => {
        const page = await open(t, key, 1);
        await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('Home');
        const cell = field => page.locator(`.bl-scroll [data-field="${field}"]`).first().innerText();
        assert.deepEqual([await cell('tipo'), await cell('stato'), await cell('fase')], [code, state, phase]);
        await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('End');
        const codes = await page.locator('.bl-scroll .bl-codes').first().evaluate(node =>
            [...node.querySelectorAll('.bl-mark')].map(mark => mark.textContent).filter(Boolean).join(' '));
        assert.equal(codes, evidence);
    });

    test(`${key}: pointing at ${code} shows «${name}»`, async t => {
        const page = await open(t, key, 1);
        await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('Home');
        await page.locator('.bl-scroll [data-field="tipo"]').first().hover();
        await page.locator('.bl-hint').waitFor({ timeout: 3000 });
        assert.equal(await page.locator('.bl-hint').innerText(), name);
    });

    test(`${key}: the detail header shows the practice type «${kind}»`, async t => {
        const page = await open(t, key, 4);
        assert.equal(await page.locator('.pd-context [data-field="tipo"]').innerText(), kind);
    });
}

// Each evidence code has its own tooltip (the lead's screens of 27/11/2026); only B's is the extracted field.
const MARKS = [
    ['tip-05', 'B', 'Origination BSTORE', true],
    ['tip-05', 'V', 'Prodotto Voucher', false],
    ['tip-08', 'BC', 'Origination BSTORE Comparatori', false],
    ['tip-09', 'BM', 'Origination BSTORE Mediatori', false],
];
for (const [key, mark, text, field] of MARKS) {
    test(`${key}: pointing at ${mark} shows «${text}»${field ? ' as the B tooltip field' : ', which is no field'}`, async t => {
        const page = await open(t, key, 1);
        await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('End');
        await page.locator('.bl-scroll .bl-mark', { hasText: new RegExp(`^${mark}$`) }).first().hover();
        const tooltip = page.locator('#bper-evidence-tooltip');
        await tooltip.waitFor({ timeout: 3000 });
        assert.equal(await tooltip.innerText(), text);
        assert.equal(await tooltip.getAttribute('data-field'), field ? 'tooltip_evidenze_b' : null);
    });
}

// Note a Istruttoria (the lead's screens of 27/11/2026, docs/guida-pef.md 4.5): its note starts with the request note
// and goes on with "Note BPI Mutui:"; the active tab and the box title tell it from Note da Richiesta, and no
// extracted field is on it.
test('the Note a Istruttoria tab opens its own page, which carries no extracted field', async t => {
    const page = await open(t, 'tip-01', 9);
    const request = await page.locator('[data-field="note_della_richiesta"]').innerText();
    await page.locator('.pd-worktabs').getByRole('button', { name: 'Note a Istruttoria' }).click();
    const panel = page.locator('[data-panel="istruttoria"]');
    await panel.waitFor({ timeout: 4000 });
    assert.equal(await page.locator('.pd-worktabs .pd-selected-tab').innerText(), 'Note a Istruttoria');
    const titles = await panel.locator('.pd-bar').allInnerTexts();
    assert.deepEqual(titles.slice(0, 2).map(s => s.trim()), ['Precedente nota all\'Istruttoria', 'Nota all\'istruttoria']);
    const note = await panel.locator('.ni-body').innerText();
    assert.ok(note.startsWith(request.split('\n')[0]), 'the note starts with the request note');
    assert.ok(note.includes('Note BPI Mutui:'), 'and goes on with the BPI Mutui notes');
    assert.equal(await panel.locator('[data-field]').count(), 0);
    assert.equal(await page.locator('[data-field="note_della_richiesta"]').isVisible(), false);
});

test('Note da Richiesta brings the request note back after Note a Istruttoria', async t => {
    const page = await open(t, 'tip-01', 9);
    await page.locator('.pd-worktabs').getByRole('button', { name: 'Note a Istruttoria' }).click();
    await page.locator('[data-panel="istruttoria"]').waitFor({ timeout: 4000 });
    await page.locator('.pd-worktabs').getByRole('button', { name: 'Note da Richiesta' }).click();
    await page.locator('[data-field="note_della_richiesta"]').waitFor({ timeout: 4000 });
    assert.equal(await page.locator('[data-panel="istruttoria"]').isVisible(), false);
});

// The row menu decides how the practice opens (docs/guida-pef.md 7.4, owner's decision of 28/11/2026): Avvia
// Lavorazione works it (buttons enabled, a gear on the tab), Visualizza Pratica only shows it (buttons greyed, an eye).
async function fromMenu(t, key, item) {
    const page = await open(t, key, 1);
    await page.locator('.bl-scroll .bl-kebab').first().click();
    await page.getByRole('menuitem', { name: item }).click();
    await page.locator('#detail-view .pd-subjects').waitFor({ timeout: 15000 });
    return page;
}

test('the row menu has six items, Assegna between Sospendi and Abbandona', async t => {
    const page = await open(t, 'tip-12', 1);
    await page.locator('.bl-scroll .bl-kebab').first().click();
    await page.getByRole('menuitem').first().waitFor({ timeout: 3000 });
    assert.deepEqual(await page.getByRole('menuitem').allInnerTexts(),
        ['Avvia Lavorazione', 'Visualizza Pratica', 'Monitoraggio Pratica', 'Sospendi', 'Assegna', 'Abbandona']);
});

for (const [item, mode, disabled, icon] of [
    ['Avvia Lavorazione', 'lavorazione', 'false', '.pef-gear'], ['Visualizza Pratica', 'visualizzazione', 'true', '.pef-eye']]) {
    test(`${item} opens the practice in ${mode}`, async t => {
        const page = await fromMenu(t, 'tip-12', item);
        assert.equal(await page.locator('#detail-view').getAttribute('data-mode'), mode);
        const next = page.locator('#detail-view').getByRole('button', { name: /Avvia Step Succ/ });
        assert.equal(await next.first().getAttribute('aria-disabled'), disabled);
        assert.equal(await page.locator(`#practice-tab ${icon}`).isVisible(), true);
    });
}

// Legenda Icone and Applicazione Filtro (the lead's screens of 27/11/2026, docs/guida-pef.md 2.2-2.5).
test('Legenda Icone opens a dialog with the 53 icons of the real legend, and closes', async t => {
    const page = await open(t, 'tip-05', 1);
    await page.getByRole('button', { name: 'Legenda Icone' }).click();
    const dialog = page.getByRole('dialog', { name: 'Legenda Icone' });
    await dialog.waitFor({ timeout: 3000 });
    const rows = await dialog.locator('tbody tr').allInnerTexts();
    assert.equal(rows.length, 53);
    assert.ok(rows.some(r => r.includes('Prodotto Voucher')) && rows.some(r => r.includes('Offerta Fuori Sede')));
    await dialog.getByRole('button', { name: 'Chiudi' }).click();
    assert.equal(await page.getByRole('dialog').count(), 0);
});

for (const [column, title, count, first] of [['Tipo', 'Tipo Pratica', 14, 'Nuova/Modifica'],
    ['Stato', 'Stato di lavorazione della Pratica', 6, 'In Lavorazione'],
    ['Fase', 'Fase in cui è la Pratica', 9, 'Verifica Preliminare'],
    ['Evidenze', 'Evidenze Pratica', 56, 'Allegati per Fideiussioni o Finanziamenti']]) {
    test(`the ${column} filter opens Applicazione Filtro with its ${count} real values`, async t => {
        const page = await open(t, 'tip-05', 1);
        const bar = page.getByRole('scrollbar', { name: /Scorri le colonne/ });
        await bar.press(column === 'Evidenze' ? 'End' : 'Home');
        await page.getByRole('button', { name: 'Filtra ' + column }).first().click();
        const dialog = page.getByRole('dialog', { name: 'Applicazione Filtro' });
        await dialog.waitFor({ timeout: 3000 });
        assert.equal(await dialog.locator('h3').innerText(), title);
        const labels = await dialog.locator('label').allInnerTexts();
        assert.deepEqual([labels.length, labels[0].trim()], [count, first]);
    });
}

test('a Stato filter without the row\'s state hides it and counts 0 results', async t => {
    const page = await open(t, 'tip-05', 1);
    await page.getByRole('button', { name: 'Filtra Stato' }).first().click();
    const dialog = page.getByRole('dialog', { name: 'Applicazione Filtro' });
    await dialog.getByLabel('In Lavorazione').check();
    await dialog.getByRole('button', { name: 'APPLICA FILTRO' }).click();
    assert.equal(await page.locator('.bl-result-count').innerText(), '0 risultati');
    assert.equal(await page.locator('.bl-scroll tbody tr').first().isVisible(), false);
});

// The selection checkbox is on approved rows and on worked rows past Istruttoria (docs/guida-pef.md 3.3); a ticked
// row fills RICHIEDI STAMPE; an abandoned row shows a bubble after its state.
for (const [key, has] of [['tip-03', true], ['tip-02', true], ['tip-12', true], ['tip-04', false], ['tip-01', false]]) {
    test(`${key}: the row ${has ? 'has' : 'has no'} selection checkbox`, async t => {
        const page = await open(t, key, 1);
        await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('Home');
        assert.equal(await page.locator('.bl-scroll tbody .bl-select').count(), has ? 1 : 0);
    });
}

test('ticking a row fills RICHIEDI STAMPE', async t => {
    const page = await open(t, 'tip-03', 1);
    await page.getByRole('scrollbar', { name: /Scorri le colonne/ }).press('Home');
    const prints = page.locator('.bl-prints');
    assert.equal(await prints.evaluate(node => node.classList.contains('bl-active')), false);
    await page.locator('.bl-scroll tbody .bl-select').check();
    assert.equal(await prints.evaluate(node => node.classList.contains('bl-active')), true);
});

for (const [key, has] of [['tip-04', true], ['tip-03', false], ['tip-01', false]]) {
    test(`${key}: the state cell ${has ? 'shows' : 'shows no'} bubble after it`, async t => {
        const page = await open(t, key, 1);
        assert.equal(await page.locator('.bl-scroll [data-field="stato"] .bl-state-note').count(), has ? 1 : 0);
    });
}

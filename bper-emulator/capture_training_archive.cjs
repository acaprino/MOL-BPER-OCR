// Capture multi-geometry synthetic training & validation screens from a running BPER simulator server.
//
//   node bper-emulator/capture_training_archive.cjs --url http://127.0.0.1:8765 --out DIR
//        --practices k1,k2,... [--native-hd | --reference-practices k1,k2,...]
//        [--window-shape [--viewport WxH] [--scale F] [--home] [--scroll-bottom]]
//
// --window-shape captures only the wide PEF states (no Scheda Privati, no reference) for the window-shape test set
// (tools/window_shape_corpus.py): the browser lays the page out natively at --viewport (CSS px, default 1912x1012)
// with device scale factor --scale (default 1), so the PNG is viewport x scale pixels. --home adds the application's
// Home page once, as it opens with no practice: a page outside the nine catalogue views that the router must reject.
// A tooltip state the window cannot show whole is left out and listed under `dropped` in shard.json. --scroll-bottom
// (training captures) adds every state again with the page scrolled to its bottom, where the window scrolls it.
//
// Captures per practice:
//   - wide (1912 x 1012, native scale with --native-hd): elenco base, Tipo hover (tooltip_descrizione_bmb),
//     B evidence hover (tooltip_evidenze_b), non-B evidence hover distractor (V/BM/BC), soggetti (8-col and 10-col),
//     gestione-fidi base + tooltips (steps 6-8), note da richiesta, and Note a Istruttoria distractor.
//   - reference (842 x 617, ?capture=1): canonical availableSteps for practices in --reference-practices.
//   - scheda-privati (1920 x 945): every state in practice.schedaStates when practice.scheda is present.
//
// Uses the real browser DOM visibility & occlusion judge (same rules as audit_truth.cjs) so clipped or occluded
// fields are marked PARZIALE (masked as IGNORE during training) rather than corrupting labels.
'use strict';

const fsp = require('node:fs/promises');
const path = require('node:path');
const { parseArgs } = require('node:util');
const { readFields, SCHEDA_BINDS_SOURCE } = require('./audit_truth.cjs');

const WIDE_VIEWPORT = { width: 1912, height: 1012 };
const WIDE_CSS_ZOOM = '1.242'; // 1.38 native scale * 0.9 browser zoom (matches real 1912px archive lots)
const REF_VIEWPORT = { width: 842, height: 617 };
const SCHEDA_VIEWPORT = { width: 1920, height: 945 };

const FINANCIAL_TOOLTIPS = [
    'tooltip_descrizione_m_consap',
    'tooltip_descrizione_consap_dr_bis',
    'tooltip_descrizione_ipoteca',
];
const SUBJECT_SLOTS = [1, 2, 3, 4].flatMap(n => [`ndg_${n}`, `denominazione_${n}`, `ruolo_${n}`]);
const SCHEDA_TOP_FIELDS = [
    'ndg', 'denominazione', 'ultima_validazione_scheda', 'professione_principale', 'dal',
    'numero_mensilita', 'retribuzione_annua_netta', 'tipo_contratto',
    'datore_di_lavoro_anagrafica', 'rating_ufficiale', 'score_cgs',
];
const SCHEDA_BOTTOM_FIELDS = [
    'datore_di_lavoro_anagrafica', 'rating_ufficiale', 'score_cgs',
    'nr_altri_componenti_nucleo', 'di_cui_percepiscono_reddito', 'importo_totale_annuo_nucleo',
    'note_scheda_privati',
];

async function settle(page) {
    await page.evaluate(async () => {
        await document.fonts.ready;
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
}

function normalizeValue(text) {
    return String(text ?? '').replace(/\s+/g, ' ').trim();
}

function filterStatedRows(rows, stated, override = {}) {
    if (!stated) return rows;
    const overrideKeys = new Set(Object.keys(override));
    return rows.filter(r => stated.has(r.field) || overrideKeys.has(r.field));
}

function buildRowsFromDom(domFields, { includeEmpty = [], override = {} } = {}) {
    // Row 0 = header/list/scheda/tooltip; Row 1 = first table row (FIDI contract, ADR 0023 & audit_truth.cjs:205).
    const byField = new Map();
    for (const item of domFields) {
        if (item.row > 1) continue;
        const prev = byField.get(item.field);
        if (!prev || (prev.status === 'invisible' && item.status !== 'invisible')) {
            byField.set(item.field, item);
        }
    }
    const rows = new Map();
    for (const [field, item] of byField.entries()) {
        if (item.status === 'invisible') continue;
        const text = field === 'note_scheda_privati' || field === 'note_della_richiesta'
            ? String(item.text ?? '').trim() : normalizeValue(item.text);
        if (item.status === 'visible') {
            if (text) rows.set(field, { field, value: text, outcome: 'TRASCRITTO' });
            else if (includeEmpty.includes(field)) rows.set(field, { field, value: '', outcome: 'VUOTO' });
        } else if (item.status === 'clipped' && text) {
            rows.set(field, { field, value: text, outcome: 'PARZIALE' });
        }
    }
    for (const field of includeEmpty) {
        if (!rows.has(field)) rows.set(field, { field, value: '', outcome: 'VUOTO' });
    }
    for (const [field, spec] of Object.entries(override)) {
        if (spec === null) rows.delete(field);
        else rows.set(field, { field, ...spec });
    }
    return [...rows.values()];
}

async function waitStep(page, key, step, wideZoom = null) {
    await page.waitForFunction(({ key, step }) =>
        document.querySelector('#frame[data-ready]') &&
        document.querySelector('#practice')?.value === key &&
        document.querySelector('#screen')?.value === String(step) &&
        document.getElementById('original')?.hidden,
    { key, step });
    if (wideZoom) {
        await page.evaluate(z => {
            const frame = document.getElementById('frame');
            if (frame) frame.style.setProperty('--zoom', z);
        }, wideZoom);
    }
}

async function saveShot(page, outDir, practiceKey, counters, { pageName, variant, geometry, kind, scheda = false, includeEmpty = [], override = {}, stated = null }) {
    const idx = (counters[pageName] = (counters[pageName] || 0) + 1);
    const numero = String(idx).padStart(2, '0');
    const stem = `${pageName}-${numero}`;
    const relImg = `pratiche/${practiceKey}/${stem}.png`;
    const relTxt = `texts/${practiceKey}/${stem}.txt`;
    const imgPath = path.join(outDir, relImg);
    const txtPath = path.join(outDir, relTxt);
    await fsp.mkdir(path.dirname(imgPath), { recursive: true });
    await fsp.mkdir(path.dirname(txtPath), { recursive: true });
    const dom = await page.evaluate(s => window.__readFields(s), scheda);
    const rows = filterStatedRows(buildRowsFromDom(dom.fields, { includeEmpty, override }), stated, override);
    await page.screenshot({ path: imgPath });
    await fsp.writeFile(txtPath, dom.pageText, 'utf8');
    const size = page.viewportSize() || await page.evaluate(() => ({ width: Math.round(innerWidth * devicePixelRatio), height: Math.round(innerHeight * devicePixelRatio) }));
    return {
        screen: `${practiceKey}/${stem}`,
        practice: practiceKey,
        page: pageName,
        numero,
        variant,
        file: relImg,
        text_file: relTxt,
        width: size.width,
        height: size.height,
        geometry,
        kind,
        rows,
    };
}

async function installReader(page) {
    await page.addInitScript(`(() => {
        ${SCHEDA_BINDS_SOURCE}
        const _readFields = ${readFields.toString()};
        window.__readFields = scheda => ({
            fields: _readFields(scheda),
            pageText: document.body.innerText || '',
        });
    })();`);
}

// Window-shape mode: a short window scrolls #stage, and the hash steps keep that scroll. Each step opens at the top,
// as a page the operator opens does. With --scroll-bottom each state is also captured with #stage scrolled to its
// bottom, the other end the operator reaches, wherever the stage scrolls at all.
async function stageToTop(page) {
    await page.evaluate(() => document.getElementById('stage')?.scrollTo(0, 0));
}

// Scrolls #stage to `position`; false for the bottom of a stage that does not scroll, a state the window has once.
async function placeStage(page, position) {
    return page.evaluate(position => {
        const stage = document.getElementById('stage');
        if (!stage) return position === 'top';
        stage.scrollTo(0, position === 'top' ? 0 : stage.scrollHeight);
        return position === 'top' || stage.scrollTop > 0;
    }, position);
}

// Whether a hover left #stage at its bottom: Playwright scrolls a hovered cell into view when it is off screen.
async function stageAtBottom(page) {
    return page.evaluate(() => {
        const stage = document.getElementById('stage');
        return Boolean(stage) && stage.scrollTop > 0 && stage.scrollTop >= stage.scrollHeight - stage.clientHeight - 1;
    });
}

// Window-shape mode: a tooltip state is labelled only if its tooltip is on screen from top to bottom and starts on
// screen. Its right edge may pass the window's: the evidence tooltip does so at the trained 1912 x 1012 too.
// Returns null when it is, else the box that kept it off screen.
async function offScreenBox(page, selector) {
    const box = await page.evaluate(sel => {
        const node = document.querySelector(sel);
        if (!node || node.hidden) return { hidden: true };
        const r = node.getBoundingClientRect();
        return { top: r.top, left: r.left, bottom: r.bottom, right: r.right, width: innerWidth, height: innerHeight };
    }, selector);
    const off = box.hidden || box.top < -1 || box.left < -1 || box.bottom > box.height + 1 || box.left >= box.width;
    return off ? box : null;
}

// `dropped` (window-shape mode) receives the tooltip states this window cannot show, with the box that ruled each out:
// they are not captured, and the corpus check reads them instead of finding a state missing. Each record carries
// `scroll`, the stage position it was captured at.
async function captureWidePractice(page, baseUrl, practice, outDir, counters, records, nativeHD, windowShape = false, dropped = [], scrollBottom = false) {
    const key = practice.key;
    const zoom = nativeHD ? null : WIDE_CSS_ZOOM;
    const positions = windowShape && scrollBottom ? ['top', 'bottom'] : ['top'];
    let position = 'top';
    // The pass's stage position; false when the bottom pass meets a stage that does not scroll.
    const place = async () => !windowShape || placeStage(page, position);
    const shoot = async options => {
        const record = await saveShot(page, outDir, key, counters, options);
        records.push(windowShape ? { ...record, scroll: position } : record);
    };
    const shown = async (selector, kind) => {
        if (!windowShape) return true;
        let box = await offScreenBox(page, selector);
        if (!box && position === 'bottom' && !await stageAtBottom(page)) box = { scrolledAway: true };
        if (box) dropped.push({ practice: key, kind, scroll: position, selector, box });
        return !box;
    };
    const makeUrl = step => {
        const u = new URL(baseUrl);
        u.searchParams.set('practice', key);
        u.searchParams.set('loading', 'off');
        // Same URL, same document: the bottom pass must reload, or it would start from the top pass's last state
        // (an open Istruttoria tab or panel) instead of the step's.
        if (position === 'bottom') u.searchParams.set('pass', 'bottom');
        u.hash = String(step);
        return u.href;
    };
    const steps = new Set(practice.availableSteps || []);
    const evidenceCodes = String(practice.evidence || '').split(/\s+/).filter(Boolean);
    const stated = Array.isArray(practice.provenance?.stated) ? new Set(practice.provenance.stated) : null;

    // 1. Elenco wide base
    for (position of steps.has(1) ? positions : []) {
        await page.goto(makeUrl(1));
        await waitStep(page, key, 1, zoom);
        await page.evaluate(() => {
            const sc = document.querySelector('#bl-results-scroll');
            if (sc) sc.scrollLeft = 0;
        });
        if (position === 'bottom' && !await place()) continue;
        await page.mouse.move(5, 5);
        await settle(page);
        await shoot({
            pageName: 'elenco', variant: '', geometry: 'wide', kind: 'elenco-base',
            includeEmpty: ['evidenze', 'tooltip_evidenze_b', 'tooltip_descrizione_bmb'],
            override: { tooltip_evidenze_b: { value: '', outcome: 'VUOTO' }, tooltip_descrizione_bmb: { value: '', outcome: 'VUOTO' } },
            stated,
        });

        // 2. Elenco wide: hover Tipo -> tooltip_descrizione_bmb
        if (practice.typeName && practice.typeName.trim()) {
            const tipoCell = page.locator('#list-view .bl-results tbody [data-field="tipo"]').first();
            if (await tipoCell.count()) {
                await tipoCell.hover();
                await page.waitForFunction(() => {
                    const h = document.querySelector('#list-view .bl-hint');
                    return h && !h.hidden && h.textContent.trim().length > 0;
                });
                await settle(page);
                const hintInfo = await page.evaluate(() => {
                    const h = document.querySelector('#list-view .bl-hint');
                    return h && !h.hidden ? h.textContent.trim() : '';
                });
                if (hintInfo && await shown('#list-view .bl-hint', 'elenco-tip-tipo')) {
                    await shoot({
                        pageName: 'elenco', variant: 'tooltip', geometry: 'wide', kind: 'elenco-tip-tipo',
                        includeEmpty: ['evidenze', 'tooltip_evidenze_b'],
                        override: {
                            tooltip_descrizione_bmb: { value: normalizeValue(hintInfo), outcome: 'TRASCRITTO' },
                            tooltip_evidenze_b: { value: '', outcome: 'VUOTO' },
                        },
                        stated,
                    });
                }
                await page.mouse.move(5, 5);
                await settle(page);
            }
        }

        // 3. Elenco wide: hover B evidence -> tooltip_evidenze_b (positive)
        if (evidenceCodes.includes('B') && practice.evidenceTooltip && practice.evidenceTooltip.trim()) {
            const markB = page.locator('#list-view .bl-evidence .bl-mark[data-mark="B"]').first();
            if (await markB.count()) {
                await markB.hover();
                await page.waitForFunction(() => {
                    const t = document.querySelector('#bper-evidence-tooltip');
                    return t && !t.hidden && t.textContent.trim().length > 0;
                });
                await settle(page);
                if (await shown('#bper-evidence-tooltip', 'elenco-tip-b')) {
                    await shoot({
                        pageName: 'elenco', variant: 'tooltip', geometry: 'wide', kind: 'elenco-tip-b',
                        includeEmpty: ['evidenze', 'tooltip_descrizione_bmb'],
                        override: { tooltip_descrizione_bmb: { value: '', outcome: 'VUOTO' } },
                        stated,
                    });
                }
                await page.mouse.move(5, 5);
                await settle(page);
            }
        }

        // 4. Elenco wide distractor: hover non-B evidence (V, BM, BC) -> tooltip_evidenze_b MUST be VUOTO
        const otherMark = ['V', 'BM', 'BC'].find(code => evidenceCodes.includes(code));
        if (otherMark) {
            const loc = page.locator(`#list-view .bl-evidence .bl-mark[data-mark="${otherMark}"]`).first();
            if (await loc.count()) {
                await loc.hover();
                await page.waitForFunction(() => {
                    const t = document.querySelector('#bper-evidence-tooltip');
                    return t && !t.hidden && t.textContent.trim().length > 0;
                });
                await settle(page);
                const kind = `elenco-distractor-${otherMark.toLowerCase()}`;
                if (await shown('#bper-evidence-tooltip', kind)) {
                    await shoot({
                        pageName: 'elenco', variant: 'tooltip', geometry: 'wide', kind,
                        includeEmpty: ['evidenze', 'tooltip_evidenze_b', 'tooltip_descrizione_bmb'],
                        override: {
                            tooltip_evidenze_b: { value: '', outcome: 'VUOTO' },
                            tooltip_descrizione_bmb: { value: '', outcome: 'VUOTO' },
                        },
                        stated,
                    });
                }
                await page.mouse.move(5, 5);
                await settle(page);
            }
        }
    }

    // At native HD, capture the extended table at its actual scroll position.
    for (position of nativeHD && steps.has(2) ? positions : []) {
        // A training capture reloads per pass; step 2 is the Elenco scrolled right, reached from step 1 as the test set
        // reached it (a fresh load at #2 does not always settle where the whole table fits, as at zoom 90 %).
        if (scrollBottom) {
            await page.goto(makeUrl(1));
            await waitStep(page, key, 1, zoom);
        }
        await page.goto(makeUrl(2));
        try {
            await waitStep(page, key, 2);
        } catch (error) {
            // In the training capture some practices at zoom 90 % never settle on step 2 (cause not established): the
            // state is recorded as dropped rather than failing the shard. Any other capture still fails loudly.
            if (!scrollBottom || error.name !== 'TimeoutError') throw error;
            const screen = await page.evaluate(() => document.querySelector('#screen')?.value ?? null);
            dropped.push({ practice: key, kind: 'elenco-esteso', scroll: position, selector: '#screen', box: { unsettled: true, screen } });
            continue;
        }
        if (!await place()) continue;
        await page.mouse.move(5, 5);
        await settle(page);
        await shoot({ pageName: 'elenco', variant: 'destra', geometry: 'wide', kind: 'elenco-esteso', stated });
    }

    // 5. Soggetti wide (8 columns) + 10 columns from Istruttoria
    for (position of steps.has(4) ? positions : []) {
        await page.goto(makeUrl(4));
        await waitStep(page, key, 4, zoom);
        if (!await place()) continue;
        await settle(page);
        await shoot({ pageName: 'soggetti', variant: '', geometry: 'wide', kind: 'soggetti-8col', includeEmpty: SUBJECT_SLOTS, stated });
        const openedIst = async () => {
            const istBtn = page.locator('[data-group="IST"]').first();
            if (await istBtn.count() && await istBtn.isVisible()) {
                const navSogg = page.locator('[data-nav="IST.soggetti"]').first();
                if (!(await navSogg.count() && await navSogg.isVisible())) {
                    await istBtn.click();
                    await settle(page);
                }
                if (await navSogg.count() && await navSogg.isVisible() && (await navSogg.getAttribute('aria-disabled')) !== 'true') {
                    await navSogg.click();
                    return true;
                }
            }
            const seg = page.locator('[data-nav="VEP.segnalazioni"]').first();
            if (await seg.count() && await seg.isVisible()) {
                await seg.click();
                await settle(page);
                const nextBtn = page.locator('[data-panel="alerts"] [data-rs="next"]').first();
                if (await nextBtn.count() && await nextBtn.isVisible()) {
                    await nextBtn.click();
                    return true;
                }
            }
            return false;
        };
        if (await openedIst()) {
            await page.waitForFunction(() => !!document.querySelector('[data-panel="subjects"][data-under="IST"]:not([hidden])'));
            if (!await place()) continue;
            await settle(page);
            await shoot({ pageName: 'soggetti', variant: '', geometry: 'wide', kind: 'soggetti-10col', includeEmpty: SUBJECT_SLOTS, stated });
        }
    }

    // 6. Gestione Fidi wide (step 5 + available tooltips 6, 7, 8)
    for (const step of [5, 6, 7, 8]) {
        for (position of steps.has(step) ? positions : []) {
            await page.goto(makeUrl(step));
            await waitStep(page, key, step, zoom);
            if (!await place()) continue;
            if (step >= 6) {
                await page.waitForFunction(() => {
                    const t = document.querySelector('#pd-tip');
                    return t && !t.hidden && t.textContent.trim().length > 0;
                });
                // A hovered cell is on screen: in a short window the operator scrolls its row, and the tooltip, into
                // view. The bottom pass keeps the stage at its bottom instead, and drops a tooltip that is off screen.
                if (windowShape && position === 'top') await page.locator('#pd-tip').scrollIntoViewIfNeeded();
            }
            await settle(page);
            const kind = step === 5 ? 'fidi-base' : `fidi-tip-${step}`;
            if (step >= 6 && !await shown('#pd-tip', kind)) continue;
            await shoot({
                pageName: 'gestione-fidi',
                variant: step >= 6 ? 'tooltip' : '',
                geometry: 'wide',
                kind,
                includeEmpty: FINANCIAL_TOOLTIPS,
                stated,
            });
        }
    }

    // 7. Note da Richiesta (step 9) + Note a Istruttoria distractor
    for (position of steps.has(9) ? positions : []) {
        await page.goto(makeUrl(9));
        await waitStep(page, key, 9, zoom);
        if (!await place()) continue;
        // Open the native two-line preview before recording its OCR ground truth.
        await page.getByRole('button', { name: 'Nota della richiesta', exact: true }).click();
        if (position === 'bottom' && !await place()) continue;
        await page.mouse.move(5, 5);
        await settle(page);
        await shoot({ pageName: 'note', variant: '', geometry: 'wide', kind: 'note-richiesta', stated });
        const istTab = page.locator('[data-panel="tabs"] button[data-page="istruttoria"]').first();
        if (await istTab.count() && await istTab.isVisible()) {
            await istTab.click();
            await page.waitForFunction(() => !!document.querySelector('[data-panel="istruttoria"]:not([hidden])'));
            if (!await place()) continue;
            await settle(page);
            await shoot({
                pageName: 'note', variant: 'istruttoria', geometry: 'wide', kind: 'note-distractor-istruttoria',
                includeEmpty: ['note_della_richiesta'],
                override: { note_della_richiesta: { value: '', outcome: 'VUOTO' } },
                stated,
            });
        }
    }
}

// The Home page as a fresh session opens it (?loading=off skips its 7 s dashboard wait): it shows no practice, so
// one capture per run stands for every practice. Its record has no practice. With --scroll-bottom it is captured
// again at the bottom of a stage that scrolls.
async function captureHome(page, baseUrl, outDir, records, positions = ['top']) {
    for (const position of positions) {
        const u = new URL(baseUrl);
        u.searchParams.set('loading', 'off');
        await page.goto(u.href);
        await page.waitForFunction(() =>
            document.querySelector('#frame[data-ready]') &&
            document.getElementById('home-view')?.hidden === false &&
            document.querySelector('#home-view .hm-summaries')?.hidden === false);
        if (position === 'bottom' && !await placeStage(page, position)) continue;
        await page.mouse.move(5, 5);
        await settle(page);
        const counters = { home: position === 'top' ? 0 : 1 };
        const record = await saveShot(page, outDir, 'home', counters, { pageName: 'home', variant: '', geometry: 'wide', kind: 'home' });
        records.push({ ...record, practice: null, scroll: position });
    }
}

function parseViewport(text) {
    const match = /^(\d+)x(\d+)$/.exec(text);
    if (!match) throw new Error('Not a viewport (WIDTHxHEIGHT): ' + text);
    return { width: Number(match[1]), height: Number(match[2]) };
}

async function captureReferencePractice(page, baseUrl, practice, outDir, counters, records) {
    const key = practice.key;
    const stated = Array.isArray(practice.provenance?.stated) ? new Set(practice.provenance.stated) : null;
    await page.setViewportSize(REF_VIEWPORT);
    for (const step of (practice.availableSteps || [])) {
        const u = new URL(baseUrl);
        u.searchParams.set('practice', key);
        u.searchParams.set('capture', '1');
        u.searchParams.set('loading', 'off');
        u.hash = String(step);
        await page.goto(u.href);
        await waitStep(page, key, step);
        if (step === 3) {
            await page.waitForFunction(() => {
                const t = document.querySelector('#bper-evidence-tooltip');
                return t && !t.hidden;
            });
        } else if (step >= 6 && step <= 8) {
            await page.waitForFunction(() => {
                const t = document.querySelector('#pd-tip');
                return t && !t.hidden;
            });
        }
        await settle(page);
        const meta = step <= 3
            ? { pageName: 'elenco', variant: step === 3 ? 'tooltip' : '', includeEmpty: ['evidenze', 'tooltip_evidenze_b'] }
            : step === 4
                ? { pageName: 'soggetti', variant: '', includeEmpty: SUBJECT_SLOTS }
                : step <= 8
                    ? { pageName: 'gestione-fidi', variant: step >= 6 ? 'tooltip' : '', includeEmpty: FINANCIAL_TOOLTIPS }
                    : { pageName: 'note', variant: '', includeEmpty: [] };
        records.push(await saveShot(page, outDir, key, counters, {
            ...meta,
            geometry: 'reference',
            kind: `ref-step-${step}`,
            stated,
        }));
    }
}

async function captureSchedaPractice(page, baseUrl, practice, outDir, counters, records) {
    if (!practice.scheda || !Array.isArray(practice.schedaStates) || !practice.schedaStates.length) return;
    const stated = Array.isArray(practice.provenance?.stated) ? new Set(practice.provenance.stated) : null;
    await page.setViewportSize(SCHEDA_VIEWPORT);
    try {
        for (const state of practice.schedaStates) {
            const u = new URL('/schede/SchedaPrivati/', baseUrl);
            u.searchParams.set('practice', practice.key);
            u.searchParams.set('scroll', String(state.scroll));
            u.searchParams.set('noteScroll', String(state.noteScroll));
            u.hash = `/schede/${encodeURIComponent(practice.scheda.ndg)}/${encodeURIComponent(practice.scheda.schedaId)}`;
            await page.goto(u.href);
            await page.waitForFunction(ndg =>
                document.body?.dataset.ready === 'true' &&
                document.querySelector('[data-bind="ndg"]')?.textContent === ndg,
            practice.scheda.ndg);
            await settle(page);
            const isTop = state.name === 'scheda-privati-01';
            const expectedFields = isTop ? SCHEDA_TOP_FIELDS : SCHEDA_BOTTOM_FIELDS;
            // Only keep fields belonging to this scroll band (top vs bottom) + explicitly include visible empties.
            const dom = await page.evaluate(() => window.__readFields(true));
            const filteredFields = dom.fields.filter(item => expectedFields.includes(item.field));
            const visibleInBand = filteredFields.filter(item => item.status === 'visible').map(item => item.field);
            const idx = (counters['scheda-privati'] = (counters['scheda-privati'] || 0) + 1);
            const numero = String(idx).padStart(2, '0');
            const stem = `scheda-privati-${numero}`;
            const relImg = `pratiche/${practice.key}/${stem}.png`;
            const relTxt = `texts/${practice.key}/${stem}.txt`;
            const imgPath = path.join(outDir, relImg);
            const txtPath = path.join(outDir, relTxt);
            await fsp.mkdir(path.dirname(imgPath), { recursive: true });
            await fsp.mkdir(path.dirname(txtPath), { recursive: true });
            await page.screenshot({ path: imgPath });
            await fsp.writeFile(txtPath, dom.pageText, 'utf8');
            records.push({
                screen: `${practice.key}/${stem}`,
                practice: practice.key,
                page: 'scheda-privati',
                numero,
                variant: '',
                file: relImg,
                text_file: relTxt,
                width: SCHEDA_VIEWPORT.width,
                height: SCHEDA_VIEWPORT.height,
                geometry: 'scheda',
                kind: state.name,
                rows: filterStatedRows(buildRowsFromDom(filteredFields, { includeEmpty: visibleInBand }), stated),
            });
        }
    } finally {
        await page.setViewportSize(REF_VIEWPORT);
    }
}

async function main() {
    const { values } = parseArgs({ options: {
        url: { type: 'string' },
        out: { type: 'string' },
        practices: { type: 'string' },
        'reference-practices': { type: 'string' },
        'native-hd': { type: 'boolean' },
        'include-test': { type: 'boolean' },
        'window-shape': { type: 'boolean' },
        viewport: { type: 'string' },
        scale: { type: 'string' },
        home: { type: 'boolean' },
        'scroll-bottom': { type: 'boolean' },
    } });
    if (!values.url || !values.out || !values.practices) {
        throw new Error('Usage: capture_training_archive.cjs --url URL --out DIR --practices k1,k2 [--reference-practices k1] [--include-test] [--window-shape [--viewport WxH] [--scale F] [--home] [--scroll-bottom]]');
    }
    const keys = values.practices.split(',').map(s => s.trim()).filter(Boolean);
    const refSet = new Set((values['reference-practices'] || '').split(',').map(s => s.trim()).filter(Boolean));
    const includeTest = Boolean(values['include-test']);
    const nativeHD = Boolean(values['native-hd']) || (!refSet.size && !includeTest);
    if (nativeHD && (refSet.size || includeTest)) {
        throw new Error('--native-hd requires synthetic practices at native viewport sizes');
    }
    const windowShape = Boolean(values['window-shape']);
    const scrollBottom = Boolean(values['scroll-bottom']);
    if (!windowShape && (values.viewport || values.scale || values.home || scrollBottom)) {
        throw new Error('--viewport, --scale, --home and --scroll-bottom belong to --window-shape');
    }
    const wideViewport = values.viewport ? parseViewport(values.viewport) : WIDE_VIEWPORT;
    const scale = values.scale ? Number(values.scale) : 1;
    if (!(scale > 0 && Number.isFinite(scale))) throw new Error('Not a device scale factor: ' + values.scale);
    const outDir = path.resolve(values.out);
    await fsp.mkdir(outDir, { recursive: true });

    const response = await fetch(new URL('/api/practices.json', values.url));
    if (!response.ok) throw new Error('Failed to fetch /api/practices.json: ' + response.status);
    const catalog = await response.json();
    const byKey = new Map(catalog.practices.map(p => [p.key, p]));
    const selected = keys.map(k => {
        const p = byKey.get(k);
        const allowed = p && (p.role === 'sintetica' || (includeTest && p.role === 'test'));
        if (!allowed) throw new Error('Unknown or disallowed practice (use --include-test for role=test): ' + k);
        return p;
    });

    const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
    const browser = await chromium.launch({
        channel: 'chrome',
        headless: true,
        args: ['--disable-gpu', '--no-sandbox'],
    });

    const records = [];
    const dropped = [];
    try {
        const widePage = await browser.newPage({ viewport: wideViewport, deviceScaleFactor: scale });
        widePage.setDefaultTimeout(12000);
        await installReader(widePage);

        const refPage = await browser.newPage({ viewport: REF_VIEWPORT, deviceScaleFactor: 1 });
        refPage.setDefaultTimeout(12000);
        await installReader(refPage);

        if (values.home) await captureHome(widePage, values.url, outDir, records, scrollBottom ? ['top', 'bottom'] : ['top']);
        for (const practice of selected) {
            const counters = {};
            await captureWidePractice(widePage, values.url, practice, outDir, counters, records, nativeHD, windowShape, dropped, scrollBottom);
            if (windowShape) continue;
            if (refSet.has(practice.key)) {
                await captureReferencePractice(refPage, values.url, practice, outDir, counters, records);
            }
            await captureSchedaPractice(refPage, values.url, practice, outDir, counters, records);
        }
    } finally {
        await browser.close();
    }

    const meta = { screens: records };
    if (windowShape) Object.assign(meta, { source: 'bper-emulator-window-shapes', viewport: wideViewport, scale, scrollBottom, dropped });
    else if (nativeHD) meta.source = 'bper-emulator-native-hd';
    await fsp.writeFile(path.join(outDir, 'shard.json'), JSON.stringify(meta, null, 2), 'utf8');
    console.log(`Captured ${records.length} screens for ${selected.length} practices in ${outDir}`);
}

if (require.main === module) {
    main().catch(err => {
        console.error(err.stack || err.message);
        process.exitCode = 1;
    });
}
module.exports = { buildRowsFromDom, filterStatedRows, waitStep };

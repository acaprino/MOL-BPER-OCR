#!/usr/bin/env node
// Capture the simulator's PEF pages at several window sizes, for the window corpus (tools/window_corpus.py).
// The page lays itself out again when its window changes size (site/app.css), so no screenshot is scaled.
//
//   node bper-emulator/capture_window_sizes.cjs --url http://127.0.0.1:8765 --out DIR [--practices 3] [--sizes LIST]
//
// A size is WIDTHxHEIGHT@SCALE. SCALE is `native` (the page's own 1.38), `capture` (?capture=1, the scale of the
// reference screenshots) or a number given to --zoom, as capture_training_archive.cjs does for the wide archive lots.
// Only practices of role `sintetica` are captured. Writes one PNG per practice, size and page, and captures.json.
'use strict';

const fsp = require('node:fs/promises');
const path = require('node:path');
const { parseArgs } = require('node:util');
const { waitStep } = require('./capture_training_archive.cjs');

const DEFAULT_SIZES = '842x617@capture,1024x700@native,1280x897@native,1600x900@native,1912x1012@1.242';
const STEPS = [1, 4, 5, 6, 7, 8, 9]; // Elenco, Soggetti, Gestione Fidi (four states), Note

function parseSize(text) {
    const match = /^(\d+)x(\d+)@(native|capture|\d+(?:\.\d+)?)$/.exec(text.trim());
    if (!match) throw new Error('Not a size (WIDTHxHEIGHT@native|capture|NUMBER): ' + text);
    return { width: Number(match[1]), height: Number(match[2]), zoom: match[3] };
}

async function main() {
    const { values } = parseArgs({ options: {
        url: { type: 'string' }, out: { type: 'string' },
        practices: { type: 'string', default: '3' }, sizes: { type: 'string', default: DEFAULT_SIZES },
    } });
    if (!values.url || !values.out) throw new Error('Usage: capture_window_sizes.cjs --url URL --out DIR [--practices N] [--sizes LIST]');
    const sizes = values.sizes.split(',').map(parseSize);
    const outDir = path.resolve(values.out);
    await fsp.mkdir(outDir, { recursive: true });

    const response = await fetch(new URL('/api/practices.json', values.url));
    if (!response.ok) throw new Error('Failed to fetch /api/practices.json: ' + response.status);
    const practices = (await response.json()).practices.filter(p => p.role === 'sintetica').slice(0, Number(values.practices));
    if (!practices.length) throw new Error('The simulator serves no practice of role sintetica');

    const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
    const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--disable-gpu', '--no-sandbox'] });
    const captures = [];
    try {
        for (const size of sizes) {
            const page = await browser.newPage({ viewport: { width: size.width, height: size.height }, deviceScaleFactor: 1 });
            page.setDefaultTimeout(12000);
            for (const practice of practices) {
                for (const step of STEPS.filter(s => (practice.availableSteps || []).includes(s))) {
                    const url = new URL(values.url);
                    url.searchParams.set('practice', practice.key);
                    url.searchParams.set('loading', 'off');
                    if (size.zoom === 'capture') url.searchParams.set('capture', '1');
                    url.hash = String(step);
                    await page.goto(url.href);
                    await waitStep(page, practice.key, step, /^\d/.test(size.zoom) ? size.zoom : null);
                    const file = `${practice.key}__${size.width}x${size.height}-${size.zoom}__s${step}.png`;
                    await page.screenshot({ path: path.join(outDir, file) });
                    captures.push({ file, practice: practice.key, role: practice.role, step,
                        viewport: [size.width, size.height], zoom: size.zoom });
                }
            }
            await page.close();
        }
    } finally {
        await browser.close();
    }
    await fsp.writeFile(path.join(outDir, 'captures.json'), JSON.stringify(captures, null, 2), 'utf8');
    console.log(`Captured ${captures.length} windows of ${practices.length} practices at ${sizes.length} sizes in ${outDir}`);
}

main().catch(error => { console.error(error.message || error); process.exit(1); });

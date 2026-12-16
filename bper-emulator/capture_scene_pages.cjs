#!/usr/bin/env node
// Capture the simulator's pages at the sizes a list asks for, for the desktop scenes (tools/desktop_scenes.py).
// A scene decides the size of its window's content first; the page is then drawn at that size, never scaled.
//
//   node bper-emulator/capture_scene_pages.cjs --url http://127.0.0.1:8765 --plan captures.json --out DIR
//
// The plan is a JSON list of {practice, page, width, height, scale}: page is a step 1-9, "home" or "ricerca";
// scale is the display scale the browser draws at (1 when absent), so the PNG is width x height times scale.
// Only practices of role `sintetica` are captured. Writes <practice>__<page>__<width>x<height>[@scale].png,
// skipping the files already there, and fails on a step the practice does not have.
'use strict';

const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const { parseArgs } = require('node:util');
const { waitStep } = require('./capture_training_archive.cjs');

const WORKERS = 4;

function scaleOf(item) {
    return item.scale || 1;
}

function fileOf(item) {
    const scale = scaleOf(item) === 1 ? '' : `@${scaleOf(item)}`;
    return `${item.practice}__${item.page}__${item.width}x${item.height}${scale}.png`;
}

async function capture(page, base, item, file) {
    const url = new URL(base);
    url.searchParams.set('loading', 'off');
    await page.setViewportSize({ width: item.width, height: item.height });
    if (item.page === 'home' || item.page === 'ricerca') {
        if (item.page === 'ricerca') url.hash = 'ricerca';
        await page.goto('about:blank');
        await page.goto(url.href);
        await page.waitForFunction(() => document.querySelector('#frame[data-ready]'));
    } else {
        url.searchParams.set('practice', item.practice);
        url.hash = String(item.page);
        await page.goto('about:blank');
        await page.goto(url.href);
        await waitStep(page, item.practice, item.page);
    }
    await page.screenshot({ path: file });
}

async function main() {
    const { values } = parseArgs({ options: { url: { type: 'string' }, plan: { type: 'string' }, out: { type: 'string' } } });
    if (!values.url || !values.plan || !values.out) throw new Error('Usage: capture_scene_pages.cjs --url URL --plan FILE --out DIR');
    const outDir = path.resolve(values.out);
    await fsp.mkdir(outDir, { recursive: true });
    const plan = JSON.parse(await fsp.readFile(values.plan, 'utf8'));

    const response = await fetch(new URL('/api/practices.json', values.url));
    if (!response.ok) throw new Error('Failed to fetch /api/practices.json: ' + response.status);
    const practices = new Map((await response.json()).practices.map(p => [p.key, p]));
    for (const item of plan) {
        const practice = practices.get(item.practice);
        if (!practice || practice.role !== 'sintetica') throw new Error('Not a synthetic practice of this simulator: ' + item.practice);
        if (typeof item.page === 'number' && !(practice.availableSteps || []).includes(item.page)) {
            throw new Error(`${item.practice} has no step ${item.page}`);
        }
    }
    const todo = plan.filter(item => !fs.existsSync(path.join(outDir, fileOf(item))));

    const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
    const launch = { headless: true, args: ['--disable-gpu', '--no-sandbox'] };
    if (process.env.CAPTURE_CHANNEL !== 'bundled') launch.channel = 'chrome';
    const browser = await chromium.launch(launch);
    let next = 0;
    try {
        await Promise.all(Array.from({ length: WORKERS }, async () => {
            const pages = new Map();  // one page per display scale: the scale belongs to the browser context
            while (next < todo.length) {
                const item = todo[next++];
                if (!pages.has(scaleOf(item))) {
                    const page = await browser.newPage({ deviceScaleFactor: scaleOf(item) });
                    page.setDefaultTimeout(20000);
                    pages.set(scaleOf(item), page);
                }
                await capture(pages.get(scaleOf(item)), values.url, item, path.join(outDir, fileOf(item)));
            }
            for (const page of pages.values()) await page.close();
        }));
    } finally {
        await browser.close();
    }
    console.log(`Captured ${todo.length} pages (${plan.length - todo.length} already there) in ${outDir}`);
}

main().catch(error => { console.error(error.message || error); process.exit(1); });

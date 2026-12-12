const { test } = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');

test('the live driver settles an expanded request note after the explicit action', async t => {
    const scratch = await fs.mkdtemp(path.join(os.tmpdir(), 'bper-live-note-'));
    t.after(() => fs.rm(scratch, { recursive: true, force: true }));
    const scenario = path.join(scratch, 'scenario.json');
    await fs.writeFile(scenario, JSON.stringify({
        geometry: { window: [1912, 1012], position: [0, 0], zoom: 1 },
        loading: false,
        dwell_ms: 0,
        steps: [{ do: 'start' }, { do: 'search', practice: 'demo' }, { do: 'open', practice: 'demo' },
            { do: 'next' }, { do: 'tab', to: 'note' }, { do: 'expand-note' }],
    }));

    const env = { ...process.env };
    if (process.getuid?.() === 0) {
        // The Modal Chrome container runs as root.
        env.CHROME_PATH = path.join(scratch, 'chrome');
        await fs.writeFile(env.CHROME_PATH, '#!/bin/sh\nexec google-chrome --no-sandbox "$@"\n', { mode: 0o700 });
    }
    const driver = path.resolve(__dirname, '../../bper-emulator/live_driver.cjs');
    const result = spawnSync(process.execPath, [driver, '--headless', '--out', scratch, '--scenario', scenario,
        '--url', process.env.BPER_TEST_URL || 'http://127.0.0.1:8765/'],
    { env, input: 'quit\n', encoding: 'utf8', timeout: 45_000 });
    assert.equal(result.status, 0, `${result.error ?? ''}\n${result.stderr}\n${result.stdout}`);
    const events = result.stdout.trim().split('\n').map(line => JSON.parse(line));
    assert.equal(events.find(event => event.event === 'done')?.ok, true, result.stdout);
    const notes = events.filter(event => event.event === 'settled' && event.state.page === 'notes');
    assert.deepEqual(notes.map(event => event.state.noteExpanded), [false, true]);
});

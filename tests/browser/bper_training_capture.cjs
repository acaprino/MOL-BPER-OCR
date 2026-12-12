const { after, before, test } = require('node:test');
const assert = require('node:assert/strict');
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');

const repo = path.resolve(__dirname, '../..');
const scratch = fs.mkdtempSync(path.join(os.tmpdir(), 'bper-train-cap-test-'));
let serverProc = null;
let serverUrl = '';

function freePort() {
    return new Promise((resolve, reject) => {
        const srv = net.createServer();
        srv.listen(0, '127.0.0.1', () => {
            const { port } = srv.address();
            srv.close(() => resolve(port));
        });
        srv.on('error', reject);
    });
}

async function waitPort(port, proc) {
    for (let i = 0; i < 100; i++) {
        if (proc.exitCode !== null) throw new Error('Simulator exited early: ' + proc.exitCode);
        const ok = await new Promise(resolve => {
            const sock = net.connect(port, '127.0.0.1', () => { sock.end(); resolve(true); });
            sock.on('error', () => resolve(false));
        });
        if (ok) return;
        await new Promise(r => setTimeout(r, 150));
    }
    throw new Error('Simulator timed out on port ' + port);
}

before(async () => {
    const port = await freePort();
    serverUrl = `http://127.0.0.1:${port}`;
    serverProc = spawn(process.env.PYTHON || 'python', [
        'bper-emulator/serve_bper_simulator.py',
        '--db', path.join(scratch, 'pratiche.sqlite3'),
        '--port', String(port),
        '--include-archive', '--include-test',
    ], { cwd: repo, stdio: 'ignore' });
    await waitPort(port, serverProc);
});

after(() => {
    if (serverProc && serverProc.exitCode === null) serverProc.kill();
    if (path.dirname(scratch) === path.resolve(os.tmpdir()) && path.basename(scratch).startsWith('bper-train-cap-test-')) {
        fs.rmSync(scratch, { recursive: true, force: true });
    }
});

function runCapture(...args) {
    return spawnSync(process.execPath, [
        'bper-emulator/capture_training_archive.cjs', '--url', serverUrl, ...args,
    ], { cwd: repo, encoding: 'utf8', timeout: 90_000 });
}

test('training capture refuses role=test practices without --include-test', () => {
    const out = path.join(scratch, 'refused-test');
    const res = runCapture('--out', out, '--practices', 'arch-51792073');
    assert.notEqual(res.status, 0);
    assert.match(res.stderr, /--include-test/i);
});

test('training capture allows role=test with --include-test and filters rows by provenance.stated', () => {
    const out = path.join(scratch, 'allowed-test');
    const res = runCapture('--out', out, '--practices', 'arch-51792073', '--include-test');
    assert.equal(res.status, 0, res.stderr);
    const shard = JSON.parse(fs.readFileSync(path.join(out, 'shard.json'), 'utf8'));
    assert.ok(shard.screens.length >= 1);
    // arch-51792073 only states 7 elenco fields; unstated fields like filiale_relazione must not appear.
    const allFields = new Set(shard.screens.flatMap(s => s.rows.map(r => r.field)));
    assert.ok(allFields.has('ndg'));
    assert.ok(!allFields.has('filiale_relazione'));
});

test('native HD captures include the expanded request note', () => {
    const out = path.join(scratch, 'native-note');
    const result = runCapture('--out', out, '--practices', 'demo', '--native-hd');
    assert.equal(result.status, 0, result.stderr);
    const shard = JSON.parse(fs.readFileSync(path.join(out, 'shard.json'), 'utf8'));
    assert.equal(shard.source, 'bper-emulator-native-hd');
    const screen = shard.screens.find(item => item.kind === 'note-richiesta');
    assert.ok(screen, 'expected a native note screenshot');
    const field = screen.rows.find(item => item.field === 'note_della_richiesta');
    assert.equal(field?.outcome, 'TRASCRITTO');
    assert.ok(field.value.split('\n').length > 2);
});

test('filterStatedRows removes unstated blank scheda fields while keeping stated and override fields', () => {
    const { filterStatedRows } = require(path.join(repo, 'bper-emulator/capture_training_archive.cjs'));
    const rows = [
        { field: 'ndg', value: '12345678', outcome: 'TRASCRITTO' },
        { field: 'dal', value: '', outcome: 'VUOTO' },
        { field: 'note_della_richiesta', value: '', outcome: 'VUOTO' },
    ];
    const filtered = filterStatedRows(rows, new Set(['ndg']), { note_della_richiesta: { value: '', outcome: 'VUOTO' } });
    assert.deepEqual(filtered.map(r => r.field), ['ndg', 'note_della_richiesta']);
});

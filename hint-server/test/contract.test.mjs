// Hint service contract tests (decision C): the hint service may only choose from the server-provided
// permittedDirections and holds no movement rules. Run with: node --test test/   (from hint-server/)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
// The in-process tests below exercise success mode whatever the environment says (the hint image sets
// HINT_MODE=timeout). The mode is read when server.mjs loads, so it is set first and the module is imported after.
process.env.HINT_MODE = 'success';
const { advise, parseRequest } = await import('../server.mjs');

const here = dirname(fileURLToPath(import.meta.url));
const hintDir = join(here, '..');

const valid = {
  permittedDirections: ['south', 'east'],
  position: { x: 0, y: 4 },
  target: { x: 2, y: 4, label: 'the key' },
  stateVersion: 0,
};

// ---- parseRequest: request shape -----------------------------------------------------------------
test('accepts a well-formed request', () => {
  assert.notEqual(parseRequest(valid), null);
});

test('accepts an empty permitted list (finished game) and a null target', () => {
  assert.notEqual(parseRequest({ ...valid, permittedDirections: [], target: null }), null);
});

for (const [name, body] of [
  ['an unknown direction', { ...valid, permittedDirections: ['up'] }],
  ['an upper-case direction', { ...valid, permittedDirections: ['EAST'] }],
  ['a duplicate direction', { ...valid, permittedDirections: ['east', 'east'] }],
  ['a non-array permitted list', { ...valid, permittedDirections: 'east' }],
  ['a missing permitted list', { position: valid.position, target: valid.target }],
  ['a missing position', { ...valid, position: undefined }],
  ['a non-integer position', { ...valid, position: { x: '0', y: 4 } }],
  ['a target without a label', { ...valid, target: { x: 2, y: 4 } }],
  ['a target with a non-integer coordinate', { ...valid, target: { x: 2.5, y: 4, label: 'x' } }],
  ['the old board/state contract', { board: {}, state: { position: { x: 0, y: 0 } }, stateVersion: 0 }],
  ['a non-object body', ['east']],
  ['no body', null],
]) {
  test(`rejects ${name}`, () => {
    assert.equal(parseRequest(body), null);
  });
}

// ---- advise: choice is limited to the permitted list ---------------------------------------------
test('success mode never returns a direction outside permittedDirections', async () => {
  // The target is far north, but north is not permitted, so the reply must come from the list.
  const request = parseRequest({ ...valid, permittedDirections: ['south', 'east'], target: { x: 0, y: 0, label: 'the exit' } });
  const reply = await advise(request);
  assert.equal(reply.source, 'model');
  assert.ok(['south', 'east'].includes(reply.hint.action.direction));
  assert.notEqual(reply.hint.action.direction, 'north');
});

test('success mode prefers the permitted direction closest to the target', async () => {
  const request = parseRequest({ ...valid, permittedDirections: ['south', 'east'], position: { x: 2, y: 3 }, target: { x: 2, y: 4, label: 'the key' } });
  const reply = await advise(request);
  assert.equal(reply.hint.action.direction, 'south');
});

test('a single permitted direction is the only possible answer', async () => {
  const request = parseRequest({ ...valid, permittedDirections: ['east'], target: { x: 0, y: 0, label: 'the exit' } });
  const reply = await advise(request);
  assert.equal(reply.hint.action.direction, 'east');
});

test('no permitted direction gives hint null with source fallback', async () => {
  const request = parseRequest({ ...valid, permittedDirections: [], target: null });
  const reply = await advise(request);
  assert.equal(reply.hint, null);
  assert.equal(reply.source, 'fallback');
});

// ---- HTTP: each mode through the real process --------------------------------------------------
async function freePort() {
  return new Promise((resolve, reject) => {
    const s = createServer();
    s.unref();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

async function startServer(mode) {
  const port = await freePort();
  const child = spawn(process.execPath, [join(hintDir, 'server.mjs')], {
    env: { ...process.env, HINT_MODE: mode, HINT_PORT: String(port) },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 100; i++) {
    try {
      const r = await fetch(base + '/healthz');
      if (r.ok) return { child, base };
    } catch {
      // not listening yet
    }
    await new Promise((r) => setTimeout(r, 50));
  }
  child.kill();
  throw new Error(`hint server (${mode}) did not start`);
}

async function post(base, body, raw) {
  const r = await fetch(base + '/api/hint', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Request-Id': 'test-req' },
    body: raw ?? JSON.stringify(body),
  });
  return { status: r.status, body: await r.json() };
}

for (const mode of ['success', 'validation', 'timeout']) {
  test(`HTTP ${mode} mode answers only with a permitted direction`, async () => {
    const { child, base } = await startServer(mode);
    try {
      const { status, body } = await post(base, { ...valid, permittedDirections: ['east'] });
      assert.equal(status, 200);
      assert.equal(body.requestId, 'test-req');
      if (body.hint !== null) assert.equal(body.hint.action.direction, 'east');
      if (mode === 'success') assert.equal(body.source, 'model');
      else assert.equal(body.source, 'fallback');
    } finally {
      child.kill();
    }
  });
}

test('HTTP validation mode: the impossible direction "up" is replaced by the first permitted direction', async () => {
  const { child, base } = await startServer('validation');
  try {
    const { body } = await post(base, { ...valid, permittedDirections: ['south', 'east'] });
    assert.equal(body.source, 'fallback');
    assert.equal(body.hint.action.direction, 'south');
    assert.notEqual(body.hint.action.direction, 'up');
  } finally {
    child.kill();
  }
});

test('HTTP rejects an unpermitted or unknown direction in the request with 400 INVALID_REQUEST', async () => {
  const { child, base } = await startServer('success');
  try {
    const bad = await post(base, { ...valid, permittedDirections: ['up'] });
    assert.equal(bad.status, 400);
    assert.equal(bad.body.code, 'INVALID_REQUEST');
    const old = await post(base, { board: {}, state: { position: { x: 0, y: 0 } }, stateVersion: 0 });
    assert.equal(old.status, 400);
    const malformed = await post(base, null, '{');
    assert.equal(malformed.status, 400);
    assert.equal(malformed.body.code, 'INVALID_REQUEST');
  } finally {
    child.kill();
  }
});

// ---- decision C: no movement rules in the hint service -------------------------------------------
test('server.mjs does not import or mention treasure-rules.mjs', () => {
  const source = readFileSync(join(hintDir, 'server.mjs'), 'utf8');
  assert.equal(source.includes('treasure-rules'), false);
  assert.equal(/\bevaluate\s*\(/.test(source), false, 'no rule evaluation call');
});

test('no hint-service file imports treasure-rules.mjs', () => {
  const files = readdirSync(hintDir).filter((f) => f.endsWith('.mjs'));
  for (const f of files) {
    if (f === 'treasure-rules.mjs') continue;
    const text = readFileSync(join(hintDir, f), 'utf8');
    assert.equal(text.includes('treasure-rules'), false, `${f} mentions treasure-rules`);
  }
});

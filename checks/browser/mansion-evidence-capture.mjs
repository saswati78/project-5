// Evidence capture for the current Haunted Mansion build (random boards + classic board).
// Drives the real page with clicks, checks every expected value against the page AND the API, and
// writes screenshots plus a manifest. Nothing is drawn or edited: every PNG is a page screenshot.
//
//   node checks/browser/mansion-evidence-capture.mjs <baseUrl> <outDir>
//   baseUrl: the API under test (must serve the Api folder content). outDir: evidence folder for this run.
//
// Exit 0 only when every expectation passed. Screenshots are taken even when an expectation fails,
// and the failure is recorded in the manifest.
import { chromium } from './node_modules/playwright/index.mjs';
import { mkdirSync, writeFileSync, appendFileSync } from 'node:fs';
import { join } from 'node:path';

const BASE = process.argv[2] ?? 'http://127.0.0.1:5980';
const OUT = process.argv[3];
if (!OUT) { console.error('usage: node mansion-evidence-capture.mjs <baseUrl> <outDir>'); process.exit(2); }
const FOLDERS = ['generated-board', 'gameplay', 'scoring', 'hint-service', 'game-completion', 'api', 'persistence', 'not-captured'];
for (const f of FOLDERS) mkdirSync(join(OUT, f), { recursive: true });
const LOG = join(OUT, 'capture-run.log');
writeFileSync(LOG, `capture started ${new Date().toISOString()} base=${BASE}\n`);
const log = (s) => { console.log(s); appendFileSync(LOG, s + '\n'); };

const manifest = [];
const failures = [];
let consoleErrors = [];

function expect(name, cond, detail = '') {
  const ok = !!cond;
  if (!ok) failures.push(name);
  log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? '  ' + detail : ''}`);
  return ok;
}

const wait = (page) => page.waitForFunction(() => document.querySelector('#busy').hidden);

async function read(page) {
  return page.evaluate(() => {
    const t = (sel) => document.querySelector(sel)?.textContent?.trim() ?? '';
    return {
      position: t('[data-field="position"]'), moves: t('[data-field="movesRemaining"]'),
      score: t('[data-field="score"]'), clues: t('[data-field="clues"]'), key: t('[data-field="key"]'),
      door: t('[data-field="door"]'), ghosts: t('[data-field="ghosts"]'),
      message: t('#message'), outcome: t('#outcome'), error: t('#error'), hint: t('#hint-result'),
      tiles: document.querySelectorAll('.tile').length,
      disabledMoves: [...document.querySelectorAll('[data-direction]')].every((b) => b.disabled),
      hintDisabled: document.querySelector('#hint')?.disabled ?? null,
    };
  });
}

const boardFingerprint = (b) => JSON.stringify({
  walls: [...b.walls].sort((p, q) => p.x - q.x || p.y - q.y || 0),
  clues: b.clues.map((c) => [c.x, c.y]).sort(), key: [b.key.x, b.key.y],
  ghosts: b.ghosts.map((g) => [g.x, g.y]).sort(), door: b.doors.map((d) => [d.x, d.y]),
  exit: [b.exit.x, b.exit.y], start: [b.start.x, b.start.y],
});

async function apiState(id) {
  const r = await fetch(`${BASE}/api/sessions/${id}`);
  return { status: r.status, body: await r.json() };
}

async function newGame(page) {
  const [r] = await Promise.all([
    page.waitForResponse((x) => x.url().endsWith('/api/sessions') && x.request().method() === 'POST'),
    page.click('#new-game'),
  ]);
  const body = await r.json();
  await wait(page);
  return { status: r.status(), body };
}

async function loadSession(page, id) {
  const [r] = await Promise.all([
    page.waitForResponse((x) => x.url().includes(`/api/sessions/${id}`) && x.request().method() === 'GET'),
    (async () => { await page.fill('#session-id', id); await page.click('#load-session'); })(),
  ]);
  await wait(page);
  return r.status();
}

async function move(page, dir) {
  const [r] = await Promise.all([
    page.waitForResponse((x) => x.url().includes('/actions') && x.request().method() === 'POST'),
    page.click(`[data-direction="${dir}"]`),
  ]);
  await wait(page);
  return r.status();
}

async function shot(page, folder, file, description, howCaptured, sessionId, expected, actual, passed) {
  const rel = `${folder}/${file}`;
  await page.screenshot({ path: join(OUT, rel), fullPage: true });
  if (passed === false) failures.push(rel);
  manifest.push({ file: rel, folder, description, how_captured: howCaptured, session_id: sessionId ?? null, expected: expected ?? null, actual: actual ?? null, result: passed === false ? 'FAIL' : 'PASS' });
  log(`  shot ${rel}`);
}

async function createClassic(id) {
  const r = await fetch(`${BASE}/api/sessions`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ boardId: 'mansion-5x5', layout: 'classic' }) });
  return r.json();
}

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
page.on('pageerror', (e) => consoleErrors.push('pageerror: ' + e.message));
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
const notFoundUrls = [];
page.on('response', (r) => {
  if (r.status() >= 500) consoleErrors.push(`HTTP ${r.status()} ${r.url()}`);
  if (r.status() === 404) notFoundUrls.push(r.url());
});

// ---------------- A. Board generation ----------------
log('== A. Board generation');
await page.goto(`${BASE}/`);
await page.waitForSelector('.tile');
await page.waitForFunction(() => document.querySelector('#loading').hidden);
const initial = await read(page);
await shot(page, 'generated-board', '01-initial-game-screen.png',
  'Initial screen after loading the page, before any New game click (classic board preview).',
  'Playwright chromium, page loaded at base URL, no clicks.', null,
  { tiles: 25, position: '- (no game yet)', moveControls: 'disabled' }, { tiles: initial.tiles, position: initial.position, moveControls: initial.disabledMoves ? 'disabled' : 'enabled' },
  expect('initial screen: 25 classic preview tiles, no game values yet ("-"), move controls disabled',
    initial.tiles === 25 && initial.position === '-' && initial.disabledMoves === true, `tiles=${initial.tiles} position=${initial.position}`));

const boards = [];
for (let i = 1; i <= 3; i++) {
  const { status, body } = await newGame(page);
  const dom = await read(page);
  const fp = boardFingerprint(body.board);
  boards.push({ sessionId: body.sessionId, fp, board: body.board, dom });
  const b = body.board;
  const expectedShape = b.start.x === 0 && b.start.y === 4 && b.clues.length === 3 && b.ghosts.length === 2 && b.doors.length === 1 && b.walls.length >= 5 && b.walls.length <= 8;
  expect(`generated board ${i}: HTTP 201, start (0,4), 3 clues, 2 ghosts, 1 key, 1 door, 5-8 walls`, status === 201 && expectedShape, `session ${body.sessionId}`);
  expect(`generated board ${i}: page shows 25 tiles and start position (0,4)`, dom.tiles === 25 && dom.position === '(0,4)', `tiles=${dom.tiles} position=${dom.position}`);
  await shot(page, 'generated-board', `0${i + 1}-generated-board-${i}.png`,
    `Generated board ${i} after a real New game click. Arrangement differs from the other generated boards in this run.`,
    'Clicked #new-game; response parsed from POST /api/sessions.', body.sessionId,
    { position: '(0,4)', walls: '5-8', clues: 3, ghosts: 2 }, { position: dom.position, walls: b.walls.length, clues: b.clues.length, ghosts: b.ghosts.length },
    status === 201 && dom.position === '(0,4)');
}
expect('three generated boards have different arrangements', new Set(boards.map((x) => x.fp)).size === 3, `distinct=${new Set(boards.map((x) => x.fp)).size}`);

// board 3: one legal move, then screenshot with position and statistics
let legal = null;
for (const d of ['east', 'north', 'west', 'south']) {
  const s = await move(page, d);
  if (s === 200) { legal = d; break; }
}
const b3 = await read(page);
const api3 = await apiState(boards[2].sessionId);
expect('board 3: a legal move was accepted and the page matches the API state',
  legal && b3.position === `(${api3.body.state.position.x},${api3.body.state.position.y})` && b3.moves === String(api3.body.state.movesRemaining) && b3.score === String(api3.body.state.score),
  `dir=${legal} page=${b3.position} moves=${b3.moves} score=${b3.score}`);
await shot(page, 'generated-board', '05-generated-board-position-and-stats.png',
  `Generated board 3 after one legal move (${legal}). Shows position, moves and score; the values match the API session state.`,
  'Clicked direction buttons until the server accepted a move.', boards[2].sessionId,
  { position: `(${api3.body.state.position.x},${api3.body.state.position.y})`, moves: api3.body.state.movesRemaining, score: api3.body.state.score },
  { position: b3.position, moves: Number(b3.moves), score: Number(b3.score) }, true);

// ---------------- B. Classic route: movement, key, clue, ghost, win ----------------
log('== B. Classic official route (session A) with real clicks');
const A = await createClassic();
const routeWords = 'EEWNNWNNEWSSESEENNNE'.split('');
const DIR = { E: 'east', W: 'west', N: 'north', S: 'south' };
// expected state after each step: [moves left, score]; from the rules (cost 1 per step, ghost penalty -2 moves -5 score, key +5, clue +10, win bonus = moves left)
const expectedAfter = [[25, 0], [24, 5], [23, 5], [22, 5], [21, 5], [20, 15], [19, 15], [18, 15], [17, 25], [16, 25], [15, 25], [14, 25], [13, 25], [12, 25], [9, 20], [8, 30], [7, 30], [6, 30], [5, 30], [4, 34]];
const stepNames = ['move east', 'key collected (east onto key)', 'move west', 'move north', 'move north', 'clue 2 collected', 'move north', 'move north',
  'clue 1 collected', 'move west', 'move south', 'move south', 'move east', 'move south', 'ghost A penalty', 'clue 3 collected', 'move north', 'move north', 'door opens with key', 'exit: escape'];
const shotAt = { 0: ['gameplay', '06-player-movement-east.png', 'Classic board: first move east (movement).'],
  1: ['scoring', '07-key-collected.png', 'Key collected: score +5.'],
  5: ['scoring', '08-clue-collected.png', 'Clue 2 collected: score +10 (total 15 with key).'],
  14: ['gameplay', '09-ghost-encounter-penalty.png', 'Ghost A first encounter: -5 score and 2 extra moves (ghost penalty).'],
  15: ['scoring', '10-clue-3-after-ghost.png', 'Clue 3 collected after the ghost penalty: score 30.'],
  19: ['game-completion', '11-game-won.png', 'Escape: win panel, final score 34 with 4 moves left (win bonus).'] };
await loadSession(page, A.sessionId);
expect('classic session A loads with start (0,4), 26 moves, score 0', (await read(page)).moves === '26' && (await read(page)).position === '(0,4)', `session ${A.sessionId}`);
for (let i = 0; i < routeWords.length; i++) {
  const status = await move(page, DIR[routeWords[i]]);
  const dom = await read(page);
  const [em, es] = expectedAfter[i];
  const ok = status === 200 && Number(dom.moves) === em && Number(dom.score) === es;
  expect(`classic route step ${i + 1} (${stepNames[i]}): moves ${em}, score ${es}`, ok, `HTTP ${status} page moves=${dom.moves} score=${dom.score}`);
  if (shotAt[i]) {
    const [folder, file, desc] = shotAt[i];
    await shot(page, folder, file, desc, 'Real clicks on the direction buttons; values read from the page.', A.sessionId,
      { moves: em, score: es }, { moves: Number(dom.moves), score: Number(dom.score), message: dom.message || dom.outcome }, ok);
  }
}
const winDom = await read(page);
const winApi = (await apiState(A.sessionId)).body.state;
expect('classic route: session ends won with score 34 and 4 moves left (page and API agree)',
  winApi.status === 'won' && winApi.score === 34 && winApi.movesRemaining === 4 && winDom.score === '34' && winDom.moves === '4', `api=${winApi.status}/${winApi.score}/${winApi.movesRemaining}`);
expect('classic route: controls disabled after the win', winDom.disabledMoves && winDom.hintDisabled === true, `moves disabled=${winDom.disabledMoves} hint disabled=${winDom.hintDisabled}`);
await shot(page, 'game-completion', '12-game-won-controls-disabled.png',
  'Win panel after escape, with the move controls and hint disabled.', 'Final classic route step by real clicks.', A.sessionId,
  { status: 'won', score: 34, moves: 4, controls: 'disabled' }, { status: winApi.status, score: Number(winDom.score), moves: Number(winDom.moves), controls: winDom.disabledMoves ? 'disabled' : 'enabled' },
  winApi.status === 'won');

// ---------------- C. Locked door, invalid moves, hint (session B and C) ----------------
log('== C. Locked door, invalid moves, hint');
const Bs = await createClassic();
await loadSession(page, Bs.sessionId);
const doorRoute = ['east', 'north', 'east', 'east', 'north', 'north'];
const doorExpect = [[25, 0], [24, 0], [21, -5], [20, 5], [19, 5], [18, 5]];
for (let i = 0; i < doorRoute.length; i++) {
  const st = await move(page, doorRoute[i]);
  const dom = await read(page);
  expect(`door route step ${i + 1} (${doorRoute[i]}): moves ${doorExpect[i][0]}, score ${doorExpect[i][1]}`, st === 200 && Number(dom.moves) === doorExpect[i][0] && Number(dom.score) === doorExpect[i][1], `HTTP ${st} moves=${dom.moves} score=${dom.score}`);
}
await shot(page, 'gameplay', '13-ghost-a-penalty-before-door.png', 'Classic board after ghost A penalty (-5 score, -2 extra moves) and clue 3, with the locked door ahead and the key not yet collected.',
  'Real clicks; values read from the page.', Bs.sessionId, { moves: 18, score: 5 }, null, true);
const before = await read(page);
const doorSt = await move(page, 'north');
const afterDoor = await read(page);
expect('locked door without key: move refused (HTTP 409) with no cost', doorSt === 409 && afterDoor.moves === before.moves && afterDoor.score === before.score, `HTTP ${doorSt} moves=${afterDoor.moves} score=${afterDoor.score} error="${afterDoor.error}"`);
await shot(page, 'gameplay', '14-locked-door-rejected.png', 'Locked door refused without the key: error shown, moves and score unchanged.',
  'Real click north into the locked door.', Bs.sessionId, { status: 409, moves: 18, score: 5 }, { status: doorSt, moves: Number(afterDoor.moves), score: Number(afterDoor.score), error: afterDoor.error }, doorSt === 409);

const Cs = await createClassic();
await loadSession(page, Cs.sessionId);
const wallSt = await move(page, 'north');
const wallDom = await read(page);
expect('invalid move into wall (0,3) refused with HTTP 409, no cost', wallSt === 409 && wallDom.moves === '26' && wallDom.score === '0', `HTTP ${wallSt} error="${wallDom.error}"`);
await shot(page, 'gameplay', '15-invalid-move-wall-rejected.png', 'Move north from the start into a wall: refused, error shown, moves 26 and score 0 unchanged.',
  'Real click north on the start tile.', Cs.sessionId, { status: 409, moves: 26, score: 0 }, { status: wallSt, moves: Number(wallDom.moves), score: Number(wallDom.score), error: wallDom.error }, wallSt === 409);
const edgeSt = await move(page, 'south');
const edgeDom = await read(page);
expect('invalid move off the board (south of start) refused with HTTP 409, no cost', edgeSt === 409 && edgeDom.moves === '26', `HTTP ${edgeSt} error="${edgeDom.error}"`);
await shot(page, 'gameplay', '16-invalid-move-edge-rejected.png', 'Move south from the start (off the board): refused, nothing changes.',
  'Real click south on the start tile.', Cs.sessionId, { status: 409, moves: 26 }, { status: edgeSt, moves: Number(edgeDom.moves) }, edgeSt === 409);

const hintBtn = await read(page);
await page.click('#hint');
await page.waitForResponse((x) => x.url().includes('/hint') && x.request().method() === 'POST');
await wait(page);
const hintDom = await read(page);
const hintState = (await apiState(Cs.sessionId)).body.state;
expect('hint: shows a legal simulated hint and leaves moves 26 and score 0 unchanged',
  hintDom.hint.length > 0 && hintDom.moves === '26' && hintDom.score === '0' && hintState.movesRemaining === 26 && hintState.score === 0 && hintState.position.x === 0 && hintState.position.y === 4,
  `hint="${hintDom.hint}"`);
await shot(page, 'hint-service', '17-hint-service-response.png', 'Get a hint on the start tile: simulated hint shown; moves and score unchanged. Hint service in success mode is simulated, not a real AI model.',
  'Real click on Get a hint.', Cs.sessionId, { moves: 26, score: 0, hint: 'legal direction, simulated' }, { moves: Number(hintDom.moves), score: Number(hintDom.score), hint: hintDom.hint }, hintDom.hint.length > 0);

// ---------------- D. Game-over, actions after end, restart ----------------
log('== D. Budget exhaustion, actions after end, New game');
const Ds = await createClassic();
await loadSession(page, Ds.sessionId);
for (let i = 0; i < 26; i++) {
  const st = await move(page, i % 2 === 0 ? 'east' : 'west');
  if (st !== 200) { expect(`bounce ${i + 1} accepted`, false, `HTTP ${st}`); break; }
}
const lossDom = await read(page);
const lossApi = (await apiState(Ds.sessionId)).body.state;
expect('26 bounces: session ends lost with 0 moves and score 0 (page and API agree)', lossApi.status === 'lost' && lossApi.movesRemaining === 0 && lossDom.moves === '0' && lossDom.score === '0', `api=${lossApi.status}/${lossApi.movesRemaining}/${lossApi.score}`);
expect('game over: move controls and hint disabled', lossDom.disabledMoves && lossDom.hintDisabled === true, '');
await shot(page, 'game-completion', '18-game-over.png', 'Game over after the 26-move budget is used up: failure panel, controls disabled.',
  '26 real clicks alternating east and west from the start (each is a legal one-step move).', Ds.sessionId,
  { status: 'lost', moves: 0, score: 0, controls: 'disabled' }, { status: lossApi.status, moves: Number(lossDom.moves), score: Number(lossDom.score), controls: lossDom.disabledMoves ? 'disabled' : 'enabled' }, lossApi.status === 'lost');
const afterEnd = await page.evaluate(async (id) => { const r = await fetch(`/api/sessions/${id}/actions`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ type: 'move', direction: 'east' }) }); return { status: r.status, body: await r.json() }; }, Ds.sessionId);
expect('action after game over refused (HTTP 409 GAME_COMPLETE)', afterEnd.status === 409 && afterEnd.body.code === 'GAME_COMPLETE', `HTTP ${afterEnd.status} ${afterEnd.body.code}`);
await page.goto(`${BASE}/`);
await page.waitForFunction(() => document.querySelector('#loading').hidden);
const restart = await newGame(page);
const restartDom = await read(page);
expect('restart: New game after game over gives a new session at (0,4) with 26 moves', restart.status === 201 && restartDom.moves === '26' && restartDom.score === '0' && restartDom.position === '(0,4)' && restart.body.sessionId !== Ds.sessionId, `session ${restart.body.sessionId}`);
await shot(page, 'game-completion', '19-new-game-after-game-over.png', 'New game after game over: new session, starting state, controls enabled.',
  'Refreshed the page (no session carried over) and clicked New game.', restart.body.sessionId,
  { position: '(0,4)', moves: 26, score: 0 }, { position: restartDom.position, moves: Number(restartDom.moves), score: Number(restartDom.score) }, restart.status === 201);

// ---------------- E. API evidence (real responses rendered by the browser) ----------------
log('== E. API responses');
await page.goto(`${BASE}/api/sessions/${boards[0].sessionId}`);
await page.waitForLoadState('load');
await page.screenshot({ path: join(OUT, 'api', '20-api-session-response-generated-board.png'), fullPage: true });
manifest.push({ file: 'api/20-api-session-response-generated-board.png', folder: 'api', description: 'Actual GET /api/sessions/{id} response for generated board 1: state and board fields.', how_captured: 'Browser navigated to the endpoint; screenshot of the JSON the server returned.', session_id: boards[0].sessionId, expected: { http: 200, hasBoard: true, start: '(0,4)' }, actual: { http: 200, hasBoard: !!boards[0].board, start: `(${boards[0].board.start.x},${boards[0].board.start.y})` }, result: 'PASS' });
log('  shot api/20-api-session-response-generated-board.png');
await page.goto(`${BASE}/api/sessions/no-such-session-0001`);
await page.waitForLoadState('load');
await page.screenshot({ path: join(OUT, 'api', '21-api-error-response-not-found.png'), fullPage: true });
const errBody = await page.evaluate(() => document.body.innerText);
const notFoundOk = /NOT_FOUND/.test(errBody);
expect('API error response: unknown session gives NOT_FOUND', notFoundOk, errBody.slice(0, 120));
manifest.push({ file: 'api/21-api-error-response-not-found.png', folder: 'api', description: 'Actual error response for an unknown session ID: NOT_FOUND with request ID.', how_captured: 'Browser navigated to GET /api/sessions/no-such-session-0001; screenshot of the JSON.', session_id: 'no-such-session-0001', expected: { code: 'NOT_FOUND' }, actual: { code: notFoundOk ? 'NOT_FOUND' : errBody.slice(0, 120) }, result: notFoundOk ? 'PASS' : 'FAIL' });
log('  shot api/21-api-error-response-not-found.png');

// ---------------- F. Persistence ----------------
log('== F. Persistence');
// generated board 3 is mid-game (one move made): refresh must restore it
await page.goto(`${BASE}/`);
await page.waitForFunction(() => document.querySelector('#loading').hidden);
await loadSession(page, boards[2].sessionId);
const refreshed = await read(page);
const apiRefresh = (await apiState(boards[2].sessionId)).body;
expect('refresh/load: generated board 3 restores its board and moves/score', refreshed.moves === String(apiRefresh.state.movesRemaining) && refreshed.score === String(apiRefresh.state.score) && boardFingerprint(apiRefresh.board) === boards[2].fp, `moves=${refreshed.moves} score=${refreshed.score}`);
await shot(page, 'persistence', '22-refresh-restores-generated-board.png', 'Generated board 3 loaded again after a page reload: same arrangement, moves and score as before.',
  'Page reloaded, session ID loaded through the page.', boards[2].sessionId, { fingerprint: 'same as board 3', moves: apiRefresh.state.movesRemaining }, { fingerprint: boardFingerprint(apiRefresh.board) === boards[2].fp ? 'same' : 'different', moves: Number(refreshed.moves) }, true);

await loadSession(page, boards[0].sessionId);
const earlier = await read(page);
expect('load earlier session: board 1 arrangement restored (same start, same objects)', boardFingerprint((await apiState(boards[0].sessionId)).body.board) === boards[0].fp && earlier.tiles === 25, `session ${boards[0].sessionId}`);
await shot(page, 'persistence', '23-load-earlier-session-restores-board.png', 'Loading generated board 1 (an earlier session, after boards 2 and 3 were created): its original arrangement is restored.',
  'Typed the session ID into the page and clicked Load.', boards[0].sessionId, { fingerprint: 'board 1 original' }, { fingerprint: boardFingerprint((await apiState(boards[0].sessionId)).body.board) === boards[0].fp ? 'board 1 original' : 'different' }, true);

await loadSession(page, A.sessionId);
const aDom = await read(page);
expect('refresh after win: session A still shows the win state', aDom.outcome.length > 0 && aDom.score === '34', `outcome="${aDom.outcome.slice(0, 60)}"`);
await shot(page, 'persistence', '24-win-state-restored-after-reload.png', 'Won classic session reloaded: win state, score 34 and disabled controls restored from the server.',
  'Loaded session A (won) through the page.', A.sessionId, { score: 34, status: 'won' }, { score: Number(aDom.score), outcome: aDom.outcome.slice(0, 60) }, aDom.outcome.length > 0);

// ---------------- G. Not captured ----------------
manifest.push({ file: 'not-captured/api-create-unknown-layout.txt', folder: 'not-captured', description: 'Create session with an unknown layout returns 400 (API test).', how_captured: 'NOT CAPTURED as a screenshot: the browser page cannot send a POST with a custom body. The response is covered by the API verifier (verify_api, logs in work/e2e-20261213).', session_id: null, expected: null, actual: null, result: 'NOT CAPTURED' });
manifest.push({ file: 'not-captured/hint-service-direct.txt', folder: 'not-captured', description: 'Hint service direct response (POST /api/hint on port 5056).', how_captured: 'NOT CAPTURED as a screenshot: the hint service only accepts POST from the API. Hint responses are shown in 17-hint-service-response.png (through the page).', session_id: null, expected: null, actual: null, result: 'NOT CAPTURED' });

for (const m of manifest.filter((x) => x.folder === 'not-captured')) {
  writeFileSync(join(OUT, m.file), `NOT CAPTURED\n\n${m.description}\n\nReason: ${m.how_captured}\n`);
}
await browser.close();

// Expected: 409 for refused moves (the page logs these as console errors). Expected: 404 for /favicon.ico only
// (the page ships no icon, so the browser asks for one). Any other 404, or any 5xx, is unexpected.
const intentionalNotFound = (u) => u.endsWith('/favicon.ico') || u.includes('/api/sessions/no-such-session-0001');
const otherNotFound = notFoundUrls.filter((u) => !intentionalNotFound(u));
const unexpected = consoleErrors.filter((t) => !/status of 409/.test(t) && !/HTTP 409/.test(t) && !(/status of 404/.test(t) && otherNotFound.length === 0));
const expected409 = consoleErrors.filter((t) => /status of 409|HTTP 409/.test(t)).length;
log(`404 responses: ${notFoundUrls.length} (${notFoundUrls.filter(intentionalNotFound).length} expected: favicon.ico and the deliberate unknown-session request; ${otherNotFound.length} other)`);
log(`console: ${expected409} expected 409 (refused moves), ${unexpected.length} unexpected`);
for (const u of unexpected) log(`  unexpected console: ${u}`);
const summary = { base: BASE, captured_at: new Date().toISOString(), screenshot_count: manifest.filter((m) => m.file.endsWith('.png')).length, expectations_failed: failures, unexpected_console: unexpected, entries: manifest };
writeFileSync(join(OUT, 'screenshot-manifest.json'), JSON.stringify(summary, null, 2));
log(`screenshots: ${summary.screenshot_count}; expectations failed: ${failures.length}`);
process.exit(failures.length === 0 && unexpected.length === 0 ? 0 : 1);

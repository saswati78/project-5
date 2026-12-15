// End-to-end browser verification of the Haunted Mansion page (scratch; not part of the repository).
// Real clicks only. After every click the page's values are compared with the independent model (model.py).
import { chromium } from '/home/satyam-kumar/Desktop/saswati /w05-dotnet-application-development/projects/p5/source/checks/browser/node_modules/playwright/index.mjs';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const BASE = process.argv[2] ?? 'http://127.0.0.1:5960';
const OUT = process.argv[3] ?? 'verify_browser.json';
const MODEL = fileURLToPath(new URL('./model.py', import.meta.url));
const results = [];
const consoleErrors = [];
const badResponses = [];
const refusedResponses = [];
const failures = [];

function check(name, ok, detail = '') {
  results.push({ name, ok: !!ok, detail });
  if (!ok) { failures.push(name); console.log(`FAIL  ${name}  ${detail}`); }
}

function model(cmd, payload) {
  const r = spawnSync('python3', [MODEL], { input: JSON.stringify({ cmd, ...payload }), encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`model ${cmd} failed: ${r.stderr}`);
  return JSON.parse(r.stdout);
}

/** The page text the model predicts for a state (same wording the page uses). */
function expectedDisplay(s) {
  return {
    position: `(${s.pos[0]},${s.pos[1]})`,
    movesLeft: String(s.moves),
    score: String(s.score),
    clues: `${s.collected.filter((c) => c.startsWith('clue')).length} of 3`,
    key: s.has_key ? 'Held' : 'Not found',
    door: s.door_open ? 'Open' : 'Locked',
    ghosts: `${s.ghosts.length} of 2`,
  };
}

async function shownDisplay(page) {
  return page.evaluate(() => {
    const f = (n) => document.querySelector(`[data-field="${n}"]`).textContent;
    return { position: f('position'), movesLeft: f('movesRemaining'), score: f('score'), clues: f('clues'),
      key: f('key'), door: f('door'), ghosts: f('ghosts') };
  });
}

async function shownSession(page) {
  return page.inputValue('#session-id');
}

async function tileLabels(page) {
  return page.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.getAttribute('aria-label')));
}

/** Compares every tile with the stored board. Returns a list of problems (empty = match). */
function tileProblems(labels, board) {
  const expect = [
    ...board.walls.map((w) => [w.x, w.y, 'Wall']),
    ...board.clues.map((c) => [c.x, c.y, 'Clue']),
    [board.key.x, board.key.y, 'Key'],
    [board.doors[0].x, board.doors[0].y, 'Mansion door'],
    ...board.ghosts.map((g) => [g.x, g.y, 'Ghost']),
    [board.exit.x, board.exit.y, 'Exit'],
  ];
  const wrong = [];
  for (const [x, y, label] of expect) {
    const shown = labels[y * 5 + x] ?? '';
    if (!shown.includes(label)) wrong.push(`(${x},${y}) expected ${label}, shows "${shown}"`);
  }
  // every other cell must be plain floor or the start
  const special = new Set(expect.map(([x, y]) => `${x},${y}`));
  for (let y = 0; y < 5; y++) for (let x = 0; x < 5; x++) {
    if (special.has(`${x},${y}`)) continue;
    const shown = labels[y * 5 + x] ?? '';
    if (!(shown.startsWith('Floor') || shown.startsWith('Start') || shown.includes('Detective'))) {
      wrong.push(`(${x},${y}) should be floor, shows "${shown}"`);
    }
  }
  return wrong;
}

async function storedEnvelope(page, id) {
  return page.evaluate(async (sid) => (await fetch(`/api/sessions/${encodeURIComponent(sid)}`)).json(), id);
}

async function waitIdle(page) {
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
}

async function clickNewGame(page) {
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/sessions') && r.request().method() === 'POST'),
    page.click('#new-game'),
  ]);
  await waitIdle(page);
  return resp.status();
}

async function loadById(page, id) {
  await page.fill('#session-id', id);
  await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/sessions/') && r.request().method() === 'GET'),
    page.click('#load-session'),
  ]);
  await waitIdle(page);
}

async function move(page, direction) {
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/actions') && r.request().method() === 'POST'),
    page.click(`[data-direction="${direction}"]`),
  ]);
  await waitIdle(page);
  return resp.status();
}

async function errorShown(page) {
  return page.evaluate(() => { const e = document.querySelector('#error'); return e.hidden ? '' : e.textContent; });
}

async function outcome(page) {
  return page.evaluate(() => {
    const o = document.querySelector('#outcome');
    return o.hidden ? null : { status: o.getAttribute('data-status'), text: o.textContent };
  });
}

async function controlsDisabled(page) {
  return page.evaluate(() => [...document.querySelectorAll('[data-direction]')].every((b) => b.disabled));
}

/** Plays directions with real clicks; after each, compares the page with the model's predicted state. */
async function playAndCompare(page, board, states, label) {
  let allOk = true;
  for (const step of states) {
    const status = await move(page, step.direction);
    const shown = await shownDisplay(page);
    const expected = expectedDisplay(step.state);
    const ok = (step.accepted === undefined || (step.accepted ? status === 200 : status === 409))
      && JSON.stringify(shown) === JSON.stringify(expected);
    if (!ok) {
      allOk = false;
      check(`${label}: ${step.direction} shows what the model predicts`, false,
        `status ${status} shown ${JSON.stringify(shown)} expected ${JSON.stringify(expected)} reason ${step.reason ?? ''}`);
      break;
    }
  }
  check(`${label}: every click matches the model (display, moves, score, status)`, allOk);
  return allOk;
}

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
page.on('console', (msg) => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
page.on('pageerror', (err) => consoleErrors.push(`pageerror: ${err.message}`));
page.on('response', (r) => { if (r.status() >= 500 || (r.status() === 404 && !r.url().endsWith('favicon.ico'))) badResponses.push(`${r.status()} ${r.url()}`); if (r.status() === 409) refusedResponses.push(`${r.request().method()} ${new URL(r.url()).pathname}`); });

await page.goto(`${BASE}/`);
await page.waitForSelector('.tile');
await page.waitForFunction(() => document.querySelector('#loading').hidden);
check('page: the board renders 25 tiles on load', (await page.locator('.tile').count()) === 25);

// ---- A. New game gives different boards, each matching the stored board ----
console.log('== A. New game arrangements');
const games = [];
for (let i = 0; i < 3; i++) {
  const status = await clickNewGame(page);
  check(`newgame ${i + 1}: server answers 201`, status === 201, `status ${status}`);
  const id = await shownSession(page);
  const env = await storedEnvelope(page, id);
  const labels = await tileLabels(page);
  const problems = tileProblems(labels, env.board);
  check(`newgame ${i + 1}: every wall and object is drawn where the stored board has it`, problems.length === 0, problems[0] ?? '');
  const shown = await shownDisplay(page);
  check(`newgame ${i + 1}: starts at (0,4), 26 moves, score 0, no clues, key not found, door locked, 0 of 2 ghosts`,
    JSON.stringify(shown) === JSON.stringify(expectedDisplay({ pos: [0, 4], moves: 26, score: 0, collected: [], has_key: false, door_open: false, ghosts: [], status: 'playing' })),
    JSON.stringify(shown));
  games.push({ id, board: env.board, labels });
}
const hashes = games.map((g) => JSON.stringify(g.board));
check('newgame: three New game clicks give three different boards', new Set(hashes).size === 3);

// ---- B. A full generated game won with real clicks ----
console.log('== B. generated board, played to a win');
const gA = games[2];
const solved = model('solve', { board: gA.board });
check('solver: the generated board has a winning route within 26 moves', solved.cost !== null && solved.cost <= 26,
  `cost ${solved.cost}`);
const initialState = { pos: [0, 4], moves: 26, score: 0, collected: [], has_key: false, door_open: false, ghosts: [], status: 'playing' };
await playAndCompare(page, gA.board, solved.states, 'win route');
const winOut = await outcome(page);
check('win: the win panel shows and says the mansion was escaped',
  winOut && winOut.status === 'won' && /escaped/i.test(winOut.text), JSON.stringify(winOut));
check('win: all move buttons are disabled', await controlsDisabled(page));
check('win: Get a hint is disabled', await page.evaluate(() => document.querySelector('#hint').disabled));
const endState = solved.states[solved.states.length - 1].state;
check('win: final score and moves equal the model (score includes the win bonus)',
  (await shownDisplay(page)).score === String(endState.score) && (await shownDisplay(page)).movesLeft === String(endState.moves),
  `${JSON.stringify(await shownDisplay(page))} vs ${JSON.stringify(expectedDisplay(endState))}`);

// refresh after the win
await page.reload();
await page.waitForFunction(() => document.querySelector('#busy').hidden && document.querySelector('#session-id').value !== '');
check('refresh after win: same session restored', (await shownSession(page)) === gA.id);
check('refresh after win: same board drawn', JSON.stringify(tileProblems(await tileLabels(page), gA.board)) === '[]');
check('refresh after win: same values and win panel', JSON.stringify(await shownDisplay(page)) === JSON.stringify(expectedDisplay(endState))
  && (await outcome(page))?.status === 'won');

// ---- C. Starting a new game after a win ----
console.log('== C. New game after a win');
await clickNewGame(page);
const gB = { id: await shownSession(page), board: (await storedEnvelope(page, await shownSession(page))).board };
check('new game after win: a new session', gB.id !== gA.id);
check('new game after win: a different arrangement', JSON.stringify(gB.board) !== JSON.stringify(gA.board));
check('new game after win: initial values shown, no outcome panel, controls enabled',
  JSON.stringify(await shownDisplay(page)) === JSON.stringify(expectedDisplay(initialState))
  && (await outcome(page)) === null && !(await controlsDisabled(page)));

// ---- D. Hint and invalid moves on the new game ----
console.log('== D. hint and invalid moves');
const legalStart = model('legal', { board: gB.board, state: initialState }).legal;
const beforeHint = await shownDisplay(page);
await Promise.all([page.waitForResponse((r) => r.url().includes('/hint')), page.click('#hint')]);
await page.waitForFunction(() => !document.querySelector('#hint-result').hidden);
const hintText = await page.textContent('#hint-result');
const hintDir = (hintText.match(/Try (north|east|south|west)/) ?? [])[1];
check('hint: the suggested direction is legal from the start (per the model)', legalStart.includes(hintDir),
  `hint "${hintText.trim()}" legal ${JSON.stringify(legalStart)}`);
check('hint: getting a hint changes nothing on screen', JSON.stringify(await shownDisplay(page)) === JSON.stringify(beforeHint));
const beforeBad = await shownDisplay(page);
const badStatus = await move(page, 'south');
check('invalid: south from (0,4) is refused by the server (409)', badStatus === 409, `status ${badStatus}`);
check('invalid: refused move shows the error and changes nothing',
  (await errorShown(page)).includes('blocks that way') && JSON.stringify(await shownDisplay(page)) === JSON.stringify(beforeBad));

// ---- E. A generated game played to the end (win or loss) with real clicks ----
console.log('== E. generated board, played to the end by random legal moves');
const walk = model('walk', { board: gB.board, seed: 7, max: 80 });
const walkStates = model('expect', { board: gB.board, directions: walk.directions }).states;
await playAndCompare(page, gB.board, walkStates, 'random game');
const endOut = await outcome(page);
const finalState = walk.end;
if (finalState.status === 'won' || finalState.status === 'lost') {
  check(`game over: outcome panel says "${finalState.status}"`, endOut && endOut.status === finalState.status, JSON.stringify(endOut));
  check('game over: all move buttons disabled', await controlsDisabled(page));
  // try a move after the end: controls are disabled, so use the API directly to confirm the server refuses it
  const after = await page.evaluate(async (sid) => (await fetch(`/api/sessions/${sid}/actions`, { method: 'POST',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ type: 'move', direction: 'north' }) })).status,
    gB.id);
  check('game over: the server refuses a move after the end (409)', after === 409, `status ${after}`);
} else {
  check('game over: walk did not end within the limit (recorded, not a failure)', true, `status ${finalState.status}`);
}

// ---- F. New game after the end; a loaded finished game keeps its board and outcome ----
console.log('== F. New game after the end, and loading a finished game');
await clickNewGame(page);
const gC = { id: await shownSession(page) };
gC.board = (await storedEnvelope(page, gC.id)).board;
check('new game after end: different arrangement from the finished game', JSON.stringify(gC.board) !== JSON.stringify(gB.board));
await loadById(page, gB.id);
check('load finished game: its own board is drawn', JSON.stringify(tileProblems(await tileLabels(page), gB.board)) === '[]');
check('load finished game: its values and outcome come back',
  JSON.stringify(await shownDisplay(page)) === JSON.stringify(expectedDisplay(finalState)) && (finalState.status === 'playing' || (await outcome(page))?.status === finalState.status));
await loadById(page, gA.id);
check('load earlier game: the first game board comes back', JSON.stringify(tileProblems(await tileLabels(page), gA.board)) === '[]');

// ---- G. Classic board: the official win and a loss, with real clicks ----
console.log('== G. classic board (fixed layout) by real clicks');
const classic = await page.evaluate(async () => (await (await fetch('/api/sessions', { method: 'POST',
  headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ boardId: 'mansion-5x5', layout: 'classic' }) })).json()).sessionId);
await loadById(page, classic);
const reference = await page.evaluate(async () => (await fetch('/api/boards/mansion-5x5')).json());
check('classic: the loaded classic game draws the reference board', JSON.stringify(tileProblems(await tileLabels(page), reference)) === '[]');
const officialWords = 'EEWNNWNNEWSSESEENNNE'.split('').map((c) => ({ E: 'east', W: 'west', N: 'north', S: 'south' })[c]);
const officialStates = model('expect', { board: reference, directions: officialWords }).states;
await playAndCompare(page, reference, officialStates, 'classic official route');
check('classic official route: win panel, score 34, 4 moves left',
  (await outcome(page))?.status === 'won' && (await shownDisplay(page)).score === '34' && (await shownDisplay(page)).movesLeft === '4');

await clickNewGame(page);
const classicLoss = await page.evaluate(async () => (await (await fetch('/api/sessions', { method: 'POST',
  headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ boardId: 'mansion-5x5', layout: 'classic' }) })).json()).sessionId);
await loadById(page, classicLoss);
const bounce = Array.from({ length: 26 }, (_, i) => (i % 2 === 0 ? 'east' : 'west'));
const bounceStates = model('expect', { board: reference, directions: bounce }).states;
await playAndCompare(page, reference, bounceStates, 'classic bounce to loss');
const lossOut = await outcome(page);
check('classic loss: failure panel, 0 moves, controls disabled',
  lossOut?.status === 'lost' && (await shownDisplay(page)).movesLeft === '0' && (await controlsDisabled(page)), JSON.stringify(lossOut));

// ---- H. Refresh restores the same generated game in the middle of play ----
console.log('== H. refresh mid-game');
await clickNewGame(page);
const hId = await shownSession(page);
const hBoard = (await storedEnvelope(page, hId)).board;
const hLegal = model('legal', { board: hBoard, state: initialState }).legal;
await move(page, hLegal[0]);
const midShown = await shownDisplay(page);
const midLabels = await tileLabels(page);
await page.reload();
await page.waitForFunction(() => document.querySelector('#busy').hidden && document.querySelector('#session-id').value !== '');
check('refresh mid-game: same session', (await shownSession(page)) === hId);
check('refresh mid-game: same values after reload', JSON.stringify(await shownDisplay(page)) === JSON.stringify(midShown));
check('refresh mid-game: same arrangement after reload', JSON.stringify(await tileLabels(page)) === JSON.stringify(midLabels));

await browser.close();

const summary = { base: BASE, checks: results.length, passed: results.filter((r) => r.ok).length,
  failed: failures.length, consoleErrors, pageErrors: consoleErrors.filter((e) => e.startsWith('pageerror')).length, badResponses, refusedResponses, results };
fs.writeFileSync(OUT, JSON.stringify(summary, null, 2));
console.log(`\nbrowser checks: ${summary.passed}/${summary.checks} passed`);
console.log(`console errors: ${consoleErrors.length}`);
for (const e of consoleErrors) console.log(`  console: ${e}`);
console.log(`refused moves (HTTP 409, expected in this run): ${refusedResponses.length} ${JSON.stringify(refusedResponses)}`);
console.log(`responses 5xx or unexpected 404: ${badResponses.length}`);
for (const r of badResponses) console.log(`  response: ${r}`);
const jsErrors = consoleErrors.filter((e) => !e.startsWith('Failed to load resource: the server responded with a status of 409'));
process.exit(failures.length === 0 && jsErrors.length === 0 && badResponses.length === 0 ? 0 : 1);

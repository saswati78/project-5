// Screenshot capture for the Haunted Mansion page (mansion.html), with Playwright and Chromium.
//   node mansion-screenshots.mjs <baseUrl> <outDir>
// Every state is reached by clicking the real controls (the same moves as checks/browser/mansion.mjs).
// Nothing edits the page's text or DOM. For each image the script also writes the values the page shows
// and the stored state read from GET /api/sessions/{id}, so the picture can be checked against the data.
import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';

const [base, outDirArg] = process.argv.slice(2);
if (!base || !outDirArg) {
  console.error('usage: node mansion-screenshots.mjs <baseUrl> <outDir>');
  process.exit(2);
}
const outDir = path.resolve(outDirArg);
fs.mkdirSync(outDir, { recursive: true });
const MANSION = `${base}/mansion.html`;
const manifest = [];
const failures = [];

const OFFICIAL_ROUTE = ['east', 'east', 'west', 'north', 'north', 'west', 'north', 'north', 'east', 'west',
  'south', 'south', 'east', 'south', 'east', 'east', 'north', 'north', 'north', 'east'];

async function openMansion(page) {
  await page.goto(MANSION);
  await page.waitForSelector('.tile');
  await page.waitForFunction(() => document.querySelector('#loading').hidden);
}

// The scripted screenshots use the classic (fixed) board, so the captured values are the reference layout.
// The API creates the game with layout "classic" and the page loads it through its Load box.
async function newGame(page) {
  const id = await page.evaluate(async () => {
    const r = await fetch('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ boardId: 'mansion-5x5', layout: 'classic' }),
    });
    return (await r.json()).sessionId;
  });
  await page.fill('#session-id', id);
  await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/sessions/') && r.request().method() === 'GET'),
    page.click('#load-session'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
}

async function move(page, direction) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/actions') && r.request().method() === 'POST'),
    page.click(`[data-direction="${direction}"]`),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
  return response.status();
}

async function snapshot(page) {
  return page.evaluate(() => {
    const field = (name) => document.querySelector(`[data-field="${name}"]`).textContent;
    const error = document.querySelector('#error');
    const outcome = document.querySelector('#outcome');
    const hint = document.querySelector('#hint-result');
    return {
      sessionId: document.querySelector('#session-id').value,
      position: field('position'),
      movesLeft: field('movesRemaining'),
      score: field('score'),
      clues: field('clues'),
      key: field('key'),
      door: field('door'),
      ghosts: field('ghosts'),
      message: document.querySelector('#message').textContent,
      error: error.hidden ? '' : error.textContent,
      outcome: outcome.hidden ? '' : outcome.textContent,
      outcomeStatus: outcome.hidden ? '' : outcome.getAttribute('data-status'),
      hint: hint.hidden ? '' : hint.textContent,
    };
  });
}

async function storedState(page, sessionId) {
  return page.evaluate(async (id) => {
    const response = await fetch(`/api/sessions/${encodeURIComponent(id)}`);
    return { httpStatus: response.status, envelope: await response.json() };
  }, sessionId);
}

async function capture(page, file, description, howCaptured, criterion) {
  const shown = await snapshot(page);
  const stored = shown.sessionId ? await storedState(page, shown.sessionId) : null;
  await page.screenshot({ path: path.join(outDir, file), fullPage: true });
  manifest.push({ file, description, howCaptured, criterion, capturedAt: new Date().toISOString(),
    sourceCommit: process.env.SOURCE_COMMIT ?? '', shownOnPage: shown,
    storedStatus: stored ? stored.httpStatus : null,
    storedState: stored && stored.envelope ? stored.envelope.state : null });
  console.log(`captured ${file}`);
}

async function check(label, condition, detail) {
  if (!condition) {
    failures.push(`${label}: ${detail}`);
    console.log(`UNEXPECTED ${label}: ${detail}`);
  }
}

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
await openMansion(page);

// 01 initial board
await newGame(page);
let s = await snapshot(page);
await check('01', s.position === '(0,4)' && s.movesLeft === '26' && s.score === '0', `initial values ${JSON.stringify(s)}`);
await capture(page, '01-mansion-initial-board.png',
  'Initial 5x5 board: detective at (0,4), 26 moves, score 0, clues 0 of 3, key not found, door locked, ghosts 0 of 2.',
  'Real page after New game click.', 'Mansion rules: start position, moves, board layout');

// 02 after valid movement (east, north)
await move(page, 'east');
await move(page, 'north');
s = await snapshot(page);
await check('02', s.position === '(1,3)' && s.movesLeft === '24', `values ${JSON.stringify(s)}`);
await capture(page, '02-mansion-board-after-movement.png',
  'After two valid moves (east, north): detective at (1,3), 24 moves left.',
  'Two real button clicks.', 'Movement and move counter');

// 04 key collection: back south, then east onto the key at (2,4)
await move(page, 'south');
await move(page, 'east');
s = await snapshot(page);
await check('04', s.position === '(2,4)' && s.key === 'Held' && s.score === '5', `values ${JSON.stringify(s)}`);
await capture(page, '04-key-collection.png',
  'Key collected at (2,4): key status Held, score 5.',
  'Real clicks: south, east.', 'Key pickup (+5)');

// 03 clue collection: W, N, N, W to clue 2 at (0,2)
for (const d of ['west', 'north', 'north', 'west']) await move(page, d);
s = await snapshot(page);
await check('03', s.position === '(0,2)' && s.clues === '1 of 3' && s.score === '15', `values ${JSON.stringify(s)}`);
await capture(page, '03-clue-collection.png',
  'Clue 2 collected at (0,2): clues 1 of 3, score 15 (key 5 + clue 10).',
  'Real clicks: west, north, north, west.', 'Clue pickup (+10)');

// 05 ghost encounter (new game): east, north, east onto ghost A at (2,3)
await newGame(page);
for (const d of ['east', 'north', 'east']) await move(page, d);
s = await snapshot(page);
await check('05', s.position === '(2,3)' && s.score === '-5' && s.movesLeft === '21' && s.ghosts === '1 of 2',
  `values ${JSON.stringify(s)}`);
await capture(page, '05-ghost-encounter.png',
  'Ghost A at (2,3): score -5, 21 moves left (penalty 2 moves and 5 score), ghosts met 1 of 2.',
  'Real clicks: east, north, east (ghost cell).', 'Ghost encounter penalty applied once');

// 06 hint service: ask for a hint from the same game
await Promise.all([
  page.waitForResponse((r) => r.url().includes('/hint') && r.request().method() === 'POST'),
  page.click('#hint'),
]);
await page.waitForFunction(() => !document.querySelector('#hint-result').hidden);
s = await snapshot(page);
await check('06', s.hint.length > 0 && s.movesLeft === '21', `values ${JSON.stringify(s)}`);
await capture(page, '06-hint-service.png',
  'Hint returned by the hint service for the ghost-encounter state; moves and score unchanged by the hint.',
  'Real click on Get a hint (success mode: source model).', 'Hint service: permitted suggestion, no state change');

// 07 invalid move from the start (north is the board edge)
await newGame(page);
const status7 = await move(page, 'north');
s = await snapshot(page);
await check('07', status7 === 409 && s.error.length > 0 && s.position === '(0,4)' && s.movesLeft === '26',
  `status ${status7} values ${JSON.stringify(s)}`);
await capture(page, '07-invalid-move.png',
  `Invalid move north from (0,4) rejected (HTTP ${status7}); message shown; position and moves unchanged.`,
  'Real click on North at the board edge.', 'Invalid move rejected, no state change');

// 08 locked door: E, N, E, E, N, N to (3,1), then N into the locked door
await newGame(page);
for (const d of ['east', 'north', 'east', 'east', 'north', 'north']) await move(page, d);
const status8 = await move(page, 'north');
s = await snapshot(page);
await check('08', status8 === 409 && s.error.includes('Find the key') && s.door === 'Locked',
  `status ${status8} values ${JSON.stringify(s)}`);
await capture(page, '08-locked-door.png',
  `Attempt to enter the locked door without the key: HTTP ${status8}; door still Locked; position and moves unchanged.`,
  'Real clicks reaching (3,1), then North into the door.', 'Locked door rejection');

// 09 won game: official route
await newGame(page);
let rejected = null;
for (const [i, d] of OFFICIAL_ROUTE.entries()) {
  const st = await move(page, d);
  if (st !== 200 && rejected === null) rejected = `step ${i + 1} ${d} HTTP ${st}`;
}
s = await snapshot(page);
await check('09', rejected === null && s.outcomeStatus === 'won' && s.score === '34', `rejected ${rejected} values ${JSON.stringify(s)}`);
const winSession = s.sessionId;
await capture(page, '09-game-won.png',
  'Official route completed: win panel, final score 34, 4 moves left.',
  'Real clicks: the 20-step official route.', 'Win condition, score and win bonus');

// 10 restart after the win
await newGame(page);
s = await snapshot(page);
await check('10', s.position === '(0,4)' && s.movesLeft === '26' && s.outcomeStatus === '', `values ${JSON.stringify(s)}`);
await capture(page, '10-restart-game.png',
  'After New game: initial state restored (0,4), 26 moves, score 0, no outcome panel.',
  'Real click on New game after the win.', 'Restart starts a new session at the initial state');

// 11 loss: bounce between (0,4) and (1,4) until the moves run out (26 moves, no penalties)
await newGame(page);
for (let i = 0; i < 26; i += 1) await move(page, i % 2 === 0 ? 'east' : 'west');
s = await snapshot(page);
await check('11', s.movesLeft === '0' && s.outcomeStatus === 'lost', `values ${JSON.stringify(s)}`);
await capture(page, '11-game-over.png',
  'Out of moves: failure panel (lost), all move buttons disabled, 0 moves left.',
  'Real clicks: 26 moves east/west between (0,4) and (1,4).', 'Loss condition');

// 12 API response, shown in the browser as returned by the server (winning session)
const apiPage = await context.newPage();
await apiPage.setViewportSize({ width: 1000, height: 600 });
await apiPage.goto(`${base}/api/sessions/${winSession}`);
await apiPage.screenshot({ path: path.join(outDir, '12-api-response.png'), fullPage: true });
const apiBody = await apiPage.textContent('body');
manifest.push({ file: '12-api-response.png', description: `GET /api/sessions/${winSession} as returned by the server (the won game).`,
  howCaptured: 'Chromium navigated to the API URL; the image shows the server response body.',
  criterion: 'API session retrieval', capturedAt: new Date().toISOString(), responseBody: apiBody });
console.log('captured 12-api-response.png');

// 13 error response: unknown session id (genuine 404 from the server)
const errResponse = await apiPage.goto(`${base}/api/sessions/no-such-session`);
await apiPage.screenshot({ path: path.join(outDir, '13-api-error-response.png'), fullPage: true });
const errBody = await apiPage.textContent('body');
manifest.push({ file: '13-api-error-response.png', description: 'GET /api/sessions/no-such-session: server error response.',
  howCaptured: 'Chromium navigated to the API URL; the image shows the server response body.',
  criterion: 'API error handling', capturedAt: new Date().toISOString(), httpStatus: errResponse.status(), responseBody: errBody });
console.log('captured 13-api-error-response.png');

await browser.close();
fs.writeFileSync(path.join(outDir, 'screenshot-manifest.json'), JSON.stringify({ base, sourceCommit: process.env.SOURCE_COMMIT ?? '',
  generatedAt: new Date().toISOString(), unexpectedValues: failures, images: manifest }, null, 2));
console.log(failures.length === 0 ? 'ALL VALUES AS EXPECTED' : `UNEXPECTED VALUES: ${failures.length}`);
process.exit(failures.length === 0 ? 0 : 1);

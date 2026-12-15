// Screenshot capture for GENERATED boards (each New game is a random arrangement), with Playwright and Chromium.
//   node mansion-screenshots-generated.mjs <baseUrl> <outDir>
// Unlike mansion-screenshots.mjs (classic board, fixed moves), nothing here assumes a layout. Each move is chosen
// by clicking a real direction button; the server decides what is legal (a refused move is HTTP 409 and costs
// nothing). Each image is checked against the board the server stored for that session (GET /api/sessions/{id}).
// Nothing edits the page's text or DOM.
import { chromium } from 'playwright';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const [base, outDirArg] = process.argv.slice(2);
if (!base || !outDirArg) {
  console.error('usage: node mansion-screenshots-generated.mjs <baseUrl> <outDir>');
  process.exit(2);
}
const outDir = path.resolve(outDirArg);
fs.mkdirSync(outDir, { recursive: true });
const MANSION = `${base}/mansion.html`;
const DIRECTIONS = ['north', 'east', 'south', 'west'];
const manifest = [];
const failures = [];

async function openMansion(page) {
  await page.goto(MANSION);
  await page.waitForSelector('.tile');
  await page.waitForFunction(() => document.querySelector('#loading').hidden);
}

/** Clicks the real New game button and waits for the server's answer. */
async function clickNewGame(page) {
  await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/sessions') && r.request().method() === 'POST'),
    page.click('#new-game'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
}

/** Loads a session through the Load box (the path a player uses to resume a game). */
async function loadSession(page, id) {
  await page.fill('#session-id', id);
  await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/sessions/') && r.request().method() === 'GET'),
    page.click('#load-session'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
}

/** Sends one move through a real button. Returns the HTTP status. */
async function move(page, direction) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/actions') && r.request().method() === 'POST'),
    page.click(`[data-direction="${direction}"]`),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
  return response.status();
}

/** Takes the first direction the server accepts from the current position. Returns it, or null. */
async function firstLegalStep(page) {
  for (const direction of DIRECTIONS) {
    if (await move(page, direction) === 200) return direction;
  }
  return null;
}

async function storedEnvelope(page, id) {
  return page.evaluate(async (sessionId) => {
    const response = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`);
    return { httpStatus: response.status, envelope: await response.json() };
  }, id);
}

/** The aria-label of every tile, in order: the arrangement the page is showing. */
async function layoutOf(page) {
  return page.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.getAttribute('aria-label')).join('|'));
}

/** Compares each wall and object the server stored with the tile the page draws at that cell. */
async function mismatchesAgainstStored(page, board) {
  const expected = [
    ...board.walls.map((w) => [w.x, w.y, 'Wall']),
    ...board.clues.map((c) => [c.x, c.y, 'Clue']),
    [board.key.x, board.key.y, 'Key'],
    [board.doors[0].x, board.doors[0].y, 'Mansion door'],
    ...board.ghosts.map((g) => [g.x, g.y, 'Ghost']),
    [board.exit.x, board.exit.y, 'Exit'],
  ];
  const labels = await page.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.getAttribute('aria-label')));
  const wrong = [];
  for (const [x, y, label] of expected) {
    const shown = labels[y * 5 + x] ?? '';
    // A tile the detective stands on starts with "Detective, you are here", so the label is matched anywhere in the text.
    if (!shown.includes(label)) wrong.push(`(${x},${y}) expected ${label}, shows "${shown}"`);
  }
  return wrong;
}

/** A short fingerprint of a stored board: equal hashes mean the same arrangement. */
function boardHash(board) {
  return createHash('sha256').update(JSON.stringify(board)).digest('hex').slice(0, 16);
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
      hint: hint.hidden ? '' : hint.textContent,
    };
  });
}

/**
 * Captures one image. Reads the values the page shows and the stored session, checks that the tiles match the
 * stored board and that the shown position, moves and score equal the stored state, then runs the expectation.
 * Returns the stored board for later comparisons.
 */
async function capture(page, file, { description, howCaptured, criterion, expect }) {
  const shown = await snapshot(page);
  const stored = await storedEnvelope(page, shown.sessionId);
  const state = stored.envelope.state;
  const board = stored.envelope.board;
  const tileProblems = await mismatchesAgainstStored(page, board);
  const storedPosition = `(${state.position.x},${state.position.y})`;
  const agrees = shown.position === storedPosition && shown.movesLeft === String(state.movesRemaining)
    && shown.score === String(state.score);
  if (tileProblems.length) failures.push(`${file}: tiles differ from the stored board: ${tileProblems[0]}`);
  if (!agrees) {
    failures.push(`${file}: page shows ${shown.position}/${shown.movesLeft}/${shown.score}, stored ${storedPosition}/${state.movesRemaining}/${state.score}`);
  }
  if (expect && !expect(shown, board)) failures.push(`${file}: expectation failed`);

  await page.screenshot({ path: path.join(outDir, file), fullPage: true });
  manifest.push({
    file, description, howCaptured, criterion, capturedAt: new Date().toISOString(),
    sourceCommit: process.env.SOURCE_COMMIT ?? '', sessionId: shown.sessionId,
    arrangementHash: boardHash(board), shownOnPage: shown, storedStatus: stored.httpStatus,
    storedState: state, tilesMatchStoredBoard: tileProblems.length === 0,
  });
  console.log(`captured ${file}`);
  return { sessionId: shown.sessionId, board };
}

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await context.newPage();
await openMansion(page);

// G01: the first generated game
await clickNewGame(page);
const game1 = await capture(page, 'G01-generated-new-game.png', {
  description: 'First New game: a generated 5x5 arrangement, detective at (0,4), 26 moves, score 0.',
  howCaptured: 'Real click on New game.',
  criterion: 'Generated board: start (0,4), budget 26, tiles drawn from the stored board',
  expect: (s) => s.position === '(0,4)' && s.movesLeft === '26' && s.score === '0' && s.clues === '0 of 3',
});
const game1Layout = await layoutOf(page);

// G02: a second New game gives a different arrangement
await clickNewGame(page);
const game2 = await capture(page, 'G02-generated-second-new-game.png', {
  description: 'Second New game: a different arrangement from G01 (compare arrangementHash).',
  howCaptured: 'Real click on New game again.',
  criterion: 'Each New game is a new arrangement',
  expect: (_s, board) => JSON.stringify(board) !== JSON.stringify(game1.board),
});

// G03: three moves, each the first direction the server accepts
const steps = [];
for (let i = 0; i < 3; i += 1) steps.push(await firstLegalStep(page));
await capture(page, 'G03-generated-after-moves.png', {
  description: `After three moves on the second generated game (directions the server accepted: ${steps.join(', ')}).`,
  howCaptured: 'Real clicks; each direction is tried in N, E, S, W order and the first one the server accepts is kept.',
  criterion: 'Movement on a generated board; position, moves and score match the stored state',
  expect: (s) => steps.every(Boolean) && s.movesLeft !== '26' && s.position !== '(0,4)',
});

// G04: browser refresh restores the same session and the same arrangement
const beforeReload = await layoutOf(page);
await page.reload();
await page.waitForFunction(() => document.querySelector('#session-id').value !== '' && document.querySelector('#busy').hidden);
const afterReload = await capture(page, 'G04-generated-after-refresh.png', {
  description: 'Browser refreshed on the second generated game: same session, same arrangement, same position.',
  howCaptured: 'page.reload(); the page restores the remembered session from the server.',
  criterion: 'Refresh restores the stored board and state',
  expect: (s, board) => s.sessionId === game2.sessionId && JSON.stringify(board) === JSON.stringify(game2.board),
});
if (await layoutOf(page) !== beforeReload) failures.push('G04: the arrangement on the page changed after refresh');

// G05: a third New game is a new arrangement again
await clickNewGame(page);
const game3 = await capture(page, 'G05-generated-third-new-game.png', {
  description: 'Third New game: different from both earlier generated games (compare arrangementHash).',
  howCaptured: 'Real click on New game.',
  criterion: 'Restart creates a new arrangement',
  expect: (_s, board) => JSON.stringify(board) !== JSON.stringify(game1.board)
    && JSON.stringify(board) !== JSON.stringify(game2.board),
});

// G06: load the first game through the Load box: its original arrangement comes back
await loadSession(page, game1.sessionId);
await capture(page, 'G06-generated-load-first-game.png', {
  description: 'First generated game loaded by session ID: its original arrangement and start state come back.',
  howCaptured: 'Session ID typed into the Load box and loaded (real clicks).',
  criterion: 'Loading an existing session restores the exact arrangement',
  expect: (s, board) => s.sessionId === game1.sessionId && JSON.stringify(board) === JSON.stringify(game1.board)
    && s.position === '(0,4)',
});
if (await layoutOf(page) !== game1Layout) failures.push('G06: the loaded arrangement differs from the first game');

// G07: a hint on the loaded game (advice only; nothing changes)
await Promise.all([
  page.waitForResponse((r) => r.url().includes('/hint') && r.request().method() === 'POST'),
  page.click('#hint'),
]);
await page.waitForFunction(() => !document.querySelector('#hint-result').hidden);
await capture(page, 'G07-generated-hint.png', {
  description: 'Hint on the loaded generated game: moves and score unchanged.',
  howCaptured: 'Real click on Get a hint.',
  criterion: 'Hint works on a generated board and changes nothing',
  expect: (s) => s.hint.length > 0 && s.movesLeft === '26',
});

// G08: a refused move (south is the board edge from (0,4) on every generated board)
const refused = await move(page, 'south');
await capture(page, 'G08-generated-refused-move.png', {
  description: `Refused move south from (0,4) on the generated board: HTTP ${refused}; nothing changed.`,
  howCaptured: 'Real click on South.',
  criterion: 'Refused move rejected, state unchanged',
  expect: (s) => refused === 409 && s.position === '(0,4)' && s.movesLeft === '26' && s.error.length > 0,
});

await browser.close();

// The three New game boards must all differ (G01, G02, G05).
const threeDistinct = new Set([game1.board, game2.board, game3.board].map((b) => JSON.stringify(b))).size === 3;
if (!threeDistinct) failures.push('the three New game boards were not all different');

fs.writeFileSync(path.join(outDir, 'screenshot-manifest.json'), JSON.stringify({
  base, sourceCommit: process.env.SOURCE_COMMIT ?? '', generatedAt: new Date().toISOString(),
  boardKind: 'generated (layout "generated", the default)',
  newGameArrangementHashes: [game1, game2, game3].map((g) => boardHash(g.board)),
  unexpectedValues: failures, images: manifest,
}, null, 2));
console.log(failures.length === 0 ? 'ALL VALUES AS EXPECTED' : `UNEXPECTED VALUES: ${failures.length}`);
for (const f of failures) console.log(`UNEXPECTED ${f}`);
process.exit(failures.length === 0 ? 0 : 1);

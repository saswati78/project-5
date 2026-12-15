// Browser checks for the Haunted Mansion page (mansion.html), run in Chromium with Playwright.
//   node mansion.mjs <baseUrl>
// Each test starts in a fresh browser context (empty localStorage). The API is the source of
// truth: expected outcomes are the values in docs/PLANNING.md, and every display check is also
// compared with an independent GET /api/sessions/{id}. No game rules are coded here beyond
// the expected results of each scripted move.
import { chromium } from 'playwright';

const [base, hintMode = 'success'] = process.argv.slice(2);
if (!base) {
  console.error('usage: node mansion.mjs <baseUrl> [success|validation|timeout]');
  process.exit(2);
}
// The hint source the server must report for this hint mode (simulated model: success gives "model").
const EXPECTED_HINT_SOURCE = hintMode === 'success' ? 'model' : 'fallback';
const MANSION = `${base}/mansion.html`;
const MANSION_KEY = 'haunted-mansion.lastSessionId';

// The official winning route (docs/PLANNING.md, steps 1-20). Expected: won, score 34, 4 moves left.
const OFFICIAL_ROUTE = ['east', 'east', 'west', 'north', 'north', 'west', 'north', 'north', 'east', 'west',
  'south', 'south', 'east', 'south', 'east', 'east', 'north', 'north', 'north', 'east'];

// ---------------------------------------------------------------- helpers
async function openMansion(page) {
  await page.goto(MANSION);
  await page.waitForSelector('.tile');
  await page.waitForFunction(() => document.querySelector('#loading').hidden);
}

async function newGame(page) {
  await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/sessions') && r.request().method() === 'POST'),
    page.click('#new-game'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
}

/**
 * A scripted game on the classic (fixed) board. The API creates it with layout "classic"; the page loads it
 * through its own Load box, so the moves still go through the real buttons. Used by the route tests.
 */
async function classicGame(page) {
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

/** The aria-label of every tile, in order: a full picture of the arrangement the page is showing. */
async function layoutOf(page) {
  return page.evaluate(() => [...document.querySelectorAll('.tile')].map((t) => t.getAttribute('aria-label')).join('|'));
}

/** The board document the server stored with the current session (independent GET). */
async function storedBoard(page) {
  return page.evaluate(async () => {
    const id = document.querySelector('#session-id').value;
    return (await (await fetch(`/api/sessions/${encodeURIComponent(id)}`)).json()).board;
  });
}

/** Sends one move through the real button and waits for the API response. Returns the HTTP status. */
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
    return {
      position: field('position'),
      moves: field('movesRemaining'),
      score: field('score'),
      clues: field('clues'),
      key: field('key'),
      door: field('door'),
      ghosts: field('ghosts'),
      error: error.hidden ? '' : error.textContent,
      tiles: [...document.querySelectorAll('.tile')].map((t) => t.getAttribute('aria-label')).join('|'),
    };
  });
}

/** Independent read of the stored game state from the API. */
async function stored(page) {
  return page.evaluate(async () => {
    const id = document.querySelector('#session-id').value;
    const env = await (await fetch(`/api/sessions/${encodeURIComponent(id)}`)).json();
    return env.state;
  });
}

async function tileLabel(page, x, y) {
  return page.getAttribute(`.tile[data-x="${x}"][data-y="${y}"]`, 'aria-label');
}

async function directionsDisabled(page) {
  const values = [];
  for (const d of ['north', 'south', 'east', 'west']) {
    values.push(await page.isDisabled(`[data-direction="${d}"]`));
  }
  return values;
}

// ---------------------------------------------------------------- tests
const tests = [];
function test(id, title, fn) { tests.push({ id, title, fn }); }

test('B1', 'New game: 5x5 board, detective at (0,4), 26 moves', async (page, check) => {
  await openMansion(page);
  await newGame(page);
  const tiles = await page.locator('.tile').count();
  check(tiles === 25, `25 tiles drawn (got ${tiles})`);
  const xs = new Set(); const ys = new Set();
  for (const el of await page.locator('.tile').all()) {
    xs.add(await el.getAttribute('data-x')); ys.add(await el.getAttribute('data-y'));
  }
  check(xs.size === 5 && ys.size === 5, 'tiles cover columns 0-4 and rows 0-4');
  const s = await snapshot(page);
  check(s.position === '(0,4)', `position (0,4) (got ${s.position})`);
  check(s.moves === '26', `26 moves left (got ${s.moves})`);
  check(s.score === '0' && s.clues === '0 of 3' && s.key === 'Not found' && s.door === 'Locked' && s.ghosts === '0 of 2',
    `starting stats (score ${s.score}, clues ${s.clues}, key ${s.key}, door ${s.door}, ghosts ${s.ghosts})`);
  check((await tileLabel(page, 0, 4)).startsWith('Detective, you are here'), 'detective tile at (0,4)');
  const server = await stored(page);
  check(server.movesRemaining === 26 && server.position.x === 0 && server.position.y === 4 && server.status === 'playing',
    'stored state agrees: (0,4), 26 moves, playing');
});

test('B2', 'Movement: each direction updates position and moves left', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const steps = [['east', '(1,4)', '25'], ['north', '(1,3)', '24'], ['south', '(1,4)', '23'], ['west', '(0,4)', '22']];
  for (const [dir, pos, moves] of steps) {
    const status = await move(page, dir);
    const s = await snapshot(page);
    check(status === 200 && s.position === pos && s.moves === moves,
      `${dir}: HTTP ${status}, position ${s.position}, moves ${s.moves} (expected ${pos}, ${moves})`);
    check((await tileLabel(page, ...pos.slice(1, -1).split(',').map(Number))).startsWith('Detective'),
      `${dir}: detective tile moved to ${pos}`);
  }
  const server = await stored(page);
  check(server.movesRemaining === 22 && server.position.x === 0 && server.position.y === 4, 'stored state agrees after four moves');
});

test('B3', 'Blocked moves: walls, board edges and the locked door cost no moves', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  for (const dir of ['north', 'west', 'south']) {
    const before = await snapshot(page);
    const status = await move(page, dir);
    const after = await snapshot(page);
    check(status === 409 && after.error.includes('ILLEGAL_ACTION') && after.error.includes('blocks that way'),
      `${dir} from (0,4): HTTP ${status}, message "${after.error}"`);
    check(JSON.stringify(before) === JSON.stringify({ ...after, error: before.error }),
      `${dir}: displayed state unchanged (no move consumed)`);
  }
  const server = await stored(page);
  check(server.movesRemaining === 26 && server.position.x === 0 && server.position.y === 4,
    'stored state unchanged after the three blocked moves');

  // Reach the locked door without the key: E (1,4), N (1,3), E (2,3) ghost A, E (3,3) clue 3, N, N, N into door.
  for (const dir of ['east', 'north', 'east', 'east', 'north', 'north']) await move(page, dir);
  const before = await snapshot(page);
  check(before.position === '(3,1)' && before.moves === '18', `reached (3,1) with 18 moves (got ${before.position}, ${before.moves})`);
  const status = await move(page, 'north');
  const after = await snapshot(page);
  check(status === 409 && after.error.includes('DOOR_LOCKED') && after.error.includes('Find the key'),
    `north into locked door: HTTP ${status}, message "${after.error}"`);
  check(after.position === '(3,1)' && after.moves === '18', 'door rejection: position and moves unchanged');
  check(after.door === 'Locked', 'door still shown as locked');
  const serverAfter = await stored(page);
  check(serverAfter.position.x === 3 && serverAfter.position.y === 1 && serverAfter.movesRemaining === 18 && serverAfter.doorOpen === false,
    'stored state unchanged after door rejection');
});

test('B4', 'Clue and key pickups update score, status and the board', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  await move(page, 'east');
  let status = await move(page, 'east');
  let s = await snapshot(page);
  check(status === 200 && s.position === '(2,4)', `key tile reached (2,4): HTTP ${status}`);
  check(s.key === 'Held' && s.score === '5' && s.moves === '24', `key held, score 5, 24 moves (got ${s.key}, ${s.score}, ${s.moves})`);
  check((await tileLabel(page, 2, 4)).includes('Key (collected)'), 'key tile now marked collected');
  const keyMessage = await page.textContent('#message');
  check(keyMessage.includes('Key collected'), `key message shown ("${keyMessage}")`);

  for (const dir of ['west', 'north', 'north', 'west']) await move(page, dir);
  s = await snapshot(page);
  check(s.position === '(0,2)' && s.clues === '1 of 3' && s.score === '15' && s.moves === '20',
    `clue 2 collected at (0,2): clues ${s.clues}, score ${s.score}, moves ${s.moves} (expected 1 of 3, 15, 20)`);
  check((await tileLabel(page, 0, 2)).includes('Clue 2 (found)'), 'clue 2 tile now marked found');
  const server = await stored(page);
  check(server.score === 15 && server.collected.includes('key') && server.collected.includes('clue-2'),
    'stored state agrees: score 15, key and clue-2 collected');
});

test('B5', 'Ghost A: penalty applied once, revisit costs one move only', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  await move(page, 'east');
  await move(page, 'north');
  const status = await move(page, 'east'); // into ghost A at (2,3)
  let s = await snapshot(page);
  check(status === 200 && s.position === '(2,3)', `entered ghost A cell (2,3): HTTP ${status}, position ${s.position}`);
  check(s.moves === '21' && s.score === '-5' && s.ghosts === '1 of 2',
    `first encounter: 21 moves, score -5, ghosts 1 of 2 (got ${s.moves}, ${s.score}, ${s.ghosts})`);
  check((await page.textContent('#message')).includes('A ghost!'), 'ghost message shown on first encounter');

  await move(page, 'west');
  s = await snapshot(page);
  check(s.moves === '20' && s.score === '-5', 'stepping away costs one move, no penalty');
  await move(page, 'east'); // revisit ghost A
  s = await snapshot(page);
  check(s.position === '(2,3)' && s.moves === '19', `revisit: one move only (got ${s.moves} moves)`);
  check(s.score === '-5' && s.ghosts === '1 of 2', 'revisit: no second -5 penalty, still 1 of 2 ghosts met');
  check(!(await page.textContent('#message')).includes('A ghost!'), 'revisit shows no penalty message');
  const server = await stored(page);
  check(server.movesRemaining === 19 && server.score === -5 && server.ghostsEncountered.length === 1,
    'stored state agrees: 19 moves, score -5, one ghost encountered');
});

test('B6', 'Official route: win with score 34, 4 moves left', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  let rejected = null;
  for (const [index, dir] of OFFICIAL_ROUTE.entries()) {
    const status = await move(page, dir);
    if (status !== 200 && rejected === null) rejected = `step ${index + 1} ${dir} -> HTTP ${status}`;
  }
  check(rejected === null, `every route step accepted${rejected ? ` (first rejection: ${rejected})` : ''}`);
  const s = await snapshot(page);
  check(s.position === '(4,0)' && s.score === '34' && s.moves === '4', `final: (4,0), score 34, 4 moves (got ${s.position}, ${s.score}, ${s.moves})`);
  check(s.clues === '3 of 3' && s.key === 'Held' && s.door === 'Open' && s.ghosts === '1 of 2', 'all clues, key held, door open, one ghost met');
  const outcome = await page.textContent('#outcome');
  check(outcome.includes('You escaped the mansion') && outcome.includes('Final score 34'), `win panel shown ("${outcome}")`);
  check(await page.getAttribute('#outcome', 'data-status') === 'won', 'win panel marked won');
  const server = await stored(page);
  check(server.status === 'won' && server.score === 34 && server.movesRemaining === 4, 'stored state agrees: won, score 34, 4 moves');
});

test('B7', 'Loss: running out of moves shows the failure panel and disables controls', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  // Bounce between (0,4) and (1,4): no ghost, clue or door, so every move costs one move. 26 moves in all.
  const pattern = ['east', 'west'];
  for (let i = 0; i < 26; i += 1) {
    const status = await move(page, pattern[i % 2]);
    if (status !== 200 && i < 25) { check(false, `move ${i + 1} rejected with HTTP ${status}`); break; }
  }
  const s = await snapshot(page);
  check(s.moves === '0', `no moves left (got ${s.moves})`);
  const outcome = await page.textContent('#outcome');
  check(outcome.includes('Case failed') && outcome.includes('ran out of moves'), `failure panel shown ("${outcome}")`);
  check(await page.getAttribute('#outcome', 'data-status') === 'lost', 'failure panel marked lost');
  check((await directionsDisabled(page)).every(Boolean), 'all four move buttons disabled after loss');
  check(await page.isEnabled('#new-game'), 'New game still enabled after loss');
  const server = await stored(page);
  check(server.status === 'lost' && server.movesRemaining === 0, 'stored state agrees: lost, 0 moves');
});

test('B8', 'Controls disabled after a win; the stored state cannot change from the page', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  for (const dir of OFFICIAL_ROUTE) await move(page, dir);
  check((await directionsDisabled(page)).every(Boolean), 'all four move buttons disabled after win');
  const before = await snapshot(page);
  // Try a click through the DOM; the button is disabled, so the request must not be sent.
  let requested = false;
  page.on('request', (r) => { if (r.url().includes('/actions')) requested = true; });
  await page.evaluate(() => document.querySelector('[data-direction="north"]').click());
  await page.waitForTimeout(300);
  check(!requested, 'no action request sent from a disabled move button');
  check(JSON.stringify(await snapshot(page)) === JSON.stringify(before), 'display unchanged after attempted move');
  const server = await stored(page);
  check(server.status === 'won' && server.movesRemaining === 4, 'stored state still won with 4 moves');
});

/** Clicks Get a hint and waits for the API reply. Returns the HTTP status and parsed body. */
async function askHint(page) {
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/hint') && r.request().method() === 'POST'),
    page.click('#hint'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
  return { status: response.status(), body: await response.json().catch(() => null) };
}

test('B9', 'Hint: the server suggests a permitted direction, shown clearly; the game does not change', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const before = await snapshot(page);
  const beforeServer = await stored(page);
  const { status, body } = await askHint(page);
  check(status === 200 && body && body.hint && body.source === EXPECTED_HINT_SOURCE,
    `hint returned HTTP ${status} with source ${body?.source} (mode ${hintMode} expects ${EXPECTED_HINT_SOURCE})`);
  // At the start, the only permitted direction is east (north is a wall, west and south are the edge).
  check(body?.hint?.action?.direction === 'east', `suggested direction is east, the only permitted move (got ${body?.hint?.action?.direction})`);
  const box = page.locator('#hint-result');
  check(await box.isVisible(), 'hint panel visible');
  check((await box.locator('.hint-direction').textContent()) === 'Try east', 'direction shown as "Try east"');
  check((await box.getAttribute('data-source')) === body?.source, `source shown on the panel (${body?.source})`);
  check(JSON.stringify(await snapshot(page)) === JSON.stringify(before), 'displayed game state unchanged by the hint');
  check(JSON.stringify(await stored(page)) === JSON.stringify(beforeServer), 'stored game state unchanged by the hint');
  await move(page, 'east');
  check((await page.locator('#hint-result').isHidden()), 'hint panel cleared after a move (advice is for the old position)');
});

test('B9b', 'Hint: fallback shown; unavailable and empty replies handled; the game stays unchanged', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const before = await snapshot(page);
  const json = (status, data) => ({ status, contentType: 'application/json', body: JSON.stringify(data) });

  await page.route('**/api/sessions/*/hint', (r) => r.fulfill(json(200, {
    hint: { action: { type: 'move', direction: 'east' }, explanation: 'Fallback (simulated model timed out).' },
    source: 'fallback', requestId: 'test-b9b' })));
  let result = await askHint(page);
  check(result.status === 200 && (await page.locator('.hint-direction').textContent()) === 'Try east', 'fallback hint displayed');
  check((await page.getAttribute('#hint-result', 'data-source')) === 'fallback', 'fallback source shown');
  await page.unroute('**/api/sessions/*/hint');

  await page.route('**/api/sessions/*/hint', (r) => r.fulfill(json(503, {
    code: 'HINT_UNAVAILABLE', message: 'The hint service is unavailable; game state is unchanged.', requestId: 'test-b9b' })));
  result = await askHint(page);
  const error = await page.textContent('#error');
  check(result.status === 503 && error.includes('HINT_UNAVAILABLE') && error.includes('unavailable'), `503 shown as unavailable ("${error}")`);
  check(await page.locator('#hint-result').isHidden(), 'no stale hint shown when the service is unavailable');
  await page.unroute('**/api/sessions/*/hint');

  await page.route('**/api/sessions/*/hint', (r) => r.fulfill(json(200, { hint: null, source: 'fallback', requestId: 'test-b9b' })));
  result = await askHint(page);
  check((await page.textContent('#hint-result')).includes('No hint'), 'empty hint shown as "No hint"');
  await page.unroute('**/api/sessions/*/hint');

  const after = await snapshot(page);
  check(after.position === before.position && after.moves === before.moves && after.score === before.score && after.tiles === before.tiles,
    'game state unchanged by every hint reply, including failures');
  const server = await stored(page);
  check(server.position.x === 0 && server.position.y === 4 && server.movesRemaining === 26, 'stored state unchanged');
});

test('B9c', 'Hint is disabled after a win or a loss; the server gives no hint for a finished game', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  for (const dir of OFFICIAL_ROUTE) await move(page, dir);
  check(await page.isDisabled('#hint'), 'hint button disabled after win');
  const direct = await page.evaluate(async () => {
    const id = document.querySelector('#session-id').value;
    const r = await fetch(`/api/sessions/${encodeURIComponent(id)}/hint`, { method: 'POST' });
    return { status: r.status, body: await r.json() };
  });
  check(direct.status === 200 && direct.body.hint === null && direct.body.source === 'fallback',
    `server gives hint null after win (HTTP ${direct.status}, source ${direct.body.source})`);

  await classicGame(page);
  const pattern = ['east', 'west'];
  for (let i = 0; i < 26; i += 1) await move(page, pattern[i % 2]);
  check(await page.getAttribute('#outcome', 'data-status') === 'lost', 'loss reached');
  check(await page.isDisabled('#hint'), 'hint button disabled after loss');
});

test('B9d', 'Hints never suggest an illegal direction: each suggested move is accepted by the server', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  let played = 0;
  const rejected = [];
  while (played < 14 && !(await page.isDisabled('#hint'))) {
    const { status, body } = await askHint(page);
    if (status !== 200 || !body?.hint) { rejected.push(`step ${played + 1}: hint request HTTP ${status}, hint ${JSON.stringify(body?.hint ?? null)}`); break; }
    const direction = body.hint.action.direction;
    const moved = await move(page, direction);
    if (moved !== 200) rejected.push(`step ${played + 1}: hinted ${direction} was rejected with HTTP ${moved}`);
    played += 1;
    if (rejected.length) break;
  }
  check(rejected.length === 0, `every hinted move accepted${rejected.length ? ` (${rejected.join('; ')})` : ''}`);
  check(played >= 5, `played at least 5 hinted moves (played ${played})`);
  const server = await stored(page);
  check(server.movesRemaining < 26, 'the hinted moves were applied by the server');
});

test('B10', 'Session restores after a page refresh; unknown saved session is forgotten', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  await move(page, 'east');
  await move(page, 'east'); // key
  const before = await snapshot(page);
  const sessionId = await page.inputValue('#session-id');
  check(await page.evaluate((k) => localStorage.getItem(k), MANSION_KEY) === sessionId, 'session ID stored under haunted-mansion key');

  await page.reload();
  await openMansion(page);
  await page.waitForFunction(() => document.querySelector('[data-field="position"]').textContent !== '-');
  const after = await snapshot(page);
  check(JSON.stringify(after) === JSON.stringify(before), 'after refresh: same position, moves, score, key and tiles');
  check(await page.inputValue('#session-id') === sessionId, 'after refresh: same session ID');

  await page.evaluate((k) => localStorage.setItem(k, '00000000000000000000000000000000'), MANSION_KEY);
  await page.reload();
  await openMansion(page);
  await page.waitForFunction(() => !document.querySelector('#error').hidden);
  const err = await page.textContent('#error');
  check(err.includes('could not be found') || err.includes('NOT_FOUND'), `unknown saved session shows NOT_FOUND ("${err}")`);
  check(await page.evaluate((k) => localStorage.getItem(k), MANSION_KEY) === null, 'unknown saved session removed from localStorage');
});

test('B12', 'Narrow layout (360 px): no horizontal scroll, board square and inside the screen', async (page, check) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await openMansion(page);
  await classicGame(page);
  const m = await page.evaluate(() => {
    const board = document.querySelector('#board').getBoundingClientRect();
    const tiles = [...document.querySelectorAll('.tile')].map((t) => t.getBoundingClientRect());
    return {
      scrollWide: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      boardW: board.width, boardH: board.height,
      boardRight: board.right, vw: window.innerWidth,
      tilesInside: tiles.every((r) => r.left >= 0 && r.right <= window.innerWidth + 0.5),
      tilesSmallestSide: Math.min(...tiles.map((r) => Math.min(r.width, r.height))),
    };
  });
  check(!m.scrollWide, 'no horizontal scroll at 360 px');
  check(Math.abs(m.boardW - m.boardH) < 2, `board square (${m.boardW.toFixed(0)} x ${m.boardH.toFixed(0)})`);
  check(m.boardRight <= m.vw && m.tilesInside, 'board and every tile inside the 360 px screen');
  check(m.tilesSmallestSide >= 30, `tiles at least 30 px (smallest ${m.tilesSmallestSide.toFixed(0)} px)`);
});

test('B13', 'No hidden information: every tile is visible and labelled', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const tiles = await page.locator('.tile').all();
  let visible = 0; let labelled = 0;
  for (const el of tiles) {
    if (await el.isVisible()) visible += 1;
    const label = await el.getAttribute('aria-label');
    if (label && label.length > 0) labelled += 1;
  }
  check(visible === 25, `all 25 tiles visible (got ${visible})`);
  check(labelled === 25, `all 25 tiles have an accessible label (got ${labelled})`);
});

test('B14', 'Ghosts visible before any encounter; legend shows the penalty values', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const a = await tileLabel(page, 2, 3);
  const b = await tileLabel(page, 4, 2);
  check(a.startsWith('Ghost A') && !a.includes('already met'), `ghost A drawn at (2,3) before encounter (${a})`);
  check(b.startsWith('Ghost B') && !b.includes('already met'), `ghost B drawn at (4,2) before encounter (${b})`);
  check(await page.locator('.tile[data-x="2"][data-y="3"] use').getAttribute('href') === '#s-ghost', 'ghost A has its sprite');
  check(await page.locator('.tile[data-x="4"][data-y="2"] use').getAttribute('href') === '#s-ghost', 'ghost B has its sprite');
  const legend = await page.textContent('.legend');
  check(legend.includes('2 moves') && legend.includes('5 score'), 'legend shows 2 moves and 5 score');
});

test('B15', 'Fail next save: the failure is shown, the state is unchanged, the checkbox resets', async (page, check) => {
  await openMansion(page);
  await classicGame(page);
  const before = await snapshot(page);
  // The Testing section is collapsed by default. A user opens it first.
  await page.locator('details', { hasText: 'Testing' }).locator('summary').click();
  await page.check('#fail-next');
  const status = await move(page, 'east');
  const after = await snapshot(page);
  check(status === 500, `failed save returns HTTP 500 (got ${status})`);
  check(after.error.includes('SAVE_FAILED') && after.error.includes('could not be saved'), `failure message shown ("${after.error}")`);
  check(after.position === before.position && after.moves === before.moves && after.score === before.score,
    'display keeps the last confirmed state');
  check(!(await page.isChecked('#fail-next')), 'Fail next save resets after one request');
  const server = await stored(page);
  check(server.position.x === 0 && server.position.y === 4 && server.movesRemaining === 26,
    'stored state equals the confirmed state after a failed save');
  await move(page, 'east');
  const next = await snapshot(page);
  check(next.position === '(1,4)' && next.moves === '25' && next.error === '', 'the next move succeeds and clears the error');
});

test('B16', 'Each New game gets a new arrangement, drawn from the board the server stored', async (page, check) => {
  await openMansion(page);
  const layouts = [];
  for (let i = 0; i < 3; i += 1) {
    await newGame(page);
    layouts.push(await layoutOf(page));
    const board = await storedBoard(page);
    const expected = [
      ...board.walls.map((w) => [w.x, w.y, 'Wall']),
      ...board.clues.map((c) => [c.x, c.y, 'Clue']),
      [board.key.x, board.key.y, 'Key'],
      [board.doors[0].x, board.doors[0].y, 'Mansion door'],
      ...board.ghosts.map((g) => [g.x, g.y, 'Ghost']),
      [board.exit.x, board.exit.y, 'Exit'],
    ];
    const wrong = [];
    for (const [x, y, label] of expected) {
      const shown = await tileLabel(page, x, y);
      if (!shown || !shown.startsWith(label)) wrong.push(`(${x},${y}) expected ${label}, shows ${shown}`);
    }
    check(wrong.length === 0, `game ${i + 1}: every wall and object is drawn where the server stored it${wrong.length ? ` (${wrong[0]})` : ''}`);
  }
  check(new Set(layouts).size === 3, 'three New game clicks show three different arrangements');
});

test('B17', 'A reloaded game keeps its own arrangement', async (page, check) => {
  await openMansion(page);
  await newGame(page);
  const before = await layoutOf(page);
  const sessionId = await page.inputValue('#session-id');
  await page.reload();
  await page.waitForFunction(() => document.querySelector('#session-id').value !== '' && document.querySelector('#busy').hidden);
  check(await page.inputValue('#session-id') === sessionId, 'the same session is restored after reload');
  check(await layoutOf(page) === before, 'the restored game has the same arrangement');
});

test('B11', 'The root address opens the Haunted Mansion page (the only page in this release)', async (page, check) => {
  await page.goto(`${base}/`);
  await page.waitForSelector('.tile');
  check(await page.locator('.tile').count() === 25, 'root page draws the 5x5 board (25 tiles)');
  check(await page.locator('.cell').count() === 0, 'no other game board is drawn');
  check((await page.title()).includes('Haunted Mansion'), 'page title names Haunted Mansion');
});

// ---------------------------------------------------------------- runner
const browser = await chromium.launch();
let passed = 0; let failed = 0;
try {
  for (const t of tests) {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const page = await context.newPage();
    const problems = [];
    const check = (condition, message) => { if (!condition) problems.push(message); };
    page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
    // Chromium logs "Failed to load resource" for every 4xx/5xx response. The negative tests cause those
    // on purpose and assert each status directly, so that generic message is ignored. Other errors count.
    page.on('console', (m) => {
      if (m.type() === 'error' && !m.text().startsWith('Failed to load resource')) problems.push(`console error: ${m.text()}`);
    });
    try {
      await t.fn(page, check);
    } catch (error) {
      problems.push(`exception: ${error.message.split('\n')[0]}`);
    } finally {
      await context.close();
    }
    if (problems.length === 0) {
      passed += 1;
      console.log(`  PASS ${t.id}  ${t.title}`);
    } else {
      failed += 1;
      console.log(`  FAIL ${t.id}  ${t.title}`);
      for (const p of problems) console.log(`         - ${p}`);
    }
  }
} finally {
  await browser.close();
}
console.log(`\nPASS ${passed}  FAIL ${failed}  (total ${tests.length})`);
process.exit(failed === 0 ? 0 : 1);

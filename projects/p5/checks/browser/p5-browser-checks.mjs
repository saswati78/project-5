// P5 owned browser checks (Chromium via the supplied Playwright install).
//   W5_BROWSER_DIR=<supplied browser dir> node p5-browser-checks.mjs <baseUrl> <scenario>
// scenario: completion | reload | hint-unavailable
// Each scenario prints ok/FAIL lines and exits 0 only when every check passes.
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const browserDir = process.env.W5_BROWSER_DIR;
if (!browserDir) {
  console.error('FAIL W5_BROWSER_DIR is not set (point it at assets/integrated-release/browser)');
  process.exit(2);
}
const { chromium } = await import(pathToFileURL(path.join(browserDir, 'node_modules/playwright/index.mjs')).href);

const [base, scenario] = process.argv.slice(2);
let failures = 0;
let checks = 0;
function check(condition, message) {
  checks += 1;
  console.log(`  ${condition ? 'ok  ' : 'FAIL'} browser[${scenario}]: ${message}`);
  if (!condition) failures += 1;
}

const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  await page.goto(base);
  const idle = () => page.waitForSelector('#busy', { state: 'hidden' });
  const click = async (selector) => { await page.click(selector); await idle(); };
  const field = (name) => page.locator(`[data-field="${name}"]`).innerText();
  const shown = async () => ({
    position: await field('position'), moves: await field('movesRemaining'), score: await field('score'),
    collected: await field('collected'), status: await field('status'),
  });
  const directionButtons = () => page.locator('[data-direction]');
  const storedState = (id) => page.evaluate(async (sid) =>
    (await (await fetch(`/api/sessions/${sid}`)).json()).state, id);
  const sessionIdValue = () => page.inputValue('#session-id');
  await page.waitForSelector('.cell');

  if (scenario === 'completion') {
    await click('#new-game');
    for (const d of ['east', 'east', 'south', 'south']) await click(`[data-direction="${d}"]`);
    const won = await shown();
    check(won.status === 'won' && won.score === '10', 'East, East, South, South wins with score 10');

    const message = page.locator('#completion');
    check(await message.count() === 1 && await message.isVisible(), 'a completion message is visible after the win');
    const text = (await message.count()) ? await message.innerText() : '';
    check(/won/i.test(text) && text.includes('10'), `the completion message says the player won with score 10 (${text})`);

    const enabled = await directionButtons().evaluateAll((els) => els.filter((e) => !e.disabled).length);
    check(enabled === 0, `all four move controls are disabled after the win (enabled: ${enabled})`);

    // A direct API request is rejected and the stored state does not change.
    const before = await storedState(await sessionIdValue());
    const rejected = await page.evaluate(async (sid) => {
      const r = await fetch(`/api/sessions/${sid}/actions`, { method: 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ type: 'move', direction: 'west' }) });
      return { status: r.status, body: await r.json() };
    }, await sessionIdValue());
    check(rejected.status === 409 && rejected.body.code === 'GAME_COMPLETE',
      `a move after completion returns 409 GAME_COMPLETE (got ${rejected.status} ${rejected.body.code})`);
    check(typeof rejected.body.requestId === 'string' && rejected.body.requestId.length > 0,
      'the rejected completed-game request carries a requestId');
    const after = await storedState(await sessionIdValue());
    check(JSON.stringify(before) === JSON.stringify(after), 'stored state is unchanged by the rejected action');
    check(JSON.stringify(await shown()) === JSON.stringify(won), 'the page still shows the confirmed won state');
  }

  if (scenario === 'reload') {
    await click('#new-game');
    await click('[data-direction="east"]');
    const beforeReload = await shown();
    const id = await sessionIdValue();
    await page.reload();
    await page.waitForSelector('.cell');
    await idle();
    check((await sessionIdValue()) === id, 'after a browser refresh the session ID is restored');
    check(JSON.stringify(await shown()) === JSON.stringify(beforeReload),
      'after a browser refresh the last confirmed state is restored from the server');
    await click('[data-direction="east"]');
    check((await field('position')) === '(2,0)', 'the restored session accepts further moves');
  }

  if (scenario === 'reload-missing') {
    // A remembered session that no longer exists on the server: clear message, stale ID forgotten, page still usable.
    const missing = '0'.repeat(32);
    await page.evaluate((id) => localStorage.setItem('treasure-hunt.lastSessionId', id), missing);
    await page.reload();
    await page.waitForSelector('.cell');
    await idle();
    const error = await page.locator('#error').innerText();
    check(error.includes('NOT_FOUND') && /could not be found/i.test(error), `a missing remembered session shows a clear NOT_FOUND message (${error})`);
    const stillSaved = await page.evaluate(() => localStorage.getItem('treasure-hunt.lastSessionId'));
    check(stillSaved === null, 'the stale session ID is forgotten');
    check((await field('status')) === '-', 'no state is shown for the missing session');
    await click('#new-game');
    check((await field('position')) === '(0,0)' && (await page.locator('#error').isHidden()),
      'New game still works after the missing session, and the error is cleared');
  }

  if (scenario === 'layout') {
    await page.setViewportSize({ width: 360, height: 740 });
    await page.reload();
    await page.waitForSelector('.cell');
    await click('#new-game');
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(overflow <= 0, `no horizontal scrolling at 360px wide (overflow ${overflow}px)`);
    const boardBox = await page.locator('#board').boundingBox();
    check(boardBox !== null && boardBox.x >= 0 && boardBox.x + boardBox.width <= 360,
      `the board fits inside a 360px viewport (${JSON.stringify(boardBox)})`);
    const moveBox = await page.locator('[data-direction="east"]').boundingBox();
    check(moveBox !== null && moveBox.x + moveBox.width <= 360, 'the move controls fit inside a 360px viewport');
  }

  if (scenario === 'hint-unavailable') {
    await click('#new-game');
    await click('[data-direction="east"]');
    const before = await shown();
    await click('#hint');
    const error = await page.locator('#error').innerText();
    check(error.includes('HINT_UNAVAILABLE'), `a hint failure shows HINT_UNAVAILABLE (${error})`);
    check(/unavailable/i.test(error) && /unchanged/i.test(error), 'the hint failure message says the service is unavailable and state is unchanged');
    check(await page.locator('#hint-result').isHidden(), 'no hint text is shown after a failure');
    check(JSON.stringify(await shown()) === JSON.stringify(before), 'a hint failure leaves the displayed state unchanged');
    const stored = await storedState(await sessionIdValue());
    check(stored.position.x === 1 && stored.position.y === 0 && stored.movesRemaining === 5, 'a hint failure leaves the stored state unchanged');
  }
} finally {
  await browser.close();
}
console.log(failures === 0 ? `PASS browser ${scenario} (${checks} checks)` : `FAIL browser ${scenario} (${failures} of ${checks} failed)`);
process.exit(failures === 0 ? 0 : 1);

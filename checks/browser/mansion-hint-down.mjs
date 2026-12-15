// J4 browser check: the hint service is stopped. The Mansion page must show the unavailable message,
// leave the game unchanged, and still accept a move. Chromium (Playwright), the same API as the other checks.
//   node mansion-hint-down.mjs <baseUrl>
// The API behind baseUrl must have HINT_URL pointing at a port with no listener (set by
// checks/mansion_hint_failure_check.py). Nothing here starts or stops a service.
import { chromium } from 'playwright';

const [base] = process.argv.slice(2);
if (!base) {
  console.error('usage: node mansion-hint-down.mjs <baseUrl>');
  process.exit(2);
}
const MANSION = `${base}/mansion.html`;
const MESSAGE = 'The hint service is unavailable. The game is unchanged.';

const results = [];
const check = (label, ok) => results.push([label, Boolean(ok)]);
const problems = [];

const browser = await chromium.launch();
try {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
  // "Failed to load resource" is the expected browser message for the 503 response; any other error counts.
  page.on('console', (m) => {
    if (m.type() === 'error' && !m.text().startsWith('Failed to load resource')) problems.push(`console error: ${m.text()}`);
  });

  await page.goto(MANSION);
  await page.waitForSelector('.tile');
  await page.waitForFunction(() => document.querySelector('#loading').hidden);
  // A classic-board game (east is the legal first move here), loaded through the page's Load box.
  const sessionId = await page.evaluate(async () => {
    const r = await fetch('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ boardId: 'mansion-5x5', layout: 'classic' }),
    });
    return (await r.json()).sessionId;
  });
  await page.fill('#session-id', sessionId);
  await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/sessions/') && r.request().method() === 'GET'),
    page.click('#load-session'),
  ]);
  await page.waitForFunction(() => document.querySelector('#busy').hidden);

  const storedState = () => page.evaluate(async () => {
    const id = document.querySelector('#session-id').value;
    const r = await fetch(`/api/sessions/${encodeURIComponent(id)}`);
    return r.json();
  });
  const before = await storedState();

  const hintReply = page.waitForResponse((r) => r.url().includes('/hint') && r.request().method() === 'POST');
  await page.click('#hint');
  const response = await hintReply;
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
  const body = await response.json().catch(() => null);
  check(`Get a hint: HTTP 503 from the API (got ${response.status()})`, response.status() === 503);
  check(`Get a hint: code HINT_UNAVAILABLE (got ${body?.code})`, body?.code === 'HINT_UNAVAILABLE');
  check('error panel visible', await page.isVisible('#error'));
  const errorText = (await page.textContent('#error')) ?? '';
  check(`error panel shows "${MESSAGE}"`, errorText.includes(MESSAGE));
  check('no hint panel shown', await page.locator('#hint-result').isHidden());
  const afterHint = await storedState();
  check('stored state unchanged by the failed hint', JSON.stringify(afterHint) === JSON.stringify(before));

  const moveReply = page.waitForResponse((r) => r.url().includes('/actions') && r.request().method() === 'POST');
  await page.click('[data-direction="east"]');
  const moved = await moveReply;
  await page.waitForFunction(() => document.querySelector('#busy').hidden);
  check(`move east still accepted while the hint service is down (HTTP ${moved.status()})`, moved.status() === 200);
  const afterMove = await storedState();
  check('the move charged one move (26 -> 25)',
    afterMove.state.movesRemaining === before.state.movesRemaining - 1 && afterMove.state.movesRemaining === 25);

  check('no page errors or console errors other than the expected resource message', problems.length === 0);
  await context.close();
} finally {
  await browser.close();
}

for (const [label, ok] of results) console.log(`  ${ok ? 'ok  ' : 'FAIL'} ${label}`);
for (const p of problems) console.log(`  - ${p}`);
const passed = results.every(([, ok]) => ok);
console.log(`${passed ? 'PASS' : 'FAIL'} mansion hint service down in the browser (${results.filter(([, ok]) => ok).length}/${results.length})`);
process.exit(passed ? 0 : 1);

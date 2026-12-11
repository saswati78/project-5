// P5 owned evidence capture: screenshots of the running game through the supplied Chromium/Playwright.
//   W5_BROWSER_DIR=<supplied browser dir> node p5-screenshots.mjs <baseUrl> <outDir>
// Writes PNG files and prints the observed page text so the screenshots can be checked against it.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const browserDir = process.env.W5_BROWSER_DIR;
const { chromium } = await import(pathToFileURL(path.join(browserDir, 'node_modules/playwright/index.mjs')).href);
const [base, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 900, height: 620 } });
  await page.goto(base);
  await page.waitForSelector('.cell');
  const idle = () => page.waitForSelector('#busy', { state: 'hidden' });
  const click = async (selector) => { await page.click(selector); await idle(); };
  const field = (name) => page.locator(`[data-field="${name}"]`).innerText();

  await click('#new-game');
  await page.screenshot({ path: path.join(outDir, '1-new-game.png') });
  for (const d of ['east', 'east', 'south', 'south']) await click(`[data-direction="${d}"]`);
  console.log('win message:', await page.locator('#completion').innerText());
  console.log('status:', await field('status'), 'score:', await field('score'));
  console.log('enabled move buttons after win:',
    await page.locator('[data-direction]').evaluateAll((els) => els.filter((e) => !e.disabled).length));
  await page.screenshot({ path: path.join(outDir, '2-won-controls-disabled.png') });

  // Browser refresh: the last session should come back from the server.
  const idBefore = await page.inputValue('#session-id');
  await page.reload();
  await page.waitForSelector('.cell');
  await idle();
  console.log('after refresh, session ID restored:', (await page.inputValue('#session-id')) === idBefore,
    'status:', await field('status'));
  await page.screenshot({ path: path.join(outDir, '3-after-refresh-restored.png') });

  await page.setViewportSize({ width: 360, height: 740 });
  await page.screenshot({ path: path.join(outDir, '4-narrow-360px.png'), fullPage: true });
} finally {
  await browser.close();
}
console.log(`screenshots written to ${outDir}`);

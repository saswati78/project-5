// P5 owned evidence capture: Grafana "Hint request evidence" dashboard filtered by one request ID.
//   W5_BROWSER_DIR=<supplied browser dir> node p5-grafana-screenshot.mjs <grafanaDashboardUrl> <outPng>
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const browserDir = process.env.W5_BROWSER_DIR;
const { chromium } = await import(pathToFileURL(path.join(browserDir, 'node_modules/playwright/index.mjs')).href);
const [url, out] = process.argv.slice(2);
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(12000); // let the panels query Loki through the data source
  console.log('page title:', await page.title());
  await page.screenshot({ path: out, fullPage: false });
  console.log('written', out);
} finally {
  await browser.close();
}

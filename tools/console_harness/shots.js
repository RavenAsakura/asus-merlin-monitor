// README screenshots of the Console through server.py (start it with --anonymize so no real name, MAC or public
// address is in the pictures). One viewport-sized PNG per view.
//   node shots.js <out dir>     env: PLAYWRIGHT_CORE, CHROME, BASE (default http://127.0.0.1:18081)
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const OUT = process.argv[2];
const BASE = process.env.BASE || 'http://127.0.0.1:18081';
const VIEWS = [
  ['dashboard', 'dashboard', {}],
  ['topology', 'topology', {}],
  ['clients', 'clients', {}],
  ['radios', 'radios', {}],
  ['ports', 'ports', {}],
  ['traffic-monitor', 'insights', { insights: { tab: 'tmon' } }],
  ['traffic-monitor-24h', 'insights', { insights: { tab: 'tmon', tmv: '24h' } }],
  ['insights-wifi', 'insights', { insights: { tab: 'wifi' } }],
  ['storage', 'storage', {}],
];
(async () => {
  const b = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  for (const [name, page, st] of VIEWS) {
    const p = await b.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
    await p.goto(`${BASE}/d/console-${page}?st=${encodeURIComponent(JSON.stringify(st))}`);
    await p.waitForSelector('#u-main .u-page, #u-main .u-dash, #u-main .u-set, #u-main .u-errorbox', { timeout: 150000 });
    await p.waitForTimeout(name.startsWith('traffic-monitor') ? 9000 : 4000);    // live charts fill in a few seconds
    if (process.env.NO_SHOTS !== '1') await p.screenshot({ path: `${OUT}/${name}.png` });
    console.log(name);
    await p.close();
  }
  await b.close();
})();

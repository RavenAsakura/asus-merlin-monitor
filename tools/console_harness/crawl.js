// Visits every console page, the six Insights tabs and three side panels through server.py and writes, per view, a
// screenshot, the visible text and a report (error boxes, empty states, console errors).
//   node crawl.js <out dir>     env: PLAYWRIGHT_CORE, CHROME, BASE (default http://127.0.0.1:18081)
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const fs = require('fs');
const OUT = process.argv[2];
const BASE = process.env.BASE || 'http://127.0.0.1:18081';
const runs = [];
for (const p of ['dashboard', 'topology', 'devices', 'ports', 'radios', 'clients', 'alarms', 'storage', 'integrations', 'syslog', 'settings']) runs.push([p, p, '{}']);
for (const t of ['tmon', 'flows', 'traffic', 'internet', 'dns', 'wifi']) runs.push(['insights-' + t, 'insights', JSON.stringify({ insights: { tab: t } })]);
(async () => {
  const b = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  const report = {};
  const visit = async (name, page, st, panelSel) => {
    const p = await b.newPage({ viewport: { width: 1600, height: 1100 } });
    const errs = [];
    p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 220)); });
    p.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message));
    await p.goto(`${BASE}/d/console-${page}?st=${encodeURIComponent(st)}`);
    try { await p.waitForSelector('#u-main .u-page, #u-main .u-dash, #u-main .u-set, #u-main .u-errorbox', { timeout: 150000 }); } catch (e) { errs.push('TIMEOUT'); }
    await p.waitForTimeout(2500);
    if (panelSel) { const el = await p.$(panelSel); if (el) { await el.click(); await p.waitForTimeout(6000); } else errs.push('no panel element ' + panelSel); }
    const info = await p.evaluate((pn) => {
      const sc = pn ? document.querySelector('#u-panel') : document.querySelector('#u-main');
      return { errbox: !!document.querySelector('.u-errorbox'), empties: [...sc.querySelectorAll('.u-empty')].map((e) => e.textContent.trim()), dashes: (sc.innerText.match(/—/g) || []).length,
        text: sc.innerText.replace(/\n{2,}/g, '\n').slice(0, 6000) };
    }, !!panelSel);
    await p.evaluate(() => { const m = document.querySelector('#u-main'); m.style.height = 'auto'; m.style.overflow = 'visible'; });
    await p.screenshot({ path: `${OUT}/${name}.png`, fullPage: !panelSel });
    fs.writeFileSync(`${OUT}/${name}.txt`, info.text);
    report[name] = { errbox: info.errbox, empties: info.empties, dashes: info.dashes, errs: errs.filter((e) => !/status of 404/.test(e)) };
    await p.close();
  };
  for (const [n, pg, st] of runs) await visit(n, pg, st);
  await visit('panel-client', 'clients', '{}', '[data-act^="open:client:"]');
  await visit('panel-router', 'devices', '{}', '[data-act="open:device:router"]');
  await visit('panel-radio', 'radios', '{}', '[data-act^="open:radio:"]');
  fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(report, null, 1));
  for (const [k, v] of Object.entries(report)) console.log(k.padEnd(18), v.errbox ? 'ERRORBOX' : 'ok', 'empties:', v.empties.length, JSON.stringify(v.empties).slice(0, 160), 'dashes:', v.dashes, v.errs.length ? 'ERRS:' + JSON.stringify(v.errs).slice(0, 300) : '');
  await b.close();
})();

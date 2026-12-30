// "Most Active Clients": top stations by current throughput. Clicking a tile selects that client in the
// $client variable (Client Detail row) and scrolls to that row.
// Refs: A throughput bps by name (top 10, Traffic Analyzer, Wi-Fi and wired), B known LAN clients, K device family
const list = rows('A').map((r) => ({ n: r.name, v: num(r.v) || 0 })).filter((x) => x.n).sort((a, b) => b.v - a.v).slice(0, 10);
const G = context.grafana || {};
const current = typeof G.replaceVariables === 'function' ? G.replaceVariables('$client') : '';
const tiles = list.map((x) => {
  const sel = x.n === current;
  // One border colour for every tile (palette blue); the selected client gets a brighter ring.
  const glow = sel ? 'border-color:#4797ff;box-shadow:0 0 0 3px #4797ff55;' : '';
  return `<div class="tile ux-pick" data-client="${esc(x.n)}" title="${esc(x.n)} · ${fmtBps(x.v)} · click for details" style="cursor:pointer">` +
    `<div class="ic" style="${glow}">${devIcon(x.n, 30)}</div>` +
    `<div class="t1"${sel ? ' style="font-weight:600"' : ''}>${esc(x.n)}</div><div class="t2">${fmtBps(x.v)}</div></div>`;
}).join('');
render(`
<div class="ux-h"><h3>Most Active Clients</h3><span class="mut" style="font-size:13px">${one('B') === null ? '' : one('B') + ' clients'}${list.length ? ' · click for details' : ''}</span></div>
${list.length ? `<div class="tiles">${tiles}</div>` : '<div class="ux-empty">No client activity.</div>'}
<style>.ux-pick:hover .ic{background:#18233a}.ux-pick:hover .t1{color:#fff}</style>`);

if (context.element.querySelectorAll && G.locationService) {
  context.element.querySelectorAll('.ux-pick').forEach((el) => el.addEventListener('click', () => {
    G.locationService.partial({ 'var-client': el.getAttribute('data-client') }, true);
    // Bring the Client Detail row into view (best effort: the row header is found by its title).
    setTimeout(() => {
      const row = Array.from(document.querySelectorAll('[data-testid*="dashboard-row-title"], .dashboard-row__title'))
        .find((r) => /Client Detail/.test(r.textContent || r.getAttribute('data-testid') || ''));
      if (row && row.scrollIntoView) row.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 300);
  }));
}

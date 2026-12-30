// "DNS Protection": Pi-hole 24 h summary from the existing pihole-exporter job.
// Refs: A total queries, B blocked, C blocked %, D unique clients, E blocking enabled,
//       F top domains, G top blocked domains, H top clients, I top blocked clients, J cached, K forwarded
const q = one('A'), bl = one('B'), pct = one('C'), uc = one('D'), en = one('E'), cached = one('J'), fwd = one('K');
const top = (ref, key) => rows(ref).map((r) => ({ k: r[key] || r.client || '?', v: num(r.v) || 0 }))
  .filter((x) => x.v > 0).sort((a, b) => b.v - a.v).slice(0, 10);
const nf = (n) => (n === null ? '–' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e4 ? (n / 1e3).toFixed(1) + 'k' : Math.round(n).toLocaleString('en-US'));
function list(title, items, color) {
  const max = Math.max(1, ...items.map((i) => i.v));
  // Name, bar and count stay together: the name column is capped and the bar takes the remaining width.
  const lis = items.map((i) => `<div style="display:flex;align-items:center;gap:8px;padding:3px 0">` +
    `<span style="flex:0 1 auto;width:150px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(i.k)}">${esc(i.k)}</span>` +
    `<span class="bar" style="flex:1;min-width:30px"><i style="width:${Math.max(3, (i.v / max) * 100)}%;background:${color}"></i></span>` +
    `<span style="width:46px;text-align:right">${nf(i.v)}</span></div>`).join('');
  return `<div style="flex:1;min-width:0;align-self:stretch;border-left:1px solid #4a505a;padding-left:20px"><div style="font-weight:600;margin-bottom:6px">${title}</div>${lis || '<div class="mut">No data</div>'}</div>`;
}
const stat = (label, value, cls) => `<div style="display:flex;flex-direction:column;gap:3px"><span class="mut" style="font-size:13px">${label}</span><span class="${cls || ''}" style="font-size:32px;font-weight:600;line-height:1.1">${value}</span></div>`;
const clients = top('H', 'name').map((x) => x);
render(`
<div class="ux-h"><h3>DNS Protection · Pi-hole</h3><span class="${en === 1 ? 'ok' : 'bad'}" style="font-size:13px">${en === 1 ? 'Blocking enabled' : en === 0 ? 'Blocking disabled' : ''}</span></div>
<div style="display:flex;gap:20px;align-items:flex-start">
  <div style="display:grid;grid-template-columns:repeat(2,minmax(110px,auto));gap:20px 44px;flex:none;padding:4px 8px 0 4px">
    ${stat('Queries 24h', nf(q))}${stat('Blocked', nf(bl), 'bad')}
    ${stat('Blocked %', pct === null ? '–' : pct.toFixed(1) + '%', 'warn')}${stat('Clients', nf(uc))}
    ${stat('Cached', nf(cached), 'dn')}${stat('Forwarded', nf(fwd), 'upc')}
  </div>
  ${list('Top Domains', top('F', 'domain'), '#1f6fff')}
  ${list('Top Blocked', top('G', 'domain'), '#f04a4a')}
  ${list('Top Clients', clients, '#39c45b')}
  ${list('Most Blocked Clients', top('I', 'name'), '#f5a623')}
</div>`);

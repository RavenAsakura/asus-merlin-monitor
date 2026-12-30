// "WiFi Technology": associated clients by PHY generation and band.
// Refs: A count by (wifi_generation, band), B avg RSSI by group, C throughput bps by group
const g = {};
const key = (r) => `${r.wifi_generation || 'unknown'}|${r.band || ''}`;
const get = (r) => (g[key(r)] = g[key(r)] || { gen: r.wifi_generation || 'unknown', band: r.band || '', n: 0, rssi: null, bps: 0 });
rows('A').forEach((r) => { get(r).n = num(r.v) || 0; });
rows('B').forEach((r) => { get(r).rssi = num(r.v); });
rows('C').forEach((r) => { get(r).bps = num(r.v) || 0; });
const list = Object.values(g).filter((x) => x.n > 0).sort((a, b) => b.n - a.n || b.bps - a.bps);
const total = list.reduce((a, x) => a + x.n, 0);
const maxBps = Math.max(1, ...list.map((x) => x.bps));
const cols = ['#1f6fff', '#4797ff', '#7db6ff', '#41c6f2', '#2a5bb8', '#a9cdfa'];
const parts = list.map((x, k) => ({ v: x.n, color: cols[k % cols.length] }));
const trs = list.slice(0, 5).map((x, k) => {
  const [q, cls] = quality(x.rssi);
  const w = Math.max(x.bps > 0 ? 4 : 0, Math.round((x.bps / maxBps) * 100));
  return `<tr><td><span class="dot" style="background:${cols[k % cols.length]}"></span>${esc(x.gen.replace('Wi-Fi', 'WiFi'))}&nbsp;&nbsp;<span style="color:#d7d9dc">${esc(bandTxt(x.band))}</span></td>` +
    `<td style="text-align:left"><span class="bar" title="${fmtBps(x.bps)}"><i style="width:${w}%"></i></span></td>` +
    `<td class="${cls}" style="text-align:left" title="${x.rssi === null ? '' : Math.round(x.rssi) + ' dBm avg'}">${q}</td><td>${x.n}</td></tr>`;
}).join('');

render(`
<div class="ux-h"><h3>WiFi Technology</h3><span class="mut" style="font-size:13px">driver assoclist</span></div>
<div class="ux-body">
  ${donut(parts, 158, 13, String(total), 'Total Connections')}
  ${list.length ? `<table class="ux-t"><tr><th>Type</th><th style="text-align:left">Activity</th><th style="text-align:left">Experience</th><th>Connections</th></tr>${trs}</table>`
    : '<div class="ux-empty">No associated stations.</div>'}
</div>`);

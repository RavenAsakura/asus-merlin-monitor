// "Wi-Fi Link Quality": per associated station, signal vs negotiated PHY rate, retries and hints.
// Refs (all instant, by mac): A info (name, band, wifi_generation), B RSSI dBm, C PHY rate AP->client (download),
//   D PHY rate client->AP (upload), E max PHY rate capability, F link bandwidth MHz, G retry % (10 min),
//   H current throughput bps (both directions)
const by = {};
const put = (ref, key) => rows(ref).forEach((r) => { if (r.mac) { (by[r.mac] = by[r.mac] || { mac: r.mac })[key] = num(r.v); } });
rows('A').forEach((r) => { if (r.mac) Object.assign(by[r.mac] = by[r.mac] || { mac: r.mac }, { name: r.name, band: r.band, gen: r.wifi_generation }); });
put('B', 'rssi'); put('C', 'dn'); put('D', 'up'); put('E', 'max'); put('F', 'bw'); put('G', 'retry'); put('H', 'thr');
const list = Object.values(by).filter((c) => c.name && c.rssi !== undefined && c.rssi !== null)
  .sort((a, b) => a.rssi - b.rssi);

const mbps = (b) => (b === null || b === undefined ? '–' : b >= 1e9 ? (b / 1e9).toFixed(2) + ' Gbps' : Math.round(b / 1e6) + ' Mbps');
const QCOL = { ok: '#39c45b', warn: '#f5a623', bad: '#f04a4a', mut: '#8b8e94' };
function hints(c) {
  const h = [];
  if (c.rssi < -75) h.push(['bad', 'Weak signal: far from the router or behind walls']);
  else if (c.rssi < -67) h.push(['warn', 'Fair signal: speed drops with distance']);
  if (c.retry !== null && c.retry !== undefined && c.thr > 1e5 && c.retry >= 20) {
    h.push([c.retry >= 40 ? 'bad' : 'warn', 'Many retransmissions: interference or congestion']);
  }
  // VHT/HE/EHT rates on 2.4 GHz usually come from a dual-band chip, but that is not proof of a 5 GHz radio.
  if (/2\.4/.test(c.band || '') && /Wi-Fi [567]/.test(c.gen || '') && c.rssi >= -60) {
    h.push(['mut', 'Strong signal on 2.4 GHz: if it supports 5 GHz it would be faster there']);
  }
  return h;
}
let attention = 0;
const trs = list.map((c) => {
  const [q, cls] = quality(c.rssi);
  const pos = Math.max(4, Math.min(100, ((c.rssi + 90) / 50) * 100));
  const hs = hints(c);
  if (hs.some((x) => x[0] !== 'mut')) attention++;
  const pct = c.max ? Math.round((Math.max(c.dn || 0, c.up || 0) / c.max) * 100) : null;
  const band = [bandTxt(c.band), c.bw ? c.bw + ' MHz' : '', c.gen && c.gen !== 'unknown' ? c.gen : ''].filter(Boolean).join(' · ');
  const retry = c.retry === null || c.retry === undefined || !(c.thr > 1e5) ? '<span class="mut">–</span>'
    : `<span class="${c.retry >= 40 ? 'bad' : c.retry >= 20 ? 'warn' : ''}">${c.retry.toFixed(0)}%</span>`;
  return `<tr>` +
    `<td class="nm" title="${esc(c.mac)}"><span class="dot" style="background:${(typeof CLIENT_COLORS !== 'undefined' && CLIENT_COLORS[c.name]) || '#5b6270'};margin-right:8px"></span><span style="display:inline-flex;vertical-align:middle;margin-right:8px">${devIcon(c.name, 20)}</span>${esc(c.name)}</td>` +
    `<td style="text-align:left" class="mut">${esc(band)}</td>` +
    `<td style="text-align:left"><span class="bar" style="width:90px"><i style="width:${pos}%;background:${QCOL[cls]}"></i></span>` +
    ` <span style="display:inline-block;width:62px">${Math.round(c.rssi)} dBm</span><span class="${cls}" style="font-size:12.5px">${q}</span></td>` +
    `<td class="dn">${mbps(c.dn)}</td><td class="upc">${mbps(c.up)}</td>` +
    `<td class="mut" title="Highest negotiated rate as a share of the client's maximum">${pct === null ? '–' : pct + '% of ' + mbps(c.max)}</td>` +
    `<td>${retry}</td>` +
    `<td style="text-align:left;white-space:normal;font-size:12.5px">${hs.map((x) => `<div class="${x[0]}">${esc(x[1])}</div>`).join('') || '<span class="ok">OK</span>'}</td></tr>`;
}).join('');

render(`
<div class="ux-h"><h3>Wi-Fi Link Quality</h3>
  <span class="mut" style="font-size:13px">${list.length} Wi-Fi clients${attention ? ` · <span class="warn">${attention} need attention</span>` : ''} · weakest first</span></div>
<table class="ux-t">
  <tr><th>Client</th><th style="text-align:left">Link</th><th style="text-align:left">Signal</th><th>PHY ↓</th><th>PHY ↑</th>
      <th>Capacity used</th><th title="Retransmitted frames AP→client, last 10 min, only when the client is active">Retries</th><th style="text-align:left">Notes</th></tr>
  ${trs || '<tr><td colspan="8" class="ux-empty" style="text-align:left">No associated Wi-Fi clients.</td></tr>'}
</table>
<div class="mut" style="font-size:12px;margin-top:8px">PHY rate = speed negotiated by the radio for the last frame (not throughput). It falls when the device is idle or in power saving.</div>`);

// Left column: identity, WAN, uptime, Internet status, activity, latency, 24 h health.
// Refs: A info, B wan_info, C uptime, D WAN down bps, E WAN up bps, F ping rtt,
//       G availability 24h, H ping_up range (24 h), I wan_connected,
//       J-O newest speed test (download bps, upload bps, latency s, jitter s, timestamp, info)
const info = rows('A')[0] || {};
const wan = rows('B')[0] || {};
const uptime = one('C'), dn = one('D'), up = one('E'), avail = one('G'), conn = one('I');
const pings = rows('F');
const ping = (n) => { const p = pings.find((r) => r.name === n); return p ? num(p.v) : null; };
const healthRows = rows('H').map((r) => ({ t: Number(r.Time), v: num(r.v) })).filter((r) => isFinite(r.t));
const now = new Date();
const clock = now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', timeZoneName: 'short' });

const online = conn === 1;
const check = online
  ? '<svg width="16" height="16" viewBox="0 0 16 16"><path d="M2 8.5l4 4 8-9" fill="none" stroke="#39c45b" stroke-width="2.4" stroke-linecap="round"/></svg>'
  : '<svg width="16" height="16" viewBox="0 0 16 16"><path d="M3 3l10 10M13 3L3 13" stroke="#f04a4a" stroke-width="2.4" stroke-linecap="round"/></svg>';
const availPct = avail === null ? '–' : (avail * 100).toFixed(avail >= 0.9995 ? 0 : 1) + '%';
const availCls = avail === null ? 'mut' : avail >= 0.99 ? 'ok' : avail >= 0.95 ? 'warn' : 'bad';

const cfIcon = '<svg width="22" height="14" viewBox="0 0 22 14"><path d="M5 13h14a3 3 0 0 0 .4-6A6 6 0 0 0 8 5.5 4 4 0 0 0 5 13z" fill="#f38020"/><path d="M3 13h12" stroke="#fbad41" stroke-width="2"/></svg>';
const gIcon = '<svg width="16" height="16" viewBox="0 0 48 48"><path fill="#FFC107" d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.6-.4-3.9z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.1H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.6-.4-3.9z"/></svg>';
const gwIcon = '<svg width="16" height="16" viewBox="0 0 16 16"><path d="M2 8l6-5 6 5M4 7v6h8V7" fill="none" stroke="#4797ff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
const lat = (icon, v, title) => `<span title="${title}" style="display:flex;align-items:center;gap:8px">${icon}<span>${fmtMs(v)}</span></span>`;

// 96 fixed 15-minute buckets over the last 24 h; grey = no data (collector not running yet)
const NB = 96, end = Date.now(), start = end - 24 * 3600 * 1000, step = (end - start) / NB;
const buckets = Array.from({ length: NB }, () => null);
for (const r of healthRows) {
  const i = Math.floor((r.t - start) / step);
  if (i >= 0 && i < NB && r.v !== null) buckets[i] = buckets[i] === null ? r.v : Math.min(buckets[i], r.v);
}
const segs = buckets.map((v) => `<i style="flex:1;background:${v === null ? '#3a3d42' : v >= 1 ? '#39c45b' : '#f04a4a'}"></i>`).join('');

render(`
<div style="text-align:center;color:#e4e6eb;padding:10px 0 12px;border-bottom:1px solid #2c2f33;margin:-4px -12px 16px">${esc(clock)}</div>
<div style="display:flex;justify-content:center;margin:0 0 10px">${routerSvg(124)}</div>
<div style="font-weight:600;font-size:15.5px">${esc(info.model || 'RT-BE92U')} <span class="mut" style="font-weight:400;font-size:13px">· ASUS</span></div>
<div class="mut" style="font-size:13px;margin:2px 0 14px">ASUSWRT-Merlin ${esc(info.firmware || '')}</div>
<div class="ux-kv"><span>WAN IP (${esc(wan.ifname || 'eth0')})</span><span>${esc(wan.ip || '–')}</span></div>
<div class="ux-kv"><span>Gateway IP</span><span>${esc(wan.gateway || '–')}</span></div>
<div class="ux-kv"><span>Public IP</span><span>${esc(wan.public_ip || '–')}</span></div>
<div class="ux-sep"></div>
<div class="ux-kv"><span style="font-weight:600">System Uptime</span><span>${fmtDur(uptime)}</span></div>
<div class="ux-sep"></div>
<div class="ux-kv"><span>Internet</span><span style="display:flex;align-items:center;gap:10px">${check}<span>${online ? 'Online · ' + esc((wan.proto || '').toUpperCase()) : 'Offline'}</span></span></div>
<div class="ux-kv"><span>Uptime</span><span class="${availCls}">${availPct}</span></div>
<div class="ux-kv"><span>Activity</span><span><span class="dn">↓ ${fmtBps(dn)}</span>&nbsp;&nbsp;<span class="upc">↑ ${fmtBps(up)}</span></span></div>
<div class="ux-kv" style="margin-top:6px">${lat(gwIcon, ping('gateway'), 'Gateway')}${lat(gIcon, ping('google'), 'Google 8.8.8.8')}${lat(cfIcon, ping('cloudflare'), 'Cloudflare 1.1.1.1')}</div>
<div class="ux-sep"></div>
<div class="ux-kv"><span style="font-weight:600">Internet Health</span><span class="mut" style="font-size:13px">ICMP · 24h</span></div>
<div style="display:flex;gap:0;height:7px;border-radius:4px;overflow:hidden;margin:8px 0 6px">${segs}</div>
<div class="ux-kv mut" style="font-size:13px;padding:0"><span class="mut">-24h</span><span class="mut">Now</span></div>
<div class="ux-sep"></div>
<div id="ux-speedtest"></div>
`);
// The Speedtest section (#ux-speedtest) is drawn by grafana/ui/speedtest.js, appended to this card.

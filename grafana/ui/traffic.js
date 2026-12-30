// "Traffic Identification": bytes per service/application over the dashboard range.
// Refs: A download bytes by service (or app), B upload bytes, C/D WAN down/up bytes (optional, adds the
// "Internet (WAN)" row), E clients per service (optional). CARD_TITLE / CARD_UNIT may be predefined.
const APP_NAMES = {
  tiktok: 'TikTok', linkedin: 'LinkedIn', whatsapp: 'WhatsApp', facebook: 'Facebook', instagram: 'Instagram',
  youtube: 'YouTube', netflix: 'Netflix', github: 'GitHub', 'google-play': 'Google Play', bytedance: 'ByteDance',
  others: 'Other', pinterest: 'Pinterest', thunderbird: 'Thunderbird', grafana: 'Grafana', spotify: 'Spotify',
  telegram: 'Telegram', twitter: 'X (Twitter)', discord: 'Discord', zoom: 'Zoom', steam: 'Steam', twitch: 'Twitch',
  amazon: 'Amazon', 'prime-video': 'Prime Video', disney: 'Disney+', icloud: 'iCloud', google: 'Google', microsoft: 'Microsoft',
};
// Display names only (the series keep their labels): shorter labels for traffic without a DNS name.
Object.assign(APP_NAMES, { 'Unresolved (UDP)': 'No DNS · UDP', 'Unresolved (TCP)': 'No DNS · TCP',
  'Unresolved (QUIC)': 'No DNS · QUIC', Unresolved: 'No DNS' });
const pretty = (a) => APP_NAMES[a] || (a && a === a.toLowerCase() ? a.replace(/(^|[-_ ])(\w)/g, (m, s, c) => (s ? ' ' : '') + c.toUpperCase()) : a);
const dl = {}, ul = {}, nc = {};
const KEYOF = (r) => r.service || r.app;
rows('A').forEach((r) => { const k = KEYOF(r); if (k) dl[k] = (dl[k] || 0) + (num(r.v) || 0); });
rows('B').forEach((r) => { const k = KEYOF(r); if (k) ul[k] = (ul[k] || 0) + (num(r.v) || 0); });
rows('E').forEach((r) => { const k = KEYOF(r); if (k) nc[k] = num(r.v); });
const apps = Array.from(new Set(Object.keys(dl).concat(Object.keys(ul))));
const items = apps.map((a) => ({ a, d: dl[a] || 0, u: ul[a] || 0, t: (dl[a] || 0) + (ul[a] || 0) }))
  .filter((i) => i.t > 0).sort((x, y) => y.t - x.t);
const total = items.reduce((s, i) => s + i.t, 0);
const top = items.slice(0, 5);
const rest = items.slice(5).reduce((s, i) => s + i.t, 0);
const parts = top.map((i, k) => ({ v: i.t, color: PALETTE[k] }));
if (rest > 0) parts.push({ v: rest, color: '#5b6270' });
const badge = (a, k) => `<span style="display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:5px;background:${PALETTE[k]}22;color:${PALETTE[k]};font-size:11px;font-weight:700;margin-right:9px;vertical-align:middle">${esc(pretty(a).replace(/[^A-Za-z0-9]/g, '').slice(0, 1) || '?')}</span>`;
const trs = top.map((i, k) => `<tr><td class="nm" title="${esc(i.a)}${nc[i.a] ? ' · ' + nc[i.a] + ' client(s)' : ''}"><span class="dot" style="background:${PALETTE[k]}"></span>${badge(i.a, k)}${esc(pretty(i.a))}</td>` +
  `<td class="dn">${fmtBytes(i.d)}</td><td class="upc">${fmtBytes(i.u)}</td><td>${fmtBytes(i.t)}</td></tr>`).join('');

const wd = one('C'), wu = one('D');
const hasWan = rows('C').length > 0 || rows('D').length > 0;
const TITLE = typeof CARD_TITLE !== 'undefined' ? CARD_TITLE : 'Traffic Identification';
const UNIT = typeof CARD_UNIT !== 'undefined' ? CARD_UNIT : 'Services';
const wanRow = !hasWan ? '' : `<tr class="ux-wan" title="Total Internet traffic on the WAN port (eth0) in the selected range">` +
  `<td><span class="dot" style="background:transparent;border:1px solid #8b8e94"></span>Internet (WAN)</td>` +
  `<td class="dn">↓ ${fmtBytes(wd)}</td><td class="upc">↑ ${fmtBytes(wu)}</td>` +
  `<td>${wd === null && wu === null ? '–' : fmtBytes((wd || 0) + (wu || 0))}</td></tr>`;
const body = items.length ? trs
  : '<tr><td colspan="4" class="ux-empty" style="text-align:left">No traffic in this range yet.</td></tr>';

render(`
<div class="ux-h"><h3>${esc(TITLE)}</h3></div>
<div class="ux-body">
  ${donut(parts, 158, 13, fmtBytes(total), items.length + ' ' + UNIT)}
  <table class="ux-t ux-compact"><tr><th>Name</th><th>Download</th><th>Upload</th><th>Total</th></tr>${wanRow}${body}</table>
</div>`);

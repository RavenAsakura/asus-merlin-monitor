// Shared helpers for the console-style Business Text panels (afterRender code).
// `context` is provided by marcusolsson-dynamictext-panel >= 5.0.
const S = (context.panelData && context.panelData.series) || [];
const V = (f) => (f && f.values ? (typeof f.values.toArray === 'function' ? f.values.toArray() : Array.from(f.values)) : []);

// Rows of every frame with the given refId; labels merged, numeric value in r.v
function rows(ref) {
  const out = [];
  for (const fr of S) {
    if (ref && fr.refId !== ref) continue;
    const fields = fr.fields || [];
    const cols = fields.map(V);
    const n = cols.length ? cols[0].length : 0;
    for (let i = 0; i < n; i++) {
      const r = {};
      fields.forEach((f, j) => {
        if (f.labels) Object.assign(r, f.labels);
        r[f.name] = cols[j][i];
        if (f.type === 'number' && r.v === undefined) r.v = cols[j][i];
      });
      out.push(r);
    }
  }
  return out;
}
const num = (x) => (x === null || x === undefined || !isFinite(x) ? null : Number(x));
const one = (ref) => { const r = rows(ref); return r.length ? num(r[r.length - 1].v) : null; };
const esc = (s) => String(s === null || s === undefined ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function fmtBytes(b) {
  if (b === null || !isFinite(b)) return '–';
  const u = ['B', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  while (Math.abs(b) >= 1000 && i < u.length - 1) { b /= 1000; i++; }
  return (i === 0 ? b.toFixed(0) : b >= 100 ? b.toFixed(0) : b >= 10 ? b.toFixed(1) : b.toFixed(2)) + ' ' + u[i];
}
function fmtBps(b) {
  if (b === null || !isFinite(b)) return '–';
  if (b >= 1e9) return (b / 1e9).toFixed(2) + ' Gbps';
  if (b >= 1e6) return (b / 1e6).toFixed(2) + ' Mbps';
  if (b >= 1e3) return (b / 1e3).toFixed(1) + ' Kbps';
  return b.toFixed(0) + ' bps';
}
function fmtDur(s) {
  if (s === null) return '–';
  s = Math.floor(s);
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return d ? `${d}d ${h}h ${m}m` : h ? `${h}h ${m}m ${x}s` : `${m}m ${x}s`;
}
function fmtMs(sec) {
  if (sec === null) return '–';
  const ms = sec * 1000;
  return ms < 1 ? ms.toFixed(2) + ' ms' : ms < 10 ? ms.toFixed(1) + ' ms' : Math.round(ms) + ' ms';
}
const bandTxt = (b) => String(b || '').replace('GHz', ' GHz');
function quality(rssi) {
  if (rssi === null) return ['Unknown', 'mut'];
  if (rssi >= -60) return ['Excellent', 'ok'];
  if (rssi >= -67) return ['Good', 'ok'];
  if (rssi >= -75) return ['Fair', 'warn'];
  return ['Poor', 'bad'];
}
const PALETTE = ['#1f6fff', '#4797ff', '#41c6f2', '#7db6ff', '#36d399', '#f5a623', '#b07cff', '#ff6b8b', '#e4c440', '#8f9bb3'];

function donut(parts, size, stroke, top, bottom) {
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, h = size / 2;
  const tot = parts.reduce((a, p) => a + p.v, 0);
  let off = 0, arcs = '';
  if (tot > 0) {
    for (const p of parts) {
      const len = (p.v / tot) * c;
      if (len <= 0) continue;
      const gap = parts.length > 1 ? Math.min(2, len / 3) : 0;
      arcs += `<circle r="${r}" cx="${h}" cy="${h}" fill="none" stroke="${p.color}" stroke-width="${stroke}" stroke-dasharray="${(len - gap).toFixed(2)} ${c.toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}" transform="rotate(-90 ${h} ${h})"/>`;
      off += len;
    }
  }
  return `<div class="ux-donut" style="width:${size}px;height:${size}px"><svg width="${size}" height="${size}">` +
    `<circle r="${r}" cx="${h}" cy="${h}" fill="none" stroke="#1b2f52" stroke-width="${stroke}"/>${arcs}</svg>` +
    `<div class="ux-donut-c"><b>${top}</b><span>${bottom}</span></div></div>`;
}

// Device glyphs (outline). Cards that add a refId "K" query (asus_router_client_device_info) get the
// collector's device family (name > networkmap type > DHCP vendor class > OS > MAC vendor);
// otherwise the family is guessed from the name alone.
const KINDS = {};
rows('K').forEach((r) => { if (r.name && r.kind) KINDS[r.name] = r.kind; });
function devKind(name) {
  const n = String(name || '').toLowerCase();
  // The collector's family (name rules, then networkmap / DHCP hints) wins; the name rules below are the same.
  if (KINDS[name] && KINDS[name] !== 'generic') return KINDS[name];
  if (/watch/.test(n)) return 'watch';
  if (/printer|epson|canon|brother|laserjet|deskjet|officejet/.test(n)) return 'printer';
  if (/vmware|virtualbox|proxmox|server|\bnas\b|synology|raspberry/.test(n)) return 'server';
  if (/ipad|tab|kindle/.test(n)) return 'tablet';
  if (/iphone|phone|pixel|galaxy|oneplus|android|xiaomi|redmi|moto|honor|huawei|poco|realme|oppo|vivo/.test(n)) return 'phone';
  if (/tv|chromecast|roku|fire|shield|apple-tv|appletv/.test(n)) return 'tv';
  if (/xbox|playstation|ps[45]|switch|nintendo/.test(n)) return 'console';
  if (/thinkpad|laptop|macbook|notebook|desktop|pc|imac|mac-|zenbook|vivobook|asus|surface/.test(n)) return 'laptop';
  return KINDS[name] || 'generic';
}
// Full-colour device pictures (drawn as SVG, in the spirit of the product images UniFi shows), chosen by the
// device family and, inside a family, by brand words in the name: ThinkPad, ASUS, iPhone, Android phones, iPad,
// Xbox... Gradient ids are unique per picture because several of the same kind share one page.
let ICON_SEQ = 0;
const uid = () => 'di' + (++ICON_SEQ) + Math.random().toString(36).slice(2, 6);
const svgBox = (w, h, vb, body) => `<svg width="${w}" height="${h}" viewBox="${vb}" aria-hidden="true">${body}</svg>`;

function tvIcon(size) {
  const id = uid();
  return svgBox(Math.round(size * 1.3), Math.round(size * 0.95), '0 0 40 29', `
  <defs>
    <linearGradient id="${id}s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b4fd8"/><stop offset=".55" stop-color="#5fb4f5"/><stop offset="1" stop-color="#bfe6fb"/></linearGradient>
    <linearGradient id="${id}w" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1fc2c9"/><stop offset="1" stop-color="#0e8fb8"/></linearGradient>
    <clipPath id="${id}c"><rect x="2.2" y="2.2" width="35.6" height="19.6" rx=".6"/></clipPath>
  </defs>
  <rect x=".8" y=".8" width="38.4" height="22.4" rx="1.6" fill="#0b0d10" stroke="#3a3f47" stroke-width=".8"/>
  <g clip-path="url(#${id}c)">
    <rect x="2" y="2" width="36" height="20" fill="url(#${id}s)"/>
    <path d="M2 14.2c7-1.2 18-1 36 .2V22H2z" fill="url(#${id}w)"/>
    <path d="M2 18.2c9-2.4 22-2.6 36-.6V22H2z" fill="#f3e6c4"/>
    <path d="M2 19.6c10-1.6 22-1.8 36-.4V22H2z" fill="#e2cf9f"/>
    <path d="M26 14.6c1.5-2.4 3.6-3.6 6.2-3.4 1.6-1.6 4-2.2 5.8-1.6V15z" fill="#1d6b3a"/>
    <path d="M31.5 15.2l.6-7.2M34.6 15.4l-.2-6.6" stroke="#5a4326" stroke-width=".55" fill="none"/>
    <path d="M32.1 8c-1.4-.9-3.1-.8-4.2.2M32.1 8c1.2-1 3-1.1 4.1-.3M32.1 8c-.6-1.2-.4-2.4.6-3M34.4 8.8c1.3-.8 2.9-.6 3.8.4M34.4 8.8c-1.1-.9-2.8-.9-3.6-.1" stroke="#1f7a3c" stroke-width="1.1" stroke-linecap="round" fill="none"/>
    <ellipse cx="8" cy="5.4" rx="3.2" ry=".9" fill="#fff" opacity=".55"/>
  </g>
  <path d="M15.5 23.2l-1.6 3.6h12.2l-1.6-3.6" fill="#1a1d22" stroke="#4a4f57" stroke-width=".6" stroke-linejoin="round"/>
  <path d="M11.5 27.4h17" stroke="#6b717b" stroke-width="1.2" stroke-linecap="round"/>`);
}

// Laptop seen from the front, lid open. ThinkPad: black body, red TrackPoint, Windows-blue screen.
// ASUS / generic Windows: slate-grey body. MacBook: silver body, macOS-like purple screen.
function laptopIcon(size, n) {
  const id = uid();
  const v = /thinkpad|lenovo/.test(n) ? { body: '#1c1d20', edge: '#3a3c41', base: '#26272b', s1: '#0a3d91', s2: '#2a8cf0', dot: '#e0252b' }
    : /mac/.test(n) ? { body: '#c9ccd1', edge: '#9ea2a8', base: '#b8bcc2', s1: '#3b2a8a', s2: '#c25cc9', dot: '' }
    : { body: '#4a5361', edge: '#6b7482', base: '#59616e', s1: '#123c7a', s2: '#36b3e8', dot: '' };
  return svgBox(Math.round(size * 1.3), Math.round(size * 0.95), '0 0 40 29', `
  <defs>
    <linearGradient id="${id}s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${v.s1}"/><stop offset="1" stop-color="${v.s2}"/></linearGradient>
    <linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${v.base}"/><stop offset="1" stop-color="${v.body}"/></linearGradient>
  </defs>
  <rect x="6" y="2" width="28" height="19" rx="1.6" fill="${v.body}" stroke="${v.edge}" stroke-width=".7"/>
  <rect x="7.6" y="3.6" width="24.8" height="15.6" rx=".5" fill="url(#${id}s)"/>
  <path d="M7.6 14.5c6-3.5 14-5 24.8-3.2v7.9H7.6z" fill="#ffffff" opacity=".13"/>
  <path d="M2 22.2h36l-2.2 3.6c-.3.5-.8.7-1.4.7H5.6c-.6 0-1.1-.2-1.4-.7z" fill="url(#${id}b)" stroke="${v.edge}" stroke-width=".6" stroke-linejoin="round"/>
  <path d="M16.5 22.2h7l-.5 1.1h-6z" fill="${v.edge}"/>
  ${v.dot ? `<circle cx="20" cy="24.6" r=".9" fill="${v.dot}"/>` : ''}`);
}

// Phone front. iPhone: thin bezel, dynamic island, pink-purple wallpaper. Android: punch-hole camera,
// teal-blue wallpaper (Honor, Huawei, OnePlus, Pixel...).
function phoneIcon(size, n) {
  const id = uid();
  const apple = /iphone|apple/.test(n) || !/honor|huawei|oneplus|pixel|galaxy|samsung|xiaomi|redmi|moto|android|poco|realme|oppo|vivo/.test(n);
  const g = apple ? ['#ff5f6d', '#a64bf4', '#3a7bd5'] : ['#00c6a7', '#1e88e5', '#283593'];
  return svgBox(Math.round(size * 0.62), Math.round(size * 1.12), '0 0 18 32', `
  <defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${g[0]}"/><stop offset=".55" stop-color="${g[1]}"/><stop offset="1" stop-color="${g[2]}"/></linearGradient></defs>
  <rect x="1" y="1" width="16" height="30" rx="3.2" fill="#15171b" stroke="#5b6069" stroke-width=".8"/>
  <rect x="2.2" y="2.2" width="13.6" height="27.6" rx="2.3" fill="url(#${id})"/>
  <path d="M2.2 20c4-3.5 8.5-4.5 13.6-3v10.5c0 1.3-1 2.3-2.3 2.3h-9c-1.3 0-2.3-1-2.3-2.3z" fill="#fff" opacity=".14"/>
  ${apple ? '<rect x="6.6" y="3.3" width="4.8" height="1.5" rx=".75" fill="#0b0c0e"/>' : '<circle cx="9" cy="4.1" r=".9" fill="#0b0c0e"/>'}`);
}

// Tablet front (iPad): wide bezel-less slate, blue-violet wallpaper.
function tabletIcon(size) {
  const id = uid();
  return svgBox(Math.round(size * 0.95), Math.round(size * 1.12), '0 0 27 32', `
  <defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4facfe"/><stop offset=".6" stop-color="#7b5cf0"/><stop offset="1" stop-color="#e0559b"/></linearGradient></defs>
  <rect x="1" y="1" width="25" height="30" rx="2.6" fill="#15171b" stroke="#5b6069" stroke-width=".8"/>
  <rect x="2.4" y="2.4" width="22.2" height="27.2" rx="1.5" fill="url(#${id})"/>
  <path d="M2.4 21c6-4 13-5 22.2-2.6v9.7c0 .8-.7 1.5-1.5 1.5H3.9c-.8 0-1.5-.7-1.5-1.5z" fill="#fff" opacity=".14"/>
  <circle cx="13.5" cy="1.7" r=".45" fill="#0b0c0e"/>`);
}

// Smartwatch: black case, sport band, coloured activity rings.
function watchIcon(size) {
  return svgBox(Math.round(size * 0.7), Math.round(size * 1.12), '0 0 20 32', `
  <path d="M5.5 1h9l.8 6H4.7zM4.7 25h10.6l-.8 6h-9z" fill="#3d4450"/>
  <rect x="2.5" y="6.5" width="15" height="19" rx="4" fill="#15171b" stroke="#6b717b" stroke-width=".8"/>
  <rect x="18" y="12" width="1.2" height="4" rx=".5" fill="#6b717b"/>
  <circle cx="10" cy="16" r="5" fill="none" stroke="#fa114f" stroke-width="1.5" stroke-dasharray="25 6.4" transform="rotate(-90 10 16)"/>
  <circle cx="10" cy="16" r="3.3" fill="none" stroke="#a6ff00" stroke-width="1.3" stroke-dasharray="15 5.8" transform="rotate(-90 10 16)"/>
  <circle cx="10" cy="16" r="1.7" fill="none" stroke="#00e5ff" stroke-width="1.1" stroke-dasharray="8 2.7" transform="rotate(-90 10 16)"/>`);
}

// Game console (Xbox style): black tower with the green power light; other consoles get a white body.
function consoleIcon(size, n) {
  const xbox = /xbox/.test(n);
  return svgBox(Math.round(size * 1.2), Math.round(size * 0.95), '0 0 38 30', `
  <rect x="4" y="3" width="30" height="24" rx="2.4" fill="${xbox ? '#17191c' : '#e9ecef'}" stroke="${xbox ? '#4a4f57' : '#9aa0a8'}" stroke-width=".8"/>
  <rect x="4" y="3" width="30" height="5" rx="2.4" fill="${xbox ? '#22252a' : '#d7dbe0'}"/>
  ${xbox ? '<circle cx="28" cy="20.5" r="2.6" fill="none" stroke="#2fd15b" stroke-width="1.2"/><path d="M26.4 19l3.2 3.2M29.6 19l-3.2 3.2" stroke="#2fd15b" stroke-width="1"/>'
        : '<circle cx="28" cy="20.5" r="2" fill="#3b82f6"/>'}
  <path d="M8 17.5h10M8 20.5h8" stroke="${xbox ? '#3a3e45' : '#b8bdc4'}" stroke-width="1.1" stroke-linecap="round"/>`);
}

// Printer: light body, paper tray and a sheet coming out.
function printerIcon(size) {
  return svgBox(Math.round(size * 1.2), Math.round(size * 0.95), '0 0 38 30', `
  <rect x="10" y="2" width="18" height="8" rx="1" fill="#f6f7f9" stroke="#9aa0a8" stroke-width=".7"/>
  <rect x="3" y="9" width="32" height="13" rx="2.4" fill="#d9dde2" stroke="#8a9098" stroke-width=".8"/>
  <rect x="3" y="9" width="32" height="3.5" rx="1.6" fill="#eceff2"/>
  <circle cx="29.5" cy="15.5" r="1.1" fill="#39c45b"/><rect x="22" y="14.8" width="4.5" height="1.4" rx=".7" fill="#4b5563"/>
  <path d="M9 22h20l-1.5 6.5h-17z" fill="#ffffff" stroke="#9aa0a8" stroke-width=".7"/>
  <path d="M13 24.5h12M13.5 26.5h9" stroke="#c4c9cf" stroke-width=".8"/>`);
}

// Server / virtual machine: dark rack unit stack with status LEDs.
function serverIcon(size) {
  const unit = (y) => `<rect x="5" y="${y}" width="28" height="7.4" rx="1.4" fill="#22262c" stroke="#4a4f57" stroke-width=".7"/>
    <circle cx="9" cy="${y + 3.7}" r="1" fill="#39c45b"/><circle cx="12.2" cy="${y + 3.7}" r="1" fill="#4797ff"/>
    <path d="M18 ${y + 2.6}h11M18 ${y + 4.8}h11" stroke="#3b4049" stroke-width=".9"/>`;
  return svgBox(Math.round(size * 1.2), Math.round(size * 0.95), '0 0 38 30', unit(2) + unit(11.2) + unit(20.4));
}

function devIcon(name, size) {
  const k = devKind(name), s = size || 30, n = String(name || '').toLowerCase();
  if (k === 'tv') return tvIcon(s);
  if (k === 'laptop') return laptopIcon(s, n);
  if (k === 'phone') return phoneIcon(s, n);
  if (k === 'tablet') return tabletIcon(s);
  if (k === 'watch') return watchIcon(s);
  if (k === 'console') return consoleIcon(s, n);
  if (k === 'printer') return printerIcon(s);
  if (k === 'server') return serverIcon(s);
  const st = 'fill="none" stroke="#c9d6ea" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"';
  return `<svg width="${s}" height="${s}" viewBox="0 0 30 30"><circle cx="15" cy="15" r="10" ${st}/><path d="M10 15h10M15 10v10" ${st}/></svg>`;
}
// Product image of the RT-BE92U (grafana/ui/router.png), injected as ROUTER_IMG by build_dashboard.py
// The product photo is a black router (mean RGB ~45) on a dark theme: brightened at display time
// (the PNG is untouched) and, when large, set on a soft light halo.
const routerSvg = (w) => {
  const img = `<img src="${ROUTER_IMG}" width="${w}" height="${w}" alt="RT-BE92U" style="display:block;object-fit:contain;filter:brightness(2) contrast(1.1)">`;
  return w < 80 ? img
    : `<div style="background:radial-gradient(circle at 50% 50%,rgba(255,255,255,.16) 0%,rgba(255,255,255,.05) 45%,rgba(255,255,255,0) 70%);border-radius:50%">${img}</div>`;
};

const CSS = `
.ux{font-family:Inter,"Helvetica Neue",Arial,sans-serif;color:#e4e6eb;height:100%;box-sizing:border-box;padding:4px 12px 4px 12px;font-size:14px;overflow:hidden;line-height:1.35}
.ux *{box-sizing:border-box}
.ux-h{display:flex;align-items:center;justify-content:space-between;margin:2px 0 10px}
.ux-h h3{font-size:15px;font-weight:600;margin:0;color:#f1f2f4;letter-spacing:.1px}
.ux-tot{font-size:14px;display:flex;gap:18px;align-items:center}
.dn{color:#4797ff}.upc{color:#b07cff}.ok{color:#39c45b}.warn{color:#f5a623}.bad{color:#f04a4a}.mut{color:#8b8e94}
.ux-kv{display:flex;justify-content:space-between;align-items:center;padding:6px 0;gap:10px}
.ux-kv span:first-child{color:#e4e6eb}.ux-kv span:last-child{color:#e4e6eb;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ux-sep{border-top:1px solid #2c2f33;margin:12px 0}
.ux-body{display:flex;gap:26px;align-items:center}
table.ux-t{width:100%;border-collapse:collapse;border:none!important;background:transparent!important}
.ux-t tr,.ux-t td,.ux-t th{border:none!important;background:transparent!important}
.ux-t th{font-weight:500;color:#d7d9dc;text-align:right;padding:0 8px 5px;font-size:14px;white-space:nowrap}
.ux-t td{padding:3px 8px;text-align:right;white-space:nowrap}
.ux-t th:first-child,.ux-t td:first-child{text-align:left;padding-left:0}
.ux-t td.nm{max-width:170px;overflow:hidden;text-overflow:ellipsis}
table.ux-t.ux-compact{width:100%;max-width:440px;margin:0}
.ux-t tr.ux-wan td{color:#c9cbcf;border-bottom:1px solid #2c2f33!important;padding-bottom:6px}
.ux-t tr.ux-wan td.dn{color:#4797ff}.ux-t tr.ux-wan td.upc{color:#b07cff}
.ux-compact td:not(:first-child),.ux-compact th:not(:first-child){padding-left:24px;padding-right:0}
.ux-compact td:first-child,.ux-compact th:first-child{padding-right:8px}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:12px;vertical-align:middle}
.ux-donut{position:relative;flex:none}
.ux-donut-c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.ux-donut-c b{font-size:19px;font-weight:600}.ux-donut-c span{font-size:12.5px;color:#b9bbbf;margin-top:3px}
.bar{height:7px;border-radius:4px;background:#3a3d42;position:relative;overflow:hidden;width:100px;display:inline-block;vertical-align:middle}
.bar i{position:absolute;left:0;top:0;bottom:0;background:#1f6fff;border-radius:4px}
.tiles{display:flex;gap:4px;align-items:flex-start;overflow:hidden}
.tile{flex:1 1 0;min-width:0;max-width:96px;display:flex;flex-direction:column;align-items:center;gap:7px}
.tile .ic{width:48px;height:48px;border:2px solid #2f6fe0;border-radius:9px;display:flex;align-items:center;justify-content:center;background:#10151f}
.tile .t1{font-size:12.5px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#e4e6eb}
.tile .t2{font-size:12px;color:#8b8e94;margin-top:-4px}
.ux-empty{color:#8b8e94;padding:20px 0}
`;
// Light theme: the cards are drawn with dark colours; under Grafana's light theme the whole card is inverted (hue kept
// by the 180 degree rotation) and pictures are inverted back.
const LIGHT = !!((context.grafana && context.grafana.theme && context.grafana.theme.isDark === false) ||
  (typeof document !== 'undefined' && document.body && document.body.classList.contains('theme-light')));
const UXC = LIGHT ? 'ux lt' : 'ux';
const LCSS = '.ux.lt{filter:invert(1) hue-rotate(180deg)}.ux.lt img{filter:invert(1) hue-rotate(180deg)}';
function render(html) {
  context.element.innerHTML = `<style>${CSS}${LCSS}</style><div class="${UXC}">${html}</div>`;
}

// Section dashboards (Topology, Devices, Wireless, WAN & Performance) and the tab bar shared by the five
// "Home Network" dashboards. Loaded before common.js + summary.js in the same afterRender script, so every
// top-level name here starts with x (no clash with the shared helpers); the summary dispatcher calls
// XCARDS[CFG.card] for the cards defined here.
const X4 = `
.xsvc{columns:3;column-gap:24px;overflow:hidden}.xsg{break-inside:avoid;margin-bottom:6px}
.xsg h5{margin:4px 0 6px;font-size:11.5px;font-weight:600;color:#8b8e94;letter-spacing:.06em;text-transform:uppercase}
.xsv{display:flex;align-items:center;gap:9px;font-size:13.5px;padding:3px 0}.xsv span{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xsv b{font-weight:500;font-size:12.5px}
.xjobs{display:flex;gap:14px;align-items:center;font-size:13px;padding-top:8px;border-top:1px solid #2a2d32;margin-top:6px;flex-wrap:wrap}.xjob{display:flex;align-items:center;gap:6px}
.xrec{display:flex;flex-direction:column;gap:2px}
.xre{display:flex;align-items:center;gap:12px;padding:6px 0;border-bottom:1px solid #23262b}.xre>i{width:8px;height:8px;border-radius:50%;flex:none}
.xre .t{flex:1;min-width:0}.xre .t b{display:block;font-size:14px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xre .t small{font-size:12px;color:#8b8e94}.xre>span{font-size:12.5px;color:#8b8e94;white-space:nowrap}
.xrx{font-size:12.5px;padding-top:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xkv{display:flex;justify-content:space-between;gap:12px;font-size:14px}.xkv>span{color:#b9bbbf;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xkv b{font-weight:600;white-space:nowrap}
.xdl{display:flex;flex-direction:column;gap:6px;min-height:0;overflow:hidden}
.xdd{display:flex;flex-direction:column;justify-content:space-evenly}
.xddr{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2.6fr);gap:12px;align-items:center;padding:5px 0;border-bottom:1px solid #23262b}
.xddr .nm{display:flex;align-items:center;gap:8px;min-width:0}.xddr .nm b{font-weight:500;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xddr .ds{display:flex;flex-direction:column;gap:2px;font-size:12.5px;min-width:0}.xddr .ds span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xdcl{display:flex;flex-direction:column;justify-content:space-evenly}
.xdc{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1.6fr) 64px 92px;align-items:center;gap:12px;font-size:14px;padding:4px 0}
.xdc .nm{display:flex;align-items:center;gap:10px;min-width:0}.xdc .nm b{font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xdc .bar{height:8px;background:#23262b;border-radius:4px;overflow:hidden}.xdc .bar i{display:block;height:100%;background:#4797ff;border-radius:4px;overflow:hidden}
.xdc .bar s{display:block;height:100%;background:#f04a4a;text-decoration:none}
.xdc .n{text-align:right;color:#f1f2f4;font-weight:600}.xdc .p{text-align:right;font-size:12.5px}
.xt{display:flex;align-items:center;gap:6px;height:100%;padding:0 4px}
.xt a{display:flex;align-items:center;gap:8px;padding:8px 16px;border-radius:9px;color:#b9bbbf;text-decoration:none;font-size:14px;font-weight:500;white-space:nowrap;border:1px solid transparent}
.xt a:hover{background:#1d2025;color:#f1f2f4}
.xt a.on{background:#1f2a3d;border-color:#2c4a7a;color:#f1f2f4}
.xt a svg{opacity:.85}
.xt .sp{flex:1}
.xt .brand{font-size:13px;color:#8b8e94;white-space:nowrap;padding:0 14px 0 8px;margin-right:4px;border-right:1px solid #2a2d32;line-height:28px}
.xt .brand b{color:#f1f2f4;font-weight:700;letter-spacing:.04em}
.xt{overflow:hidden}
@media (max-width:1700px){.xt .brand{display:none}.xt a{padding:8px 11px}}
.xt .ext{font-size:13px;color:#8b8e94;padding:8px 12px}
.xt .ext:hover{color:#f1f2f4}
.xnode{background:#1d2025;border:1px solid #2a2d32;border-radius:11px;padding:9px 12px;position:relative;z-index:1}
.xnode.dim{opacity:.55}
.xnode b{display:block;font-size:13.5px;font-weight:600;color:#f1f2f4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xnode span{display:block;font-size:12px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px}
.xtp{position:relative;height:100%;overflow:auto}
.xtp svg.xl{position:absolute;left:0;top:0;pointer-events:none;z-index:0;overflow:visible}
.xrow{display:flex;align-items:center;justify-content:space-between;gap:40px;min-height:100%;padding:6px 4px;width:max-content;min-width:100%;box-sizing:border-box}
.xcol{display:flex;flex-direction:column;gap:12px}
.xseg,.xband{display:flex;align-items:center;gap:56px}
.xbands,.xleaves{display:flex;flex-direction:column;gap:6px}
.xbands{gap:10px}
.xhub{width:150px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:6px}
.xhub .c{width:56px;height:56px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#1d2025;border:1px solid #2f3339}
.xhub b{font-size:13.5px;color:#f1f2f4;font-weight:600}
.xhub span{font-size:12px;color:#8b8e94;line-height:1.4}
.xsegn{width:178px;border-left:3px solid var(--c)}
.xbandn{width:158px}
.xbandn b{color:var(--c)}
.xleaf{width:300px;display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:0 10px;align-items:center;padding:6px 11px}
.xleaf .r{font-size:12.5px;text-align:right;white-space:nowrap;color:#e4e6eb}
.xleaf .r small{display:block;font-size:11.5px;color:#8b8e94}
.xlbl{font-size:11.5px;fill:#8b8e94}
@keyframes xflow{to{stroke-dashoffset:-20}}
.xflow{stroke-dasharray:6 4;animation:xflow 1s linear infinite}
.xtab{display:grid;gap:0;align-items:center}
.xtab>div{padding:7px 14px 7px 0;border-bottom:1px solid #24272c;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:13px}
.xtab>.h{font-size:11.5px;color:#8b8e94;text-transform:uppercase;letter-spacing:.5px;font-weight:500;padding:2px 14px 8px 0}
.xtab .nm{display:flex;align-items:center;gap:10px;min-width:0}
.xtab .nm b{font-weight:500;color:#f1f2f4;font-size:13.5px;overflow:hidden;text-overflow:ellipsis}
.xtab .nm small{display:block;font-size:12px;color:#8b8e94;overflow:hidden;text-overflow:ellipsis}
.xtab .rt{text-align:right}
.xtab .mut{color:#8b8e94}
.xtiles{display:grid;gap:10px;height:100%;align-items:stretch}
.xtile{background:#1d2025;border:1px solid #2a2d32;border-radius:10px;padding:12px 14px;display:flex;flex-direction:column;justify-content:center;min-width:0;position:relative;overflow:hidden}
.xtile:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--c)}
.xtile .k{font-size:12.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xtile .v{font-size:25px;font-weight:600;color:#f1f2f4;margin-top:4px;line-height:1.1;white-space:nowrap}
.xtile .v small{font-size:13px;color:#8b8e94;font-weight:500;margin-left:4px}
.xtile .d{font-size:12px;color:#8b8e94;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xbar{height:7px;border-radius:4px;background:#24272c;overflow:hidden;display:flex}
.xbar i{display:block;height:100%}
.xlad{display:grid;grid-template-columns:minmax(0,190px) minmax(0,1fr) 64px;gap:12px;align-items:center;padding:6px 0;border-bottom:1px solid #24272c}
.xlad:last-child{border-bottom:none}
.xtrack{position:relative;height:10px;border-radius:5px;background:linear-gradient(90deg,#f04a4a33 0 30.77%,#f5a62333 30.77% 43.08%,#39c45b26 43.08% 53.85%,#39c45b40 53.85%)}
.xtrack i{position:absolute;top:50%;width:14px;height:14px;border-radius:50%;transform:translate(-50%,-50%);background:var(--c);border:2px solid #111217}
.xscale{display:grid;grid-template-columns:minmax(0,190px) minmax(0,1fr) 64px;gap:12px;font-size:11.5px;color:#6f7378;margin-top:4px}
.xscale div:nth-child(2){display:flex;justify-content:space-between}
.xrad{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;height:100%}
.xr{background:#1d2025;border:1px solid #2a2d32;border-radius:11px;padding:14px 16px;display:flex;flex-direction:column;gap:10px;min-width:0}
.xr h4{margin:0;font-size:18px;font-weight:600;display:flex;justify-content:space-between;align-items:baseline}
.xr h4 small{font-size:12.5px;color:#8b8e94;font-weight:500}
.xr .ss{font-size:12.5px;color:#b9bbbf;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xr .g4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.xr .g4 div{min-width:0}
.xr .g4 b{display:block;font-size:19px;font-weight:600;color:#f1f2f4;white-space:nowrap}
.xr .g4 span{font-size:11.5px;color:#8b8e94;white-space:nowrap}
.xlg{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;color:#b9bbbf}
.xlg i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:-1px}
.xev{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.xev div{background:#1d2025;border:1px solid #2a2d32;border-radius:10px;padding:10px 12px}
.xev b{display:block;font-size:22px;font-weight:600;color:var(--c)}
.xev span{font-size:12px;color:#8b8e94}
.xdays{display:flex;gap:3px;height:44px;align-items:stretch}
.xdays b{flex:1;border-radius:3px;background:#39c45b;opacity:.85}
.xdays b.warn{background:#f5a623;opacity:1}.xdays b.bad{background:#f04a4a;opacity:1}.xdays b.none{background:#2a2d32}
.xo{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:12px;align-items:center;padding:7px 0;border-bottom:1px solid #24272c;font-size:13px}
.xo:last-child{border-bottom:none}
.xgrade{display:inline-flex;width:26px;height:22px;border-radius:6px;align-items:center;justify-content:center;font-weight:700;font-size:12.5px;background:color-mix(in srgb,var(--c) 16%,transparent);color:var(--c)}
.xport{display:flex;gap:12px;padding:14px;background:#15171b;border:1px solid #2a2d32;border-radius:12px;justify-content:space-around}
.xport>div{display:flex;flex-direction:column;align-items:center;gap:5px;min-width:70px}
.xport b{font-size:13px;color:#f1f2f4}.xport span{font-size:12px;color:#8b8e94;text-align:center}
.xport .off b{color:#8b8e94}
.xleaf.xprob{box-shadow:inset 3px 0 0 var(--pc);border-color:color-mix(in srgb,var(--pc) 45%,#2a2d32)}
.xleaf .xpbt{font-style:normal;color:var(--pc)}
`;
// ---------------------------------------------------------------- device page links (every device name opens its page)
const xDevHref = (name) => {
  const q = new URLSearchParams(window.location.search), k = new URLSearchParams();
  ['from', 'to', 'refresh', 'kiosk'].forEach((x) => { if (q.has(x)) k.set(x, q.get(x)); });
  k.set('var-client', name);
  return '/d/asus-net-device?' + k.toString();
};
const xDevA = (name, html) => (name ? `<a class="xdev" href="${esc(xDevHref(name))}" title="Open the page of ${esc(name)}">${html}</a>` : html);
// In-app navigation through Grafana's router when it is exposed (no full reload); a normal link otherwise.
function xNav() {
  const loc = context.grafana && context.grafana.locationService;
  if (!loc) return;
  context.element.querySelectorAll('a.xdev').forEach((a) => a.addEventListener('click', (e) => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault(); loc.push(a.getAttribute('href'));
  }));
}
const XDEV = `
a.xdev{color:inherit;text-decoration:none;cursor:pointer;min-width:0}
a.xdev:hover b,a.xdev:hover .nm,a.xdev:hover>span{text-decoration:underline;text-decoration-color:#5d6168;text-underline-offset:3px}
a.xdev.blk{display:contents}
`;

// ---------------------------------------------------------------- Wi-Fi diagnosis: what is wrong with a device and what to do
// d: {rssi, retry (share, 1 h), disc (24 h), busy (channel busy share of its band), band, mloCap, mloAct}
const XSEV = { bad: 3, warn: 2, info: 1, ok: 0 };
function xDiag(d) {
  const f = [];
  const weak = d.rssi !== undefined && d.rssi !== null && d.rssi < -67;
  if (d.rssi !== undefined && d.rssi !== null) {
    if (d.rssi < -75) f.push(['bad', 'Very weak signal', `${Math.round(d.rssi)} dBm`, 'Move it closer to the router, or connect it by cable']);
    else if (weak) f.push(['warn', 'Weak signal', `${Math.round(d.rssi)} dBm`, 'Speed drops at this distance: a closer spot or a mesh node helps']);
  }
  if (d.retry !== undefined && d.retry !== null && d.retry >= 0.15) {
    const sev = d.retry >= 0.3 ? (weak ? 'bad' : 'warn') : 'warn';
    const why = `${(d.retry * 100).toFixed(0)} % of frames sent again in the last hour`;
    if (weak) f.push([sev, 'Many retransmissions', why, 'Caused by the weak signal: fix the signal first']);
    else if (d.busy !== undefined && d.busy !== null && d.busy >= 0.5) f.push([sev, 'Many retransmissions', `${why} · ${bandTxt(d.band)} channel busy ${(d.busy * 100).toFixed(0)} %`, 'Crowded channel: neighbours or interference on this band']);
    else f.push([sev, 'Many retransmissions', `${why} with good signal`, 'Interference near the device, or its own power saving or driver']);
  }
  if (d.disc !== undefined && d.disc !== null && d.disc >= 10) f.push(['warn', 'Reconnects often', `${Math.round(d.disc)} disconnects in 24 h`, 'Usually power saving on the device, or it hops between bands']);
  if (d.mloCap === 1 && d.mloAct !== 1) f.push(['info', 'Supports Wi-Fi 7 MLO', 'not linked on several bands at once', 'MLO is a router setting: it can raise speed for this device']);
  f.sort((a, b) => XSEV[b[0]] - XSEV[a[0]]);
  return { sev: f.length ? f[0][0] : 'ok', list: f };
}
const XWD = `
.xwd{display:flex;flex-direction:column;min-height:0}
.xwr{display:grid;grid-template-columns:10px minmax(190px,.45fr) minmax(0,2.6fr);gap:12px;align-items:start;padding:8px 0;border-bottom:1px solid #23262b}
.xwr:last-child{border-bottom:none}.xwr>i{width:9px;height:9px;border-radius:50%;background:var(--c);margin-top:5px}
.xwr .nm{display:flex;align-items:center;gap:8px;min-width:0}.xwr .nm b{font-weight:500;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xwr .fx{display:flex;flex-direction:column;gap:3px;min-width:0;font-size:12.5px}
.xwr .fx div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xwr .fx b{font-weight:600;color:var(--c2)}.xwr .fx span{color:#9a9da3}.xwr .fx em{font-style:normal;color:#d8dade}
.xwok{font-size:12.5px;color:#8b8e94;padding-top:8px;line-height:1.5}
`;
function xWdiag() {
  const rssi = xBy('B'), rt = xBy('Y'), dc = xBy('D'), mc = xBy('MC'), ma = xBy('MA'), busy = xBy('U', 'band'), seen = {};
  const only = CFG.only ? new Set(rows('ONLY').map((r) => r.mac)) : null;
  const list = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1) && (!only || only.has(r.mac))).map((r) => ({
    r, d: xDiag({ rssi: rssi[r.mac], retry: rt[r.mac], disc: dc[r.mac], busy: busy[r.band], band: r.band, mloCap: mc[r.mac], mloAct: ma[r.mac] }) }));
  list.sort((a, b) => XSEV[b.d.sev] - XSEV[a.d.sev] || (rssi[a.r.mac] || 0) - (rssi[b.r.mac] || 0));
  const bad = list.filter((o) => o.d.sev === 'bad' || o.d.sev === 'warn'), info = list.filter((o) => o.d.sev === 'info'), ok = list.filter((o) => o.d.sev === 'ok');
  const col = (s) => (s === 'info' ? C.blue : C[s] || C.ok);
  const row = (o) => `<div class="xwr" style="--c:${col(o.d.sev)}"><i></i><div class="nm"><span class="chipb ${bandCls(o.r.band)}">${esc(bandTxt(o.r.band))}</span>${xDevA(o.r.name, `<b>${esc(o.r.name)}</b>`)}</div>` +
    `<div class="fx">${o.d.list.map((x) => `<div style="--c2:${col(x[0])}"><b>${esc(x[1])}</b> <span>· ${esc(x[2])}</span> <em>→ ${esc(x[3])}</em></div>`).join('')}</div></div>`;
  if (only) {
    const o = list[0];
    outx(`<style>${XWD}${XDEV}</style>` + xHead(esc(CFG.title || 'Wi-Fi diagnosis'), o ? esc(bandTxt(o.r.band)) : '') + `<div class="fill xwd">` +
      (!o ? '<div class="xnod mut" style="padding-top:10px">Not on Wi-Fi now (wired or offline)</div>'
        : o.d.list.length ? o.d.list.map((x) => `<div class="xwr" style="--c:${col(x[0])};grid-template-columns:10px minmax(0,1fr)"><i></i><div class="fx" style="--c2:${col(x[0])}"><div><b>${esc(x[1])}</b> <span>· ${esc(x[2])}</span></div><div><em>→ ${esc(x[3])}</em></div></div></div>`).join('')
          : `<div class="xwr" style="--c:${C.ok};grid-template-columns:10px minmax(0,1fr)"><i></i><div class="fx" style="--c2:${C.ok}"><div><b>Healthy link</b> <span>· ${rssi[o.r.mac] === undefined ? '' : Math.round(rssi[o.r.mac]) + ' dBm · '}${rt[o.r.mac] === undefined ? '' : (rt[o.r.mac] * 100).toFixed(0) + ' % retries'}</span></div><div><em>Nothing to do</em></div></div></div>`) + `</div>`);
    return;
  }
  outx(`<style>${XWD}${XDEV}</style>` + xHead(esc(CFG.title || 'Wi-Fi diagnosis'), `${bad.length} need attention · ${ok.length + info.length} fine`) + `<div class="fill xwd">` +
    (bad.length ? bad.map(row).join('') : `<div class="xwr" style="--c:${C.ok}"><i></i><div class="nm"><b>Every Wi-Fi device is fine</b></div><div class="fx"><span>signal, retransmissions and reconnects within normal ranges</span></div></div>`) +
    (info.length ? info.map(row).join('') : '') +
    (ok.length ? `<div class="xwok">Healthy: ${ok.map((o) => xDevA(o.r.name, `<span>${esc(o.r.name)}</span>`)).join(', ')}</div>` : '') + `</div>`);
}

// ---------------------------------------------------------------- what changed: things that differ from the usual (strip)
// CFG {title, meta, okt, items: [{ref, key, t, f, ref2, f2, sev, dev}]}: a query returns rows only when something is
// unusual; t uses {k} (the key label), {v} (value in f) and {v2} (ref2 joined on the key, in f2).
const XCH = `
.xchg{display:flex;align-items:center;gap:16px;height:100%;min-width:0}
.xchg .hd{flex:none;display:flex;flex-direction:column;gap:2px;padding-right:16px;border-right:1px solid #2a2d32;min-width:150px}
.xchg .hd b{font-size:14px;font-weight:600;color:#f1f2f4}.xchg .hd span{font-size:11.5px;color:#8b8e94;white-space:nowrap}
.xchg .ls{flex:1;min-width:0;display:flex;flex-wrap:wrap;gap:6px 8px;align-content:center;max-height:100%;overflow:hidden}
.xchg .ch{display:inline-flex;align-items:center;gap:8px;padding:5px 11px;border-radius:8px;background:color-mix(in srgb,var(--c) 10%,#15171b);border:1px solid color-mix(in srgb,var(--c) 30%,transparent);font-size:12.5px;color:#e4e6eb;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}
.xchg .ch i{width:7px;height:7px;border-radius:50%;background:var(--c);flex:none}.xchg .ch b{font-weight:600}
.xchg .ok{font-size:13px;color:#b9bbbf;display:flex;align-items:center;gap:8px}.xchg .ok i{width:8px;height:8px;border-radius:50%;background:#39c45b}
`;
function xChanges() {
  const chips = [];
  (CFG.items || []).forEach((it) => {
    const r2 = {};
    if (it.ref2) rows(it.ref2).forEach((r) => { r2[it.key ? r[it.key] : '_'] = num(r.v); });
    const seen = {};
    const hits = rows(it.ref).filter((r) => { const k = it.key ? r[it.key] : '_';
      if (num(r.v) === null || k === undefined || seen[k]) return false; seen[k] = 1; return true; })
      .sort((a, b) => num(b.v) - num(a.v));
    const cap = it.max || hits.length;
    hits.slice(0, cap).forEach((r) => {
      const k = it.key ? r[it.key] : '_', v = num(r.v);
      const fv = (f, x) => { const [a, b] = xFmt(f || 'n', x); return b ? (f === 'x' ? a + b : `${a} ${b}`) : a; };
      const txt = String(it.t).replace('{v}', fv(it.f, v)).replace('{v2}', r2[k] === undefined ? '–' : fv(it.f2, r2[k]))
        .replace(/\{s\}/g, Math.round(v) === 1 ? '' : 's');
      const parts = txt.split('{k}').map(esc);
      const kk = it.key ? (it.dev ? xDevA(k, `<b>${esc(k)}</b>`) : `<b>${esc(k)}</b>`) : '';
      chips.push([XSEV[it.sev || 'warn'], `<span class="ch" style="--c:${it.sev === 'info' ? C.blue : C[it.sev || 'warn']}"><i></i><span>${parts.join(kk)}</span></span>`]);
    });
    if (hits.length > cap) chips.push([XSEV[it.sev || 'warn'] - 0.5, `<span class="ch" style="--c:${C.mut}"><span>+${hits.length - cap} ${esc(it.more || 'more')}</span></span>`]);
  });
  chips.sort((a, b) => b[0] - a[0]);
  outx(`<style>${XCH}${XDEV}</style><div class="xchg"><div class="hd"><b>${esc(CFG.title || 'What changed')}</b><span>${esc(CFG.meta || 'compared with the last 7 days')}</span></div>` +
    `<div class="ls">${chips.length ? chips.map((c) => c[1]).join('') : `<div class="ok"><i></i>${esc(CFG.okt || 'Nothing unusual')}</div>`}</div></div>`);
  // Chips that do not fit are folded into one "+n more" chip (chips are sorted: the least severe go first).
  const ls = context.element.querySelector('.xchg .ls');
  if (!ls || ls.scrollHeight <= ls.clientHeight + 1) return;
  let hidden = 0;
  const more = document.createElement('span');
  more.className = 'ch'; more.style.setProperty('--c', C.mut);
  while (ls.children.length > 1 && ls.scrollHeight > ls.clientHeight + 1) {
    if (more.parentNode) more.remove();
    ls.lastElementChild.remove(); hidden++;
    more.textContent = `+${hidden} more`; ls.appendChild(more);
  }
}

// ---------------------------------------------------------------- before / after comparison table
// CFG {title, meta, a, b (column titles), note, rows: [{k, ra, rb, f, low (lower is better), d}]}
const XCMP = `
.xcmp{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(90px,1fr) minmax(90px,1fr) minmax(96px,.9fr);gap:0 14px;align-items:center;font-size:13px}
.xcmp>div{padding:7px 0;border-bottom:1px solid #23262b;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xcmp .h{font-size:11.5px;color:#8b8e94;text-transform:uppercase;letter-spacing:.5px;padding-top:0}
.xcmp .k b{font-weight:500;color:#e4e6eb}.xcmp .k small{display:block;color:#8b8e94;font-size:11.5px}
.xcmp .n{text-align:right;color:#f1f2f4;font-weight:600}.xcmp .n.a{color:#b9bbbf;font-weight:500}
.xcmp .c{text-align:right;font-weight:600}
.xcmpn{font-size:12px;color:#8b8e94;margin-top:8px;line-height:1.45}
`;
function xCompare() {
  const fv = (f, x) => { if (x === null) return '–'; const [a, b] = xFmt(f || 'n', x); return b ? `${a} ${b}` : a; };
  const body = (CFG.rows || []).map((r) => {
    const a = one(r.ra), b = one(r.rb);
    let ch = '<span class="mut">–</span>';
    if (a !== null && b !== null && Math.abs(a) > 1e-12) {
      const p = (b - a) / Math.abs(a), better = r.low ? b < a : b > a, flat = Math.abs(p) < 0.05;
      const c = flat ? C.mut : better ? C.ok : C.warn;
      ch = `<span style="color:${c}">${flat ? '≈ same' : (p > 0 ? '▲ +' : '▼ ') + (Math.abs(p) >= 10 ? (p > 0 ? p : -p).toFixed(0) + '×' : (p * 100).toFixed(0) + ' %')}</span>`;
    }
    return `<div class="k"><b>${esc(r.k)}</b>${r.d ? `<small>${esc(r.d)}</small>` : ''}</div><div class="n a">${fv(r.f, a)}</div><div class="n">${fv(r.f, b)}</div><div class="c">${ch}</div>`;
  }).join('');
  outx(xHead(esc(CFG.title), esc(xDetail(CFG.meta || ''))) + `<style>${XCMP}</style><div class="fill" style="overflow:hidden">` +
    `<div class="xcmp"><div class="h">Metric</div><div class="h n a">${esc(CFG.a || 'Before')}</div><div class="h n">${esc(CFG.b || 'Now')}</div><div class="h c">Change</div>${body}</div>` +
    (CFG.note ? `<div class="xcmpn">${esc(xDetail(CFG.note))}</div>` : '') + `</div>`);
}

// ---------------------------------------------------------------- device page header: who it is, how it is connected, what it does
function xDevHead() {
  const info = rows('A')[0] || null, reg = rows('RG')[0] || {};
  const name = (info && info.name) || reg.name || (rows('NM')[0] || {}).name || '–';
  const mac = (info && info.mac) || reg.mac || (rows('NM')[0] || {}).mac || '';
  const online = !!info, s = one('B'), gen = (rows('I')[0] || {}).wifi_generation;
  const fv = (f, x) => { if (x === null) return '–'; const [a, b] = xFmt(f, x); return b ? `${a} <small>${b}</small>` : a; };
  const kind = (rows('K').find((r) => r.name === name) || {}).kind;
  const conn = !online ? 'Offline' : info.medium === 'wired' ? 'Wired' : `${bandTxt(info.band)} Wi-Fi${gen ? ' · ' + gen : ''}`;
  const q = one('G1'), qb = one('G2');
  const tile = (k, v, d, c) => `<div class="xtile" style="--c:${c || C.blue}"><div class="k">${esc(k)}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
  const seenAgo = one('LS');
  outx(`<div style="display:grid;grid-template-columns:minmax(260px,1.1fr) minmax(0,3.4fr);gap:18px;height:100%;align-items:center">` +
    `<div style="display:flex;gap:14px;align-items:center;min-width:0;padding-right:18px;border-right:1px solid #2a2d32">` +
    `<div style="flex:none;width:58px;height:58px;border-radius:16px;background:#1d2025;border:1px solid #2a2d32;display:flex;align-items:center;justify-content:center">${devIcon(name, 36)}</div>` +
    `<div style="min-width:0"><div style="font-size:22px;font-weight:650;color:#f1f2f4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(name)}</div>` +
    `<div style="font-size:12.5px;color:#9a9da3;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(conn)}${online && info.network && info.network !== 'br0' ? ' · Guest / IoT' : ''}${kind ? ' · ' + esc(kind) : ''}</div>` +
    `<div style="font-size:12px;color:#8b8e94;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc((info && info.ip) || reg.ip || '')}${mac ? ' · ' + esc(mac) + (xPriv(mac) ? ' · private MAC' : '') : ''}</div></div></div>` +
    `<div class="xtiles" style="grid-template-columns:repeat(6,minmax(0,1fr))">` +
    tile('Status', online ? 'Online' : 'Offline', online ? (one('H') ? 'connected ' + fmtDur(one('H')).split(' ').slice(0, 2).join(' ') : 'on the network') : (seenAgo !== null ? 'last seen ' + xFmt('ago', seenAgo).join(' ') : 'not seen recently'), online ? C.ok : C.mut) +
    tile('Now', fv('bps', one('DN')), '↓ download · ↑ ' + (one('UP') === null ? '–' : fmtBps(one('UP'))), C.blue) +
    tile('Last 24 h', fv('bytes', one('D24')), `7-day average ${one('D7') === null ? '–' : fmtBytes(one('D7') / 7)}/day`, C.blue) +
    tile('This month', fv('bytes', one('MO')), one('MP') === null ? 'so far' : `projected ${fmtBytes(one('MP'))}`, C.purple) +
    tile('Signal', online && info.medium !== 'wired' && s !== null ? `${Math.round(s)} <small>dBm</small>` : '–', online && info.medium !== 'wired' && s !== null ? quality(s)[0] : online ? 'wired: no radio' : '–', s === null ? C.mut : C[quality(s)[1]] || C.blue) +
    tile('DNS · 24 h', q === null ? '–' : xFmt('k', q).join(''), q ? `${Math.round((qb || 0) / q * 100)} % blocked by Pi-hole` : 'no queries', qb && q && qb / q >= 0.3 ? C.warn : C.ok) +
    `</div></div>`);
}

// ---------------------------------------------------------------- device picker (device page): every known device, online first
const XPK = `
.xpick{display:grid;grid-template-columns:150px minmax(0,1fr);gap:16px;height:100%;align-items:start}
.xpl{display:flex;flex-direction:column;gap:3px;padding-top:4px}.xpl b{font-size:14px;font-weight:600;color:#f1f2f4}.xpl span{font-size:12px;color:#8b8e94}
.xpc{display:flex;flex-wrap:wrap;gap:6px;max-height:100%;overflow-y:auto;align-content:flex-start}
a.xpk{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px 0 8px;border-radius:8px;background:#1b1e22;border:1px solid #2a2d32;font-size:12.5px;color:#d8dade;white-space:nowrap}
a.xpk:hover{border-color:#4a4e55;background:#22252a}
a.xpk>i{width:7px;height:7px;border-radius:50%;background:#39c45b;flex:none}
a.xpk.off{color:#8b8e94}a.xpk.off>i{background:#4a4e55}
a.xpk.cur{border-color:#4797ff;background:color-mix(in srgb,#4797ff 16%,#1b1e22);color:#f1f2f4;font-weight:600}
.xpsep{display:inline-flex;align-items:center;height:28px;padding:0 4px 0 8px;font-size:11.5px;color:#6f737a;text-transform:uppercase;letter-spacing:.06em}
`;
function xDevPick() {
  const G = context.grafana || {};
  let cur = typeof G.replaceVariables === 'function' ? G.replaceVariables('$client') : '';
  if (!cur || cur.charAt(0) === '$') cur = new URLSearchParams(window.location.search).get('var-client') || '';
  const on = new Set(rows('ON').map((r) => r.name).filter(Boolean)), seen = {};
  const list = rows('L').filter((r) => r.name && !seen[r.name] && (seen[r.name] = 1)).map((r) => ({ n: r.name, v: num(r.v) || 0 }));
  on.forEach((n) => { if (!seen[n]) { seen[n] = 1; list.push({ n, v: 0 }); } });
  if (cur && cur.charAt(0) !== '$' && !seen[cur]) list.push({ n: cur, v: 0 });
  list.forEach((o) => { o.on = on.has(o.n); });
  list.sort((a, b) => (b.on - a.on) || (b.v - a.v) || a.n.localeCompare(b.n));
  const chip = (o) => `<a class="xdev xpk${o.n === cur ? ' cur' : ''}${o.on ? '' : ' off'}" href="${esc(xDevHref(o.n))}" title="${esc(o.n)}${o.on ? ' · online' : ' · offline'}${o.v ? ' · ' + fmtBytes(o.v) + ' in 24 h' : ''}"><i></i>${devIcon(o.n, 16)}<span>${esc(o.n)}</span></a>`;
  const onl = list.filter((o) => o.on), off = list.filter((o) => !o.on);
  outx(`<style>${XPK}</style><div class="xpick"><div class="xpl"><b>Choose a device</b><span>${onl.length} online · ${list.length} in all</span></div>` +
    `<div class="xpc">${onl.map(chip).join('')}${off.length ? `<span class="xpsep">Offline</span>${off.map(chip).join('')}` : ''}</div></div>`);
}

// ---------------------------------------------------------------- Pi-hole's diagnosis messages (table message)
const XPM = `
.xpm{display:flex;flex-direction:column}
.xpmr{display:grid;grid-template-columns:118px minmax(0,1fr) 70px;gap:12px;align-items:start;padding:7px 0;border-bottom:1px solid #22252a;font-size:12.5px}
.xpmr:last-child{border-bottom:none}.xpmr .tx{color:#d8dade;line-height:1.4;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.xpmr .ty{display:inline-flex;align-items:center;gap:6px;color:var(--c);font-weight:600;white-space:nowrap}.xpmr .ty i{width:7px;height:7px;border-radius:50%;background:var(--c)}
.xpmr .ag{color:#8b8e94;text-align:right;white-space:nowrap}
`;
const XPMT = { RATE_LIMIT: ['Rate limit', '#f5a623'], LOAD: ['High load', '#f5a623'], DNSMASQ_WARN: ['DNS warning', '#8b8e94'],
  SUBNET: ['Network', '#4797ff'], HOSTNAME: ['Hostname', '#4797ff'], REGEX: ['Bad regex', '#f04a4a'], LIST: ['List problem', '#f04a4a'],
  DISK: ['Disk space', '#f04a4a'], SHMEM: ['Memory', '#f04a4a'], INACCESSIBLE: ['File access', '#f04a4a'], CERTIFICATE_DOMAIN_MISMATCH: ['Certificate', '#f5a623'] };
function xPiMsg() {
  const now = Date.now() / 1000;
  const list = rows('A').filter((r) => r.id).sort((a, b) => (num(b.v) || 0) - (num(a.v) || 0) || Number(b.id) - Number(a.id));
  const row = (r) => {
    const [t, c] = XPMT[r.type] || [String(r.type || 'Message').replace(/_/g, ' ').toLowerCase(), '#8b8e94'];
    const v = num(r.v);
    return `<div class="xpmr" style="--c:${c}"><span class="ty"><i></i>${esc(t)}</span><span class="tx" title="${esc(r.text || '')}">${esc(r.text || '')}</span>` +
      `<span class="ag">${v ? xFmt('ago', now - v).join(' ') : ''}</span></div>`;
  };
  outx(`<style>${XPM}</style>${xHead('Pi-hole messages', `${list.length} newest · Pi-hole's own diagnosis`)}` +
    (list.length ? `<div class="fill xpm">${list.map(row).join('')}</div>` : '<div class="allgood"><i>✓</i>Pi-hole has no messages.</div>'));
  fit('.xpm');
}

const outx = (html) => { context.element.innerHTML = `<style>${CSS}${SCSS}${S3}${X4}${XDEV}${LCSS}</style><div class="${UXC}">${html}</div>`; xNav(); };
const xBy = (ref, key) => { const m = {}; rows(ref).forEach((r) => { const k = r[key || 'mac']; if (k !== undefined) m[k] = num(r.v); }); return m; };
const xNet = (n) => (n === 'br0' ? 'Main network' : n === 'br57' ? 'Guest / IoT' : n || '–');
// Band colours: same validated palette as the charts (2.4 yellow, 5 blue, 6 magenta)
const XBAND = { b24: '#d28e05', b5: '#338ced', b6: '#e24d8b' };
const xHidden = (ssid) => /^[0-9A-F]{20,}$/i.test(String(ssid || ''));
const xPriv = (mac) => /^.[26AE]/i.test(String(mac || ''));
const xHead = (t, right) => `<div class="ux-h"><h3>${t}</h3>${right ? `<span class="mut" style="font-size:12.5px">${right}</span>` : ''}</div>`;
const xRj = (on, w) => `<svg width="${w || 40}" height="${(w || 40) * 0.77}" viewBox="0 0 26 20"><rect x="1" y="1" width="24" height="18" rx="3" fill="${on ? 'color-mix(in srgb,#39c45b 16%,transparent)' : 'none'}" stroke="${on ? '#39c45b' : '#4a4e55'}" stroke-width="1.5"/><path d="M7 15V10h2.5V7h7v3H19v5z" fill="${on ? '#39c45b' : '#4a4e55'}"/></svg>`;
const xG = (m) => (m >= 1000 ? (m / 1000).toFixed(m % 1000 ? 1 : 0) + ' Gbps' : m + ' Mbps');
function xGrade(ms, loss) {
  if (ms === null) return ['–', C.mut];
  const l = loss || 0;
  if (ms < 0.03 && l < 0.005) return ['A', C.ok];
  if (ms < 0.06 && l < 0.01) return ['B', C.ok];
  if (ms < 0.1 && l < 0.02) return ['C', C.warn];
  return ['D', C.bad];
}
// "2026-12-12 07:35:17" (router local time) -> epoch seconds; the browser runs in the same time zone.
const xTs = (s) => { const d = new Date(String(s || '').replace(' ', 'T')); return isNaN(d) ? null : d.getTime() / 1000; };

// ---------------------------------------------------------------- tab bar shared by the five dashboards
const XTABS = [
  ['asus-home-summary', 'Home Network', '<path d="M3 11.5 12 4l9 7.5M5.5 9.5V20h13V9.5M10 20v-5.5h4V20"/>'],
  ['asus-net-topology', 'Network Topology', '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M12 7.5v4M12 11.5l-6 5M12 11.5l6 5"/>'],
  ['asus-net-wireless', 'Wireless Analytics', '<path d="M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0"/><circle cx="12" cy="19.5" r="1.2"/>'],
  ['asus-net-traffic', 'Network Traffic', '<path d="M7 20V5M3.5 8.5 7 5l3.5 3.5M17 4v15M13.5 15.5 17 19l3.5-3.5"/>'],
  ['asus-net-pihole', 'Pi-hole Intelligence', '<path d="M12 3 4.5 6v5.5c0 4.6 3.1 8.2 7.5 9.5 4.4-1.3 7.5-4.9 7.5-9.5V6z"/><path d="m8.8 12.2 2.2 2.2 4.4-4.6"/>'],
  ['asus-net-router', 'Router Performance', '<path d="M4 18a8 8 0 1 1 16 0"/><path d="m12 18 4.2-5.6"/><path d="M4 18h16"/>'],
  ['asus-net-storage', 'Storage Health', '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 14h18"/><circle cx="16.5" cy="16.5" r=".9"/><path d="M7 16.5h5"/>'],
  ['asus-net-device', 'Devices', '<rect x="3" y="4" width="13" height="9" rx="1.5"/><path d="M7 17h5M9.5 13v4"/><rect x="17.5" y="8" width="4" height="10" rx="1"/>'],
];
function xTabs() {
  const q = new URLSearchParams(window.location.search), keep = new URLSearchParams();
  ['from', 'to', 'refresh', 'kiosk'].forEach((k) => { if (q.has(k)) keep.set(k, q.get(k)); });
  const qs = keep.toString() ? '?' + keep.toString() : '';
  const here = (CFG.uid || '');
  const tab = ([u, t, ic]) => `<a class="${u === here ? 'on' : ''}" href="/d/${u}${qs}" data-u="${u}"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ic}</svg>${t}</a>`;
  outx(`<div class="xt"><div class="brand"><b>ASUS</b> Network Command Center</div>${XTABS.map(tab).join('')}<div class="sp"></div>` +
    `<a class="ext" href="/d/asus-rt-be92u-overview${qs}">Full detail ›</a></div>`);
  // In-app navigation when Grafana exposes its router (no full page reload); a normal link otherwise.
  const loc = context.grafana && context.grafana.locationService;
  if (loc) context.element.querySelectorAll('.xt a').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); loc.push(a.getAttribute('href')); }));
}

// ---------------------------------------------------------------- topology: Internet -> ISP -> router -> networks -> bands -> devices
function xTopology() {
  const rssi = xBy('B'), rate = xBy('C'), ports = rows('H'), wan = rows('E')[0] || {}, retry = xBy('Y'), disc = xBy('DC');
  const ping = {}, loss = xBy('G', 'name');
  rows('F').forEach((r) => { ping[r.name] = num(r.v); });
  const radio = {};
  rows('N').forEach((r) => { radio[r.band] = r; });
  const isp = (rows('M')[0] || {}).isp || 'Internet';
  const seen = {};
  const cl = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1));
  const inet = [ping.cloudflare, ping.google].filter((x) => x !== null && x !== undefined);
  const wanPort = ports.find((p) => p.role === 'wan'), lanUp = ports.filter((p) => p.role !== 'wan' && num(p.v) > 0);
  // Segments: each bridge with its enabled SSIDs per band, plus the wired LAN.
  const segs = {};
  rows('D').filter((r) => !xHidden(r.ssid)).forEach((r) => {
    const s = segs[r.bridge] || (segs[r.bridge] = { id: r.bridge, bands: {} });
    const b = s.bands[r.band] || (s.bands[r.band] = { band: r.band, ssids: new Set(), clients: [] });
    b.ssids.add(r.ssid);
  });
  const wired = { id: 'wired', bands: { wired: { band: 'wired', ssids: new Set(), clients: [] } } };
  cl.forEach((c) => {
    if (c.medium === 'wired') { wired.bands.wired.clients.push(c); return; }
    const s = segs[c.network] || (segs[c.network] = { id: c.network, bands: {} });
    const b = s.bands[c.band] || (s.bands[c.band] = { band: c.band, ssids: new Set(), clients: [] });
    b.clients.push(c);
  });
  const order = (a) => (a === 'br0' ? 0 : a === 'wired' ? 2 : 1);
  const segList = Object.values(segs).sort((a, b) => order(a.id) - order(b.id) || a.id.localeCompare(b.id));
  segList.push(wired);
  let n = 0;
  const id = () => 'xn' + (++n);
  const leaf = (c, p) => {
    const r = rate[c.mac] || 0, s = rssi[c.mac];
    const sub = c.medium === 'wired' ? esc(c.ip || '') : c.medium !== 'wifi' ? `<span class="mut">asleep or left</span> · ${esc(c.ip || '')}` : `${sigBars(s === undefined ? null : s)} ${s === undefined ? '' : Math.round(s) + ' dBm'} · ${esc(c.ip || '')}`;
    // Wi-Fi devices with a problem get a coloured edge and the diagnosis as tooltip (same rules as Wireless Analytics)
    const dg = c.medium !== 'wifi' ? null : xDiag({ rssi: s, retry: retry[c.mac], disc: disc[c.mac], band: c.band });
    const pb = dg && (dg.sev === 'bad' || dg.sev === 'warn') ? dg : null;
    return `<div class="xnode xleaf${pb ? ' xprob' : ''}" id="${id()}" data-p="${p}" data-a="${r > 1000 ? 1 : 0}"${pb ? ` style="--pc:${C[pb.sev]}" title="${esc(pb.list.filter((x) => x[0] !== 'info').map((x) => x[1] + ': ' + x[2]).join(' · '))}"` : ''}><div>${devIcon(c.name, 28)}</div>` +
      `<div style="min-width:0">${xDevA(c.name, `<b>${esc(c.name)}</b>`)}<span>${pb ? `<em class="xpbt">${esc(pb.list[0][1])}</em> ${s === undefined ? '' : Math.round(s) + ' dBm'} · ${esc(c.ip || '')}` : sub}</span></div><div class="r">${r > 1000 ? fmtBps(r) : '<span class="mut">idle</span>'}</div></div>`;
  };
  const segHtml = (s) => {
    const sid = id(), isWired = s.id === 'wired';
    const all = Object.values(s.bands).reduce((a, b) => a + b.clients.length, 0);
    const net = (Object.values(s.bands).flatMap((b) => b.clients)[0] || {}).ip;
    const col = isWired ? C.ok : s.id === 'br0' ? C.blue : C.warn;
    const title = isWired ? 'Wired LAN' : xNet(s.id);
    const sub = isWired ? `${lanUp.length} of ${ports.filter((p) => p.role !== 'wan').length || 4} ports linked` : `${all} device${all === 1 ? '' : 's'}${net ? ' · ' + esc(net.split('.').slice(0, 3).join('.')) + '.x' : ''}`;
    const bands = Object.values(s.bands).sort((a, b) => (parseFloat(a.band) || 99) - (parseFloat(b.band) || 99));
    const inner = isWired
      ? (s.bands.wired.clients.length ? `<div class="xleaves">${s.bands.wired.clients.map((c) => leaf(c, sid)).join('')}</div>` : '')
      : `<div class="xbands">${bands.map((b) => {
        const bid = id(), rd = radio[b.band] || {}, bc = XBAND[bandCls(b.band)] || '#f1f2f4';
        const unk = !b.band || b.band === 'unknown';
        return `<div class="xband"><div class="xnode xbandn${b.clients.length ? '' : ' dim'}" id="${bid}" data-p="${sid}" style="--c:${unk ? '#8b8e94' : bc}"${unk ? ' title="The router still lists these devices (DHCP, ARP) but they are not on Wi-Fi or a cable right now: usually asleep or just left."' : ''}><b>${unk ? 'Not linked now' : esc(bandTxt(b.band))}</b>` +
          `<span>${unk ? 'seen by the router' : esc([...b.ssids].join(' · ') || '–')}</span><span>${rd.channel ? 'Ch ' + esc(rd.channel) + ' · ' : ''}${b.clients.length} client${b.clients.length === 1 ? '' : 's'}</span></div>` +
          (b.clients.length ? `<div class="xleaves">${b.clients.sort((x, y) => (rate[y.mac] || 0) - (rate[x.mac] || 0)).map((c) => leaf(c, bid)).join('')}</div>` : '') + `</div>`;
      }).join('')}</div>`;
    return `<div class="xseg"><div class="xnode xsegn${all || isWired ? '' : ' dim'}" id="${sid}" data-p="xrt" style="--c:${col}"><b>${title}</b><span>${sub}</span></div>${inner}</div>`;
  };
  const gwMs = ping.gateway, inMs = inet.length ? inet.reduce((a, b) => a + b, 0) / inet.length : null;
  const hub = (hid, p, icon, t, s) => `<div class="xhub" id="${hid}" ${p ? `data-p="${p}"` : ''}><div class="c">${icon}</div><b>${t}</b><span>${s}</span></div>`;
  const GW = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#41c6f2" stroke-width="1.5"><rect x="3" y="12" width="18" height="7" rx="1.5"/><path d="M7 12V8M17 12V6M7 15.5h.01M10 15.5h.01"/></svg>';
  outx(`<div class="fill xtp"><svg class="xl"></svg><div class="xrow">` +
    hub('xin', '', GLOBE, 'Internet', `${esc(isp)}<br>${fmtMs(inMs)} · loss ${Math.round((Math.max(loss.cloudflare || 0, loss.google || 0)) * 100)} %`) +
    hub('xgw', 'xin', GW, 'ISP gateway', `${esc(wan.gateway || '–')}<br>${fmtMs(gwMs)}`) +
    hub('xrt', 'xgw', `<img src="${ROUTER_IMG}" style="width:40px;height:40px;object-fit:contain">`, 'RT-BE92U',
      `WAN ${esc(wan.ip || '–')}<br>CPU ${one('I') === null ? '–' : Math.round(one('I') * 100) + ' %'} · ${one('J') === null ? '–' : Math.round(one('J')) + ' °C'}`) +
    `<div class="xcol">${segList.map(segHtml).join('')}</div></div></div>`);
  // Connectors: parent right edge -> child left edge; green and flowing when the child moves traffic.
  const box = context.element.querySelector('.xtp'), svg = box && box.querySelector('svg.xl');
  const linkLbl = { xgw: wanPort ? 'WAN ' + xG(num(wanPort.v)).replace(' Gbps', 'G').replace(' Mbps', 'M') : '' };
  const draw = () => {
    if (!box || !svg) return;
    const o = box.getBoundingClientRect(), W = box.scrollWidth, H = box.scrollHeight;
    svg.setAttribute('width', W); svg.setAttribute('height', H);
    let html = '';
    box.querySelectorAll('[data-p]').forEach((el) => {
      const p = box.querySelector('#' + el.getAttribute('data-p'));
      if (!p) return;
      const a = p.getBoundingClientRect(), b = el.getBoundingClientRect();
      const pc = p.classList.contains('xhub') ? p.querySelector('.c').getBoundingClientRect() : a;
      const bc = el.classList.contains('xhub') ? el.querySelector('.c').getBoundingClientRect() : b;
      const x1 = pc.right - o.left + box.scrollLeft, y1 = pc.top + pc.height / 2 - o.top + box.scrollTop;
      const x2 = bc.left - o.left + box.scrollLeft, y2 = bc.top + bc.height / 2 - o.top + box.scrollTop;
      const mx = (x1 + x2) / 2, act = el.getAttribute('data-a') === '1' || el.classList.contains('xhub');
      const col = el.classList.contains('dim') ? '#3a3d42' : act ? '#39c45b' : '#4a4e55';
      html += `<path d="M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}" fill="none" stroke="${col}" stroke-width="${act ? 2 : 1.4}" class="${act ? 'xflow' : ''}"/>`;
      if (linkLbl[el.id]) html += `<text class="xlbl" x="${mx}" y="${y1 - 7}" text-anchor="middle">${linkLbl[el.id]}</text>`;
    });
    svg.innerHTML = html;
  };
  draw();
  const el = context.element;
  if (el._xro) el._xro.disconnect();
  if (window.ResizeObserver) { el._xro = new ResizeObserver(() => draw()); el._xro.observe(box); }
}

// ---------------------------------------------------------------- networks & SSIDs
function xSsids() {
  const radio = {}, cnt = xBy('O', 'ifname'), up = xBy('U', 'ifname');
  rows('N').forEach((r) => { radio[r.radio] = r; });
  const list = rows('D').filter((r) => r.ifname && !xHidden(r.ssid)).sort((a, b) => (a.bridge === b.bridge ? parseFloat(a.band) - parseFloat(b.band) : a.bridge === 'br0' ? -1 : 1));
  const cols = 'minmax(0,1.4fr) 80px minmax(0,1fr) minmax(0,1fr) 70px 64px';
  outx(xHead('Networks &amp; SSIDs', `${list.length} broadcasting`) + `<div class="fill"><div class="xtab" style="grid-template-columns:${cols}">` +
    ['SSID', 'Band', 'Network', 'Channel', 'Clients', 'State'].map((h, i) => `<div class="h ${i > 3 ? 'rt' : ''}">${h}</div>`).join('') +
    list.map((r) => {
      const rd = radio[r.radio] || {}, ok = up[r.ifname] !== 0;
      return `<div><b style="font-weight:500;color:#f1f2f4">${esc(r.ssid)}</b> <span class="mut">${esc(r.ifname)}</span></div>` +
        `<div><span class="chipb ${bandCls(r.band)}">${esc(bandTxt(r.band))}</span></div><div>${r.bridge === 'br0' ? 'Main' : '<span style="color:#f5a623">Guest / IoT</span>'}</div>` +
        `<div class="mut">${rd.channel ? 'Ch ' + esc(rd.channel) + ' · ' + esc(rd.width_mhz) + ' MHz' : '–'}</div>` +
        `<div class="rt">${cnt[r.ifname] === undefined ? '–' : Math.round(cnt[r.ifname])}</div><div class="rt" style="color:${ok ? C.ok : C.bad}">${ok ? 'Up' : 'Down'}</div>`;
    }).join('') + `</div></div>`);
}

// ---------------------------------------------------------------- physical ports and WAN uplink
function xPorts() {
  const ports = rows('PS').filter((r) => r.port).sort((a, b) => (a.port[0] === 'W' ? -1 : b.port[0] === 'W' ? 1 : a.port.localeCompare(b.port)));
  const max = xBy('PM', 'port'), wan = rows('E')[0] || {};
  const kv = (k, v) => `<div class="ux-kv"><span class="mut">${k}</span><span>${v}</span></div>`;
  outx(xHead('Ports &amp; uplink', 'back panel') + `<div class="fill" style="display:flex;flex-direction:column;gap:12px"><div class="xport">` +
    ports.map((r) => {
      const on = num(r.v) > 0;
      return `<div class="${on ? '' : 'off'}" title="${esc(r.label)}">${xRj(on, 42)}<b>${r.role === 'wan' ? 'WAN' : r.port.replace('L', 'LAN ')}</b>` +
        `<span>${on ? `<span style="color:${C.ok}">${xG(num(r.v))}</span>` : 'No cable'}<br>max ${max[r.port] ? xG(max[r.port]) : '–'}</span></div>`;
    }).join('') + `</div><div>` +
    kv('Internet connection', `${esc(String(wan.proto || '–').toUpperCase())} · ${esc(wan.state || '–')}`) +
    kv('WAN address · gateway', `${esc(wan.ip || '–')} · ${esc(wan.gateway || '–')}`) +
    kv('Live traffic (WAN)', `<span class="dn">↓ ${fmtBps(one('S1'))}</span> &nbsp; <span class="upc">↑ ${fmtBps(one('S2'))}</span>`) +
    kv('LAN switch uplink', 'internal 10 Gbps (shared by LAN 1-4)') + `</div></div>`);
}

// ---------------------------------------------------------------- devices: tiles
const xBands = (l) => ['2.4GHz', '5GHz', '6GHz'].map((b) => [b, l.filter((r) => r.band === b).length]).filter((x) => x[1]).map((x) => `${x[1]} on ${bandTxt(x[0])}`).join(' · ');
function xDevStats() {
  const seen = {}, cl = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1));
  const priv = cl.filter((r) => xPriv(r.mac)).length;
  const t = (k, v, d, c) => `<div class="xtile" style="--c:${c}"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
  const nz = (x) => (x === null ? '–' : Math.round(x));
  outx(`<div class="xtiles" style="grid-template-columns:repeat(6,minmax(0,1fr))">` +
    t('Online now', cl.length, `${cl.filter((r) => r.medium === 'wired').length} wired · ${cl.filter((r) => r.medium !== 'wired').length} Wi-Fi`, C.ok) +
    t('Main network', cl.filter((r) => r.network === 'br0').length, xBands(cl.filter((r) => r.network === 'br0')), C.blue) +
    t('Guest / IoT', cl.filter((r) => r.network && r.network !== 'br0').length, xBands(cl.filter((r) => r.network && r.network !== 'br0')) || 'isolated network', C.warn) +
    t('New · 24 h', nz(one('D')), 'first time on the network', one('D') ? C.warn : C.ok) +
    t('Private MAC online', priv, 'random address per network', C.purple) +
    t('Seen · 30 days', nz(one('F')), `incl. private MACs · ${nz(one('E'))} unnamed in 24 h`, C.mut) + `</div>`);
}

// ---------------------------------------------------------------- devices: Firewalla-style list
function xDevList() {
  const rssi = xBy('B'), rate = xBy('C'), conn = xBy('H'), first = xBy('J'), sock = xBy('L');
  const gen = {}, seen = {};
  rows('I').forEach((r) => { if (r.mac) gen[r.mac] = r.wifi_generation; });
  const cl0 = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1));
  // Private MACs rotate: the history of a device (24 h, month, DNS) sits on its older addresses too. Sum every
  // address with the same name (NM), unless two devices online share that name; then each keeps its own address.
  const nm = {}, dup = {};
  rows('NM').forEach((r) => { if (r.mac && r.name) nm[r.mac] = r.name; });
  cl0.forEach((r) => { dup[r.name] = (dup[r.name] || 0) + 1; });
  const key = (mac) => { const n = nm[mac]; return n && dup[n] === 1 ? 'n:' + n : 'm:' + mac; };
  const rk = (r) => (r.name && dup[r.name] === 1 ? 'n:' + r.name : 'm:' + r.mac);
  const add = (m, k, v) => { m[k] = (m[k] || 0) + (num(v) || 0); };
  const d24 = {}, month = {}, apps = {}, dnsA = {}, dnsB = {}, top = {};
  rows('D').forEach((r) => { if (r.mac) add(d24, key(r.mac), r.v); });
  rows('F').forEach((r) => { if (r.mac) add(month, key(r.mac), r.v); });
  rows('E').forEach((r) => { if (r.mac && r.app) { const k = key(r.mac); apps[k] = apps[k] || {}; add(apps[k], r.app, r.v); } });
  Object.keys(apps).forEach((k) => { const a = apps[k]; const b = Object.keys(a).sort((x, y) => a[y] - a[x])[0]; top[k] = { app: b, v: a[b] }; });
  rows('G').forEach((r) => { if (r.mac) add(r.status === 'blocked' ? dnsB : dnsA, key(r.mac), r.v); });
  const cl = cl0.sort((a, b) => (d24[rk(b)] || 0) - (d24[rk(a)] || 0) || (rate[b.mac] || 0) - (rate[a.mac] || 0));
  const cols = 'minmax(0,1.7fr) minmax(0,1.2fr) 90px 100px 104px 92px minmax(0,1.2fr) 92px 124px';
  const hd = ['Device', 'Connection', 'Signal', 'Online for', 'Now', '24 h', 'Top app · 24 h', 'Month', 'DNS · blocked'];
  const body = cl.map((r) => {
    const wired = r.medium === 'wired', s = rssi[r.mac], k = rk(r), q = (dnsA[k] || 0) + (dnsB[k] || 0);
    const conT = (wired ? '<span class="chipb wired">Wired</span>' : r.medium !== 'wifi' ? '<span class="mut" title="Listed by the router (DHCP, ARP) but not on Wi-Fi or a cable now">Not linked now</span>' : `<span class="chipb ${bandCls(r.band)}">${esc(bandTxt(r.band))}</span>`) +
      (r.network !== 'br0' ? ' <span class="chipb guest">Guest</span>' : '') + (gen[r.mac] ? ` <span class="mut">${esc(gen[r.mac])}</span>` : '');
    const ta = top[k] ? appMeta(top[k].app)[0] : '–';
    return       `<div class="nm">${devIcon(r.name, 28)}<div style="min-width:0">${xDevA(r.name, `<b>${esc(r.name)}</b>`)}<small>${esc(r.ip || '')} · ${esc(r.mac)}${xPriv(r.mac) ? ' · private' : ''}</small></div></div>` +
      `<div>${conT}</div><div>${r.medium !== 'wifi' ? '<span class="mut">–</span>' : `${sigBars(s === undefined ? null : s)} <span class="mut">${s === undefined ? '' : Math.round(s)}</span>`}</div>` +
      `<div class="mut">${conn[r.mac] ? fmtDur(conn[r.mac]).split(' ').slice(0, 2).join(' ') : (first[r.mac] ? '' : '–')}</div>` +
      `<div class="rt">${(rate[r.mac] || 0) > 1000 ? fmtBps(rate[r.mac]) : '<span class="mut">idle</span>'}</div>` +
      `<div class="rt">${d24[k] ? fmtBytes(d24[k]) : '<span class="mut">–</span>'}</div><div>${esc(ta)}</div>` +
      `<div class="rt">${month[k] ? fmtBytes(month[k]) : '<span class="mut">–</span>'}</div>` +
      `<div class="rt">${q ? `${compact(q)} · <span style="color:${dnsB[k] ? C.bad : C.mut}">${Math.round((dnsB[k] || 0) / q * 100)} %</span>` : '<span class="mut">–</span>'}</div>`;
  }).join('');
  outx(xHead('Connected devices', `${cl.length} online · sorted by traffic in 24 h`) +
    `<div class="fill"><div class="xtab" style="grid-template-columns:${cols}">${hd.map((h, i) => `<div class="h ${[4, 5, 7, 8].includes(i) ? 'rt' : ''}">${h}</div>`).join('')}${body}</div></div>`);
}

// ---------------------------------------------------------------- devices: new and unknown
function xNewDev() {
  const first = xBy('J'), seen = {}, grp = {};
  rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1)).forEach((r) => {
    const k = r.name || r.mac, g = grp[k] || (grp[k] = { ...r, n: 0, ts: 0, priv: 0, conns: new Set() });
    g.n++; g.priv += xPriv(r.mac) ? 1 : 0; if (r.connection) g.conns.add(r.connection.replace(/^Wi-Fi /, ''));
    if ((first[r.mac] || 0) > g.ts) { g.ts = first[r.mac] || 0; g.ip = r.ip; }
  });
  const list = Object.values(grp).sort((a, b) => b.ts - a.ts), total = Object.keys(seen).length;
  const now = Date.now() / 1000;
  outx(xHead('New devices · 24 h', `${total} new address${total === 1 ? '' : 'es'} · ${list.length} device${list.length === 1 ? '' : 's'}`) +
    (list.length ? `<div class="fill"><div class="xnl" style="height:100%;overflow:hidden">${list.map((g) =>
      `<div class="cl"><div>${devIcon(g.name, 28)}</div><div style="min-width:0"><div class="nm">${esc(g.name || g.mac)}${g.n > 1 ? ` <span class="mut">×${g.n}</span>` : ''}</div>` +
      `<div class="meta">${esc([[...g.conns].join(' · ') || g.network, g.ip, g.os && g.os !== 'unknown' ? g.os : ''].filter(Boolean).join(' · '))}</div></div>` +
      `<div class="rate">${g.priv ? `<span class="chipb" style="color:#b07cff">${g.n > 1 ? 'rotating private MAC' : 'private MAC'}</span>` : esc(g.vendor || '')}<small>${g.ts ? 'latest ' + ago(now - g.ts) : ''}</small></div></div>`).join('')}</div></div>`
      : '<div class="allgood"><i>✓</i>No new devices in the last 24 hours.</div>'));
  fit('.xnl');
}

// ---------------------------------------------------------------- devices: top talkers this month
function xTalkers() {
  const by = {};
  rows('A').forEach((r) => {
    if (!r.mac) return;
    const o = by[r.mac] || (by[r.mac] = { name: r.name || r.mac, dn: 0, up: 0 });
    o[r.direction === 'upload' ? 'up' : 'dn'] += num(r.v) || 0;
  });
  const list = Object.values(by).map((o) => ({ ...o, t: o.dn + o.up })).filter((o) => o.t > 0).sort((a, b) => b.t - a.t);
  const top = list.length ? list[0].t : 1, total = list.reduce((a, o) => a + o.t, 0);
  outx(xHead('Top devices · this month', `${fmtBytes(total)} in total`) + `<div class="fill ev xtl">` + list.map((o) =>
    `<div class="app"><div class="av" style="background:#1d2025;border:1px solid #2a2d32">${devIcon(o.name, 22)}</div><div class="nm">${xDevA(o.name, esc(o.name))}</div>` +
    `<div class="by">${fmtBytes(o.t)} <span class="mut" style="font-size:12px">↓ ${fmtBytes(o.dn)} ↑ ${fmtBytes(o.up)}</span></div>` +
    `<div class="xbar" style="grid-column:2 / 4;height:6px"><i style="width:${(o.dn / top * 100).toFixed(1)}%;background:#338ced"></i><i style="width:${(o.up / top * 100).toFixed(1)}%;background:#e76624"></i></div></div>`).join('') + `</div>`);
  fit('.xtl');
}

// ---------------------------------------------------------------- wireless: radios with airtime breakdown
function xRadios() {
  const ut = {}, ssid = {}, cl = xBy('D', 'radio'), nz = xBy('Z', 'radio'), tp = xBy('T', 'radio'), txp = xBy('TX', 'radio');
  rows('U').forEach((r) => { (ut[r.radio] || (ut[r.radio] = {}))[r.type] = num(r.v) || 0; });
  rows('BS').filter((r) => !xHidden(r.ssid)).forEach((r) => { (ssid[r.radio] || (ssid[r.radio] = new Set())).add(r.ssid + (r.bridge !== 'br0' ? ' (guest)' : '')); });
  const radios = rows('N').filter((r) => r.radio).sort((a, b) => parseFloat(a.band) - parseFloat(b.band));
  const body = radios.map((r) => {
    const u = ut[r.radio] || {}, busy = u.busy || 0, own = u.inbss || 0, obss = u.obss || 0, intf = (u.nocat || 0) + (u.nopkt || 0);
    const other = Math.max(0, busy - own - obss - intf);
    const seg = [[own, '#4797ff', 'This router'], [obss, '#f5a623', 'Neighbour Wi-Fi'], [intf, '#f04a4a', 'Interference'], [other, '#8b8e94', 'Other']];
    const bc = XBAND[bandCls(r.band)];
    const n = cl[r.radio], cls = busy >= 0.75 ? 'bad' : busy >= 0.5 ? 'warn' : 'ok';
    return `<div class="xr"><h4 style="color:${bc}">${esc(bandTxt(r.band))}<small>Ch ${esc(r.channel)} · ${esc(r.width_mhz)} MHz${txp[r.radio] !== undefined ? ` · TX ${txp[r.radio].toFixed(1)} dBm` : ''}</small></h4>` +
      `<div class="ss">${esc([...(ssid[r.radio] || [])].join(' · ') || '–')}</div>` +
      `<div class="g4"><div><b>${n === undefined ? '–' : Math.round(n)}</b><span>clients</span></div><div><b style="color:${C[cls]}">${pct(busy, 0)}</b><span>airtime busy</span></div>` +
      `<div><b>${nz[r.radio] === undefined ? '–' : Math.round(nz[r.radio])}</b><span>noise dBm</span></div><div><b>${tp[r.radio] === undefined ? '–' : Math.round(tp[r.radio]) + '°'}</b><span>temp. C</span></div></div>` +
      `<div><div class="xbar" style="height:9px">${seg.map(([v, c]) => `<i style="width:${(v * 100).toFixed(1)}%;background:${c}"></i>`).join('')}</div>` +
      `<div class="xlg" style="margin-top:7px">${seg.map(([v, c, t]) => `<span><i style="background:${c}"></i>${t} ${pct(v, 0)}</span>`).join('')}</div></div>` +
      `<div class="mut" style="font-size:12px;margin-top:auto">Airtime = share of time the channel is in use, and by whom.</div></div>`;
  }).join('');
  outx(xHead('Radios', 'airtime: who is using each channel') + `<div class="fill"><div class="xrad">${body || '<div class="ux-empty">No radio data</div>'}</div></div>`);
}

// ---------------------------------------------------------------- wireless: signal ladder
function xSignal() {
  const rssi = xBy('B'), seen = {};
  const list = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1) && rssi[r.mac] !== undefined).sort((a, b) => rssi[a.mac] - rssi[b.mac]);
  const lo = -95, hi = -30, pos = (v) => Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100));
  outx(xHead('Signal strength', 'weakest first · dBm') + `<div class="fill ev xsl">` + list.map((r) => {
    const s = rssi[r.mac], q = quality(s);
    return `<div class="xlad"><div class="nm" style="display:flex;gap:8px;align-items:center;min-width:0"><span class="chipb ${bandCls(r.band)}">${esc(bandTxt(r.band))}</span>` +
      `${xDevA(r.name, `<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13.5px">${esc(r.name)}</span>`)}</div>` +
      `<div class="xtrack"><i style="left:${pos(s)}%;--c:${C[q[1]]}"></i></div><div class="rt" style="text-align:right;font-size:13px;color:${C[q[1]]}">${Math.round(s)}</div></div>`;
  }).join('') + `</div><div class="xscale"><div></div><div><span>−95 poor</span><span>−75 fair</span><span>−67 good</span><span>−60 excellent</span><span>−30</span></div><div></div></div>`);
  fit('.xsl');
}

// ---------------------------------------------------------------- wireless: link quality per client
function xLinkQ() {
  const rssi = xBy('B'), tx = xBy('T'), rx = xBy('R'), mx = xBy('M'), rt = xBy('Y'), mc = xBy('MC'), ma = xBy('MA'), seen = {};
  const list = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1)).sort((a, b) => (tx[b.mac] || 0) - (tx[a.mac] || 0));
  const cols = 'minmax(0,1.5fr) minmax(0,1.4fr) 104px 80px 80px';
  outx(xHead('Link quality', 'link rate vs. the most the device supports · retries last hour') + `<div class="fill"><div class="xtab xlq" style="grid-template-columns:${cols}">` +
    ['Device', 'To the device · of its max', 'From device', 'Retries', 'MLO'].map((h, i) => `<div class="h ${i > 1 ? 'rt' : ''}">${h}</div>`).join('') +
    list.map((r) => {
      const t = tx[r.mac], m = mx[r.mac], p = t && m ? Math.min(1, t / m) : 0, y = rt[r.mac];
      const yc = y === undefined || y === null ? C.mut : y > 0.2 ? C.bad : y > 0.08 ? C.warn : C.ok;
      const mlo = ma[r.mac] === 1 ? `<span style="color:${C.ok}">active</span>` : mc[r.mac] === 1 ? '<span class="mut">capable</span>' : '<span class="mut">–</span>';
      return `<div class="nm"><span class="chipb ${bandCls(r.band)}">${esc(bandTxt(r.band))}</span>${xDevA(r.name, `<b>${esc(r.name)}</b>`)}<span class="mut" style="font-size:12px">${esc(r.wifi_generation || '')}</span></div>` +
        `<div><div style="display:flex;justify-content:space-between;font-size:12.5px"><span>${t ? fmtBps(t) : '–'}</span><span class="mut">${m ? 'max ' + fmtBps(m) : ''}</span></div>` +
        `<div class="xbar" style="height:5px;margin-top:4px"><i style="width:${(p * 100).toFixed(1)}%;background:${p >= 0.5 ? C.ok : p >= 0.25 ? C.warn : C.bad}"></i></div></div>` +
        `<div class="rt" style="font-size:12.5px">${rx[r.mac] ? fmtBps(rx[r.mac]) : '<span class="mut">–</span>'}</div>` +
        `<div class="rt" style="color:${yc}">${y === undefined || y === null ? '–' : pct(y, 1)}</div><div class="rt">${mlo}</div>`;
    }).join('') + `</div></div>`);
}

// ---------------------------------------------------------------- wireless: connection events
function xEvents() {
  const ev = xBy('A', 'event'), names = {};
  rows('NM').forEach((r) => { if (r.mac) names[r.mac] = r.name; });
  const flap = rows('B').filter((r) => num(r.v) >= 1).sort((a, b) => b.v - a.v).slice(0, 4);
  const box = (k, v, c) => `<div style="--c:${c}"><b>${v === undefined ? 0 : Math.round(v)}</b><span>${k}</span></div>`;
  outx(xHead('Connection events · 24 h', 'from the Wi-Fi driver log') + `<div class="fill" style="display:flex;flex-direction:column;gap:12px"><div class="xev">` +
    box('connects', ev.connect, C.ok) + box('disconnects', ev.disconnect, C.warn) + box('idle timeouts', ev.inactivity, C.mut) + box('Wi-Fi 7 MLO failures', ev.mlo_assoc_fail, ev.mlo_assoc_fail ? C.bad : C.mut) + `</div>` +
    (flap.length ? `<div style="flex:1;min-height:0;display:flex;flex-direction:column"><div class="sec">Most disconnects</div><div class="xfl" style="flex:1;min-height:0;overflow:hidden">${flap.map((r) => `<div class="ux-kv" style="padding:4px 0"><span>${esc(names[r.mac] || r.mac)}${xPriv(r.mac) && !names[r.mac] ? ' <span class="mut">private</span>' : ''}</span><span>${Math.round(r.v)}</span></div>`).join('')}</div></div>` : '') + `</div>`);
  fit('.xfl');
}

// ---------------------------------------------------------------- WAN: SLA tiles
function xOutages() {
  // Outages with their start (epoch) and duration, from the collector's tables (A = seconds, S = start ts).
  const st = {};
  rows('S').forEach((r) => { st[r.start + '|' + r.end] = num(r.v); });
  return rows('D').map((r) => ({ ...r, sec: num(r.v) || 0, ts: st[r.start + '|' + r.end] || xTs(r.start) })).filter((o) => o.ts).sort((a, b) => b.ts - a.ts);
}
function xSla() {
  const outs = xOutages(), now = Date.now() / 1000, wan = rows('E')[0] || {};
  const av = (win) => { const d = outs.filter((o) => o.ts > now - win).reduce((a, o) => a + o.sec, 0); return 1 - d / win; };
  const a30 = one('A') === null ? av(30 * 86400) : one('A');
  const last = outs[0], since = last ? now - (last.ts + last.sec) : one('B');
  const m30 = outs.filter((o) => o.ts > now - 30 * 86400), mttr = m30.length ? m30.reduce((a, o) => a + o.sec, 0) / m30.length : null;
  const longest = m30.reduce((a, o) => Math.max(a, o.sec), 0);
  const ac = (x) => (x >= 0.9995 ? C.ok : x >= 0.999 ? C.warn : C.bad);
  const t = (k, v, d, c) => `<div class="xtile" style="--c:${c}"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
  const pv = (x) => (x * 100).toFixed(x >= 0.99995 ? 2 : 3) + '<small>%</small>';
  outx(`<div class="xtiles" style="grid-template-columns:repeat(6,minmax(0,1fr))">` +
    t('Availability · 24 h', pv(av(86400)), `${outs.filter((o) => o.ts > now - 86400).length} outages`, ac(av(86400))) +
    t('Availability · 7 d', pv(av(7 * 86400)), `${outs.filter((o) => o.ts > now - 7 * 86400).length} outages`, ac(av(7 * 86400))) +
    t('Availability · 30 d', pv(a30), `${m30.length} outages · longest ${fmtDur(longest)}`, ac(a30)) +
    t('Mean time to recover', mttr === null ? '–' : fmtDur(mttr), 'average outage, 30 d', mttr !== null && mttr > 300 ? C.warn : C.ok) +
    t('Internet up for', since === null ? '–' : upFor(since), last ? `since ${esc(last.end || '')}` : 'since the router started', C.blue) +
    t('Connection', esc(String(wan.proto || '–').toUpperCase()), `link ${one('P') ? xG(one('P')) : '–'} · gw ${esc(wan.gateway || '–')}`, C.purple) + `</div>`);
}

// ---------------------------------------------------------------- WAN: latency quality per target
function xQuality() {
  const now = {}, avg = xBy('G', 'name'), p95 = xBy('H', 'name'), jit = xBy('J', 'name'), loss = xBy('L', 'name'), up = xBy('M', 'name');
  rows('F').forEach((r) => { now[r.name] = { v: num(r.v), target: r.target }; });
  const label = { gateway: 'ISP gateway', cloudflare: 'Cloudflare', google: 'Google' };
  const names = Object.keys(now).sort((a, b) => (a === 'gateway' ? -1 : b === 'gateway' ? 1 : a.localeCompare(b)));
  const cols = 'minmax(0,1.5fr) repeat(5,minmax(0,1fr)) 54px';
  outx(xHead('Latency quality · 24 h', 'ping every minute') + `<div class="fill"><div class="xtab" style="grid-template-columns:${cols}">` +
    ['Target', 'Now', 'Average', '95th pct.', 'Jitter 1 h', 'Loss', 'Grade'].map((h, i) => `<div class="h ${i ? 'rt' : ''}">${h}</div>`).join('') +
    names.map((n) => {
      const g = xGrade(avg[n] === undefined ? null : avg[n], loss[n]);
      return `<div class="nm"><i style="width:8px;height:8px;border-radius:50%;background:${up[n] === 0 ? C.bad : C.ok};flex:none"></i><div style="min-width:0"><b>${esc(label[n] || n)}</b><small>${esc(now[n].target || '')}</small></div></div>` +
        `<div class="rt">${fmtMs(now[n].v)}</div><div class="rt">${fmtMs(avg[n] === undefined ? null : avg[n])}</div><div class="rt">${fmtMs(p95[n] === undefined ? null : p95[n])}</div>` +
        `<div class="rt">${fmtMs(jit[n] === undefined ? null : jit[n])}</div><div class="rt" style="color:${(loss[n] || 0) > 0.01 ? C.bad : (loss[n] || 0) > 0 ? C.warn : C.ok}">${loss[n] === undefined ? '–' : pct(loss[n], 2)}</div>` +
        `<div class="rt"><span class="xgrade" style="--c:${g[1]}">${g[0]}</span></div>`;
    }).join('') + `</div><div class="mut" style="font-size:12.5px;margin-top:12px">Gateway = the ISP router (your line). Cloudflare and Google = the wider Internet. ` +
    `Grade: A under 30 ms and no loss · B under 60 ms · C under 100 ms · D above.</div></div>`);
}

// ---------------------------------------------------------------- WAN: outage timeline
function xOutageList() {
  const outs = xOutages(), now = Date.now() / 1000, day = 86400;
  const t0 = new Date(); t0.setHours(0, 0, 0, 0);
  const days = [];
  for (let i = 29; i >= 0; i--) {
    const a = t0.getTime() / 1000 - i * day, b = a + day, o = outs.filter((x) => x.ts >= a && x.ts < b);
    const s = o.reduce((m, x) => m + x.sec, 0);
    days.push({ a, n: o.length, s, cls: !o.length ? '' : o.some((x) => x.sec >= 300) ? 'bad' : 'warn' });
  }
  const m30 = outs.filter((o) => o.ts > now - 30 * day);
  outx(xHead('Internet outages · 30 days', `${m30.length} outages · ${fmtDur(m30.reduce((a, o) => a + o.sec, 0))} down`) +
    `<div class="xdays">${days.map((d) => `<b class="${d.cls}" title="${new Date(d.a * 1000).toDateString()}: ${d.n ? d.n + ' outage(s), ' + fmtDur(d.s) : 'no outages'}"></b>`).join('')}</div>` +
    `<div class="days-l"><span>30 days ago</span><span>green = no outage · amber = short · red = 5 min or more</span><span>today</span></div>` +
    `<div class="fill ev xol" style="margin-top:8px">${m30.map((o) => `<div class="xo"><span>${esc(o.start)}</span><span class="chipb" style="color:${o.reason === 'link down' ? C.bad : C.warn}">${esc(o.reason || 'outage')}</span><span style="min-width:70px;text-align:right">${fmtDur(o.sec)}</span></div>`).join('') || '<div class="allgood"><i>✓</i>No outages in 30 days.</div>'}</div>`);
  fit('.xol');
}

// ---------------------------------------------------------------- generic KPI strip, described by CFG.items
// item: {k: label, ref, f: format, warn, crit, low (lower is worse), ok/bad (texts for f 'state'), d: detail with
// {REF:format} tokens, c: colour when there are no thresholds}
function xFmt(f, v) {
  if (v === null || v === undefined) return ['–', ''];
  const sp = (t) => { const i = t.lastIndexOf(' '); return i > 0 ? [t.slice(0, i), t.slice(i + 1)] : [t, '']; };
  switch (f) {
    case 'pct': return [(v * 100).toFixed(v < 0.1 ? 1 : 0), '%'];
    case 'avail': return [v >= 1 ? '100' : (Math.floor(v * 1e5) / 1e3).toFixed(3).replace(/\.?0+$/, ''), '%'];   // 99.968 %, never rounded up to 100
    case 'pct100': return [v.toFixed(v < 10 ? 1 : 0), '%'];
    case 'c': return [v.toFixed(0), '°C'];
    case 'bytes': return sp(fmtBytes(v));
    case 'dur': return [fmtDur(v), ''];
    case 'days': return v >= 86400 * 2 ? [(v / 86400).toFixed(0), 'days'] : v >= 3600 ? [(v / 3600).toFixed(0), 'h'] : [(v / 60).toFixed(0), 'min'];
    case 'ago': return v < 3600 ? [Math.max(1, Math.round(v / 60)).toString(), 'min ago'] : v < 172800 ? [(v / 3600).toFixed(0), 'h ago'] : [(v / 86400).toFixed(0), 'days ago'];
    case 'ms': return sp(fmtMs(v));
    case 'rate': return [v.toFixed(v < 10 ? 1 : 0), '/s'];
    case 'k': return v >= 1e6 ? [(v / 1e6).toFixed(2), 'M'] : v >= 1e4 ? [(v / 1e3).toFixed(1), 'k'] : [Math.round(v).toLocaleString('en-US'), ''];
    case 'dec': return [v.toFixed(2), ''];
    case 'date': { const d = new Date(v * 1000); return [d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }), '']; }
    case 'dbm': return [v.toFixed(1), 'dBm'];
    case 'bps': return sp(fmtBps(v));
    case 'mbps': return v >= 1000 ? [(v / 1000).toFixed(v % 1000 ? 1 : 0), 'Gbps'] : [Math.round(v).toString(), 'Mbps'];
    case 'db': return [v.toFixed(0), 'dB'];
    case 'x': return [v.toFixed(v < 10 ? 1 : 0), '×'];
    default: return [Math.round(v).toLocaleString('en-US'), ''];
  }
}
// Value, unit, colour and detail line of one indicator item (kpis strip and health header).
function xVal(it) {
  const v = one(it.ref);
  const lab = (r, l) => { const x = rows(r).find((q) => q[l] !== undefined && q[l] !== ''); return x ? String(x[l]) : null; };
  const detail = (d) => String(d || '').replace(/\{(\w+)(?::(\w+))?\}/g, (_, r, f) => {
    if (f && f.startsWith('l_')) return lab(r, f.slice(2)) || '–';
    const [a, b] = xFmt(f || 'n', one(r)); return b ? `${a} ${b}` : a; });
  const xc = (c) => C[c] || (c && c[0] === '#' ? c : null);   // token name or a series hex
  let col = xc(it.c || 'blue') || C.blue, val, unit, st = 'ok';
  if (it.f === 'label') {
    const t = lab(it.ref, it.label);
    [val, unit] = [t === null ? '–' : (it.map && it.map[t]) || t, ''];
    if (t === null) { col = C.mut; st = 'mut'; }
  } else if (it.f === 'state') {
    const good = v !== null && (it.good === undefined ? v === 0 : v === it.good);
    [val, unit] = [v === null ? '–' : good ? (it.ok || 'OK') : (it.bad || 'Check'), ''];
    st = v === null ? 'mut' : good ? 'ok' : 'bad';
    col = C[st];
  } else {
    [val, unit] = xFmt(it.f, v);
    if (v !== null && (it.warn !== undefined || it.crit !== undefined)) {
      const over = (t) => t !== undefined && (it.low ? v <= t : v >= t);
      st = over(it.crit) ? 'bad' : over(it.warn) ? 'warn' : 'ok';
      col = C[st];
    }
    if (v === null) { col = C.mut; st = 'mut'; }
    if (v !== null && it.cap !== undefined && v >= it.cap) [val, unit] = [it.capTxt || '–', ''];
  }
  return { val, unit, col, st, det: detail(it.d), note: detail(it.n) };
}
function xKpis() {
  const items = CFG.items || [];
  const tile = (it) => {
    const o = xVal(it);
    return `<div class="xtile" style="--c:${o.col}"><div class="k">${esc(it.k)}</div><div class="v"${String(o.val).length > 12 ? ' style="font-size:18px"' : ''}>${esc(o.val)}${o.unit ? `<small>${esc(o.unit)}</small>` : ''}</div><div class="d">${esc(o.det)}</div></div>`;
  };
  outx(`<div class="xtiles" style="grid-template-columns:repeat(${items.length},minmax(0,1fr))">${items.map(tile).join('')}</div>`);
}
// Health header (UniFi / Aruba style): one status verdict on the left, the few numbers that matter in the middle,
// and every secondary check as a compact dot list on the right. The verdict is the worst state of any item that
// has a threshold or a state; only a non-green verdict pulses, so the eye goes straight to a problem.
const XH = `
.xhl{display:grid;grid-template-columns:minmax(230px,.95fr) minmax(0,3fr) minmax(300px,1.55fr);gap:0;height:100%;align-items:stretch}
.xhl>div{min-width:0;display:flex;align-items:center}
.xhs{gap:16px;padding-right:22px;border-right:1px solid #2a2d32}
.xhs .ic{width:54px;height:54px;border-radius:16px;flex:none;display:flex;align-items:center;justify-content:center;color:var(--c);background:color-mix(in srgb,var(--c) 13%,transparent);border:1px solid color-mix(in srgb,var(--c) 38%,transparent)}
.xhs .k{font-size:12px;color:#8b8e94;text-transform:uppercase;letter-spacing:.7px;font-weight:600}
.xhs .v{font-size:25px;font-weight:650;color:var(--c);line-height:1.15;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xhs .d{font-size:12.5px;color:#b9bbbf;margin-top:3px;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.xhm{display:grid !important;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);padding:0 6px}
.xhm>div{padding:0 18px;border-right:1px solid #23262b;min-width:0;display:flex;flex-direction:column;justify-content:center}
.xhm>div:last-child{border-right:none}
.xhm .k{font-size:12.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:flex;align-items:center;gap:7px}
.xhm .k i{width:7px;height:7px;border-radius:50%;background:var(--c);flex:none}
.xhm .v{font-size:29px;font-weight:600;color:#f1f2f4;line-height:1.15;margin-top:4px;white-space:nowrap;letter-spacing:-.4px}
.xhm .v small{font-size:14px;color:#8b8e94;font-weight:500;margin-left:4px;letter-spacing:0}
.xhm .d{font-size:12px;color:#8b8e94;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xhm .vr{display:flex;align-items:center;gap:12px;min-width:0}.xhm .vr .v{flex:none}
.xhm .viz{flex:none;display:block}.xhm .viz.sp{width:100%;height:44px;margin-top:8px;border-bottom:1px solid #2a2d32}
.xhc{border-left:1px solid #2a2d32;padding-left:20px}
.xhc .g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 22px;width:100%}
.xhc .r{display:grid;grid-template-columns:8px minmax(0,1fr) auto;gap:9px;align-items:center;font-size:12.5px;padding:3px 0;border-bottom:1px solid #202328}
.xhc .r i{width:7px;height:7px;border-radius:50%;background:var(--c)}
.xhc .r span{color:#9a9da3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xhc .r b{font-weight:600;color:#e4e6eb;white-space:nowrap;max-width:150px;overflow:hidden;text-overflow:ellipsis}
.xhc .r b small{color:#8b8e94;font-weight:400;margin-left:3px}
@media (max-width:1650px){.xhl{grid-template-columns:minmax(200px,.9fr) minmax(0,3fr) minmax(270px,1.5fr)}.xhm>div{padding:0 12px}.xhm .v{font-size:25px}}
`;
const XHICON = {
  shield: '<path d="M12 3l7 3v5c0 4.6-3 8.3-7 10-4-1.7-7-5.4-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  disk: '<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 12h.01M11 12h6"/>',
  wifi: '<path d="M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0"/><circle cx="12" cy="19.5" r="1"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
};
function xHealth() {
  const all = (CFG.main || []).concat(CFG.checks || []).map((it) => [it, xVal(it)]);
  const rank = { bad: 3, warn: 2, ok: 0, mut: 0 };
  const worst = all.reduce((w, [it, o]) => ((it.f === 'state' || it.warn !== undefined || it.crit !== undefined) && rank[o.st] > rank[w] ? o.st : w), 'ok');
  const issues = all.filter(([it, o]) => o.st === worst && worst !== 'ok' && (it.f === 'state' || it.warn !== undefined || it.crit !== undefined))
    .map(([it, o]) => `${it.k}: ${o.val}${o.unit ? ' ' + o.unit : ''}`);
  const col = C[worst];
  const verdict = worst === 'ok' ? CFG.ok : worst === 'warn' ? (CFG.warn || 'Needs attention') : (CFG.bad || 'Problem');
  const sub = worst === 'ok' ? xDetail(CFG.okd || '') : issues.join(' · ');
  const icon = `<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${XHICON[CFG.icon] || XHICON.shield}</svg>`;
  // A number gets a picture only when the picture says more: a ring for a share of a whole (ring: true), a trend
  // line for something that moves over time (spr = range query). States and counts stay plain text.
  const ring = (it, o) => { const v = one(it.ref); if (v === null) return '';
    const f = Math.max(0, Math.min(1, it.f === 'pct100' ? v / 100 : v)), R = 17, L = 2 * Math.PI * R;
    return `<svg class="viz" width="54" height="54" viewBox="0 0 46 46"><circle cx="23" cy="23" r="${R}" fill="none" stroke="#262a30" stroke-width="6"/>` +
      `<circle cx="23" cy="23" r="${R}" fill="none" stroke="${o.st === 'ok' && it.c ? (C[it.c] || (it.c[0] === '#' ? it.c : o.col)) : o.col}" stroke-width="6" stroke-linecap="round" stroke-dasharray="${(f * L).toFixed(2)} ${L.toFixed(2)}" transform="rotate(-90 23 23)"/></svg>`; };
  const spark = (it, o) => {
    const fr = xFrames(it.spr);
    if (!fr.length) return '';
    const m = new Map();
    fr.forEach((f) => f.pts.forEach(([t, v]) => { if (v !== null) m.set(t, (m.get(t) || 0) + v); }));
    const pts = [...m.entries()].sort((a, b) => a[0] - b[0]);
    if (pts.length < 2) return '';
    const W = 240, H = 44, t0 = pts[0][0], t1 = pts[pts.length - 1][0];
    let lo = Math.min(...pts.map((p) => p[1])), hi = Math.max(...pts.map((p) => p[1]));
    if (hi - lo < 1e-9) { hi += 1; lo -= 1; }
    const X = (t) => ((t - t0) / Math.max(1, t1 - t0)) * W, Y = (v) => H - 3 - ((v - lo) / (hi - lo)) * (H - 6);
    let d = '', prev = null;
    const step = Math.min(...pts.slice(1).map((p, i) => p[0] - pts[i][0]));
    pts.forEach(([t, v]) => { d += `${prev !== null && t - prev <= step * 3 ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(v).toFixed(1)}`; prev = t; });
    const col = o.st === 'ok' || o.st === 'mut' ? (C[it.c] || (it.c && it.c[0] === '#' ? it.c : C.blue)) : o.col, id = 'g' + it.spr;
    return `<svg class="viz sp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">` +
      `<stop offset="0" stop-color="${col}" stop-opacity=".35"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs>` +
      `<path d="${d} L${W} ${H} L0 ${H} Z" fill="url(#${id})" stroke="none" opacity=".9"/><path d="${d}" fill="none" stroke="${col}" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
  };
  const main = (CFG.main || []).map((it) => { const o = xVal(it);
    // ring: beside the number; trend: full column width under the detail line, readable at a glance
    const viz = it.ring ? ring(it, o) : '', trend = it.spr ? spark(it, o) : '';
    return `<div style="--c:${o.col}"><div class="k"><i></i>${esc(it.k)}</div><div class="vr"><div class="v">${esc(o.val)}${o.unit ? `<small>${esc(o.unit)}</small>` : ''}</div>${viz}</div><div class="d">${esc(o.det)}</div>${trend}</div>`; }).join('');
  const checks = (CFG.checks || []).map((it) => { const o = xVal(it);
    const judged = it.f === 'state' || it.warn !== undefined || it.crit !== undefined;
    return `<div class="r" style="--c:${judged || o.st === 'mut' ? o.col : '#5d6168'}" title="${esc(o.det)}"><i></i><span>${esc(it.k)}</span><b>${esc(o.val)}${o.unit ? `<small>${esc(o.unit)}</small>` : ''}</b></div>`; }).join('');
  context.element.innerHTML = `<style>${CSS}${SCSS}${S3}${X4}${XH}${LCSS}</style><div class="${UXC}" style="height:100%"><div class="xhl">` +
    `<div class="xhs" style="--c:${col}"><div class="ic ${worst === 'ok' ? '' : 'pulse'}">${icon}</div><div style="min-width:0"><div class="k">${esc(CFG.title)}</div>` +
    `<div class="v">${esc(verdict)}</div><div class="d">${esc(sub)}</div></div></div>` +
    `<div class="xhm">${main}</div><div class="xhc"><div class="g">${checks}</div></div></div></div>`;
}

// ---------------------------------------------------------------- Pi-hole: who asks the most, and how much gets blocked
function xDnsClients() {
  const by = {};
  const get = (r) => { const n = r.name || r.mac || '?'; return by[n] || (by[n] = { name: n, all: 0, blk: 0, top: null, topb: null }); };
  rows('A').forEach((r) => { const o = get(r); o.all += num(r.v) || 0; if (r.status === 'blocked') o.blk += num(r.v) || 0; });
  const bl = {};
  rows('C').forEach((r) => { const o = get(r), v = num(r.v) || 0; bl[o.name + '|' + r.domain] = v; if (!o.topb || v > o.topb[1]) o.topb = [r.domain, v]; });
  // most asked domain that was let through: its queries minus the blocked ones of the same domain
  rows('B').forEach((r) => { const o = get(r), v = (num(r.v) || 0) - (bl[o.name + '|' + r.domain] || 0); if (v > 0 && (!o.top || v > o.top[1])) o.top = [r.domain, v]; });
  const list = Object.values(by).filter((o) => o.all > 0).sort((a, b) => b.all - a.all);
  const max = list.length ? list[0].all : 1;
  const dom = (d, bad) => (d ? `<span class="dm${bad ? ' b' : ''}" title="${esc(d[0])}">${esc(d[0])}</span><small>${xFmt('k', d[1]).join('')}</small>` : '<span class="mut">–</span>');
  const row = (o) => {
    const pb = o.all ? o.blk / o.all : 0;
    return `<div class="xdq"><div class="nm">${devIcon(o.name, 24)}${xDevA(o.name, `<b>${esc(o.name)}</b>`)}</div>` +
      `<div class="bar"><i style="width:${Math.max(1.5, o.all / max * 100).toFixed(1)}%"><s style="width:${(pb * 100).toFixed(1)}%"></s></i></div>` +
      `<div class="n">${xFmt('k', o.all).join('')}</div><div class="p" style="color:${pb >= 0.3 ? C.warn : pb > 0 ? '#e4e6eb' : C.mut}">${(pb * 100).toFixed(0)} %</div>` +
      `<div class="d">${dom(o.top, false)}</div><div class="d">${dom(o.topb, true)}</div></div>`;
  };
  outx(`<style>${XDQ}</style>${xHead('Devices · 24 h', `${list.length} devices asking · bar = queries, red part = blocked`)}` +
    `<div class="xdq h"><div>Device</div><div>Queries</div><div class="n">Total</div><div class="p">Blocked</div><div>Most asked · allowed</div><div>Most blocked</div></div>` +
    `<div class="fill xdql">${list.map(row).join('')}</div>`);
  fit('.xdql');
}
const XDQ = `
.xdql{display:flex;flex-direction:column}
.xdq{display:grid;grid-template-columns:minmax(150px,1.15fr) minmax(110px,1.1fr) 62px 66px minmax(0,1.55fr) minmax(0,1.55fr);gap:16px;align-items:center;padding:5px 0;border-bottom:1px solid #22252a;font-size:13.5px}
.xdq:last-child{border-bottom:none}
.xdq.h{font-size:11.5px;color:#8b8e94;text-transform:uppercase;letter-spacing:.5px;font-weight:500;padding:0 0 6px;border-bottom:1px solid #2a2d32}
.xdq .nm{display:flex;align-items:center;gap:10px;min-width:0}.xdq .nm b{font-weight:500;color:#f1f2f4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xdq .bar{height:8px;width:auto;display:block;background:#23262b;border-radius:4px;overflow:hidden}.xdq .bar i{display:flex;justify-content:flex-end;height:100%;background:#4797ff;border-radius:4px;overflow:hidden}
.xdq .bar s{display:block;height:100%;background:#eb6263;text-decoration:none}
.xdq .n{text-align:right;color:#f1f2f4;font-weight:600}.xdq .p{text-align:right}
.xdq .d{display:flex;align-items:baseline;gap:6px;min-width:0;font-size:13px}.xdq .d .dm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#d8dade;min-width:0}
.xdq .d .dm.b{color:#e4e6eb}.xdq .d small{color:#8b8e94;font-size:11.5px;flex:none}
`;
// Several compositions side by side as 100 % bars with their legend: CFG.groups [{t, ref, key, names, order, cmap}]
function xMix() {
  const grp = (g) => {
    const by = {};
    rows(g.ref).forEach((r) => { const k = r[g.key]; if (k === undefined || k === '') return; const n = (g.names && g.names[k]) || k; by[n] = (by[n] || 0) + (num(r.v) || 0); });
    let list = Object.entries(by).map(([n, v]) => ({ n, v })).filter((o) => o.v > 0).sort((a, b) => b.v - a.v);
    if (list.length > 6) { const rest = list.slice(5); list = list.slice(0, 5).concat([{ n: `Other (${rest.length})`, v: rest.reduce((a, o) => a + o.v, 0), c: XOTHER }]); }
    const order = g.order || [];
    if (order.length) list.sort((a, b) => { const ia = order.indexOf(a.n), ib = order.indexOf(b.n); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || b.v - a.v; });
    let ci = 0;
    list.forEach((o) => { if (!o.c) o.c = (g.cmap && g.cmap[o.n]) || XP[ci++ % XP.length]; });
    const tot = list.reduce((a, o) => a + o.v, 0);
    const pc = (v) => { const x = tot ? v / tot * 100 : 0; return x < 1 ? x.toFixed(1) : x.toFixed(0); };
    return `<div class="xmx"><div class="t"><b>${esc(g.t)}</b><span>${xFmt('k', tot).join(' ')} ${esc(g.u || '')}</span></div>` +
      `<div class="br">${list.map((o) => `<i style="flex:${o.v} 1 0;background:${o.c}" title="${esc(o.n)}: ${pc(o.v)} %"></i>`).join('')}</div>` +
      `<div class="lg">${list.map((o) => `<div><i style="background:${o.c}"></i><span>${esc(o.n)}</span><b>${pc(o.v)} %</b></div>`).join('')}</div></div>`;
  };
  outx(`<style>${XMX}</style>${xHead(esc(CFG.title), esc(CFG.meta || ''))}<div class="fill xmxs">${(CFG.groups || []).map(grp).join('')}</div>`);
}
const XMX = `
.xmxs{display:flex;flex-direction:column;justify-content:space-evenly;gap:8px}
.xmx .t{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:7px}.xmx .t b{font-size:13.5px;font-weight:600;color:#e4e6eb}.xmx .t span{font-size:12px;color:#8b8e94}
.xmx .br{display:flex;gap:2px;height:12px;border-radius:6px;overflow:hidden;background:#23262b}.xmx .br i{display:block;min-width:3px}
.xmx .lg{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 16px;margin-top:8px}
.xmx .lg div{display:grid;grid-template-columns:9px minmax(0,1fr) auto;gap:7px;align-items:center;font-size:12.5px}
.xmx .lg i{width:9px;height:9px;border-radius:3px}.xmx .lg span{color:#b9bbbf;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xmx .lg b{font-weight:600;color:#f1f2f4}
`;

const XSVC = [
  ['Network', [['dnsmasq', 'DHCP + DNS (dnsmasq)'], ['pihole-FTL', 'Pi-hole FTL'], ['stubby', 'DNS-over-TLS (stubby)'], ['ntp', 'Time (NTP)'], ['wanduck', 'WAN watchdog'], ['hostapd', 'Wi-Fi auth (hostapd)']]],
  ['Access', [['dropbear', 'SSH (dropbear)'], ['httpd', 'Web admin (http)'], ['httpds', 'Web admin (https)'], ['avahi-daemon', 'mDNS (avahi)'], ['smbd', 'File sharing (Samba)']]],
  ['System', [['crond', 'Scheduler (cron)'], ['syslogd', 'System log'], ['networkmap', 'Client discovery'], ['conn_diag', 'Connection diagnostics']]],
  ['Monitoring', [['prometheus', 'Prometheus'], ['grafana', 'Grafana'], ['node_exporter', 'Node Exporter'], ['pihole-exporter-nbx3', 'Pi-hole Exporter'], ['asus_speedtest.py', 'Speed test service']]],
];
function xServices() {
  const up = xBy('A', 'service'), tgt = {};
  rows('B').forEach((r) => { tgt[r.job] = num(r.v); });
  const all = XSVC.flatMap(([, l]) => l).filter(([k]) => up[k] !== undefined);
  const down = all.filter(([k]) => !up[k]);
  const dot = (ok) => `<i style="width:8px;height:8px;border-radius:50%;flex:none;background:${ok ? C.ok : C.bad}"></i>`;
  const grp = ([g, l]) => {
    const items = l.filter(([k]) => up[k] !== undefined);
    if (!items.length) return '';
    return `<div class="xsg"><h5>${g}</h5>${items.map(([k, t]) => `<div class="xsv">${dot(up[k])}<span>${esc(t)}</span><b style="color:${up[k] ? C.mut : C.bad}">${up[k] ? 'running' : 'stopped'}</b></div>`).join('')}</div>`;
  };
  const jobs = Object.keys(tgt).sort().map((j) => `<span class="xjob">${dot(tgt[j])}${esc(j === 'pihole_nbx3' ? 'pihole' : j)}</span>`).join('');
  outx(xHead('Services', `${all.length - down.length} of ${all.length} running` + (down.length ? ` · <b style="color:${C.bad}">${down.length} stopped</b>` : '')) +
    `<div class="fill xsvc"${CFG.cols ? ` style="columns:${CFG.cols};column-gap:20px"` : ''}>${XSVC.map(grp).join('')}</div><div class="xjobs"><span class="mut">Scrape targets</span>${jobs}</div>`);
}

// ---------------------------------------------------------------- recent events: one timeline from several sources
function xRecent() {
  const now = Date.now() / 1000, ev = [];
  const add = (ts, kind, title, sub, col) => { if (ts && ts > now - 7 * 86400) ev.push({ ts, kind, title, sub, col }); };
  const bt = one('BT'); if (bt) add(bt, 'Router', 'Router started', 'reboot, firmware install or power cut', C.warn);
  xOutages().forEach((o) => add(o.ts, 'Internet', `Internet down ${fmtDur(o.sec)}`, o.reason ? String(o.reason) : 'WAN outage', C.bad));
  const names = {}; rows('NM').forEach((r) => { names[r.mac] = r.name; });
  const first = xBy('J');
  const nd = {};
  rows('NW').forEach((r) => { const k = r.name || r.mac, t = first[r.mac] || 0, o = nd[k] || (nd[k] = { ts: 0, n: 0, r }); o.n += 1; if (t > o.ts) { o.ts = t; o.r = r; } });
  Object.entries(nd).forEach(([k, o]) => add(o.ts, 'Devices', `New device: ${k}${o.n > 1 ? ` (${o.n} addresses)` : ''}`, o.n > 1 ? 'private MAC rotation' : ([o.r.ip, o.r.vendor].filter(Boolean).join(' · ') || 'first time on the network'), C.blue));
  const fe = one('FE'); if (fe) add(fe, 'Storage', 'Filesystem error on the SSD', 'ext4 reported an error', C.bad);
  const ac = one('AC'); if (ac) add(ac, 'Network', 'An IP address moved to another device', 'ARP: replaced device, conflict or private MAC', C.warn);
  const gv = one('GV'); if (gv) add(gv, 'DNS', 'Pi-hole block lists updated', 'gravity', C.mut);
  const sp = one('SP'); if (sp) add(sp, 'Internet', 'Speed test', 'measured download and upload', C.mut);
  const bk = one('BK'); if (bk) add(bk, 'Maintenance', 'Nightly backup completed', 'router, Pi-hole and monitoring', C.mut);
  ev.sort((a, b) => b.ts - a.ts);
  // Counts of the last 24 h that have no exact time
  const extra = [];
  const disc = rows('WD').reduce((a, r) => a + (num(r.v) || 0), 0); if (disc >= 1) extra.push(`${Math.round(disc)} Wi-Fi disconnections`);
  const lk = rows('LK').filter((r) => num(r.v) >= 1); if (lk.length) extra.push(lk.map((r) => `${r.device} link changed ${Math.round(num(r.v))}×`).join(' · '));
  const lg = rows('LG').reduce((a, r) => a + (num(r.v) || 0), 0); if (lg >= 1) extra.push(`${Math.round(lg)} failed router logins`);
  const sf = rows('SF').length; if (sf) extra.push(`${sf} collector source${sf > 1 ? 's' : ''} failing now`);
  const when = (ts) => { const d = now - ts; return d < 3600 ? `${Math.max(1, Math.round(d / 60))} min ago` : d < 86400 ? `${Math.round(d / 3600)} h ago` : `${Math.round(d / 86400)} d ago`; };
  outx(xHead('Recent events', '7 days · newest first') +
    `<div class="fill xrec">${ev.map((e) => `<div class="xre"><i style="background:${e.col}"></i><div class="t"><b>${esc(e.title)}</b><small>${esc(e.kind)} · ${esc(e.sub)}</small></div><span>${when(e.ts)}</span></div>`).join('') || '<div class="ux-empty">Nothing in the last 7 days</div>'}</div>` +
    (extra.length ? `<div class="xrx"><span class="mut">Last 24 h:</span> ${esc(extra.join(' · '))}</div>` : ''));
  fit('.xrec');
}

// ---------------------------------------------------------------- DHCP: pool, leases, expiry
function xDhcp() {
  const size = one('PA'), used = one('PU'), lt = one('LT'), res = one('RS'), names = {};
  rows('NM').forEach((r) => { names[r.mac] = r.name; });
  const L = rows('LR').map((r) => ({ ...r, left: num(r.v) || 0 })).sort((a, b) => a.left - b.left);
  const by = { main: 0, guest: 0 }; L.forEach((r) => { by[r.network] = (by[r.network] || 0) + 1; });
  const pc = size ? (used || 0) / size : 0;
  outx(xHead('DHCP', `${L.length} active leases`) +
    `<div class="fill" style="display:flex;flex-direction:column;gap:12px">` +
    `<div class="xkv"><span>Main pool</span><b>${used === null ? '–' : Math.round(used)} of ${size === null ? '–' : Math.round(size)} used</b></div>` +
    `<div class="xbar" style="height:8px"><i style="width:${(pc * 100).toFixed(1)}%;background:${pc > 0.9 ? C.bad : pc > 0.75 ? C.warn : C.blue}"></i></div>` +
    `<div class="xkv"><span>Lease time</span><b>${lt === null ? '–' : fmtDur(lt)}</b></div>` +
    `<div class="xkv"><span>Reservations (static)</span><b>${res === null ? '–' : Math.round(res)}</b></div>` +
    `<div class="xkv"><span>Leases · main / guest</span><b>${by.main || 0} / ${by.guest || 0}</b></div>` +
    `<div class="mut" style="font-size:12px;margin-top:4px">EXPIRING FIRST</div><div class="xdl">` +
    L.slice(0, 6).map((r) => `<div class="xkv"><span>${esc(names[r.mac] || r.mac)} <small class="mut">${esc(r.ip)}</small></span><b>${fmtDur(r.left)}</b></div>`).join('') + `</div></div>`);
  fit('.xdl');
}

// ---------------------------------------------------------------- ARP: neighbour table
function xArp() {
  const by = {}; let total = 0, inc = 0;
  rows('A').forEach((r) => { const n = num(r.v) || 0; (by[r.device] || (by[r.device] = {}))[r.state] = n; total += n; if (r.state === 'incomplete') inc += n; });
  const ch = one('C'), last = one('L');
  const lbl = { br0: 'Main network (br0)', br57: 'Guest / IoT (br57)', eth0: 'WAN (eth0)' };
  outx(xHead('ARP table', `${total} entries`) +
    `<div class="fill" style="display:flex;flex-direction:column;gap:10px">` +
    `<div class="xtab" style="grid-template-columns:minmax(0,1.6fr) 1fr 1fr 1fr"><div class="h">Interface</div><div class="h">Complete</div><div class="h">Incomplete</div><div class="h">Static</div>` +
    Object.keys(by).sort().map((d) => `<div>${esc(lbl[d] || d)}</div><div>${by[d].complete || 0}</div><div style="color:${by[d].incomplete ? C.warn : 'inherit'}">${by[d].incomplete || 0}</div><div>${by[d].permanent || 0}</div>`).join('') + `</div>` +
    `<div class="xkv"><span>Incomplete entries</span><b style="color:${inc ? C.warn : C.ok}">${inc}</b></div>` +
    `<div class="xkv"><span>IP → MAC changes since boot</span><b>${ch === null ? '–' : Math.round(ch)}</b></div>` +
    `<div class="xkv"><span>Last change</span><b>${last ? new Date(last * 1000).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : 'none seen'}</b></div>` +
    `<div class="mut" style="font-size:12px">Incomplete = asked for, no answer (device gone). IPv6 is disabled on this router.</div></div>`);
}

// ---------------------------------------------------------------- filesystems
function xFs() {
  const g = (ref) => { const o = {}; rows(ref).forEach((r) => { o[r.mountpoint] = num(r.v); }); return o; };
  const sz = g('S'), av = g('A'), fi = g('F'), ff = g('FF'), ro = g('RO'), meta = {};
  rows('S').forEach((r) => { meta[r.mountpoint] = r; });
  const role = { '/tmp/mnt/asus': 'USB SSD · Entware (/opt), Prometheus, backups', '/jffs': 'Internal flash · scripts and settings', '/data': 'Internal flash · firmware data', '/tmp/mnt/defaults': 'Internal flash · defaults', '/tmp': 'RAM', '/var': 'RAM', '/tmp/mnt': 'RAM' };
  const mps = Object.keys(sz).filter((m) => role[m]).sort((a, b) => (sz[b] || 0) - (sz[a] || 0));
  const cols = 'minmax(0,2.2fr) 64px 86px 86px minmax(0,1.3fr) 70px 84px';
  outx(xHead('Filesystems', `${mps.length} mounted · "/" is the read-only firmware image (always 100 %)`) +
    `<div class="fill"><div class="xtab" style="grid-template-columns:${cols}">` +
    ['Mount', 'Type', 'Size', 'Free', 'Used', 'Inodes', 'Mode'].map((h) => `<div class="h">${h}</div>`).join('') +
    mps.map((m) => {
      const u = sz[m] ? 1 - (av[m] || 0) / sz[m] : 0, iu = fi[m] ? 1 - (ff[m] || 0) / fi[m] : null, c = u > 0.9 ? C.bad : u > 0.8 ? C.warn : C.ok;
      return `<div><b>${esc(m)}</b><small class="mut" style="display:block">${esc(role[m])}</small></div><div>${esc(meta[m].fstype)}</div><div>${fmtBytes(sz[m])}</div><div>${fmtBytes(av[m])}</div>` +
        `<div style="display:flex;align-items:center;gap:8px"><div class="xbar" style="height:7px;flex:1"><i style="width:${(u * 100).toFixed(1)}%;background:${c}"></i></div><span style="color:${c};min-width:44px;text-align:right">${(u * 100).toFixed(u < 0.1 ? 1 : 0)} %</span></div>` +
        `<div>${iu === null ? '–' : (iu * 100).toFixed(iu < 0.1 ? 1 : 0) + ' %'}</div><div>${ro[m] ? 'read-only' : 'writable'}</div>`;
    }).join('') + `</div></div>`);
}

// ---------------------------------------------------------------- Pi-hole: top domains of each device
function xDomByDev() {
  const dev = {};
  rows('A').forEach((r) => { const n = r.name || r.client_ip || r.mac; (dev[n] || (dev[n] = [])).push({ d: r.domain, v: num(r.v) || 0, b: false }); });
  rows('B').forEach((r) => { const n = r.name || r.client_ip || r.mac; (dev[n] || (dev[n] = [])).push({ d: r.domain, v: num(r.v) || 0, b: true }); });
  const tot = (l) => l.reduce((a, x) => a + x.v, 0);
  const list = Object.entries(dev).sort((a, b) => tot(b[1]) - tot(a[1])).slice(0, 6);
  outx(xHead('Domains by device · 24 h', 'top 3 asked · red = blocked') + `<div class="fill xdd">` + list.map(([n, l]) =>
    `<div class="xddr"><div class="nm">${devIcon(n, 22)}<b>${esc(n)}</b></div><div class="ds">${l.sort((a, b) => b.v - a.v).slice(0, 3).map((x) =>
      `<span style="color:${x.b ? C.bad : 'inherit'}">${esc(x.d)} <small class="mut">${xFmt('k', x.v).join('')}</small></span>`).join('')}</div></div>`).join('') + `</div>`);
  fit('.xdd');
}

// ---------------------------------------------------------------- generic cards (UniFi / Aruba style): chart with views, top list,
// donut, table, state timeline. Described by CFG; the builder (tools/build_sections.py) writes the queries.
// Categorical order checked for the dark card surface with the dataviz validator (CVD and normal-vision separation pass).
const XP = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef'];
const XOTHER = '#6f7378';
// Section pages: upload is orange everywhere (charts and text). Blue/purple fails the CVD check (protan ΔE 2.3);
// blue/orange passes (27.5). The rule is in the chart stylesheet, which Home Network does not load.
const X5 = `
body .upc,body .ux-t tr.ux-wan td.upc{color:#e76624}
body .chipb.b24{color:#d28e05}body .chipb.b5{color:#338ced}body .chipb.b6{color:#e24d8b}
.xch-h{gap:12px}.xch-h h3{white-space:nowrap}.xmeta{margin-left:auto;font-size:12.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.xvseg{display:inline-flex;background:#111317;border:1px solid #2a2d32;border-radius:8px;padding:2px;gap:2px;flex:none}
.xvseg button{background:none;border:0;color:#9a9da3;font:500 12.5px Inter,"Helvetica Neue",Arial,sans-serif;padding:4px 11px;border-radius:6px;cursor:pointer;white-space:nowrap}
.xvseg button:hover{color:#f1f2f4}.xvseg button.on{background:#262a31;color:#f1f2f4;box-shadow:0 1px 2px #0006}
.xcb{flex:1 1 auto;min-height:0;display:flex;gap:18px}
.xcm{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;min-height:0}
.xlgd{display:flex;flex-wrap:wrap;gap:2px 6px;margin:0 0 6px -8px;max-height:52px;overflow:hidden;flex:none}
.xlg1{display:flex;align-items:center;gap:7px;font-size:12.5px;color:#b9bbbf;padding:3px 8px;border-radius:6px;cursor:pointer;white-space:nowrap;user-select:none}
.xlg1:hover{background:#1d2025}.xlg1.off{opacity:.38}
.xlg1 i{width:12px;height:3px;border-radius:2px;background:var(--c);flex:none}.xlg1.sq i{height:10px;width:10px;border-radius:3px}
.xlg1 b{color:#f1f2f4;font-weight:600}.xlg1 small{color:#8b8e94;font-size:11.5px}
.xmore{font-size:12px;color:#8b8e94;padding:3px 8px}
.xplot{position:relative;flex:1 1 auto;min-height:0}
.xplot svg{display:block;overflow:visible}
.xg{stroke:#262a30;stroke-width:1}.xg.z{stroke:#3a3e45}
.xax{font-size:11px;fill:#7d8188;font-family:Inter,"Helvetica Neue",Arial,sans-serif}
.xcur{stroke:#8b8e94;stroke-width:1;stroke-dasharray:3 3}
.xref{stroke:#8b8e94;stroke-width:1.5;stroke-dasharray:6 4}.xrefl{fill:#b9bbbf;paint-order:stroke;stroke:#181b1f;stroke-width:3px;stroke-linejoin:round}
.xtt{position:absolute;pointer-events:none;background:#0f1114f5;border:1px solid #33373e;border-radius:9px;padding:8px 11px;font-size:12.5px;color:#e4e6eb;white-space:nowrap;z-index:5;box-shadow:0 8px 24px #000a;min-width:150px}
.xtt .hd{color:#8b8e94;font-size:11.5px;margin-bottom:5px}
.xtt .r{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:1px 0}.xtt .r span{display:flex;align-items:center;gap:7px}
.xtt .r i{width:9px;height:9px;border-radius:3px}.xtt .r b{font-weight:600}.xtt .tot{border-top:1px solid #2a2d32;margin-top:4px;padding-top:4px;color:#b9bbbf}
.xnod{display:flex;align-items:center;justify-content:center;height:100%;color:#8b8e94;font-size:13px}
.xhero{display:flex;gap:30px;margin:0 0 10px;flex:none;flex-wrap:wrap;overflow:hidden;max-height:62px}
.xhero>div{display:flex;flex-direction:column;min-width:0}.xhero .k{font-size:12px;color:#8b8e94;display:flex;align-items:center;gap:6px;white-space:nowrap}
.xhero .k i{width:8px;height:8px;border-radius:50%;background:var(--c)}
.xhero .v{font-size:24px;font-weight:600;color:#f1f2f4;line-height:1.2;white-space:nowrap}.xhero .v small{font-size:13px;color:#8b8e94;font-weight:500;margin-left:4px}
.xhero .d{font-size:11.5px;color:#8b8e94;white-space:nowrap}
.xside{flex:none;width:clamp(190px,28%,270px);border-left:1px solid #2a2d32;padding-left:16px;display:flex;flex-direction:column;overflow:hidden}
.xside .xsr{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:6px 0;border-bottom:1px solid #23262b;font-size:13px}
.xside .xsr:last-child{border-bottom:none}.xside .xsr span{color:#8b8e94;white-space:nowrap}.xside .xsr b{font-weight:500;color:#f1f2f4;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.xside .xsr b small{display:block;font-size:11.5px;color:#8b8e94;font-weight:400}
.xstats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px;margin-top:10px;flex:none}
.xstats>div{background:#1d2025;border:1px solid #2a2d32;border-radius:9px;padding:7px 10px;min-width:0}
.xstats .k{font-size:11.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xstats .v{font-size:16px;font-weight:600;color:#f1f2f4;white-space:nowrap}
.xstats .v small{font-size:11.5px;color:#8b8e94;font-weight:500;margin-left:3px}.xstats .d{font-size:11px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xtop{display:flex;flex-direction:column}
.xtr{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr) 78px 48px;gap:12px;align-items:center;padding:5px 0;font-size:13px}
.xtr .nm{display:flex;align-items:center;gap:9px;min-width:0}.xtr .nm b{font-weight:500;color:#e4e6eb;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xtr .nm small{color:#8b8e94;font-size:11.5px;margin-left:4px}
.xtr .v{text-align:right;color:#f1f2f4;font-weight:600;white-space:nowrap}.xtr .p{text-align:right;color:#8b8e94;font-size:12px}
.xtr .xbar{height:6px}
.xdn{display:flex;gap:22px;align-items:center;height:100%;min-height:0}
.xdn svg{flex:none}.xdn .lg{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;overflow:hidden;max-height:100%}
.xdn .lr{display:grid;grid-template-columns:12px minmax(0,1fr) auto 46px;gap:9px;align-items:center;font-size:13px;padding:4px 0;border-bottom:1px solid #23262b}
.xdn .lr:last-child{border-bottom:none}.xdn .lr i{width:10px;height:10px;border-radius:3px}.xdn .lr span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#e4e6eb}
.xdn .lr b{font-weight:600;color:#f1f2f4;text-align:right}.xdn .lr small{text-align:right;color:#8b8e94;font-size:12px}
.xcbar{display:flex;flex-direction:column;gap:3px;min-width:0}.xcbar .xbar{height:4px}
.xtl{display:flex;flex-direction:column;min-height:0}
.xscr{overflow-y:auto;scrollbar-width:thin;scrollbar-color:#3a3e45 transparent}
.xscr .xtab>.h{position:sticky;top:0;background:#181b1f;z-index:1}
.xtlr{display:grid;grid-template-columns:minmax(0,170px) minmax(0,1fr) 92px;gap:14px;align-items:center;padding:4px 0}
.xtlr .nm{display:flex;align-items:center;gap:8px;min-width:0;font-size:13px}.xtlr .nm b{font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xtlr .tr{position:relative;height:14px;border-radius:4px;background:#1d2025;overflow:hidden}
.xtlr .tr i{position:absolute;top:0;bottom:0;border-radius:2px}
.xtlr .st{font-size:12px;text-align:right;white-space:nowrap}
.xtlx{display:grid;grid-template-columns:minmax(0,170px) minmax(0,1fr) 92px;gap:14px;font-size:11px;color:#6f7378;padding-top:4px}
.xtlx div:nth-child(2){position:relative;height:14px}.xtlx span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.xtl.ev{justify-content:space-evenly}
`;
const outx5 = (html) => { context.element.innerHTML = `<style>${CSS}${SCSS}${S3}${X4}${X5}${XDEV}${LCSS}</style><div class="${UXC}">${html}</div>`; xNav(); };
const xLab = (r, l) => { const x = rows(r).find((q) => q[l] !== undefined && q[l] !== ''); return x ? String(x[l]) : null; };
// "{REF:format}" and "{REF:l_label}" tokens of a detail line, from instant queries
const xDetail = (d) => String(d || '').replace(/\{(\w+)(?::(\w+))?\}/g, (_, r, f) => {
  if (f && f.startsWith('l_')) return xLab(r, f.slice(2)) || '–';
  const [a, b] = xFmt(f || 'n', one(r)); return b ? `${a} ${b}` : a; });
const XU = { bps: ['bps', 'Kbps', 'Mbps', 'Gbps'], bytes: ['B', 'KB', 'MB', 'GB', 'TB'], Bps: ['B/s', 'KB/s', 'MB/s', 'GB/s'] };
function xSI(v, units, axis) {
  let i = 0;
  while (Math.abs(v) >= 1000 && i < units.length - 1) { v /= 1000; i++; }
  const a = Math.abs(v);
  const d = axis ? (a >= 10 || a === Math.round(a) ? 0 : 1) : (i === 0 || a >= 100 ? 0 : a >= 10 ? 1 : 2);
  return v.toFixed(d) + ' ' + units[i];
}
// Value text for axes (axis = true: short) and tooltips, by format
function xNum(f, v, axis) {
  if (v === null || v === undefined || !isFinite(v)) return '–';
  const a = Math.abs(v);
  const k = (x) => (a >= 1e6 ? +(x / 1e6).toFixed(a >= 1e7 ? 0 : 1) + 'M' : a >= 1e3 ? +(x / 1e3).toFixed(a >= 1e4 ? 0 : 1) + 'k'
    : a >= 10 || x === Math.round(x) ? String(Math.round(x)) : x.toFixed(a >= 1 ? 1 : 2));
  switch (f) {
    case 'bps': case 'bytes': case 'Bps': return xSI(v, XU[f], axis);
    case 's': return a >= 1 ? +v.toFixed(a >= 10 ? 0 : 1) + ' s' : a === 0 ? '0 ms' : fmtMs(v);
    case 'pct': { const p = v * 100; return (Math.abs(p) >= 10 || p === Math.round(p) ? Math.round(p) : p.toFixed(Math.abs(p) < 1 ? 2 : 1)) + ' %'; }
    case 'c': return (axis ? Math.round(v) : v.toFixed(1)) + ' °C';
    case 'dbm': return Math.round(v) + ' dBm';
    case 'pps': return k(v) + ' pps';
    case 'rate': return k(v) + '/s';
    case 'x': return v.toFixed(v < 10 ? 1 : 0) + '×';
    case 'ago': return xFmt('ago', v).join(' ');
    default: return k(v);
  }
}
// Time series of one refId: [{lab, pts: [[ms, value|null]]}]
function xFrames(ref) {
  const out = [];
  for (const fr of S) {
    if (fr.refId !== ref) continue;
    const fs = fr.fields || [], tf = fs.find((f) => f.type === 'time');
    if (!tf) continue;
    const t = V(tf);
    fs.filter((f) => f.type === 'number').forEach((f) => {
      const v = V(f), pts = [];
      for (let i = 0; i < t.length; i++) pts.push([t[i], num(v[i])]);
      out.push({ lab: f.labels || {}, pts });
    });
  }
  return out;
}
const xTpl = (tpl, lab) => String(tpl).replace(/\{(\w+)\}/g, (_, k) => (lab[k] === undefined ? '' : lab[k])).replace(/\s+/g, ' ').trim();
const xAvg = (s) => { let n = 0, t = 0; s.pts.forEach((p) => { if (p[1] !== null) { n++; t += p[1]; } }); return n ? t / n : 0; };
// Series of a view: names from label templates, colours by entity (cmap) or in the fixed palette order; past the
// palette the biggest stay and the rest fold into "Other" (summed in stacks, left out of line charts).
function xSeries(view) {
  let list = [];
  (view.s || []).forEach((sp) => {
    const fr = xFrames(sp.r).map((f) => {
      let n = sp.n ? xTpl(sp.n, f.lab) : Object.values(f.lab).join(' ');
      if (view.map && view.map[n]) n = view.map[n];
      return { n: n || sp.r, c: sp.c || (view.cmap && view.cmap[n]) || null, pts: f.pts, dash: sp.dash };
    });
    fr.sort((a, b) => a.n.localeCompare(b.n, undefined, { numeric: true }));
    // counts per interval: series that stay at zero (or empty) are left out, so the real ones keep a colour
    list.push(...(/bars/.test(view.k || '') ? fr.filter((x) => x.pts.some((q) => q[1])) : fr));
  });
  // a series that never leaves zero says nothing (and crowds the legend): out, unless nothing else is left.
  // In a stack, layers too thin to see (peak under 1 % of the biggest layer's) fold into one grey "Other".
  const mx = (x) => x.pts.reduce((a, q) => Math.max(a, Math.abs(q[1] || 0)), 0);
  const live = list.filter((x) => mx(x) > 0);
  if (live.length && live.length < list.length && !view.keep) list = live;
  if (/^stack$/.test(view.k || '') && list.length > 2) {
    const top = Math.max(...list.map(mx)), thin = list.filter((x) => mx(x) < top * 0.01);
    if (thin.length > 1) {
      const m = new Map();
      thin.forEach((x) => x.pts.forEach(([t, v]) => { if (v !== null) m.set(t, (m.get(t) || 0) + v); }));
      list = list.filter((x) => !thin.includes(x));
      list.push({ n: 'Other', c: XOTHER, pts: [...m.entries()].sort((a, b) => a[0] - b[0]) });
    }
  }
  let more = 0;
  if (list.length > XP.length) {
    const big = new Set(list.slice().sort((a, b) => xAvg(b) - xAvg(a)).slice(0, XP.length - 1));
    const rest = list.filter((s) => !big.has(s));
    more = rest.length;
    list = list.filter((s) => big.has(s));
    if (/stack/.test(view.k || '')) {
      const m = new Map();
      rest.forEach((s) => s.pts.forEach(([t, v]) => { if (v !== null) m.set(t, (m.get(t) || 0) + v); }));
      list.push({ n: `Other (${rest.length})`, c: XOTHER, pts: [...m.entries()].sort((a, b) => a[0] - b[0]) });
      more = 0;
    }
  }
  let ci = 0;
  list.forEach((s) => { if (!s.c) s.c = XP[ci++ % XP.length]; });
  list.more = more;
  return list;
}
function xMono(p) {
  const n = p.length, seg = [];
  if (n < 3) { for (let i = 1; i < n; i++) seg.push([p[i - 1], p[i - 1], p[i], p[i]]); return seg; }
  const d = [], m = new Array(n);
  for (let i = 0; i < n - 1; i++) d.push((p[i + 1][1] - p[i][1]) / ((p[i + 1][0] - p[i][0]) || 1));
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; continue; }
    const a = m[i] / d[i], b = m[i + 1] / d[i], h = a * a + b * b;
    if (h > 9) { const t = 3 / Math.sqrt(h); m[i] = t * a * d[i]; m[i + 1] = t * b * d[i]; }
  }
  for (let i = 0; i < n - 1; i++) {
    const dx = (p[i + 1][0] - p[i][0]) / 3;
    seg.push([p[i], [p[i][0] + dx, p[i][1] + m[i] * dx], [p[i + 1][0] - dx, p[i + 1][1] - m[i + 1] * dx], p[i + 1]]);
  }
  return seg;
}
const xF = (q) => q[0].toFixed(1) + ' ' + q[1].toFixed(1);
const xCurve = (seg, rev) => (rev ? seg.slice().reverse().map((s) => `C${xF(s[2])} ${xF(s[1])} ${xF(s[0])}`)
  : seg.map((s) => `C${xF(s[1])} ${xF(s[2])} ${xF(s[3])}`)).join('');
function xNice(lo, hi, n) {
  if (!(hi > lo)) hi = lo + (Math.abs(lo) || 1);
  const raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), m = raw / p;
  const st = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
  const t = [];
  for (let v = Math.floor(lo / st) * st; v <= Math.ceil(hi / st) * st + st / 2; v += st) t.push(+v.toFixed(10));
  return t;
}
// Draws one view into box (an SVG sized to the box) with a crosshair tooltip. view.k: area (default), line, bars,
// stack (stacked areas), stackbars; view.min / view.max: numbers or 'auto' (fit the data, for dBm and degrees);
// view.dots: one dot per sample (discrete events such as speed tests), no hatched gaps.
function xPlot(box, view, series, off) {
  const W = Math.floor(box.clientWidth), H = Math.floor(box.clientHeight);
  if (W < 60 || H < 50) return;
  const k = view.k || 'area', bars = /bars/.test(k), stack = /stack/.test(k), f = view.f || 'n';
  const vis = series.filter((s) => !off.has(s.n));
  const ts = [...new Set(vis.flatMap((s) => s.pts.filter((p) => p[1] !== null).map((p) => p[0])))].sort((a, b) => a - b);
  if (!ts.length) {      // bar views drop all-zero series: with an "empty" text that means "nothing happened", not missing data
    box.innerHTML = view.empty && /bars/.test(view.k || '') && (view.s || []).some((sp) => xFrames(sp.r).length)
      ? `<div class="allgood" style="justify-content:center;height:100%;padding:0"><i>✓</i>${esc(view.empty)}</div>`
      : '<div class="xnod">No data in this period</div>';
    return;
  }
  let step = Infinity;
  for (let i = 1; i < ts.length; i++) step = Math.min(step, ts[i] - ts[i - 1]);
  if (!isFinite(step) || step <= 0) step = view.st || 60000;
  const ix = new Map(ts.map((t, i) => [t, i]));
  const Y = vis.map((s) => { const a = new Array(ts.length).fill(null); s.pts.forEach(([t, v]) => { if (ix.has(t)) a[ix.get(t)] = v; }); return a; });
  const base = [], top = [];
  if (stack) {
    const acc = new Array(ts.length).fill(0);
    Y.forEach((a, j) => { base[j] = acc.slice(); a.forEach((v, i) => { if (v !== null) acc[i] += v; }); top[j] = a.map((v, i) => (v === null ? null : acc[i])); });
  } else Y.forEach((a, j) => { top[j] = a; base[j] = null; });
  const all = [];
  top.forEach((a) => a.forEach((v) => { if (v !== null) all.push(v); }));
  if (view.empty && all.every((v) => v === 0)) { box.innerHTML = `<div class="allgood" style="justify-content:center;height:100%;padding:0"><i>✓</i>${esc(view.empty)}</div>`; return; }
  let lo = Math.min(...all), hi = Math.max(...all);
  // reference lines (threshold, average) are part of the scale; spikes far above the usual level are clipped so the
  // rest stays readable (the tooltip keeps the real value, a caret marks each clipped point)
  const refs = (view.ref || []).slice();
  if (view.avg) {
    const tot = ts.map((_, i) => Y.reduce((a, y) => a + (y[i] || 0), 0));
    refs.push({ v: tot.reduce((a, b) => a + b, 0) / tot.length, n: 'Average' });
  }
  refs.forEach((r) => { hi = Math.max(hi, r.v); lo = Math.min(lo, r.v); });
  let clip = null;
  if (view.clip && all.length > 20) {
    const srt = all.slice().sort((a, b) => a - b), q = srt[Math.floor(view.clip * (srt.length - 1))];
    if (q > 0 && hi > q * 2.5) { clip = Math.max(q * 1.6, ...refs.map((r) => r.v * 1.1)); hi = clip; }
  }
  if (view.min === 'auto') { const pad = (hi - lo) * 0.15 || 1; lo -= pad; } else lo = view.min !== undefined ? Math.min(view.min, lo) : Math.min(0, lo);
  if (view.max === 'auto') { const pad = (hi - lo) * 0.1 || 1; hi += pad; } else if (view.max !== undefined) hi = view.max; else hi = Math.max(view.smax || 0, hi);
  const ticks = xNice(lo, hi, H > 190 ? 4 : 3);
  lo = ticks[0]; hi = ticks[ticks.length - 1];
  const labs = ticks.map((v) => xNum(f, v, true));
  const pl = Math.max(...labs.map((l) => l.length)) * 6.3 + 12, pr = 6, pt = 8, pb = 20;
  // x axis = the panel's time range (Grafana passes it with the data), so gaps at the edges stay visible
  const tr = context.panelData && context.panelData.timeRange, rf = tr && tr.from ? +tr.from.valueOf() : NaN, rt = tr && tr.to ? +tr.to.valueOf() : NaN;
  const t0 = Math.min(isFinite(rf) ? rf : Infinity, bars ? ts[0] - step : ts[0]);
  let t1 = Math.max(isFinite(rt) ? rt : -Infinity, ts[ts.length - 1]);
  if (t1 <= t0) t1 = t0 + step;
  const X = (t) => pl + ((t - t0) / (t1 - t0)) * (W - pl - pr);
  const Yp = (v) => pt + (1 - (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (H - pt - pb);
  const y0 = Yp(Math.max(lo, Math.min(0, hi)));
  let g = ticks.map((v, i) => `<line x1="${pl}" x2="${W - pr}" y1="${Yp(v).toFixed(1)}" y2="${Yp(v).toFixed(1)}" class="xg${v === 0 ? ' z' : ''}"/>` +
    `<text x="${pl - 8}" y="${(Yp(v) + 4).toFixed(1)}" text-anchor="end" class="xax">${esc(labs[i])}</text>`).join('');
  const D1 = 864e5, span = t1 - t0, want = Math.max(2, Math.floor((W - pl) / 105));
  const xs = [3e5, 9e5, 18e5, 36e5, 72e5, 108e5, 216e5, 432e5, D1, 2 * D1, 7 * D1, 14 * D1].find((c) => span / c <= want) || 30 * D1;
  const off0 = new Date(t0).getTimezoneOffset() * 6e4;
  const fmtT = (t) => { const d = new Date(t); return xs >= D1 || (span > D1 && d.getHours() === 0 && d.getMinutes() === 0)
    ? d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }); };
  for (let t = Math.ceil((t0 - off0) / xs) * xs + off0; t <= t1; t += xs) {
    const x = X(t);
    if (x > pl + 14 && x < W - pr - 14) g += `<text x="${x.toFixed(1)}" y="${H - 4}" text-anchor="middle" class="xax">${fmtT(t)}</text>`;
  }
  let defs = '', m = '';
  const refSvg = () => refs.map((r) => { const y = Yp(r.v).toFixed(1);
    return `<line x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}" class="xref"/>` +
      // bars grow towards the right edge more often than not (recent days): their label sits at the left
      `<text x="${bars ? pl + 4 : W - pr - 2}" y="${(+y - 5).toFixed(1)}" text-anchor="${bars ? 'start' : 'end'}" class="xax xrefl">${esc(r.n)} ${esc(xNum(f, r.v))}</text>`; }).join('');
  if (bars) {
    const n = stack ? 1 : vis.length, slot = Math.max(1, X(ts[0]) - X(ts[0] - step));
    const bw = Math.max(1, Math.min(24, (slot - (slot > 6 ? 3 : 0.5)) / n - (n > 1 ? 1 : 0)));
    const lastOf = ts.map((_, i) => { let l = -1; vis.forEach((s, j) => { if (Y[j][i]) l = j; }); return l; });
    const col = (x, y, w, h, r) => (r > 0.5
      ? `M${x.toFixed(1)} ${(y + h).toFixed(1)}V${(y + r).toFixed(1)}Q${x.toFixed(1)} ${y.toFixed(1)} ${(x + r).toFixed(1)} ${y.toFixed(1)}` +
        `H${(x + w - r).toFixed(1)}Q${(x + w).toFixed(1)} ${y.toFixed(1)} ${(x + w).toFixed(1)} ${(y + r).toFixed(1)}V${(y + h).toFixed(1)}Z`
      : `M${x.toFixed(1)} ${(y + h).toFixed(1)}V${y.toFixed(1)}H${(x + w).toFixed(1)}V${(y + h).toFixed(1)}Z`);
    vis.forEach((s, j) => top[j].forEach((v, i) => {
      if (v === null || !Y[j][i]) return;
      const cx = X(ts[i]) - slot / 2, x = cx - (n * bw + (n - 1)) / 2 + (stack ? 0 : j * (bw + 1));
      let yb = stack ? Yp(base[j][i]) : y0;
      const yt = Yp(v);
      if (stack && base[j][i] > 0 && yb - yt > 3) yb -= 2;
      const h = yb - yt;
      if (h < 0.4) return;
      const end = !stack || j === lastOf[i];
      m += `<path d="${col(x, yt, bw, h, end ? Math.min(4, bw / 2, h) : 0)}" fill="${s.c}"/>`;
    }));
    m += refSvg();
  } else {
    const gap = Math.max(step * 2.5, view.gap || 0);
    const fill = (k === 'area' && vis.length <= 3 || k === 'line' && vis.length === 1) && view.min !== 'auto';
    const stepped = view.step || (f === 'n' && hi <= 60 && all.every((v) => v === Math.round(v)));
    const P = (sg, arr) => { const o = [];
      sg.forEach((i, q) => { const x = X(ts[i]).toFixed(1), y = Yp(arr[i]).toFixed(1);
        if (q && stepped) o.push(x + ' ' + Yp(arr[sg[q - 1]]).toFixed(1)); o.push(x + ' ' + y); });
      return o; };
    // path through a segment, forwards or backwards (for a stack's lower edge): steps for counts, else a monotone curve
    const pts = (sg, arr) => sg.map((i) => [X(ts[i]), Yp(arr[i])]);
    const path = (sg, arr, rev) => {
      if (stepped) { const o = P(sg, arr); if (rev) o.reverse(); return o.join('L'); }
      const p = pts(sg, arr), seg = xMono(p);
      return xF(rev ? p[p.length - 1] : p[0]) + xCurve(seg, rev);
    };
    // stretches with no samples at all: a hatched band, so a gap never reads as zero
    defs += '<pattern id="xhatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#ffffff10" stroke-width="2"/></pattern>';
    // view.dots: discrete events (one sample per speed test): no hatched gaps, they are not missing data
    if (!view.dots) for (let i = 0; i < ts.length; i++) {
      const prev = i ? ts[i - 1] : t0;
      if (ts[i] - prev <= gap) continue;
      const xa = X(prev), xb = X(ts[i]);
      m += `<rect x="${xa.toFixed(1)}" y="${pt}" width="${(xb - xa).toFixed(1)}" height="${H - pt - pb}" fill="url(#xhatch)"/>`;
      // one line lower when the "peaks clipped" note holds the top-left corner
      if (xb - xa > 60) m += `<text x="${((xa + xb) / 2).toFixed(1)}" y="${pt + (clip ? 30 : 14)}" text-anchor="middle" class="xax">${i ? 'no data' : 'not collected yet'}</text>`;
    }
    m += refSvg();
    vis.forEach((s, j) => {
      const a = top[j], b = base[j], segs = [];
      if (view.dots) {
        // one dot per event, joined by a faint straight line so the trend between events still reads
        const q = a.map((v, i) => (v === null ? 0 : [X(ts[i]).toFixed(1), Yp(v).toFixed(1)])).filter(Boolean);
        m += `<path d="M${q.join('L').replace(/,/g, ' ')}" fill="none" stroke="${s.c}" stroke-opacity=".35"/>` + q.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="3.5" fill="${s.c}"/>`).join('');
        return;
      }
      let cur = [];
      a.forEach((v, i) => {
        if (v === null || (cur.length && ts[i] - ts[cur[cur.length - 1]] > gap)) { if (cur.length) segs.push(cur); cur = []; }
        if (v !== null) cur.push(i);
      });
      if (cur.length) segs.push(cur);
      const id = 'xg' + Math.random().toString(36).slice(2, 8);
      if (fill) defs += `<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${s.c}" stop-opacity=".24"/><stop offset="1" stop-color="${s.c}" stop-opacity="0"/></linearGradient>`;
      segs.forEach((sg) => {
        const line = 'M' + path(sg, a);
        if (stack) {
          // a stacked layer is the data itself: near-solid fill (low alpha turns warm hues brown on the dark card),
          // layers separated by a 2 px line in the card colour instead of an outline
          m += `<path d="${line}L${path(sg, b, true)}Z" fill="${s.c}" fill-opacity=".72"/>`;
          if (j < vis.length - 1) m += `<path d="${line}" fill="none" stroke="#181b1f" stroke-width="2" stroke-linejoin="round"/>`;
          return;
        } else if (fill) {
          m += `<path d="${line}L${X(ts[sg[sg.length - 1]]).toFixed(1)} ${y0.toFixed(1)}L${X(ts[sg[0]]).toFixed(1)} ${y0.toFixed(1)}Z" fill="url(#${id})"/>`;
        }
        m += sg.length > 1 ? `<path d="${line}" fill="none" stroke="${s.c}" stroke-width="${k === 'line' ? 2 : 1.7}" stroke-linejoin="round"${s.dash ? ' stroke-dasharray="5 4"' : ''}/>`
          : `<circle cx="${X(ts[sg[0]]).toFixed(1)}" cy="${Yp(a[sg[0]]).toFixed(1)}" r="3" fill="${s.c}"/>`;
      });
    });
    // the latest value of each line, ringed in the card colour (only when it is current, not the end of old data)
    if (!stack && vis.length <= 4) vis.forEach((s, j) => {
      let i = top[j].length - 1;
      while (i >= 0 && top[j][i] === null) i--;
      if (i < 0 || t1 - ts[i] > Math.max(3 * step, (t1 - t0) * 0.03)) return;
      m += `<circle cx="${X(ts[i]).toFixed(1)}" cy="${Yp(top[j][i]).toFixed(1)}" r="4" fill="${s.c}" stroke="#181b1f" stroke-width="2"/>`;
    });
  }
  if (clip !== null) {
    let lastX = -99;
    vis.forEach((s, j) => top[j].forEach((v, i) => {
      if (v === null || v <= hi) return;
      const x = bars ? X(ts[i]) - Math.max(1, X(ts[0]) - X(ts[0] - step)) / 2 : X(ts[i]);
      if (x - lastX < 7) return;
      lastX = x;
      m += `<path d="M${(x - 4).toFixed(1)} ${pt + 6}L${x.toFixed(1)} ${pt}L${(x + 4).toFixed(1)} ${pt + 6}Z" fill="${s.c}" stroke="#181b1f" stroke-width="1"/>`;
    }));
    m += `<text x="${pl + 6}" y="${pt + 12}" class="xax">peaks above ${esc(xNum(f, hi))} clipped · hover for the value</text>`;
  }
  box.innerHTML = `<svg width="${W}" height="${H}"><defs>${defs}</defs>${g}${m}<line class="xcur" y1="${pt}" y2="${H - pb}" style="display:none"/><g class="xdots"></g>` +
    `<rect x="${pl}" y="0" width="${Math.max(0, W - pl - pr)}" height="${H}" fill="transparent"/></svg><div class="xtt" style="display:none"></div>`;
  const svg = box.querySelector('svg'), tt = box.querySelector('.xtt'), cur = svg.querySelector('.xcur'), dots = svg.querySelector('.xdots');
  const hide = () => { tt.style.display = 'none'; cur.style.display = 'none'; dots.innerHTML = ''; };
  svg.addEventListener('mouseleave', hide);
  svg.addEventListener('mousemove', (e) => {
    const r = svg.getBoundingClientRect(), mx = e.clientX - r.left;
    if (mx < pl || mx > W - pr) { hide(); return; }
    const t = t0 + ((mx - pl) / (W - pl - pr)) * (t1 - t0);
    let a = 0, b = ts.length - 1;
    while (b - a > 1) { const md = (a + b) >> 1; if (ts[md] < t) a = md; else b = md; }
    const i = bars ? (ts[a] >= t ? a : b) : (Math.abs(ts[a] - t) <= Math.abs(ts[b] - t) ? a : b);
    const x = bars ? X(ts[i] - step / 2) : X(ts[i]);
    cur.setAttribute('x1', x); cur.setAttribute('x2', x); cur.style.display = '';
    dots.innerHTML = bars ? '' : vis.map((s, j) => (top[j][i] === null ? '' : `<circle cx="${x.toFixed(1)}" cy="${Yp(top[j][i]).toFixed(1)}" r="4" fill="${s.c}" stroke="#181b1f" stroke-width="2"/>`)).join('');
    const d = new Date(bars ? ts[i] - 1 : ts[i]);
    const hd = bars && step >= D1 ? d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
      : bars ? `${new Date(ts[i] - step).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })} – ${new Date(ts[i]).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
        : d.toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    let tot = 0, any = 0;
    const ln = vis.map((s, j) => { const v = Y[j][i]; if (v !== null) { tot += v; any++; } return `<div class="r"><span><i style="background:${s.c}"></i>${esc(s.n)}</span><b>${xNum(f, v)}</b></div>`; });
    if (stack) ln.reverse();
    tt.innerHTML = `<div class="hd">${esc(hd)}</div>${ln.join('')}${stack && any > 1 ? `<div class="r tot"><span>Total</span><b>${xNum(f, tot)}</b></div>` : ''}`;
    tt.style.display = 'block';
    const tw = tt.offsetWidth, th = tt.offsetHeight;
    tt.style.left = (x + 14 + tw > W ? Math.max(0, x - 14 - tw) : x + 14) + 'px';
    tt.style.top = Math.max(0, Math.min(H - th, e.clientY - r.top - th / 2)) + 'px';
  });
}
const xHeroItem = (h) => { const [a, b] = xFmt(h.f || 'n', one(h.ref));
  return `<div style="--c:${h.c ? C[h.c] || h.c : 'transparent'}"><div class="k">${h.c ? '<i></i>' : ''}${esc(h.k)}</div><div class="v">${esc(a)}${b ? `<small>${esc(b)}</small>` : ''}</div>${h.d ? `<div class="d">${esc(xDetail(h.d))}</div>` : ''}</div>`; };
function xSideItem(s) {
  if (s.h) return `<div class="sec" style="margin-top:8px">${esc(s.h)}</div>`;
  let v;
  if (s.f === 'label') { v = xLab(s.ref, s.label) || '–'; if (s.map && s.map[v]) v = s.map[v]; }
  else if (s.f === 'state') { const x = one(s.ref); v = x === null ? '–' : x === (s.good === undefined ? 1 : s.good) ? s.ok || 'OK' : s.bad || 'Check'; }
  else { const [a, b] = xFmt(s.f || 'n', one(s.ref)); v = b ? `${a} ${b}` : a; }
  return `<div class="xsr"><span>${esc(s.k)}</span><b>${esc(v)}${s.d ? `<small>${esc(xDetail(s.d))}</small>` : ''}</b></div>`;
}
const xStatItem = (h) => { const [a, b] = xFmt(h.f || 'n', one(h.ref));
  return `<div><div class="k">${esc(h.k)}</div><div class="v">${esc(a)}${b ? `<small>${esc(b)}</small>` : ''}</div>${h.d ? `<div class="d">${esc(xDetail(h.d))}</div>` : ''}</div>`; };
function xChart() {
  const views = CFG.views || [], el = context.element, key = 'xv:' + (CFG.uid || '') + ':' + CFG.title;
  let cur = 0;
  try { cur = Math.max(0, Math.min(views.length - 1, parseInt(localStorage.getItem(key) || '0', 10) || 0)); } catch (e) { cur = 0; }
  outx5(`<div class="ux-h xch-h"><h3>${esc(CFG.title)}</h3>${views.length > 1 ? `<div class="xvseg">${views.map((v, i) => `<button data-i="${i}">${esc(v.n)}</button>`).join('')}</div>` : ''}` +
    `<span class="xmeta">${esc(xDetail(CFG.meta || ''))}</span></div>` +
    (CFG.hero ? `<div class="xhero">${CFG.hero.map(xHeroItem).join('')}</div>` : '') +
    `<div class="xcb"><div class="xcm"><div class="xlgd"></div><div class="xplot"></div>` +
    (CFG.stats ? `<div class="xstats">${CFG.stats.map(xStatItem).join('')}</div>` : '') + `</div>` +
    (CFG.side ? `<div class="xside">${CFG.side.map(xSideItem).join('')}</div>` : '') + `</div>`);
  const plot = el.querySelector('.xplot'), lgd = el.querySelector('.xlgd'), off = new Set();
  let ser = [];
  const replot = () => xPlot(plot, views[cur], ser, off);
  const draw = () => {
    const v = views[cur];
    if (!v) return;
    el.querySelectorAll('.xvseg button').forEach((b) => b.classList.toggle('on', +b.dataset.i === cur));
    ser = xSeries(v);
    const sum = /bars/.test(v.k || '') && v.leg !== 'last', many = ser.length > 3;
    lgd.innerHTML = ser.map((s) => {
      const vals = s.pts.map((p) => p[1]).filter((x) => x !== null);
      if (!vals.length) return `<span class="xlg1${off.has(s.n) ? ' off' : ''}${/bars/.test(v.k || '') ? ' sq' : ''}" data-n="${esc(s.n)}" style="--c:${s.c}"><i></i>${esc(s.n)} <small>no data</small></span>`;
      const tot = vals.reduce((a, b) => a + b, 0), mx = Math.max(...vals), last = vals[vals.length - 1];
      const main = sum ? tot : last;
      const sub = many ? '' : sum ? `max ${xNum(v.f, mx)}` : `avg ${xNum(v.f, tot / vals.length)} · max ${xNum(v.f, mx)}`;
      return `<span class="xlg1${off.has(s.n) ? ' off' : ''}${/bars/.test(v.k || '') ? ' sq' : ''}" data-n="${esc(s.n)}" style="--c:${s.c}" title="${sum ? 'Total in the period' : 'Latest value'}"><i></i>${esc(s.n)} <b>${xNum(v.f, main)}</b>${sub ? `<small>${sub}</small>` : ''}</span>`;
    }).join('') + (ser.more ? `<span class="xmore">+${ser.more} smaller not drawn</span>` : '');
    if (ser.length < 2 && !v.legend) lgd.style.display = ser.length && ser[0].pts.length ? '' : 'none';
    lgd.querySelectorAll('.xlg1').forEach((c) => c.addEventListener('click', () => { const n = c.dataset.n; if (off.has(n)) off.delete(n); else off.add(n); draw(); }));
    replot();
  };
  el.querySelectorAll('.xvseg button').forEach((b) => b.addEventListener('click', () => {
    cur = +b.dataset.i; off.clear();
    try { localStorage.setItem(key, String(cur)); } catch (e) { /* private mode */ }
    draw();
  }));
  draw();
  if (window.ResizeObserver) {
    if (el._xro) el._xro.disconnect();
    let w0 = plot.clientWidth, h0 = plot.clientHeight;
    el._xro = new ResizeObserver(() => { if (plot.clientWidth !== w0 || plot.clientHeight !== h0) { w0 = plot.clientWidth; h0 = plot.clientHeight; replot(); } });
    el._xro.observe(plot);
  }
}
// Top-N list with bars (instant query): CFG {title, meta, ref, key, f, names, icon: 'dev', c, cmap, sub (label)}
function xTop() {
  const key = CFG.key || 'name', by = {}, sub = {};
  rows(CFG.ref || 'A').forEach((r) => {
    const k = r[key];
    if (k === undefined || k === '') return;
    by[k] = (by[k] || 0) + (num(r.v) || 0);
    if (CFG.sub && r[CFG.sub]) sub[k] = r[CFG.sub];
  });
  const list = Object.entries(by).map(([k, v]) => ({ k, n: (CFG.names && CFG.names[k]) || k, v })).filter((o) => o.v > 0).sort((a, b) => b.v - a.v);
  const tot = list.reduce((a, o) => a + o.v, 0), mx = list.length ? list[0].v : 1;
  const meta = String(CFG.meta || '').replace('{total}', xNum(CFG.f, tot)).replace('{count}', String(list.length));
  outx5(xHead(esc(CFG.title), esc(xDetail(meta))) + `<div class="fill xtop">` + (list.length ? list.map((o, i) =>
    `<div class="xtr"><div class="nm">${CFG.icon === 'dev' ? devIcon(o.n, 20) + xDevA(o.n, `<b>${esc(o.n)}</b>`) : `<b>${esc(o.n)}</b>`}${sub[o.k] ? `<small>${esc(sub[o.k])}</small>` : ''}</div>` +
    `<div class="xbar"><i style="width:${Math.max(1, (o.v / mx) * 100).toFixed(1)}%;background:${(CFG.cmap && CFG.cmap[o.n]) || CFG.c || XP[0]}"></i></div>` +
    `<div class="v">${xNum(CFG.f, o.v)}</div><div class="p">${tot ? ((o.v / tot) * 100).toFixed(o.v / tot < 0.1 ? 1 : 0) + ' %' : ''}</div></div>`).join('')
    : `<div class="xnod">${esc(CFG.empty || 'Nothing in this period')}</div>`) + `</div>`);
  fit('.xtop');
}
// Donut with a legend (instant query): CFG {title, meta, ref, key, f, names, order, cmap, center}
function xDonut() {
  const key = CFG.key, by = {};
  rows(CFG.ref || 'A').forEach((r) => { const k = r[key]; if (k === undefined || k === '') return; by[k] = (by[k] || 0) + (num(r.v) || 0); });
  let list = Object.entries(by).map(([k, v]) => ({ n: (CFG.names && CFG.names[k]) || k, v })).filter((o) => o.v > 0).sort((a, b) => b.v - a.v);
  if (list.length > 6) { const rest = list.slice(5); list = list.slice(0, 5).concat([{ n: `Other (${rest.length})`, v: rest.reduce((a, o) => a + o.v, 0), c: XOTHER }]); }
  const order = CFG.order || [];
  list.forEach((o) => { if (!o.c) o.c = (CFG.cmap && CFG.cmap[o.n]) || null; });
  let ci = 0;
  list.slice().sort((a, b) => { const ia = order.indexOf(a.n), ib = order.indexOf(b.n); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); })
    .forEach((o) => { if (!o.c) o.c = XP[ci++ % XP.length]; });
  const tot = list.reduce((a, o) => a + o.v, 0);
  const sz = Math.max(110, Math.min(170, (context.element.clientHeight || 300) - 70)), R = 50, L = 2 * Math.PI * R;
  let acc = 0;
  const arcs = list.map((o) => {
    const len = (o.v / tot) * L, gap = list.length > 1 ? Math.min(2.2, len / 2) : 0;
    const s = `<circle cx="60" cy="60" r="${R}" fill="none" stroke="${o.c}" stroke-width="15" stroke-dasharray="${Math.max(0, len - gap).toFixed(2)} ${(L - len + gap).toFixed(2)}" stroke-dashoffset="${(-acc).toFixed(2)}" transform="rotate(-90 60 60)"><title>${esc(o.n)}: ${xNum(CFG.f, o.v)}</title></circle>`;
    acc += len;
    return s;
  }).join('');
  const [cv, cu] = xFmt(CFG.f === 'bytes' ? 'bytes' : 'k', tot);
  outx5(xHead(esc(CFG.title), esc(xDetail(CFG.meta || ''))) + `<div class="fill">` + (tot ? `<div class="xdn"><svg width="${sz}" height="${sz}" viewBox="0 0 120 120">` +
    `<circle cx="60" cy="60" r="${R}" fill="none" stroke="#1d2025" stroke-width="15"/>${arcs}` +
    `<text x="60" y="60" text-anchor="middle" style="font:600 19px Inter,Arial,sans-serif;fill:#f1f2f4">${esc(cv)}${cu ? `<tspan style="font-size:11px;fill:#8b8e94"> ${esc(cu)}</tspan>` : ''}</text>` +
    `<text x="60" y="76" text-anchor="middle" style="font:500 10px Inter,Arial,sans-serif;fill:#8b8e94">${esc(CFG.center || 'total')}</text></svg>` +
    `<div class="lg">${list.map((o) => `<div class="lr"><i style="background:${o.c}"></i><span>${esc(o.n)}</span><b>${xNum(CFG.f, o.v)}</b><small>${((o.v / tot) * 100).toFixed(o.v / tot < 0.1 ? 1 : 0)} %</small></div>`).join('')}</div></div>`
    : `<div class="xnod">Nothing in this period</div>`) + `</div>`);
}
// Table joined on one label (instant queries): CFG {title, meta, key, names: ref with key+name labels, icon, sub: [ref,label],
// cols: [{h, r, f, bar, c, lab, warn, crit, low, w}], sort, n}
function xTable() {
  const key = CFG.key || 'name', cols = CFG.cols || [], keys = new Map(), sub = {};
  const nm = CFG.names ? CFG.names : null;
  cols.forEach((c) => rows(c.r).forEach((r) => { const k = r[key]; if (k !== undefined && k !== '' && !keys.has(k)) keys.set(k, k); }));
  if (nm) rows(nm[0]).forEach((r) => { if (keys.has(r[key]) && r[nm[1]]) keys.set(r[key], r[nm[1]]); });
  if (CFG.sub) rows(CFG.sub[0]).forEach((r) => { const t = r[CFG.sub[1]]; if (r[key] !== undefined && t) sub[r[key]] = CFG.submap && t in CFG.submap ? CFG.submap[t] : t; });
  const val = cols.map((c) => {
    const m = {};
    rows(c.r).forEach((r) => {
      const k = r[key];
      if (k === undefined) return;
      if (c.lab) { m[k] = r[c.lab]; return; }
      const v = num(r.v);
      if (v !== null) m[k] = (m[k] || 0) + v;
    });
    return m;
  });
  const si = CFG.sort || 0;
  let list = [...keys.entries()].map(([k, n]) => ({ k, n: (CFG.map && CFG.map[n]) || n, v: val.map((m) => (m[k] === undefined ? null : m[k])) }));
  list.sort((a, b) => (CFG.asc ? 1 : -1) * ((a.v[si] === null ? -Infinity : a.v[si]) - (b.v[si] === null ? -Infinity : b.v[si])));
  if (CFG.order) list.sort((a, b) => CFG.order.indexOf(a.k) - CFG.order.indexOf(b.k));
  const mx = cols.map((c, j) => Math.max(0, ...list.map((o) => (typeof o.v[j] === 'number' ? o.v[j] : 0))));
  const tmpl = `minmax(170px,${CFG.nw || 1.4}fr) ` + cols.map((c) => (c.bar ? 'minmax(120px,1.3fr)' : `minmax(${c.w || '104px'},1fr)`)).join(' ');
  const cell = (c, v, j) => {
    if (c.lab) return `<div class="mut">${esc((c.map && c.map[v]) || v || '–')}</div>`;
    const t = xNum(c.f, v);
    if (c.bar) return `<div><div class="xcbar"><span>${t}</span><div class="xbar"><i style="width:${mx[j] && v ? Math.max(1, (v / mx[j]) * 100).toFixed(1) : 0}%;background:${c.c || XP[0]}"></i></div></div></div>`;
    let col = '';
    if (v !== null && (c.warn !== undefined || c.crit !== undefined)) {
      const over = (th) => th !== undefined && (c.low ? v <= th : v >= th);
      col = over(c.crit) ? C.bad : over(c.warn) ? C.warn : '';
    }
    return `<div class="rt"${col ? ` style="color:${col}"` : v === null ? ' class="rt mut"' : ''}>${t}</div>`;
  };
  outx5(xHead(esc(CFG.title), esc(xDetail(String(CFG.meta || '').replace('{count}', String(list.length))))) + `<div class="fill xscr"><div class="xtab xtb" style="grid-template-columns:${tmpl}">` +
    `<div class="h">${esc(CFG.nh || 'Device')}</div>${cols.map((c) => `<div class="h${c.lab ? '' : ' rt'}">${esc(c.h)}</div>`).join('')}` +
    list.map((o) => `<div class="nm">${CFG.icon === 'dev' ? devIcon(o.n, 22) : ''}<span style="min-width:0">${CFG.icon === 'dev' ? xDevA(o.n, `<b>${esc(o.n)}</b>`) : `<b>${esc(o.n)}</b>`}${sub[o.k] ? `<small>${esc(sub[o.k])}</small>` : ''}</span></div>` +
      cols.map((c, j) => cell(c, o.v[j], j)).join('')).join('') + `</div></div>`);
}
// State timeline (range query, 1 = on): CFG {title, meta, ref, key, on, off, icon, onTxt, offTxt}
function xTimeline() {
  const by = {}, key = CFG.key || 'name';
  xFrames(CFG.ref || 'A').forEach((f) => { const k = f.lab[key]; if (k) by[k] = (by[k] || []).concat(f.pts); });
  const all = Object.values(by).flat().map((p) => p[0]);
  if (!all.length) { outx5(xHead(esc(CFG.title), '') + '<div class="fill"><div class="xnod">No data in this period</div></div>'); return; }
  const t0 = Math.min(...all), t1 = Math.max(...all), span = Math.max(1, t1 - t0);
  const onC = CFG.onC || '#0aac23', offC = CFG.offC || '#3a3e45';
  const list = Object.entries(by).map(([k, pts]) => {
    pts.sort((a, b) => a[0] - b[0]);
    let step = Infinity;
    for (let i = 1; i < pts.length; i++) step = Math.min(step, pts[i][0] - pts[i - 1][0] || Infinity);
    if (!isFinite(step)) step = 6e4;
    const segs = [];
    let on = 0, n = 0;
    pts.forEach(([t, v]) => {
      if (v === null) return;
      n++; if (v >= 1) on++;
      const st = v >= 1 ? 1 : 0, last = segs[segs.length - 1];
      if (last && last.s === st && t - last.b <= step * 2.5) last.b = t; else segs.push({ s: st, a: t, b: t });
    });
    const lastV = pts.length ? pts[pts.length - 1][1] : null;
    return { k, segs, frac: n ? on / n : 0, now: lastV !== null && lastV >= 1, step };
  }).sort((a, b) => (b.now - a.now) || (b.frac - a.frac) || a.k.localeCompare(b.k));
  const pos = (t) => ((t - t0) / span) * 100;
  const fmtT = (t) => new Date(t).toLocaleString('en-GB', span > 2 * 864e5 ? { day: 'numeric', month: 'short' } : { hour: '2-digit', minute: '2-digit' });
  const D1 = 864e5, xs = [36e5, 72e5, 108e5, 216e5, 432e5, D1, 2 * D1, 7 * D1].find((c) => span / c <= 6) || 14 * D1, o0 = new Date(t0).getTimezoneOffset() * 6e4;
  let ticks = '';
  for (let t = Math.ceil((t0 - o0) / xs) * xs + o0; t <= t1; t += xs) { const q = pos(t); if (q > 3 && q < 97) ticks += `<span style="left:${q.toFixed(2)}%">${new Date(t).toLocaleString('en-GB', xs >= D1 ? { day: 'numeric', month: 'short' } : { hour: '2-digit', minute: '2-digit' })}</span>`; }
  const nOn = list.filter((o) => o.now).length;
  if (CFG.grid) {           // many sources: one chip each (worst first), red when it failed now, amber when it failed in the period
    const g = list.slice().sort((a, b) => (a.now - b.now) || (a.frac - b.frac) || a.k.localeCompare(b.k));
    const bad = g.filter((o) => !o.now || o.frac < 1).length;
    outx5(`<style>.xchips{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:6px 10px;align-content:start}` +
      `.xchip{display:grid;grid-template-columns:8px minmax(0,1fr) auto;gap:8px;align-items:center;font-size:12.5px;padding:5px 9px;border-radius:7px;background:#1d2025;border:1px solid #262a30}` +
      `.xchip i{width:7px;height:7px;border-radius:50%;background:var(--c)}.xchip span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#d8dade}.xchip b{font-weight:500;color:var(--c);font-size:12px}</style>` +
      xHead(esc(CFG.title), bad ? `${bad} of ${g.length} with failures in the period` : `all ${g.length} ${esc(CFG.onTxt || 'OK')} in the whole period`) +
      `<div class="fill xchips xscr">${g.map((o) => { const c = !o.now ? C.bad : o.frac < 1 ? C.warn : C.ok;
        return `<div class="xchip" style="--c:${c}" title="${esc(o.k)}: ${(o.frac * 100).toFixed(1)} % of runs OK"><i></i><span>${esc((CFG.names && CFG.names[o.k]) || o.k)}</span><b>${o.frac >= 1 ? '100 %' : (o.frac * 100).toFixed(o.frac > 0.99 ? 1 : 0) + ' %'}</b></div>`; }).join('')}</div>`);
    return;
  }
  outx5(xHead(esc(CFG.title), `${nOn} of ${list.length} ${esc(CFG.onTxt || 'online')} now`) + `<div class="fill xtl ev xscr">` + list.map((o) =>
    `<div class="xtlr"><div class="nm">${CFG.icon === 'dev' ? devIcon(o.k, 20) : `<i style="width:8px;height:8px;border-radius:50%;background:${o.now ? onC : C.bad}"></i>`}<b>${esc((CFG.names && CFG.names[o.k]) || o.k)}</b></div>` +
    `<div class="tr">${o.segs.map((s) => `<i style="left:${pos(s.a - o.step / 2).toFixed(2)}%;width:${Math.max(0.3, pos(s.b + o.step / 2) - pos(s.a - o.step / 2)).toFixed(2)}%;background:${s.s ? onC : offC}" title="${esc(s.s ? CFG.onTxt || 'online' : CFG.offTxt || 'offline')}: ${esc(fmtT(s.a))} – ${esc(fmtT(s.b))}"></i>`).join('')}</div>` +
    `<div class="st" style="color:${o.now ? '#e4e6eb' : C.mut}">${o.now ? esc(CFG.onTxt || 'online') : esc(CFG.offTxt || 'offline')} · ${(o.frac * 100).toFixed(0)} %</div></div>`).join('') +
    `</div><div class="xtlx"><div></div><div>${ticks}</div><div></div></div>`);
}

// ---------------------------------------------------------------- storage: SMART explained, endurance, space, backups
// Each SMART row: what it measures in plain words, the value, and what is normal. Rows without a threshold are
// information (grey dot): e.g. unsafe shutdowns rise by 4 at every router boot on this enclosure.
function xExplain() {
  const fv = (o) => `${esc(o.val)}${o.unit ? `<small>${esc(o.unit)}</small>` : ''}`;
  const id = (CFG.id || []).map((it) => { const o = xVal(it);
    return `<div><span>${esc(it.k)}</span><b>${fv(o)}</b>${o.det ? `<em>${esc(o.det)}</em>` : ''}</div>`; }).join('');
  let bad = 0, warn = 0;
  const rws = (CFG.rows || []).map((it) => {
    const o = xVal(it), judged = it.f === 'state' || it.warn !== undefined || it.crit !== undefined;
    if (judged && o.st === 'bad') bad++; else if (judged && o.st === 'warn') warn++;
    const dot = judged ? o.col : '#5d6168';
    return `<div class="r"><i style="background:${dot}"></i><div class="l"><b>${esc(it.k)}</b><span>${esc(o.det)}</span></div>` +
      `<div class="v" style="color:${judged && o.st !== 'ok' && o.st !== 'mut' ? o.col : '#f1f2f4'}">${fv(o)}</div><div class="n">${esc(o.note)}</div></div>`;
  }).join('');
  const verdict = bad ? `<b style="color:${C.bad}">${bad} attribute${bad > 1 ? 's' : ''} failing</b>` : warn ? `<b style="color:${C.warn}">${warn} to watch</b>` : `<b style="color:${C.ok}">all attributes normal</b>`;
  outx(`<style>${XEX}</style>${xHead(esc(CFG.title), `${verdict} · ${esc(CFG.meta || '')}`)}<div class="fill xex"><div class="id">${id}</div><div class="rs">${rws}</div></div>`);
}
const XEX = `
.xex{display:grid;grid-template-columns:minmax(190px,26%) minmax(0,1fr);gap:18px;min-height:0}
.xex .id{display:flex;flex-direction:column;gap:9px;padding:14px;background:#15171b;border:1px solid #2a2d32;border-radius:12px;overflow:hidden}
.xex .id div{display:flex;flex-direction:column;gap:1px}.xex .id span{font-size:11.5px;color:#8b8e94;text-transform:uppercase;letter-spacing:.05em}
.xex .id b{font-size:14px;font-weight:600;color:#f1f2f4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xex .id b small{font-size:11.5px;color:#8b8e94;margin-left:2px;font-weight:500}
.xex .id em{font-style:normal;font-size:11.5px;color:#8b8e94}
.xex .rs{display:flex;flex-direction:column;justify-content:space-between;min-height:0;overflow:hidden}
.xex .r{display:grid;grid-template-columns:9px minmax(0,1fr) auto 128px;gap:12px;align-items:center;padding:5px 0;border-bottom:1px solid #23262b}
.xex .r:last-child{border-bottom:0}.xex .r>i{width:9px;height:9px;border-radius:50%}
.xex .l{display:flex;flex-direction:column;min-width:0}.xex .l b{font-size:13px;font-weight:600;color:#e4e6eb}
.xex .l span{font-size:11.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xex .v{font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;text-align:right}.xex .v small{font-size:11px;color:#8b8e94;margin-left:2px;font-weight:500}
.xex .n{font-size:11.5px;color:#8b8e94;text-align:right}
`;

function xEndure() {
  const w = one('EW'), d = one('ED'), u = one('EU'), r = one('ER'), tbw = CFG.tbw;
  const f = w === null ? null : w / tbw, est = u === null ? null : u / 100;
  const pc = (x) => (x === null ? '–' : x * 100 < 10 ? (x * 100).toFixed(1) : String(Math.round(x * 100)));
  const col = f === null ? C.mut : f >= 0.9 ? C.bad : f >= 0.7 ? C.warn : C.ok;
  const yrs = d ? Math.max(0, tbw - (w || 0)) / d / 365.25 : null;
  const pace = yrs === null ? '–' : yrs >= 100 ? '100+' : yrs >= 10 ? yrs.toFixed(0) : yrs.toFixed(1);
  const st = (k, v, sub) => `<div><span>${k}</span><b>${v}</b><em>${sub}</em></div>`;
  outx(`<style>${XEN}</style>${xHead(esc(CFG.title), esc(CFG.meta || ''))}<div class="fill xen">` +
    `<div class="top"><div class="big" style="color:${col}">${pc(f)}<small>%</small></div><div class="cap"><b>of the rated endurance written</b>` +
    `<span>${fmtBytes(w)} of ${fmtBytes(tbw)} ${esc(CFG.tbwNote || '')}</span></div></div>` +
    `<div class="ebar"><i style="width:${Math.min(100, (f || 0) * 100).toFixed(2)}%;background:${col}"></i>` +
    (est !== null ? `<u style="left:${Math.min(100, est * 100).toFixed(2)}%" title="drive's own wear estimate"></u>` : '') + `</div>` +
    `<div class="xenl"><span><i style="background:${col}"></i>written vs. rated</span>${est !== null ? `<span><u></u>drive's own wear estimate ${pc(est)} %</span>` : ''}</div>` +
    `<div class="say">${yrs === null ? '' : `Writing <b>${fmtBytes(d)}</b> a day, the drive reaches its rated ${fmtBytes(tbw)} in about <b>${pace} years</b>${est !== null && f !== null && est < f ? ` · its own wear counter (${pc(est)} %) is even more optimistic` : ''}.`}</div>` +
    `<div class="st">${st('Written per day', fmtBytes(d), CFG.paceFrom && Date.now() / 1000 < CFG.paceFrom ? 'last 24 h · since the tuning' : 'average, last 7 days')}${st('At this pace', `${pace} <small>years</small>`, 'until the rated endurance')}` +
    `${st('Read · lifetime', fmtBytes(r), 'reads do not wear flash')}</div></div>`);
}
const XEN = `
.xen{display:flex;flex-direction:column;justify-content:space-evenly;gap:12px}
.xen .say{font-size:13px;color:#b9bbbf;line-height:1.5}.xen .say b{color:#f1f2f4;font-weight:600}
.xen .top{display:flex;align-items:center;gap:16px}.xen .big{font-size:44px;font-weight:700;line-height:1;font-variant-numeric:tabular-nums}
.xen .big small{font-size:18px;margin-left:2px;color:#8b8e94}.xen .cap{display:flex;flex-direction:column;gap:3px}
.xen .cap b{font-size:14px;font-weight:600;color:#e4e6eb}.xen .cap span{font-size:12.5px;color:#8b8e94}
.xen .ebar{position:relative;height:14px;border-radius:7px;background:#23262b}.xen .ebar i{display:block;height:100%;border-radius:7px;min-width:4px}
.xen .ebar u{position:absolute;top:-4px;bottom:-4px;width:2px;background:#f1f2f4;border-radius:1px}
.xen .xenl{display:flex;gap:18px;font-size:12px;color:#8b8e94}.xen .xenl span{display:flex;align-items:center;gap:6px}
.xen .xenl i{width:9px;height:9px;border-radius:3px}.xen .xenl u{width:2px;height:11px;background:#f1f2f4}
.xen .st{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.xen .st div{padding:10px 12px;background:#15171b;border:1px solid #2a2d32;border-radius:10px;display:flex;flex-direction:column;gap:2px}
.xen .st span{font-size:12px;color:#8b8e94}.xen .st b{font-size:18px;font-weight:650;color:#f1f2f4;font-variant-numeric:tabular-nums}
.xen .st b small{font-size:12px;color:#8b8e94;font-weight:500}.xen .st em{font-style:normal;font-size:11.5px;color:#8b8e94}
`;

function xSpace() {
  const size = one('SZ'), used = one('SU'), rsv = one('RV');
  const parts = (CFG.parts || []).map((p, i) => ({ n: p.n, note: p.note || '', v: Math.max(0, one(p.ref) || 0), c: p.c || XP[i % XP.length] }));
  const known = parts.reduce((a, p) => a + p.v, 0);
  if (used !== null && used > known) parts.push({ n: CFG.other || 'Everything else', note: CFG.otherNote || '', v: used - known, c: XOTHER });
  const list = parts.filter((p) => p.v > 0).sort((a, b) => (a.c === XOTHER) - (b.c === XOTHER) || b.v - a.v);
  const tot = list.reduce((a, p) => a + p.v, 0) || 1, pu = size ? (used || 0) / size : 0;
  const pct = (v, t) => { const x = t ? v / t * 100 : 0; return x < 1 ? x.toFixed(1) : x.toFixed(0); };
  const flash = (CFG.flash || []).map((f) => { const a = one(f.used), b = one(f.size), x = a !== null && b ? a / b : null;
    const c = x === null ? C.mut : x >= 0.9 ? C.bad : x >= 0.8 ? C.warn : C.blue;
    return `<div class="fr"><div><b>${esc(f.n)}</b><span>${esc(f.note || '')}</span></div><div class="fb"><i style="width:${((x || 0) * 100).toFixed(1)}%;background:${c}"></i></div>` +
      `<em>${fmtBytes(a)} of ${fmtBytes(b)}</em><b style="color:${c === C.blue ? '#f1f2f4' : c}">${x === null ? '–' : pct(a, b) + ' %'}</b></div>`; }).join('');
  outx(`<style>${XSP}</style>${xHead(esc(CFG.title), esc(CFG.meta || ''))}<div class="fill xsp">` +
    `<div class="sum"><b>${fmtBytes(used)}</b><span>used of ${fmtBytes(size)} · ${pct(used || 0, size)} %${rsv ? ` · ${fmtBytes(rsv)} reserved by ext4` : ''}</span><div class="cap"><i style="width:${Math.max(0.6, pu * 100).toFixed(2)}%"></i></div></div>` +
    `<div class="br">${list.map((p) => `<i style="flex:${p.v} 1 0;background:${p.c}" title="${esc(p.n)}: ${fmtBytes(p.v)}"></i>`).join('')}</div>` +
    `<div class="xspl">${list.map((p) => `<div><i style="background:${p.c}"></i><div class="nm"><b>${esc(p.n)}</b><em>${esc(p.note)}</em></div><b>${fmtBytes(p.v)}</b><small>${pct(p.v, tot)} %</small></div>`).join('')}</div>` +
    (flash ? `<div class="fl"><h5>${esc(CFG.flashTitle || 'Router internal flash')}</h5>${flash}</div>` : '') + `</div>`);
}
const XSP = `
.xsp{display:flex;flex-direction:column;gap:10px;min-height:0}
.xsp .sum{display:grid;grid-template-columns:auto auto minmax(80px,1fr);gap:12px;align-items:baseline}
.xsp .sum>b{font-size:24px;font-weight:700;color:#f1f2f4;font-variant-numeric:tabular-nums}.xsp .sum span{font-size:12.5px;color:#8b8e94}
.xsp .cap{height:6px;border-radius:3px;background:#23262b;align-self:center}.xsp .cap i{display:block;height:100%;border-radius:3px;background:#4797ff}
.xsp .br{display:flex;gap:2px;height:14px;border-radius:7px;overflow:hidden;background:#23262b}.xsp .br i{display:block;min-width:3px}
.xsp .xspl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 22px}
.xsp .xspl>div{display:grid;grid-template-columns:9px minmax(0,1fr) auto 38px;gap:8px;align-items:center;font-size:12.5px}
.xsp .xspl i{width:9px;height:9px;border-radius:3px}.xsp .xspl .nm{display:flex;flex-direction:column;min-width:0;text-align:left}
.xsp .xspl .nm b{font-weight:600;color:#e4e6eb;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.xsp .xspl em{font-style:normal;font-size:11px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xsp .xspl>div>b{font-weight:600;color:#f1f2f4;font-variant-numeric:tabular-nums}.xsp .xspl small{color:#8b8e94;text-align:right;font-variant-numeric:tabular-nums}
.xsp .fl{margin-top:auto;display:flex;flex-direction:column;gap:6px;padding-top:8px;border-top:1px solid #23262b}
.xsp .fl h5{margin:0 0 2px;font-size:11.5px;font-weight:600;color:#8b8e94;letter-spacing:.06em;text-transform:uppercase}
.xsp .fr{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(60px,1fr) 120px 44px;gap:12px;align-items:center;font-size:12.5px}
.xsp .fr>div:first-child{display:flex;gap:8px;align-items:baseline;min-width:0}.xsp .fr>div:first-child b{color:#e4e6eb;font-weight:600;white-space:nowrap}
.xsp .fr>div:first-child span{color:#8b8e94;font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xsp .fb{height:6px;border-radius:3px;background:#23262b}.xsp .fb i{display:block;height:100%;border-radius:3px;min-width:2px}
.xsp .fr em{font-style:normal;color:#8b8e94;text-align:right;font-variant-numeric:tabular-nums}.xsp .fr>b{text-align:right;font-variant-numeric:tabular-nums}
`;

function xBackups() {
  const now = Date.now() / 1000;
  let worst = 'ok';
  const rank = { ok: 0, warn: 1, bad: 2 };
  const jobs = (CFG.jobs || []).map((j) => {
    const last = one(j.last), status = j.status ? one(j.status) : 1, age = last ? now - last : null;
    let st = age === null ? 'bad' : age >= j.crit ? 'bad' : age >= j.warn ? 'warn' : 'ok';
    if (status === 0) st = 'bad';
    if (rank[st] > rank[worst]) worst = st;
    const col = C[st], icon = st === 'ok' ? '✓' : '!';
    const why = status === 0 ? 'last run failed' : age === null ? 'never ran' : st !== 'ok' ? `overdue · expected ${esc(j.s)}` : esc(j.s);
    const meta = [j.size && one(j.size) !== null ? fmtBytes(one(j.size)) : null, j.dur && one(j.dur) !== null ? `took ${fmtDur(one(j.dur)).replace(/^0m /, '')}` : null].filter(Boolean).join(' · ');
    const kept = [j.cnt && one(j.cnt) !== null ? `${Math.round(one(j.cnt))} ${esc(j.cntTxt || 'copies')}` : null, j.kept && one(j.kept) !== null ? fmtBytes(one(j.kept)) : null].filter(Boolean).join(' · ');
    const frac = age === null ? 1 : Math.min(1, age / j.crit);
    return `<div class="j" style="--c:${col}"><div class="ic">${icon}</div><div class="nm"><b>${esc(j.n)}</b><span>${why}</span></div>` +
      `<div class="ag"><b>${age === null ? '–' : xFmt('ago', age).join(' ')}</b><div class="ab"><i style="width:${(frac * 100).toFixed(1)}%"></i></div></div>` +
      `<div class="mt"><span>${meta || '&nbsp;'}</span><span>${kept || '&nbsp;'}</span></div></div>`;
  }).join('');
  const head = worst === 'ok' ? `<b style="color:${C.ok}">all copies on time</b>` : worst === 'warn' ? `<b style="color:${C.warn}">a copy is late</b>` : `<b style="color:${C.bad}">a copy is missing or failed</b>`;
  outx(`<style>${XBK}</style>${xHead(esc(CFG.title), head)}<div class="fill xbk">${jobs}</div>` +
    (CFG.foot ? `<div class="xbkf mut">${esc(CFG.foot)}</div>` : ''));
}
const XBK = `
.xbk{display:flex;flex-direction:column;justify-content:space-evenly;gap:8px}
.xbk .j{display:grid;grid-template-columns:30px minmax(0,1.2fr) minmax(90px,.9fr) minmax(0,1fr);gap:12px;align-items:center;padding:8px 10px;background:#15171b;border:1px solid #2a2d32;border-radius:10px}
.xbk .ic{width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;color:var(--c);background:color-mix(in srgb,var(--c) 16%,transparent)}
.xbk .nm{display:flex;flex-direction:column;min-width:0}.xbk .nm b{font-size:13.5px;font-weight:600;color:#e4e6eb}
.xbk .nm span{font-size:11.5px;color:#8b8e94;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.xbk .ag b{font-size:14px;font-weight:600;color:#f1f2f4;font-variant-numeric:tabular-nums}.xbk .ab{height:4px;border-radius:2px;background:#23262b;margin-top:5px}
.xbk .ab i{display:block;height:100%;border-radius:2px;background:var(--c)}
.xbk .mt{display:flex;flex-direction:column;align-items:flex-end;font-size:12px;color:#8b8e94;text-align:right;min-width:0}
.xbk .mt span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
.xbkf{font-size:11.5px;margin-top:6px}
`;

const XCARDS = { changes: xChanges, wdiag: xWdiag, compare: xCompare, devhead: xDevHead, devpick: xDevPick, pimsg: xPiMsg, health: xHealth, mix: xMix, explain: xExplain, endure: xEndure, space: xSpace, backups: xBackups, chart: xChart, top: xTop, donut: xDonut, table: xTable, timeline: xTimeline, tabs: xTabs, kpis: xKpis, dnsclients: xDnsClients, services: xServices, recent: xRecent, dhcp: xDhcp, arp: xArp, fs: xFs, dombydev: xDomByDev, topology: xTopology, ssids: xSsids, ports: xPorts, devstats: xDevStats, devlist: xDevList, newdev: xNewDev,
  talkers: xTalkers, radios: xRadios, signal: xSignal, linkq: xLinkQ, events: xEvents, sla: xSla, quality: xQuality, outages: xOutageList };

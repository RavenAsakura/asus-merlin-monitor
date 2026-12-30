// Cards of the "Home Network · Summary" dashboard (tools/build_summary.py). Same look as the Overview cards
// (common.js: dark surface, Inter, blue/purple traffic, green/amber/red states). CFG is set per panel by the
// builder: CFG.card selects the card, CFG.id the KPI. Every value can be missing: shown as "–", never as 0.
const SCSS = `
.ux{font-variant-numeric:tabular-nums;display:flex;flex-direction:column}
.ux>*{flex:none}.ux>.fill{flex:1 1 auto;min-height:0;overflow:hidden}
.ev{display:flex;flex-direction:column;justify-content:space-evenly}
@keyframes pulse{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--c) 70%,transparent)}70%{box-shadow:0 0 0 7px transparent}100%{box-shadow:0 0 0 0 transparent}}
.pulse{animation:pulse 1.8s ease-out infinite}
.cat{font-size:11px;font-weight:600;letter-spacing:.4px;text-transform:uppercase;color:#8b8e94;border:1px solid #2f3339;border-radius:5px;padding:1px 6px;white-space:nowrap}
.cats{display:flex;gap:6px;align-items:center;font-size:12px;color:#8b8e94}
.cats b{color:#e4e6eb;font-weight:600;margin-left:3px}
.clock{font-size:12.5px;color:#b9bbbf}.clock b{color:#f1f2f4;font-weight:600;font-size:13px}
.ports{display:flex;gap:8px;margin-top:12px;padding:10px 12px;background:#15171b;border:1px solid #2a2d32;border-radius:10px;width:max-content;max-width:100%}
.port{display:flex;flex-direction:column;align-items:center;gap:4px;min-width:56px}
.port .pn{font-size:12px;font-weight:600;color:#d8d9dc;letter-spacing:.2px;white-space:nowrap}
.port .ps{font-size:12px;color:#22c55e;white-space:nowrap}
.port.off .pn{color:#6f737a}.port.off .ps{color:#5b5f66}
.prow{display:flex;align-items:center;gap:14px;margin-top:12px}.prow .ports{margin-top:0}
.pnote{font-size:12.5px;color:#8b8e94;line-height:1.5;white-space:nowrap}
.sm-head{display:flex;align-items:center;justify-content:space-between;gap:16px;margin:4px 0 14px}
.sm-title{display:flex;align-items:center;gap:14px;min-width:0}
.sm-title h2{font-size:19px;font-weight:600;margin:0;color:#f1f2f4;letter-spacing:.1px}
.sm-title p{margin:3px 0 0;color:#8b8e94;font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pill{display:inline-flex;align-items:center;gap:8px;padding:6px 14px;border-radius:999px;font-size:13px;font-weight:600;white-space:nowrap;border:1px solid}
.pill.ok{background:rgba(57,196,91,.10);border-color:rgba(57,196,91,.35);color:#39c45b}
.pill.warn{background:rgba(245,166,35,.10);border-color:rgba(245,166,35,.40);color:#f5a623}
.pill.bad{background:rgba(240,74,74,.10);border-color:rgba(240,74,74,.45);color:#f04a4a}
.pill.mut{background:rgba(139,142,148,.10);border-color:#3a3d42;color:#b9bbbf}
.pill i{width:8px;height:8px;border-radius:50%;background:currentColor}
.svcs{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:10px}
.svc{background:#1d2025;border:1px solid #2a2d32;border-radius:10px;padding:11px 13px 12px;min-width:0;position:relative;overflow:hidden}
.svc:before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;background:var(--c)}
.svc .n{font-size:11.5px;color:#8b8e94;text-transform:uppercase;letter-spacing:.6px;font-weight:500}
.svc .s{font-size:15px;font-weight:600;margin-top:5px;display:flex;align-items:center;gap:8px;color:var(--c)}
.svc .s i{width:8px;height:8px;border-radius:50%;background:var(--c);box-shadow:0 0 0 3px rgba(255,255,255,.04)}
.svc .d{font-size:12.5px;color:#b9bbbf;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi{display:flex;flex-direction:column;height:100%;padding:6px 2px 0}
.kpi .l{font-size:13px;color:#b9bbbf;display:flex;justify-content:space-between;align-items:center;gap:8px}
.kpi .v{font-size:30px;font-weight:600;letter-spacing:-.6px;margin-top:8px;line-height:1.05;color:#f1f2f4;white-space:nowrap}
.kpi .v small{font-size:15px;color:#b9bbbf;font-weight:500;margin-left:4px;letter-spacing:0}
.kpi .sub{font-size:12.5px;color:#8b8e94;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kpi .foot{margin-top:auto;padding-bottom:4px}
.tag{font-size:11.5px;font-weight:600;padding:2px 8px;border-radius:999px}
.tag.ok{background:rgba(57,196,91,.12);color:#39c45b}.tag.warn{background:rgba(245,166,35,.12);color:#f5a623}
.tag.bad{background:rgba(240,74,74,.12);color:#f04a4a}.tag.mut{background:#24272c;color:#b9bbbf}
.days{display:flex;gap:2px;height:24px;align-items:stretch}
.days b{flex:1;border-radius:2px;background:#39c45b;opacity:.85}
.days b.warn{background:#f5a623;opacity:1}.days b.bad{background:#f04a4a;opacity:1}.days b.none{background:#2a2d32}
.days-l{display:flex;justify-content:space-between;font-size:12px;color:#6f7378;margin-top:5px}
.dev{display:grid;grid-template-columns:40px minmax(0,1fr) auto;align-items:center;gap:3px 12px;padding:4px 0;border-bottom:1px solid #24272c}
.dev:last-child{border-bottom:none}
.dev .ic{display:flex;align-items:center;justify-content:center;height:28px}
.dev .nm{font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dev .by{font-size:13px;color:#e4e6eb;text-align:right;white-space:nowrap}
.dev .tr{grid-column:2 / 4;height:5px;border-radius:3px;background:#24272c;overflow:hidden;margin-top:-1px}
.dev .tr i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,#1f6fff,#4797ff)}
.att{display:grid;grid-template-columns:12px minmax(0,1fr) auto;gap:2px 12px;padding:7px 0;border-bottom:1px solid #24272c;align-items:start}
.att:last-child{border-bottom:none}
.att>i{width:9px;height:9px;border-radius:50%;margin-top:5px;background:var(--c)}
.att .t{font-size:14px;color:#f1f2f4;font-weight:500}
.att .x{font-size:12.5px;color:#8b8e94;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.att .w{font-size:12px;color:#8b8e94;white-space:nowrap;margin-top:2px}
.allgood{display:flex;align-items:center;gap:12px;color:#b9bbbf;padding:26px 4px;font-size:14px}
.allgood i{width:28px;height:28px;border-radius:50%;background:rgba(57,196,91,.14);color:#39c45b;display:flex;align-items:center;justify-content:center;font-style:normal;font-weight:700}
.mt{display:grid;grid-template-columns:150px minmax(0,1fr) 78px;align-items:center;gap:12px;padding:7px 0}
.mt span:first-child{font-size:13.5px;color:#e4e6eb}
.mt .tr{height:7px;border-radius:4px;background:#24272c;overflow:hidden}
.mt .tr i{display:block;height:100%;border-radius:4px;background:var(--c)}
.mt b{font-weight:600;font-size:13.5px;text-align:right;color:var(--c)}
.cols2{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:28px}
.sec{font-size:12px;color:#8b8e94;text-transform:uppercase;letter-spacing:.6px;margin:2px 0 6px;font-weight:500}
`;
// Remove trailing rows of a list that do not fit in its box (a cut row reads as a bug); keeps at least one.
function fit(sel) {
  const box = context.element.querySelector(sel);
  if (!box) return;
  while (box.children.length > 1 && box.scrollHeight > box.clientHeight + 1) box.lastElementChild.remove();
}
const C = { ok: '#39c45b', warn: '#f5a623', bad: '#f04a4a', mut: '#8b8e94', blue: '#4797ff', purple: '#b07cff' };
const out = (html) => { context.element.innerHTML = `<style>${CSS}${SCSS}${LCSS}</style><div class="${UXC}">${html}</div>`; };
const vals = (ref) => rows(ref).map((r) => num(r.v)).filter((v) => v !== null);
const pct = (x, d) => (x === null ? '–' : (x * 100).toFixed(d === undefined ? 1 : d) + ' %');
function ago(s) {
  if (s === null) return '–';
  if (s < 90) return 'just now';
  if (s < 5400) return Math.round(s / 60) + ' min ago';
  if (s < 172800) return Math.round(s / 3600) + ' h ago';
  return Math.round(s / 86400) + ' days ago';
}
function upFor(s) {
  if (s === null) return '–';
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m} min`;
}
function compact(n) {
  if (n === null) return '–';
  if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + 'M';
  if (n >= 1e4) return (n / 1e3).toFixed(n >= 1e5 ? 0 : 1) + 'k';
  return Math.round(n).toLocaleString('en-US');
}
// Value and unit split, so the unit can be drawn smaller.
const vu = (s) => { const m = String(s).match(/^([^ ]+) (.+)$/); return m ? `${m[1]}<small>${m[2]}</small>` : s; };

// Area sparkline from the values of one refId (time order), scaled to its own min/max.
function spark(ref, color, h) {
  let v = vals(ref);
  const H = h || 46, W = 300;
  if (v.length < 2) return `<div style="height:${H}px"></div>`;
  const step = Math.ceil(v.length / 72);          // bucket averages: a readable trend, not every 1-minute blip
  if (step > 1) { const b = []; for (let i = 0; i < v.length; i += step) { const s = v.slice(i, i + step); b.push(s.reduce((x, y) => x + y, 0) / s.length); } v = b; }
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((x, i) => [(i / (v.length - 1)) * W, H - 3 - ((x - lo) / span) * (H - 8)]);
  const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
  const id = 'sp' + Math.random().toString(36).slice(2, 8);
  return `<svg width="100%" height="${H}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="display:block">` +
    `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".35"/>` +
    `<stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>` +
    `<path d="${line} L${W} ${H} L0 ${H} Z" fill="url(#${id})"/>` +
    `<path d="${line}" fill="none" stroke="${color}" stroke-width="1.8" vector-effect="non-scaling-stroke"/>` +
    `<path d="M${pts[pts.length - 1][0].toFixed(1)} ${pts[pts.length - 1][1].toFixed(1)}h0" stroke="#181b1f" stroke-width="11" stroke-linecap="round" vector-effect="non-scaling-stroke"/>` +
    `<path d="M${pts[pts.length - 1][0].toFixed(1)} ${pts[pts.length - 1][1].toFixed(1)}h0" stroke="${color}" stroke-width="7" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>`;
}

// ---------------------------------------------------------------- status header
function health() {
  const info = rows('A')[0] || {};
  const v = (r) => one(r);
  const items = [];
  const add = (name, cls, state, detail) => items.push({ name, cls, state, detail });
  const nd = (name) => add(name, 'mut', 'No data', 'metric missing');

  if (v('C') === null || v('D') === null) nd('Internet');
  else if (v('C') === 1 && v('D') === 1) add('Internet', 'ok', 'Online', `${fmtMs(v('E'))} latency`);
  else add('Internet', 'bad', 'Offline', v('C') === 1 ? 'no reply from the Internet' : 'WAN disconnected');

  if (v('B') === null) nd('Router');
  else add('Router', v('B') < 3600 ? 'warn' : 'ok', v('B') < 3600 ? 'Restarted' : 'Running', `up ${upFor(v('B'))}`);

  if (v('F') === null || v('G') === null) nd('DNS filtering');
  else if (v('F') * v('G') === 1) add('DNS filtering', 'ok', 'Filtering', `${v('H') === null ? '–' : v('H').toFixed(1) + ' %'} blocked`);
  else add('DNS filtering', 'bad', 'Off', v('G') === 1 ? 'blocking disabled' : 'Pi-hole not answering');

  if (v('I') === null || v('J') === null) nd('Wi-Fi');
  else if (v('I') >= v('J')) add('Wi-Fi', 'ok', 'All radios up', `${v('J')} radios · ${v('W') === null ? '–' : v('W')} devices`);
  else add('Wi-Fi', 'bad', `${v('J') - v('I')} radio down`, `${v('I')} of ${v('J')} up`);

  if (v('L') === null) nd('AiProtection');
  else if (v('M2') === 0) add('AiProtection', 'mut', 'Disabled', 'switched off in the router');   // a choice, not a fault
  else if (v('L') === 1 && v('M') === 1) add('AiProtection', 'ok', 'Protected', 'IPS · malicious sites');
  else add('AiProtection', 'warn', 'Off', v('L') === 1 ? 'a protection is disabled' : 'engine stopped');

  if (v('N') === null) nd('SSD');
  else add('SSD', v('N') === 0 ? 'ok' : 'bad', v('N') === 0 ? 'Healthy' : 'Check disk', v('O') === null ? '' : `${Math.round(v('O'))} °C`);

  if (v('P') === null) nd('Backups');
  else if (v('P') === 1 && v('Q') !== null && v('Q') < 129600) add('Backups', 'ok', 'Up to date', `last ${ago(v('Q'))}`);
  else add('Backups', 'bad', v('P') === 1 ? 'Overdue' : 'Failed', `last OK ${ago(v('Q'))}`);

  if (v('R') === null) nd('Monitoring');
  else add('Monitoring', v('R') === 0 ? 'ok' : 'warn', v('R') === 0 ? 'Healthy' : `${v('R')} issue${v('R') > 1 ? 's' : ''}`,
    v('R') === 0 ? 'all data fresh' : 'see Monitoring row');

  const bad = items.filter((i) => i.cls === 'bad').length, warn = items.filter((i) => i.cls === 'warn').length;
  const pill = bad ? `<span class="pill bad"><i></i>${bad} service${bad > 1 ? 's' : ''} down</span>`
    : warn ? `<span class="pill warn"><i></i>${warn} need${warn > 1 ? '' : 's'} attention</span>`
      : `<span class="pill ok"><i></i>All systems operational</span>`;
  const sub = [info.model, info.firmware && 'Merlin ' + info.firmware.replace('_', ' '), info.lan_ip].filter(Boolean).map(esc).join(' · ');
  out(`<div class="sm-head"><div class="sm-title">${routerSvg(46)}<div><h2>Home Network</h2><p>${sub}</p></div></div>${pill}</div>` +
    `<div class="svcs">${items.map((i) => `<div class="svc" style="--c:${C[i.cls]}"><div class="n">${i.name}</div>` +
      `<div class="s"><i></i>${esc(i.state)}</div><div class="d">${esc(i.detail)}</div></div>`).join('')}</div>`);
}

// ---------------------------------------------------------------- KPI cards
function kpi() {
  const a = one('A'), b = one('B'), c = one('C');
  let label = CFG.label, value = '–', sub = '', tag = '', foot = '';
  if (CFG.id === 'avail') {
    value = a === null ? '–' : (a * 100).toFixed(a >= 0.9999 ? 2 : 3) + '<small>%</small>';
    // One bar per day (oldest left): green = no outage, amber = under 5 min down, red = 5 min or more.
    const day = 86400, now = Date.now() / 1000, today = Math.floor(now / day);
    const down = new Array(30).fill(0);
    const st = {};
    rows('S').forEach((r) => { st[r.start + '|' + r.end] = num(r.v); });
    rows('D').forEach((r) => {
      const t = st[r.start + '|' + r.end], d = num(r.v);
      if (t === null || t === undefined || d === null) return;
      const i = 29 - (today - Math.floor(t / day));
      if (i >= 0 && i < 30) down[i] += d;
    });
    const n = rows('D').filter((r) => st[r.start + '|' + r.end] > now - 30 * day).length;
    sub = `${n} outage${n === 1 ? '' : 's'} · ${fmtDur(down.reduce((x, y) => x + y, 0)).replace(/ 0s$/, '')} down`;
    tag = a === null ? '' : a >= 0.999 ? '<span class="tag ok">Excellent</span>' : a >= 0.99 ? '<span class="tag warn">Fair</span>' : '<span class="tag bad">Poor</span>';
    foot = `<div class="days">${down.map((d) => `<b class="${d >= 300 ? 'bad' : d > 0 ? 'warn' : ''}" title="${Math.round(d)} s down"></b>`).join('')}</div>` +
      `<div class="days-l"><span>30 days ago</span><span>today</span></div>`;
  } else if (CFG.id === 'latency') {
    value = a === null ? '–' : vu(fmtMs(a));
    sub = `ISP gateway ${fmtMs(b)} · loss ${pct(c, 0)}`;
    tag = a === null ? '' : a < 0.06 ? '<span class="tag ok">Good</span>' : a < 0.1 ? '<span class="tag warn">Fair</span>' : '<span class="tag bad">High</span>';
    foot = spark('S', C.blue);
  } else if (CFG.id === 'today') {
    value = a === null && b === null ? '–' : vu(fmtBytes((a || 0) + (b || 0)));
    sub = `<span class="dn">↓ ${fmtBytes(a)}</span> &nbsp; <span class="upc">↑ ${fmtBytes(b)}</span>`;
    foot = spark('S', C.blue);
  } else if (CFG.id === 'month') {
    value = a === null ? '–' : vu(fmtBytes(a));
    sub = `so far ${fmtBytes(b)} · last month ${fmtBytes(c)}`;
    if (a !== null && c) {
      const d = a / c - 1;
      tag = `<span class="tag ${d > 0.2 ? 'warn' : 'mut'}">${d >= 0 ? '+' : '−'}${Math.abs(d * 100).toFixed(0)} % vs last</span>`;
    }
    const r = one('E');
    foot = `<div class="days-l" style="margin-bottom:6px"><span>month elapsed</span><span>${pct(r, 0)}</span></div>` +
      `<div class="mt" style="padding:0;grid-template-columns:1fr;--c:${C.blue}"><div class="tr"><i style="width:${Math.min(100, (r || 0) * 100)}%"></i></div></div>`;
  } else if (CFG.id === 'devices') {
    value = a === null ? '–' : String(Math.round(a));
    sub = `${b === null ? '–' : Math.round(b)} on guest Wi-Fi · ${c === null ? '–' : Math.round(c)} new in 24 h`;
    foot = spark('S', C.purple);
  } else if (CFG.id === 'dns') {
    value = vu(compact(a) + ' queries');
    sub = `${compact(c)} blocked · ${b === null ? '–' : b.toFixed(1) + ' %'}`;
    foot = spark('S', C.blue);
  }
  out(`<div class="kpi"><div class="l"><span>${esc(label)}</span>${tag}</div><div class="v">${value}</div>` +
    `<div class="sub">${sub}</div><div class="foot">${foot}</div></div>`);
}

// ---------------------------------------------------------------- top devices
function devices() {
  const list = rows('A').filter((r) => num(r.v) > 0).sort((x, y) => y.v - x.v).slice(0, CFG.max || 7);
  const top = list.length ? list[0].v : 1;
  const body = list.length ? list.map((r) => `<div class="dev"><div class="ic">${devIcon(r.name, 28)}</div>` +
    `<div class="nm">${esc(r.name)}</div><div class="by">${fmtBytes(r.v)}</div>` +
    `<div class="tr"><i style="width:${Math.max(2, (r.v / top) * 100).toFixed(1)}%"></i></div></div>`).join('')
    : '<div class="ux-empty">No traffic recorded</div>';
  out(`<div class="ux-h"><h3>${esc(CFG.label)}</h3><span class="mut" style="font-size:12.5px">download + upload</span></div>${body}`);
}

// ---------------------------------------------------------------- needs attention
function attention() {
  const items = [];
  let cat = '';
  const add = (cls, t, x, w) => items.push({ cls, t, x, w, cat });
  const fmtT = (s) => { const d = new Date(s * 1000); return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) + ' ' + d.toTimeString().slice(0, 5); };

  cat = 'Security';
  const fail = rows('C').filter((r) => num(r.v) > 0);
  if (fail.length) {
    const n = Math.round(fail.reduce((s, r) => s + r.v, 0));
    add('bad', `${n} failed router login${n > 1 ? 's' : ''} in 24 h`, fail.map((r) => `${r.service} from ${r.source}`).join(' · '), '');
  }
  if (one('H') === 0) add('bad', 'Pi-hole blocking is disabled', 'ads, trackers and malware domains are not being filtered', '');
  cat = 'Monitoring';
  const down = rows('I');
  if (down.length) add('bad', `${down.length} monitoring source${down.length > 1 ? 's' : ''} failing`, down.map((r) => r.source).join(' · '), '');

  cat = 'Internet';
  const st = {};
  rows('S').forEach((r) => { st[r.start + '|' + r.end] = num(r.v); });
  const outs = rows('A').map((r) => ({ ...r, t: st[r.start + '|' + r.end] })).filter((r) => r.t).sort((x, y) => y.t - x.t);
  if (outs.length) {
    const tot = outs.reduce((s, r) => s + num(r.v), 0);
    add(outs.some((r) => r.reason === 'link down' && r.v >= 300) ? 'bad' : 'warn',
      `${outs.length} Internet outage${outs.length > 1 ? 's' : ''} in 7 days · ${fmtDur(tot).replace(/ 0s$/, '')} total`,
      outs.slice(0, 3).map((r) => `${fmtT(r.t)} ${r.reason} ${fmtDur(num(r.v)).replace(/^0m /, '')}`).join(' · '), ago(Date.now() / 1000 - outs[0].t));
  }
  cat = 'Devices';
  const nw = rows('B').filter((r) => /new/.test(r.reasons || ''));
  if (nw.length) {
    const by = {};
    nw.forEach((r) => { const k = r.name || r.mac; by[k] = (by[k] || 0) + 1; });
    const names = Object.entries(by).sort((x, y) => y[1] - x[1]).slice(0, 4)
      .map(([k, n]) => (n > 1 ? `${k} ×${n}` : k)).join(' · ');
    const priv = nw.filter((r) => r.private_mac === 'yes').length;
    add('warn', `${nw.length} new device${nw.length > 1 ? 's' : ''} in 24 h`, names + (priv ? ` · ${priv} with a random (private) MAC` : ''), '');
  }
  const unnamed = rows('B').filter((r) => /unnamed/.test(r.reasons || '') && !/new/.test(r.reasons || ''));
  if (unnamed.length) add('warn', `${unnamed.length} device${unnamed.length > 1 ? 's' : ''} without a name`, unnamed.slice(0, 4).map((r) => r.ip || r.mac).join(' · '), '');
  cat = 'Maintenance';
  const boots = one('D');
  if (boots !== null && Math.round(boots) > 0) add('warn', `Router restarted ${Math.round(boots)} time${Math.round(boots) > 1 ? 's' : ''} in 7 days`, 'reboots, firmware installs or power cuts', '');
  const fw = rows('E')[0];
  if (fw && num(fw.v) === 1) add('warn', 'Firmware update available', `${fw.installed} → ${fw.latest}`, '');
  const ent = one('F');
  if (ent !== null && ent > 0) add('mut', `${Math.round(ent)} Entware package update${ent > 1 ? 's' : ''}`, 'opkg upgrade on the router', '');
  const msg = one('G');
  if (msg !== null && msg > 0) add('warn', `${Math.round(msg)} Pi-hole message${msg > 1 ? 's' : ''}`, 'see Pi-hole · Tools · Pi-hole diagnosis', '');

  const order = { bad: 0, warn: 1, mut: 2 };
  items.sort((x, y) => order[x.cls] - order[y.cls]);
  const counts = {};
  items.forEach((i) => { counts[i.cat] = (counts[i.cat] || 0) + 1; });
  const head = `<div class="ux-h"><h3>Needs attention</h3>${items.length ? `<div class="cats">${Object.entries(counts).map(([k, n]) => `<span>${k}<b>${n}</b></span>`).join('<span>·</span>')}</div>` : ''}</div>`;
  const more = items.length > 5 ? `<div class="mut" style="font-size:12.5px;padding-top:6px">+ ${items.length - 5} more in the Overview</div>` : '';
  out(head + (items.length ? items.slice(0, 5).map((i) => `<div class="att" style="--c:${C[i.cls]}"><i class="${i.cls === 'bad' ? 'pulse' : ''}"></i><div><div class="t">${esc(i.t)}</div>` +
    `<div class="x">${esc(i.x)}</div></div><div class="w"><span class="cat">${esc(i.cat)}</span>${i.w ? `<div style="margin-top:5px;text-align:right">${esc(i.w)}</div>` : ''}</div></div>`).join('') + more
    : '<div class="allgood"><i>✓</i>Nothing needs attention right now.</div>'));
}

// ---------------------------------------------------------------- router health
function routerHealth() {
  const meter = (label, x, max, txt, warnAt, badAt) => {
    const cls = x === null ? 'mut' : x >= badAt ? 'bad' : x >= warnAt ? 'warn' : 'ok';
    const w = x === null ? 0 : Math.max(2, Math.min(100, (x / max) * 100));
    return `<div class="mt" style="--c:${C[cls]}"><span>${label}</span><div class="tr"><i style="width:${w}%"></i></div><b>${x === null ? '–' : txt}</b></div>`;
  };
  const a = one('A'), b = one('B'), c = one('C'), d = one('D'), e = one('E'), f = one('F'), g = one('G');
  const kv = (k, v, cls) => `<div class="ux-kv"><span>${k}</span><span class="${cls || ''}">${v}</span></div>`;
  const h = one('H'), i = one('I'), j = one('J'), l = one('L');
  const fw = rows('E2')[0] || {};
  out(`<div class="ux-h"><h3>Router health</h3><span class="mut" style="font-size:12.5px">now</span></div><div class="cols2 fill"><div class="ev">` +
    meter('CPU', a, 1, pct(a, 0), 0.7, 0.9) +
    meter('Memory', b, 1, pct(b, 0), 0.8, 0.92) +
    meter('Processor temp.', c, 100, `${Math.round(c)} °C`, 80, 90) +
    meter('Wi-Fi radios temp.', d, 100, `${Math.round(d)} °C`, 80, 90) +
    meter('SSD temp.', e, 80, `${Math.round(e)} °C`, 55, 65) +
    meter('SSD space', f, 1, pct(f, 0), 0.8, 0.9) +
    meter('Connections table', g, 1, pct(g, 1), 0.7, 0.9) +
    `</div><div><div class="sec">Maintenance</div>` +
    kv('Nightly backup', ago(h), h !== null && h < 129600 ? 'ok' : 'bad') +
    kv('Block lists updated', ago(i), i !== null && i < 8 * 86400 ? '' : 'warn') +
    kv('Firmware', esc(fw.installed ? fw.installed.replace('_', ' ') : '–') + (num(fw.v) === 1 ? ' · update' : ''), num(fw.v) === 1 ? 'warn' : '') +
    kv('Metrics history', j === null ? '–' : Math.floor(j / 86400) + ' days') +
    kv('Metrics storage', fmtBytes(l)) +
    `</div></div>`);
}


// ================================================================ v3 cards
const S3 = `
.hero{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1.45fr) minmax(0,1fr);gap:26px;align-items:center;height:100%;padding:2px 6px}
.hs{display:flex;gap:16px;align-items:flex-start;min-width:0}
.hs .big{width:54px;height:54px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:700;background:color-mix(in srgb,var(--c) 14%,transparent);color:var(--c);box-shadow:0 0 0 6px color-mix(in srgb,var(--c) 6%,transparent)}
.hs h1{font-size:21px;font-weight:600;margin:0;color:#f1f2f4;letter-spacing:-.2px;line-height:1.2}
.hs p{margin:6px 0 0;color:#8b8e94;font-size:13px;line-height:1.5}
.topo{display:flex;align-items:center;justify-content:center;gap:0;min-width:0}
.node{display:flex;flex-direction:column;align-items:center;gap:7px;flex:none;width:118px;text-align:center}
.node .c{width:66px;height:66px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#1d2025;border:1px solid #2f3339}
.node b{font-size:13.5px;font-weight:600;color:#f1f2f4;white-space:nowrap}
.node span{font-size:12px;color:#8b8e94;white-space:nowrap;margin-top:-4px}
.link{flex:1;min-width:60px;display:flex;flex-direction:column;align-items:center;gap:6px;margin-bottom:34px}
.link .ln{height:3px;width:100%;border-radius:2px;background:repeating-linear-gradient(90deg,var(--c) 0 8px,transparent 8px 14px);background-size:28px 3px;animation:flow 1.1s linear infinite;opacity:.9}
.link .lt{font-size:12.5px;white-space:nowrap}.link .lb{font-size:12px;color:#8b8e94;white-space:nowrap}
@keyframes flow{to{background-position:28px 0}}
.chips{display:grid;grid-template-columns:1fr 1fr;gap:7px 10px}
.chip{display:flex;align-items:center;gap:9px;background:#1d2025;border:1px solid #2a2d32;border-radius:8px;padding:7px 11px;min-width:0}
.chip i{width:8px;height:8px;border-radius:50%;background:var(--c);flex:none}
.chip span{font-size:12.5px;color:#b9bbbf;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip b{margin-left:auto;font-size:12.5px;font-weight:600;color:var(--c);white-space:nowrap}
.cl{display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:0 12px;align-items:center;padding:6px 0;border-bottom:1px solid #24272c}
.cl:last-child{border-bottom:none}
.cl .nm{font-size:13.5px;color:#f1f2f4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cl .meta{display:flex;align-items:center;gap:8px;font-size:12.5px;color:#8b8e94;margin-top:3px;white-space:nowrap}
.chipb{font-size:11.5px;font-weight:600;padding:1px 7px;border-radius:5px;background:#24272c;color:#c9cbcf}
.chipb.b24{color:#d28e05}.chipb.b5{color:#338ced}.chipb.b6{color:#e24d8b}.chipb.wired{color:#39c45b}.chipb.guest{color:#f5a623}
.sig{display:inline-flex;align-items:flex-end;gap:2px;height:11px}
.sig u{width:3px;border-radius:1px;background:#3a3d42;text-decoration:none}
.sig u.on{background:var(--c)}
.rate{font-size:13px;text-align:right;white-space:nowrap;color:#e4e6eb}
.rate small{display:block;font-size:12px;color:#8b8e94}
.radios{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:2px;align-items:stretch}
.radio{background:#1d2025;border:1px solid #2a2d32;border-radius:10px;padding:14px 15px;display:flex;flex-direction:column;min-height:0}
.radio>div:last-child{margin-top:auto}
.radio h4{margin:0;font-size:18px;font-weight:600;color:#f1f2f4}
.radio .ch{font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#8b8e94;margin-top:3px}
.radio .cn{font-size:34px;font-weight:600;margin:8px 0;flex:1;display:flex;align-items:center;color:#f1f2f4;line-height:1}
.radio .cn small{font-size:13px;color:#8b8e94;font-weight:500;margin-left:4px}
.radio .mm{margin-top:10px;font-size:12.5px;color:#8b8e94;display:flex;justify-content:space-between}
.radio .tr{height:6px;border-radius:3px;background:#24272c;overflow:hidden;margin-top:5px}
.radio .rx{display:flex;flex-direction:column;gap:5px;padding:9px 0 2px;border-top:1px solid #2a2d32}
.radio .rx>div{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;color:#8b8e94;white-space:nowrap}
.radio .rx b{font-weight:600;color:#e4e6eb;overflow:hidden;text-overflow:ellipsis}
.radio .tr i{display:block;height:100%;border-radius:3px;background:var(--c)}
.spd{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto;gap:16px;align-items:end;margin:4px 0 10px}
.spd .v{font-size:26px;font-weight:600;line-height:1.05;white-space:nowrap}
.spd .v small{font-size:13px;font-weight:500;margin-left:4px}
.spd .k{font-size:12px;color:#8b8e94;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px}
.grade{display:flex;align-items:center;gap:10px}
.grade b{width:40px;height:40px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:22px;background:color-mix(in srgb,var(--c) 15%,transparent);color:var(--c)}
.grade span{font-size:12px;color:#b9bbbf;white-space:nowrap}
.app{display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:3px 12px;align-items:center;padding:5px 0}
.av{width:30px;height:30px;border-radius:8px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#fff}
.app .nm{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.app .by{font-size:13.5px;text-align:right;white-space:nowrap}
.app .tr{grid-column:2 / 4;height:5px;border-radius:3px;background:#24272c;overflow:hidden}
.app .tr i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,#7c5cff,#b07cff)}
.dnsg{display:grid;grid-template-columns:auto minmax(0,1fr);gap:30px;align-items:center;height:calc(100% - 40px)}
.lg{display:flex;flex-direction:column;gap:8px;margin-top:14px;font-size:13px;color:#b9bbbf}
.lg div{display:flex;align-items:center;gap:8px}.lg i{width:9px;height:9px;border-radius:3px}
.lg b{margin-left:auto;color:#e4e6eb;font-weight:500;padding-left:14px}
.bl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 12px;padding:5px 0;align-items:center}
.bl .nm{font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bl .n{font-size:13px;color:#e4e6eb;text-align:right}
.bl .tr{grid-column:1 / 3;height:4px;border-radius:2px;background:#24272c;overflow:hidden}
.bl .tr i{display:block;height:100%;border-radius:2px;background:#eb6263}
/* Colour follows the entity, as on the section pages (2026-12-14): upload orange (blue/purple failed the protan
   check), bands amber / blue / pink, blocked = Pi-hole red. common.js (Overview) keeps its own colours. */
body .upc,body .ux-t tr.ux-wan td.upc{color:#e76624}
`;
const out3 = (html) => { context.element.innerHTML = `<style>${CSS}${SCSS}${S3}</style><div class="ux">${html}</div>`; };
const bandCls = (b) => (/2\.4/.test(b) ? 'b24' : /^5/.test(b) ? 'b5' : /^6/.test(b) ? 'b6' : '');
function sigBars(rssi) {
  const q = quality(rssi), n = rssi === null ? 0 : rssi >= -60 ? 4 : rssi >= -67 ? 3 : rssi >= -75 ? 2 : 1;
  const col = { ok: C.ok, warn: C.warn, bad: C.bad, mut: C.mut }[q[1]];
  return `<span class="sig" style="--c:${col}">${[4, 7, 10, 13].map((h, i) => `<u class="${i < n ? 'on' : ''}" style="height:${h}px"></u>`).join('')}</span>`;
}
const GLOBE = '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#4797ff" stroke-width="1.5"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.8 3.9 5.8 3.9 9s-1.3 6.2-3.9 9c-2.6-2.8-3.9-5.8-3.9-9s1.3-6.2 3.9-9z"/></svg>';
const DEVS = '<svg width="32" height="30" viewBox="0 0 26 24" fill="none" stroke="#b07cff" stroke-width="1.5" stroke-linejoin="round"><rect x="2" y="4" width="15" height="10" rx="1.2"/><path d="M0.8 17h17.4"/><rect x="18.5" y="8" width="6.5" height="12" rx="1.4"/><path d="M21 17.6h1.6"/></svg>';

// ---------------------------------------------------------------- hero: status, live topology, services
function hero() {
  const v = (r) => one(r);
  const info = rows('A')[0] || {}, sp = rows('X')[0] || {};
  const svc = [];
  const add = (name, cls, state) => svc.push({ name, cls, state });
  const has = (...r) => r.every((x) => v(x) !== null);
  add('Internet', !has('C', 'D') ? 'mut' : v('C') === 1 && v('D') === 1 ? 'ok' : 'bad', !has('C', 'D') ? 'No data' : v('C') === 1 && v('D') === 1 ? 'Online' : 'Offline');
  add('DNS filtering', !has('F', 'G') ? 'mut' : v('F') * v('G') === 1 ? 'ok' : 'bad', !has('F', 'G') ? 'No data' : v('F') * v('G') === 1 ? 'Active' : 'Off');
  add('Wi-Fi', !has('I', 'J') ? 'mut' : v('I') >= v('J') ? 'ok' : 'bad', !has('I', 'J') ? 'No data' : v('I') >= v('J') ? `${v('J')} radios` : `${v('J') - v('I')} down`);
  // Every AiProtection feature off = switched off on purpose (2026-12-14): grey "Disabled", not a warning.
  if (v('M2') === 0) add('AiProtection', 'mut', 'Disabled');
  else add('AiProtection', !has('L') ? 'mut' : v('L') === 1 && v('M') === 1 ? 'ok' : 'warn', !has('L') ? 'No data' : v('L') === 1 && v('M') === 1 ? 'Protected' : 'Off');
  add('Router', !has('B') ? 'mut' : v('B') < 3600 ? 'warn' : 'ok', !has('B') ? 'No data' : v('B') < 3600 ? 'Restarted' : 'Running');
  add('SSD', !has('N') ? 'mut' : v('N') === 0 ? 'ok' : 'bad', !has('N') ? 'No data' : v('N') === 0 ? 'Healthy' : 'Check');
  add('Backups', !has('P') ? 'mut' : v('P') === 1 && v('Q') < 129600 ? 'ok' : 'bad', !has('P') ? 'No data' : v('P') === 1 && v('Q') < 129600 ? 'Up to date' : 'Failed');
  add('Monitoring', !has('R') ? 'mut' : v('R') === 0 ? 'ok' : 'warn', !has('R') ? 'No data' : v('R') === 0 ? 'Healthy' : `${v('R')} issue${v('R') > 1 ? 's' : ''}`);
  const bad = svc.filter((s) => s.cls === 'bad'), warn = svc.filter((s) => s.cls === 'warn');
  const st = bad.length ? ['bad', '!', `${bad.map((s) => s.name).join(', ')} ${bad.length > 1 ? 'are' : 'is'} down`]
    : warn.length ? ['warn', '!', `${warn.length} item${warn.length > 1 ? 's' : ''} to look at`]
      : ['ok', '✓', 'All systems operational'];
  const t = new Date();
  const fw = info.firmware ? 'Merlin ' + String(info.firmware).replace('_', ' ') : '';
  const hm = (d) => d.toTimeString().slice(0, 8);
  // Physical ports as on the back panel (firmware port diagnostics): W0 = 10G WAN/LAN, L1 = 2.5G WAN/LAN, L2-L4 = 2.5G LAN.
  // Lit = link, with its negotiated speed; the WAN tile also carries live traffic (its own interface). LAN ports
  // share one internal uplink, so per-port traffic does not exist on this router.
  const pmax = {};
  rows('PM').forEach((r) => { pmax[r.port] = num(r.v); });
  const g = (m) => (m >= 1000 ? (m / 1000).toFixed(m % 1000 ? 1 : 0) + 'G' : m + 'M');
  const plist = rows('PS').filter((r) => r.port).sort((a, b) => (a.port[0] === 'W' ? -1 : b.port[0] === 'W' ? 1 : a.port.localeCompare(b.port)));
  const rj45 = (col) => `<svg width="36" height="28" viewBox="0 0 26 20"><rect x="1" y="1" width="24" height="18" rx="3" fill="${col === C.ok ? 'color-mix(in srgb,' + col + ' 16%,transparent)' : 'none'}" stroke="${col}" stroke-width="1.5"/>` +
    `<path d="M7 15V10h2.5V7h7v3H19v5z" fill="${col}" opacity=".9"/></svg>`;
  const lanUp = plist.filter((r) => r.role !== 'wan' && num(r.v) > 0).length, lanAll = plist.filter((r) => r.role !== 'wan').length;
  const ports = plist.map((r) => {
    const up = num(r.v) > 0, col = up ? C.ok : '#4a4e55';
    const name = r.role === 'wan' ? 'WAN' : r.port.replace('L', 'LAN ');
    return `<div class="port${up ? '' : ' off'}" title="${esc(r.label)} · ${up ? 'link ' + g(num(r.v)) : 'no cable'}">${rj45(col)}` +
      `<div class="pn">${name}</div><div class="ps">${up ? g(num(r.v)) : (pmax[r.port] ? g(pmax[r.port]) : '–')}</div></div>`;
  }).join('');
  const portNote = plist.length ? `<div class="pnote">WAN ${plist.some((r) => r.role === 'wan' && num(r.v) > 0) ? 'linked' : 'down'}<br>${lanUp} of ${lanAll} LAN in use</div>` : '';
  const left = `<div class="hs" style="--c:${C[st[0]]}"><div class="big ${st[0] === 'ok' ? '' : 'pulse'}">${st[1]}</div><div><h1>${esc(st[2])}</h1>` +
    `<p>${esc([info.model, fw].filter(Boolean).join(' · '))} · up ${upFor(v('B'))}</p>` +
    `<p class="clock"><b class="clk">${hm(t)}</b> &nbsp;·&nbsp; data refreshed ${hm(t).slice(0, 5)}, every minute</p>` +
    (ports ? `<div class="prow"><div class="ports">${ports}</div>${portNote}</div>` : '') + `</div></div>`;
  const inet = svc[0].cls, net = inet === 'bad' ? C.bad : C.ok;
  const topo = `<div class="topo">` +
    `<div class="node"><div class="c">${GLOBE}</div><b>Internet</b><span>${esc(sp.isp || 'ISP')}</span></div>` +
    `<div class="link" style="--c:${net}"><div class="lt"><span class="dn">↓ ${fmtBps(v('S1'))}</span> &nbsp;<span class="upc">↑ ${fmtBps(v('S2'))}</span></div>` +
    `<div class="ln"></div><div class="lb">${fmtMs(v('E'))} · ${v('D') === 1 ? 'no loss' : 'no reply'}</div></div>` +
    `<div class="node"><div class="c" style="background:#15181c">${routerSvg(50)}</div><b>${esc(info.model || 'Router')}</b><span>CPU ${pct(v('T1'), 0)} · ${v('T2') === null ? '–' : Math.round(v('T2')) + ' °C'}</span></div>` +
    `<div class="link" style="--c:${C.purple}"><div class="lt">${v('W') === null ? '–' : Math.round(v('W'))} online</div>` +
    `<div class="ln"></div><div class="lb">${v('W4') === null ? '–' : Math.round(v('W4'))} new in 24 h</div></div>` +
    `<div class="node"><div class="c">${DEVS}</div><b>Devices</b><span>${v('W') === null ? '–' : Math.round(v('W') - (v('W2') || 0))} main · ${v('W2') === null ? '–' : Math.round(v('W2'))} guest</span></div></div>`;
  const chips = `<div class="chips">${svc.map((s) => `<div class="chip" style="--c:${C[s.cls]}"><i class="${s.cls === 'warn' || s.cls === 'bad' ? 'pulse' : ''}"></i><span>${s.name}</span><b>${esc(s.state)}</b></div>`).join('')}</div>`;
  out3(`<div class="hero">${left}${topo}${chips}</div>`);
  // Live clock: one timer per panel element (afterRender runs again on every refresh).
  const el = context.element;
  if (el._clock) clearInterval(el._clock);
  el._clock = setInterval(() => { const c = el.querySelector('.clk'); if (c) c.textContent = hm(new Date()); else clearInterval(el._clock); }, 1000);
}

// ---------------------------------------------------------------- devices online now
function online() {
  const byMac = (ref) => { const m = {}; rows(ref).forEach((r) => { if (r.mac) m[r.mac] = num(r.v); }); return m; };
  const rssi = byMac('B'), rate = byMac('C'), gen = {};
  rows('G').forEach((r) => { if (r.mac) gen[r.mac] = r.wifi_generation; });
  const seen = {};
  const list = rows('A').filter((r) => r.mac && !seen[r.mac] && (seen[r.mac] = 1))
    .map((r) => ({ ...r, rate: rate[r.mac] || 0, rssi: rssi[r.mac] === undefined ? null : rssi[r.mac] }))
    .sort((x, y) => y.rate - x.rate || String(x.name).localeCompare(String(y.name)));
  const max = CFG.max || 6, shown = list.slice(0, max);
  const body = shown.map((r) => {
    const wired = r.medium === 'wired';
    const meta = (wired ? '<span class="chipb wired">Wired</span>' : `<span class="chipb ${bandCls(r.band)}">${esc(bandTxt(r.band) || 'Wi-Fi')}</span>`) +
      (r.network && r.network !== 'br0' ? '<span class="chipb guest">Guest</span>' : '') +
      (!wired && gen[r.mac] ? `<span>${esc(gen[r.mac])}</span>` : '') +
      (!wired && r.rssi !== null ? `${sigBars(r.rssi)}<span>${Math.round(r.rssi)} dBm</span>` : '');
    return `<div class="cl"><div class="ic">${devIcon(r.name, 26)}</div><div style="min-width:0"><div class="nm">${esc(r.name || r.mac)}</div>` +
      `<div class="meta">${meta}</div></div><div class="rate">${r.rate > 1000 ? fmtBps(r.rate) : '<span class="mut">idle</span>'}<small>now</small></div></div>`;
  }).join('');
  out3(`<div class="ux-h"><h3>Online now</h3><span class="tag mut">${list.length} device${list.length === 1 ? '' : 's'}</span></div>` +
    (list.length ? `<div class="fill ev oll">${body}</div><div class="mut olm" style="font-size:12.5px;padding-top:6px"></div>` : '<div class="ux-empty">No devices online</div>'));
  fit('.oll');
  const kept = (context.element.querySelector('.oll') || { children: [] }).children.length, m = context.element.querySelector('.olm');
  if (m) m.textContent = list.length > kept ? `+ ${list.length - kept} more in the Overview` : '';
}

// ---------------------------------------------------------------- Wi-Fi radios
function wifi() {
  const by = (ref) => { const m = {}; rows(ref).forEach((r) => { if (r.radio) m[r.radio] = num(r.v); }); return m; };
  const busy = by('B'), temp = by('C'), cli = by('D'), tx = by('F');
  const weak = {}; rows('E').forEach((r) => { if (r.band) weak[r.band] = num(r.v); });
  // Signal thresholds as on the Wireless page: -67 dBm good, -75 fair, weaker poor.
  const sigc = (d) => (d === undefined || d === null ? '#8b8e94' : d >= -67 ? C.ok : d >= -75 ? C.warn : C.bad);
  const radios = rows('A').filter((r) => r.radio).sort((x, y) => parseFloat(x.band) - parseFloat(y.band));
  const body = radios.map((r) => {
    const b = busy[r.radio], cls = b === undefined || b === null ? 'mut' : b >= 0.75 ? 'bad' : b >= 0.5 ? 'warn' : 'ok';
    const n = cli[r.radio];
    return `<div class="radio" style="--c:${C[cls]}"><h4 class="${bandCls(r.band)}" style="color:${{ b24: '#d28e05', b5: '#338ced', b6: '#e24d8b' }[bandCls(r.band)] || '#f1f2f4'}">${esc(bandTxt(r.band))}</h4>` +
      `<div class="ch" title="Channel ${esc(r.channel)} · ${esc(r.width_mhz)} MHz">Ch ${esc(r.channel)} · ${esc(r.width_mhz)} MHz</div>` +
      `<div class="cn"><span>${n === undefined || n === null ? '–' : Math.round(n)}<small>client${n === 1 ? '' : 's'}</small></span></div>` +
      `<div class="rx"><div><span>To clients now</span><b>${tx[r.radio] === undefined ? '–' : fmtBps(tx[r.radio])}</b></div>` +
      `<div><span>Weakest signal</span><b style="color:${sigc(weak[r.band])}">${weak[r.band] === undefined ? '–' : Math.round(weak[r.band]) + ' dBm'}</b></div></div><div>` +
      `<div class="mm"><span>Airtime busy</span><span style="color:var(--c)">${b === undefined ? '–' : pct(b, 0)}</span></div><div class="tr"><i style="width:${Math.max(2, (b || 0) * 100)}%"></i></div>` +
      `<div class="mm"><span>Temperature</span><span>${temp[r.radio] === undefined ? '–' : Math.round(temp[r.radio]) + ' °C'}</span></div></div></div>`;
  }).join('');
  out3(`<div class="ux-h"><h3>Wi-Fi</h3><span class="mut" style="font-size:12.5px">now</span></div><div class="radios fill">${body || '<div class="ux-empty">No radio data</div>'}</div>`);
}

// ---------------------------------------------------------------- last speed test
function speed() {
  const info = rows('F')[0] || {}, bb = rows('H')[0] || {}, ll = {};
  rows('G').forEach((r) => { ll[r.direction] = num(r.v); });
  const ts = one('E'), age = ts === null ? null : Date.now() / 1000 - ts;
  const g = bb.grade || '–', gc = { A: C.ok, B: C.ok, C: C.warn, D: C.warn }[g] || (g === '–' ? C.mut : C.bad);
  const kv = (k, val) => `<div class="ux-kv" style="padding:4px 0"><span class="mut" style="color:#b9bbbf">${k}</span><span>${val}</span></div>`;
  out3(`<div class="ux-h"><h3>Last speed test</h3><span class="mut" style="font-size:12.5px">${ago(age)}</span></div>` +
    `<div class="spd"><div><div class="k">Download</div><div class="v dn">${vu(fmtBps(one('A')))}</div></div>` +
    `<div><div class="k">Upload</div><div class="v upc">${vu(fmtBps(one('B')))}</div></div>` +
    `<div><div class="k">Bufferbloat</div><div class="grade" style="--c:${gc}"><b>${esc(g)}</b><span>+${fmtMs(num(bb.v))}</span></div></div></div>` +
    `<div class="fill ev">` + kv('Ping to test server', fmtMs(one('C'))) +
    kv('Latency idle (1.1.1.1)', fmtMs(ll.idle === undefined ? null : ll.idle)) +
    kv('Latency under load ↓ / ↑', `${fmtMs(ll.download === undefined ? null : ll.download)} / ${fmtMs(ll.upload === undefined ? null : ll.upload)}`) +
    kv('ISP · server', esc([info.isp, info.server, info.location].filter(Boolean).join(' · ') || '–')) +
    (new Set(vals('S').map((x) => Math.round(x / 1e7))).size > 2
      ? `<div style="margin-top:8px">${spark('S', C.blue, 30)}</div><div class="days-l"><span>download · 30 days</span><span>${esc(info.source || '')}</span></div>`
      : `<div class="days-l" style="margin-top:10px"><span>Run a test from the Overview (Speedtest row) to build a history</span></div>`) + `</div>`);
}

// ---------------------------------------------------------------- top applications
const APP = {
  youtube: ['YouTube', '#ff0033'], netflix: ['Netflix', '#e50914'], tiktok: ['TikTok', '#25f4ee'], instagram: ['Instagram', '#d62976'],
  facebook: ['Facebook', '#1877f2'], whatsapp: ['WhatsApp', '#25d366'], spotify: ['Spotify', '#1db954'], twitch: ['Twitch', '#9146ff'],
  'disney+': ['Disney+', '#113ccf'], 'prime video': ['Prime Video', '#00a8e1'], 'amazon': ['Amazon', '#ff9900'], apple: ['Apple', '#a2aaad'],
  'tls/ssl': ['Encrypted web', '#5b6b85'], 'http': ['Web (HTTP)', '#5b6b85'], 'quic': ['QUIC web', '#5b6b85'], google: ['Google', '#4285f4'],
  microsoft: ['Microsoft', '#00a4ef'], steam: ['Steam', '#1b2838'], xbox: ['Xbox', '#107c10'], zoom: ['Zoom', '#2d8cff'],
};
function appMeta(a) {
  const k = String(a || '').toLowerCase();
  for (const key of Object.keys(APP)) if (k === key || k.includes(key)) return APP[key];
  return [a, PALETTE[[...k].reduce((s, c) => s + c.charCodeAt(0), 0) % PALETTE.length]];
}
function apps() {
  const list = rows('A').filter((r) => num(r.v) > 0).sort((x, y) => y.v - x.v).slice(0, CFG.max || 6);
  const top = list.length ? list[0].v : 1;
  const body = list.map((r) => {
    const [nm, col] = appMeta(r.app);
    const ini = nm.replace(/[^A-Za-z0-9+ ]/g, '').split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
    return `<div class="app"><div class="av" style="background:${col}">${esc(ini)}</div><div class="nm">${esc(nm)}</div>` +
      `<div class="by">${fmtBytes(r.v)}</div><div class="tr"><i style="width:${Math.max(2, (r.v / top) * 100).toFixed(1)}%"></i></div></div>`;
  }).join('');
  out3(`<div class="ux-h"><h3>Top apps · 24 h</h3><span class="mut" style="font-size:12.5px">ASUS Traffic Analyzer</span></div>` +
    (list.length ? `<div class="fill ev appl">${body}</div>` : '<div class="ux-empty">No application data</div>'));
  fit('.appl');
}

// ---------------------------------------------------------------- DNS & privacy
function dns() {
  const tot = one('A'), blk = one('B'), cache = one('C'), fwd = one('D');
  // Same colours as the Pi-hole page: blocked red, cache aqua (green is kept for states), forwarded blue.
  const parts = [{ v: blk || 0, color: '#eb6263', n: 'Blocked' }, { v: cache || 0, color: '#00a888', n: 'From cache' }, { v: fwd || 0, color: '#338ced', n: 'Forwarded (DoT)' }];
  const share = tot ? (blk / tot) * 100 : null;
  const doms = rows('E').filter((r) => num(r.v) > 0).sort((x, y) => y.v - x.v).slice(0, 5);
  const top = doms.length ? doms[0].v : 1;
  const who = rows('F').filter((r) => num(r.v) > 0).sort((x, y) => y.v - x.v).slice(0, 3);
  out3(`<div class="ux-h"><h3>DNS &amp; privacy · 24 h</h3><span class="mut" style="font-size:12.5px">${compact(tot)} queries · Pi-hole</span></div>` +
    `<div class="dnsg"><div>${donut(parts, 132, 14, share === null ? '–' : share.toFixed(1) + '%', 'blocked')}` +
    `<div class="lg">${parts.map((p) => `<div><i style="background:${p.color}"></i>${p.n}<b>${compact(p.v)}</b></div>`).join('')}</div></div>` +
    `<div style="min-width:0"><div class="sec">Most blocked domains</div>` +
    doms.map((r) => `<div class="bl"><div class="nm">${esc(r.domain)}</div><div class="n">${compact(r.v)}</div><div class="tr"><i style="width:${Math.max(2, (r.v / top) * 100).toFixed(1)}%"></i></div></div>`).join('') +
    (who.length ? `<div class="sec" style="margin-top:12px">Most blocked devices</div><div style="font-size:13px;color:#e4e6eb">${who.map((r) => `${esc(r.name)} <span class="mut">${compact(r.v)}</span>`).join(' &nbsp;·&nbsp; ')}</div>` : '') +
    `</div></div>`);
}

(({ hero, health, kpi, devices, online, wifi, speed, apps, dns, attention, router: routerHealth })[CFG.card]
  || (typeof XCARDS !== 'undefined' && XCARDS[CFG.card]))();


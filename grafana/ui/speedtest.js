// Speed test inside the sidebar card, under Internet Health: compact speedometer with a live needle and a GO
// button, download / upload / ping on the right, last test (hover: history). Appended to sidebar.js, sharing refs
//   J download bps, K upload bps, L latency s, M jitter s, N timestamp, O info (newest test, from Prometheus).
// asus_speedtest.py on the router (port 9620) runs the firmware's Ookla client: POST /run, GET /status, GET /history.
// State lives on window so the 1-minute panel refresh does not lose a running test.
const ST = (window.__asus_speedtest = window.__asus_speedtest || { running: false, timer: null, history: null });
const ST_URL = `${location.protocol}//${location.hostname}:9620`;
const stInfo = rows('O')[0] || {};
const stMetric = one('N') === null ? null : {
  ts: one('N'), download_bps: one('J'), upload_bps: one('K'),
  latency_ms: one('L') === null ? null : one('L') * 1000, jitter_ms: one('M') === null ? null : one('M') * 1000,
  server: stInfo.server, location: stInfo.location, isp: stInfo.isp, url: stInfo.url, source: stInfo.source,
};
const SC = { dl: '#4797ff', ul: '#b07cff', ping: '#39c45b', mut: '#8b8e94', line: '#2c2f33', warn: '#f5a623', bad: '#f04a4a' };
const PHASE = { starting: 'Connecting…', ping: 'Latency', download: 'Download', upload: 'Upload' };

const stLast = () => {
  const a = ST.last, b = stMetric;
  return !a ? b : !b ? a : a.ts >= b.ts ? a : b;
};
const stAgo = (ts) => {
  const s = Math.max(0, Date.now() / 1000 - ts);
  return s < 90 ? 'just now' : s < 3600 ? Math.round(s / 60) + ' min ago' : s < 172800 ? Math.round(s / 3600) + ' h ago' : Math.round(s / 86400) + ' d ago';
};
const stMs = (v) => (v === null || v === undefined ? '–' : v < 10 ? Number(v).toFixed(1) : String(Math.round(v)));
const stMbps = (bps) => (bps === null || bps === undefined ? '–' : bps >= 1e8 ? String(Math.round(bps / 1e6)) : (bps / 1e6).toFixed(1));
const cooldownLeft = () => Math.max(0, Math.ceil(((ST.cooldownUntil || 0) - Date.now()) / 1000));

// ---------------------------------------------------------------- compact 180° speedometer (non-linear, Mbps)
const SCALE = [0, 10, 50, 100, 250, 500, 1000, 2500];
const GX = 112, GY = 112, GR = 102, A0 = 180, SWEEP = 180;
const GW = GX * 2, GH = GY + 8;
const ARC_LEN = Math.PI * GR;
const frac = (m) => {
  if (!(m > 0)) return 0;
  for (let i = 0; i < SCALE.length - 1; i++) {
    if (m <= SCALE[i + 1]) return (i + (m - SCALE[i]) / (SCALE[i + 1] - SCALE[i])) / (SCALE.length - 1);
  }
  return 1;
};
const pt = (deg, r) => [GX + r * Math.cos((deg * Math.PI) / 180), GY + r * Math.sin((deg * Math.PI) / 180)];

function skeleton() {
  const arc = `M${GX - GR} ${GY} A${GR} ${GR} 0 0 1 ${GX + GR} ${GY}`;
  const labels = { 0: '0', 6: '1G', 7: '2.5G' };
  const ticks = SCALE.map((v, i) => {
    const deg = A0 + (SWEEP * i) / (SCALE.length - 1);
    const [x1, y1] = pt(deg, GR - 10), [x2, y2] = pt(deg, GR - 16), [lx, ly] = pt(deg, GR - 26);
    return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#4a4f57" stroke-width="1.5"/>` +
      (labels[i] ? `<text x="${lx.toFixed(1)}" y="${(ly + 3).toFixed(1)}" fill="${SC.mut}" font-size="10.5" text-anchor="middle">${labels[i]}</text>` : '');
  }).join('');
  return `<div class="ux-kv"><span style="font-weight:600">Speedtest</span><span id="st-ago" class="mut" style="font-size:12.5px;cursor:default"></span></div>
  <div style="display:flex;align-items:center;gap:8px;margin-top:6px">
    <div style="position:relative;width:${GW}px;height:${GH}px;flex:none">
      <svg width="${GW}" height="${GH}" viewBox="0 0 ${GW} ${GH}">
        <path d="${arc}" fill="none" stroke="${SC.line}" stroke-width="11" stroke-linecap="round"/>
        <path id="st-arc" d="${arc}" fill="none" stroke="${SC.dl}" stroke-width="11" stroke-linecap="round"
          stroke-dasharray="${ARC_LEN.toFixed(1)}" stroke-dashoffset="${ARC_LEN.toFixed(1)}" style="transition:stroke-dashoffset .5s ease-out,stroke .3s"/>
        ${ticks}
        <g id="st-needle" style="transform-origin:${GX}px ${GY}px;transform:rotate(${A0}deg);transition:transform .5s ease-out">
          <path d="M${GX} ${GY - 3} L${GX + GR - 18} ${GY} L${GX} ${GY + 3} Z" fill="#dfe3ea"/></g>
        <circle cx="${GX}" cy="${GY}" r="5.5" fill="#dfe3ea"/>
        <text id="st-live" x="${GX}" y="${GY - 30}" fill="#e4e6eb" font-size="21" font-weight="700" text-anchor="middle"></text>
        <text id="st-live-u" x="${GX}" y="${GY - 16}" fill="${SC.mut}" font-size="11" text-anchor="middle"></text>
      </svg>
      <button id="st-go" title="Run the router's Ookla speed test (about 30 s, several GB)"
        style="position:absolute;left:${GX - 34}px;top:${GY - 80}px;width:68px;height:68px;border-radius:50%;border:2px solid ${SC.dl};background:radial-gradient(circle,#1f6fff40,#181b1f 72%);color:#fff;font-size:15px;font-weight:700;letter-spacing:.06em;cursor:pointer;padding:0">GO</button>
    </div>
    <div style="flex:1;display:grid;grid-template-columns:auto auto;justify-content:center;column-gap:10px;row-gap:4px;align-items:baseline;font-size:13px;padding-top:18px;white-space:nowrap">
      <span class="mut">Down</span><span id="st-dl" class="dn" style="font-weight:600;font-size:14px"></span>
      <span class="mut">Up</span><span id="st-ul" class="upc" style="font-weight:600;font-size:14px"></span>
      <span class="mut">Ping</span><span id="st-ping"></span>
    </div>
  </div>
  <div id="st-note" style="font-size:12px;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"></div>`;
}

function histTitle() {
  const h = ST.history || [];
  if (!h.length) return '';
  return 'Recent tests (download / upload / ping):\n' + h.slice(0, 8).map((r) => {
    const d = new Date(r.ts * 1000);
    return `${d.toLocaleDateString([], { day: 'numeric', month: 'short' })} ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` +
      `  ${stMbps(r.download_bps)} / ${stMbps(r.upload_bps)} Mbps  ${stMs(r.latency_ms)} ms  ${r.source === 'dashboard' ? 'dashboard' : 'ASUS UI'}`;
  }).join('\n');
}

function update(root) {
  const $ = (id) => root.querySelector('#' + id);
  if (!$('st-arc')) return;
  const last = stLast();
  const run = ST.running;
  const v = run ? { ping: ST.ping_ms, jit: ST.jitter_ms, dl: ST.dl_bps, ul: ST.ul_bps }
    : last ? { ping: last.latency_ms, jit: last.jitter_ms, dl: last.download_bps, ul: last.upload_bps } : {};
  $('st-dl').textContent = v.dl ? fmtBps(v.dl) : '–';
  $('st-ul').textContent = v.ul ? fmtBps(v.ul) : '–';
  $('st-ping').textContent = stMs(v.ping) + ' ms';

  const live = run && (ST.phase === 'download' || ST.phase === 'upload') ? ST.bps : 0;
  const f = frac((live || 0) / 1e6);
  $('st-arc').setAttribute('stroke-dashoffset', (ARC_LEN * (1 - f)).toFixed(1));
  $('st-arc').setAttribute('stroke', ST.phase === 'upload' ? SC.ul : SC.dl);
  $('st-needle').style.transform = `rotate(${A0 + SWEEP * f}deg)`;
  $('st-live').textContent = run ? (live ? stMbps(live) : ST.phase === 'ping' && ST.ping_ms ? stMs(ST.ping_ms) : '') : '';
  $('st-live-u').textContent = run ? (live ? 'Mbps' : ST.phase === 'ping' && ST.ping_ms ? 'ms' : '') : '';

  const go = $('st-go');
  const left = cooldownLeft();
  const armed = !run && ST.armed && Date.now() - ST.armed < 5000;
  go.style.display = run ? 'none' : 'block';
  go.disabled = left > 0;
  go.style.opacity = left > 0 ? '.45' : '1';
  go.style.cursor = left > 0 ? 'default' : 'pointer';
  go.style.borderColor = armed ? SC.warn : SC.dl;
  go.style.fontSize = armed ? '12px' : '17px';
  go.textContent = armed ? 'START?' : 'GO';

  const ago = $('st-ago');
  ago.textContent = run ? `${PHASE[ST.phase] || 'Running'} · ${Math.round((ST.progress || 0) * 100)}%` : last ? stAgo(last.ts) : '';
  ago.style.color = run ? (ST.phase === 'upload' ? SC.ul : ST.phase === 'ping' ? SC.ping : SC.dl) : '';
  ago.title = histTitle();

  const srv = run ? [ST.server, ST.location].filter(Boolean).join(' · ') : last ? [last.server, last.location].filter(Boolean).join(' · ') : '';
  const note = $('st-note');
  note.innerHTML = ST.error ? `<span style="color:${SC.warn}">${esc(ST.error)}</span>`
    : ST.reach === false ? `<span style="color:${SC.bad}">Speed test service unreachable (port 9620)</span>`
    : armed ? `<span style="color:${SC.warn}">Saturates the connection ~30 s. Click again to start.</span>`
    : left > 0 ? `<span class="mut">Next test in ${left} s</span>`
    : `<span class="mut">${esc(srv)}${!run && last && last.url ? ` · <a href="${esc(last.url)}" target="_blank" rel="noopener" style="color:${SC.dl};text-decoration:none">result</a>` : ''}</span>`;
  note.title = srv + (last && last.isp ? ' — ' + last.isp : '');
  if ((left > 0 || armed) && !ST.tick) {
    ST.tick = setTimeout(() => { ST.tick = null; if (window.__asus_speedtest_draw) window.__asus_speedtest_draw(); }, 1000);
  }
}

// ---------------------------------------------------------------- service calls
async function loadHistory() {
  try {
    const r = await fetch(ST_URL + '/history', { cache: 'no-store' });
    ST.history = (await r.json()).history || [];
  } catch (e) { /* keep the previous history */ }
  if (window.__asus_speedtest_draw) window.__asus_speedtest_draw();
}

async function stPoll() {
  clearTimeout(ST.timer);
  ST.timer = null;
  const wasRunning = ST.running;
  try {
    const r = await fetch(ST_URL + '/status', { cache: 'no-store' });
    const s = await r.json();
    Object.assign(ST, { running: s.state === 'running', phase: s.phase, progress: s.progress, bps: s.bps,
      ping_ms: s.ping_ms, jitter_ms: s.jitter_ms, dl_bps: s.dl_bps, ul_bps: s.ul_bps,
      server: s.server, location: s.location, isp: s.isp, last: s.last || ST.last, reach: true });
    ST.cooldownUntil = Date.now() + (s.cooldown_left || 0) * 1000;
    if (s.error || !wasRunning) ST.error = s.error || null;
  } catch (e) {
    ST.reach = false;
  }
  if (wasRunning && !ST.running) loadHistory();
  if (window.__asus_speedtest_draw) window.__asus_speedtest_draw();
  if (ST.running) ST.timer = setTimeout(stPoll, 500);
}

async function stRun() {
  if (ST.running || cooldownLeft() > 0) return;
  if (!ST.armed || Date.now() - ST.armed > 5000) {   // first click arms the button for 5 s
    ST.armed = Date.now();
    if (window.__asus_speedtest_draw) window.__asus_speedtest_draw();
    return;
  }
  ST.armed = 0;
  ST.error = null;
  try {
    const r = await fetch(ST_URL + '/run', { method: 'POST', cache: 'no-store' });
    const s = await r.json().catch(() => ({}));
    if (r.status === 202) {
      Object.assign(ST, { running: true, phase: 'starting', progress: 0, bps: null, ping_ms: null, jitter_ms: null, dl_bps: null, ul_bps: null });
    } else {
      ST.error = s.error || `Speed test service answered ${r.status}`;
      if (s.cooldown_left) ST.cooldownUntil = Date.now() + s.cooldown_left * 1000;
    }
  } catch (e) {
    ST.error = 'Speed test service unreachable (port 9620)';
  }
  if (window.__asus_speedtest_draw) window.__asus_speedtest_draw();
  if (ST.running) ST.timer = setTimeout(stPoll, 500);
}

window.__asus_speedtest_draw = () => {
  const el = (context.element && context.element.querySelector && context.element.querySelector('#ux-speedtest'))
    || document.getElementById('ux-speedtest');
  if (!el) return;
  if (!el.querySelector('#st-arc')) {          // built once per panel render; later updates only change values
    el.innerHTML = skeleton();
    el.querySelector('#st-go').addEventListener('click', stRun);
  }
  update(el);
};
const oldModal = document.getElementById('ux-st-modal');   // dialog of the previous version
if (oldModal) oldModal.remove();
window.__asus_speedtest_draw();
if (!ST.timer) stPoll();
if (ST.history === null) loadHistory();

// "Speedtest History": the last tests run from the dashboard and from the ASUS web UI, newest first, read from
// asus_speedtest.py (GET /history on port 9620, same service as the sidebar card). Ref A = newest test timestamp
// (Prometheus), only used to show something useful when the service cannot be reached.
const SH = (window.__asus_speedhist = window.__asus_speedhist || { rows: null, err: null, at: 0 });
const SH_URL = `${location.protocol}//${location.hostname}:9620/history`;
// Ookla's packetLoss is a percentage (0-100).
const shMbps = (b) => (b === null || b === undefined ? '–' : b >= 1e9 ? (b / 1e9).toFixed(2) + ' Gbps' : (b / 1e6).toFixed(0) + ' Mbps');
const shMs = (v) => (v === null || v === undefined ? '–' : (v < 10 ? Number(v).toFixed(1) : Math.round(v)) + ' ms');
const shWhen = (ts) => {
  const d = new Date(ts * 1000);
  return d.toLocaleDateString([], { day: 'numeric', month: 'short' }) + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

const SH_GRADE = { 'A+': '#39c45b', A: '#39c45b', B: '#e9c53a', C: '#f5a623', D: '#f04a4a', F: '#f04a4a' };

function shDraw() {
  const h = SH.rows || [];
  const best = Math.max(1, ...h.map((r) => r.download_bps || 0));
  const body = h.slice(0, 30).map((r) => `<tr>
    <td>${esc(shWhen(r.ts))}</td>
    <td class="mut">${r.source === 'dashboard' ? 'Dashboard' : 'ASUS UI'}</td>
    <td><span class="dn" style="font-weight:600">${shMbps(r.download_bps)}</span>
      <span class="bar" style="width:70px;display:inline-block;vertical-align:middle;margin-left:6px"><i style="width:${Math.max(3, ((r.download_bps || 0) / best) * 100)}%;background:#4797ff"></i></span></td>
    <td class="upc" style="font-weight:600">${shMbps(r.upload_bps)}</td>
    <td>${shMs(r.latency_ms)}</td>
    <td>${shMs(r.jitter_ms)}</td>
    <td>${r.packet_loss === null || r.packet_loss === undefined ? '–' : Number(r.packet_loss).toFixed(1) + ' %'}</td>
    <td title="${r.bufferbloat_grade ? esc(`Idle ${shMs(r.idle_latency_ms)}, download ${shMs(r.loaded_latency_download_ms)}, upload ${shMs(r.loaded_latency_upload_ms)}`) : 'Only tests run from this dashboard measure latency under load'}">${r.bufferbloat_grade ? `<b style="color:${SH_GRADE[r.bufferbloat_grade] || '#8b8e94'}">${esc(r.bufferbloat_grade)}</b> <span class="mut">+${Number(r.bufferbloat_ms).toFixed(0)} ms</span>` : '<span class="mut">–</span>'}</td>
    <td class="mut" style="max-width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc([r.server, r.location, r.isp].filter(Boolean).join(' · '))}">${esc([r.server, r.location].filter(Boolean).join(' · '))}</td>
    <td>${r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener" style="color:#4797ff;text-decoration:none">result</a>` : ''}</td>
  </tr>`).join('');
  const newest = one('A');
  const empty = SH.err
    ? `<div class="ux-empty">Speed test service unreachable (port 9620)${newest ? ' · last test ' + esc(shWhen(newest)) : ''}</div>`
    : '<div class="ux-empty">No speed tests yet: run one from the Speedtest card.</div>';
  render(`
<div class="ux-h"><h3>Speedtest History</h3><span class="mut" style="font-size:13px">${h.length ? h.length + ' tests · dashboard and ASUS web UI' : ''}</span></div>
${h.length ? `<table class="ux-st"><thead><tr><th>When</th><th>From</th><th>Download</th><th>Upload</th><th>Ping</th><th>Jitter</th><th>Loss</th><th title="Bufferbloat: extra latency while the line is busy">Load</th><th>Server</th><th></th></tr></thead><tbody>${body}</tbody></table>` : (SH.rows === null ? '<div class="ux-empty">Loading…</div>' : empty)}
<style>.ux-st{width:100%;border-collapse:collapse;font-size:13px}.ux-st th{text-align:left;font-weight:500;color:#8b8e94;padding:4px 8px;border-bottom:1px solid #2c2f33}
.ux-st td{padding:5px 8px;border-bottom:1px solid #22252a;white-space:nowrap}</style>`);
}

async function shLoad() {
  try {
    const r = await fetch(SH_URL, { cache: 'no-store' });
    SH.rows = (await r.json()).history || [];
    SH.err = null;
  } catch (e) {
    SH.err = 'unreachable';
    if (SH.rows === null) SH.rows = [];
  }
  SH.at = Date.now();
  shDraw();
}
shDraw();
if (Date.now() - SH.at > 50000) shLoad();

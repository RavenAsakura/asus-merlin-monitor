// "Meshing" equivalent: signal between the router and its Wi-Fi stations, with a
// client selector (All = average of associated stations).
// Refs: A avg RSSI, B associated count, C weakest RSSI, D RSSI per client (name, band)
const avgAll = one('A'), nAll = one('B'), worst = one('C');
const per = rows('D').map((r) => ({ name: r.name, band: r.band, v: num(r.v) }))
  .filter((r) => r.name && r.v !== null).sort((a, b) => b.v - a.v);
const lo = -85, hi = -40;
const box = (inner, label, sub) => `<div style="display:flex;flex-direction:column;align-items:center;gap:4px;width:120px">` +
  `<div style="width:46px;height:46px;border-radius:9px;background:#2a2d32;border:1px solid #3a3d42;display:flex;align-items:center;justify-content:center">${inner}</div>` +
  `<div style="font-size:13.5px;text-align:center;max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(label)}">${esc(label)}</div>` +
  (sub ? `<div class="mut" style="font-size:12px;margin-top:-4px">${esc(sub)}</div>` : '') + `</div>`;
const tick = (v) => `<span style="position:absolute;left:${((v - lo) / (hi - lo)) * 100}%;transform:translateX(-50%)">${v}</span>`;
const WIFI_ICON = '<svg width="26" height="26" viewBox="0 0 30 30" fill="none" stroke="#c9d6ea" stroke-width="1.8" stroke-linecap="round">' +
  '<path d="M4 12.5a16 16 0 0 1 22 0"/><path d="M8.2 16.6a10 10 0 0 1 13.6 0"/><path d="M12.4 20.7a4 4 0 0 1 5.2 0"/>' +
  '<circle cx="15" cy="24" r="1.3" fill="#c9d6ea" stroke="none"/></svg>';
const KEY = '__asus_signal_sel';
const W = typeof window !== 'undefined' ? window : {};
let sel = W[KEY] || 'all';
if (sel !== 'all' && !per.some((p) => p.name === sel)) sel = 'all';

function draw() {
  const cur = sel === 'all' ? null : per.find((p) => p.name === sel);
  const v = cur ? cur.v : avgAll;
  const pos = v === null ? null : Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100));
  const [q, cls] = quality(v);
  const opts = [`<option value="all"${sel === 'all' ? ' selected' : ''}>All Wi-Fi clients (avg)</option>`]
    .concat(per.map((p) => `<option value="${esc(p.name)}"${p.name === sel ? ' selected' : ''}>${esc(p.name)} · ${esc(bandTxt(p.band))} · ${Math.round(p.v)} dBm</option>`)).join('');
  const right = cur ? box(devIcon(cur.name, 26), cur.name, bandTxt(cur.band))
    : box(WIFI_ICON, (nAll === null ? '–' : nAll) + ' Wi-Fi clients', worst === null ? '' : 'weakest ' + Math.round(worst) + ' dBm');
  render(`
<div class="ux-h"><h3>Signal Quality</h3>
  <select class="ux-sel" title="Choose a client">${opts}</select></div>
<div style="display:flex;align-items:center;justify-content:center;gap:24px;margin-top:0">
  ${box(routerSvg(42), 'RT-BE92U')}
  <div style="flex:1;max-width:260px">
    <div style="position:relative;height:18px;font-size:13.5px">${pos === null ? '' : `<span style="position:absolute;left:${pos}%;transform:translateX(-50%);white-space:nowrap">${Math.round(v)} dBm</span>`}</div>
    <div style="position:relative;height:9px;border-radius:5px;background:linear-gradient(90deg,#f5a623 0%,#e9c53a 35%,#7fcf4a 65%,#39c45b 100%);margin-top:4px">
      ${pos === null ? '' : `<span style="position:absolute;left:${pos}%;top:50%;width:15px;height:15px;border-radius:50%;background:#fff;border:3px solid #3a3d42;transform:translate(-50%,-50%)"></span>`}
    </div>
    <div style="position:relative;height:18px;margin-top:7px;font-size:13px;color:#c9cbcf"><span style="position:absolute;left:0">Poor</span>${tick(-75)}${tick(-65)}${tick(-55)}<span style="position:absolute;right:0">Good</span></div>
    <div class="${cls}" style="text-align:center;font-size:13.5px;margin-top:2px">${q}</div>
  </div>
  ${right}
</div>
<style>.ux-sel{background:#181b1f;color:#e4e6eb;border:1px solid #3a3d42;border-radius:6px;padding:3px 8px;font-size:13px;max-width:230px;cursor:pointer}</style>`);
  const s = context.element.querySelector ? context.element.querySelector('.ux-sel') : null;
  if (s) s.addEventListener('change', (e) => { sel = e.target.value; W[KEY] = sel; draw(); });
}
draw();

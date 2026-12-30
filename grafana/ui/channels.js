// "Active Channels": per band, only the channels in use (primary highlighted, bonded block beside it). Refs: A radio info (radio, band, channel, width_mhz), B busy ratio by radio
const radios = rows('A');
const busy = {};
rows('B').forEach((r) => { busy[r.radio] = num(r.v); });
function bonded(band, ch, width) {
  const n = Math.max(1, Math.round(width / 20));
  if (band === '2.4GHz' || n === 1) return [ch];
  let base = 1;
  if (band === '5GHz') base = ch >= 149 ? 149 : ch >= 100 ? 100 : 36;
  const start = base + Math.floor((ch - base) / (4 * n)) * 4 * n;
  return Array.from({ length: n }, (_, i) => start + 4 * i);
}
const order = ['2.4GHz', '5GHz', '6GHz'];
// Only the channels in use: the primary one and the 20 MHz channels bonded with it (no empty band plan).
const groups = order.map((band) => {
  const r = radios.find((x) => x.band === band);
  const ch = r ? Number(r.channel) : null, w = r ? Number(r.width_mhz) : 20;
  const used = ch ? bonded(band, ch, w).sort((a, b) => a - b) : [];
  if (ch && !used.includes(ch)) used.push(ch);
  const cells = used.map((c) => {
    const col = c === ch ? '#39c45b' : '#1f7a3c';
    return `<div style="flex:none;width:34px;text-align:center"><div style="height:4px;background:${col};margin:0 1px"></div>` +
      `<div style="font-size:12.5px;margin-top:9px;color:${c === ch ? '#ffffff' : '#c9cbcf'};font-weight:${c === ch ? 600 : 400}">${c}</div></div>`;
  }).join('');
  const b = r ? busy[r.radio] : null;
  const head = `${bandTxt(band)}${ch ? ` <span class="mut">· Ch ${ch} · ${w} MHz${b === null || b === undefined ? '' : ' · ' + Math.round(b * 100) + '% busy'}</span>` : ' <span class="mut">· off</span>'}`;
  return `<div style="flex:1;min-width:0"><div style="font-size:13.5px;margin-bottom:10px;white-space:nowrap">${head}</div><div style="display:flex">${cells}</div></div>`;
}).join('<div style="width:26px;flex:none"></div>');
render(`<div class="ux-h"><h3>Active Channels</h3></div><div style="display:flex;align-items:flex-start">${groups}</div>`);

// Pages and side panels of the console app (everything except Settings, which lives in settings.js).
function uPages() {
  const { esc, fmtBytes, fmtBps, fmtDur, ago, fmtTime, fmtDate, pct, clamp, sum, by, Q, QS, QR, one, chart, donut, strip, bar, pill, dot, ic, C, expColor, bandColor, KIND_LABEL } = U;
  const S = U.S;
  const nCl = (n) => `${n} client${n === 1 ? '' : 's'}`;
  const seg = (page, key, opts, cur, cls = '') => `<div class="u-seg ${cls}">${opts.map(([v, l]) => `<a class="${String(cur) === String(v) ? 'on' : ''}" data-act="set:${page}:${key}:${esc(v)}">${esc(l)}</a>`).join('')}</div>`;
  const ranges = (page, key = 'range', cur = '1D', list = ['1H', '1D', '1W', '1M']) => seg(page, key, list.map((r) => [r, r]), cur);
  const expCell = (e) => (e == null ? '<span class="u-mut3">—</span>' : `<span class="u-exp">${bar(e / 100, expColor(e), 46)}<span style="color:${expColor(e)}">${e}%</span></span>`);
  const ud = (d, u) => `<span class="u-ud"><span class="d">↓ ${fmtBps(d)}</span><span class="u">↑ ${fmtBps(u)}</span></span>`;
  // WAN activity refreshed live (every 5 s) by the core loop, like the ASUS web UI
  const udW = (d, u) => ud(d, u).replace('class="u-ud"', 'class="u-ud" data-live="wan"');
  const conLabel = (c) => (c.medium === 'wifi' ? `${c.ssid || 'WiFi'}${c.band ? ' · ' + U.BAND_CH[c.band] : ''}` : c.medium === 'wired' ? 'Wired' : c.medium === 'offline' ? 'Offline' : 'LAN (link unknown)');
  const netLabel = (c) => (c.guest ? `${U.guest.name} (${U.guest.br})` : c.network ? 'Default (br0)' : '—');
  const sigTxt = (r) => (r == null ? '—' : `${Math.round(r)} dBm`);
  const sigColor = (r) => (r == null ? C.grey : r >= -60 ? C.green : r >= -72 ? C.yellow : C.red);
  const host = (m) => m.info.model || 'RT-BE92U';
  const fwName = (m) => (m.info.firmware ? `ASUSWRT-Merlin ${m.info.firmware.replace(/_/g, ' ')}` : 'ASUSWRT');
  const wanIsUp = (m) => m.wanUp === 1;
  // alert rule texts are Go templates; show the label they refer to instead of the raw {{ ... }}
  const untpl = (t) => String(t || '').replace(/\{\{\s*\$labels\.([a-zA-Z_]+)\s*\}\}/g, '‹$1›').replace(/\{\{\s*\$values\.[A-Za-z0-9_]+\.Value[^}]*\}\}/g, '‹value›').replace(/\{\{[^}]*\}\}/g, '…');
  const legend = (ss) => `<div class="u-legend" style="margin-top:8px">${ss.map((x) => `<span><i style="background:${x.color}${x.dash ? ';opacity:.55' : ''}"></i>${esc(x.name)}</span>`).join('')}</div>`;
  const empty = (t, h = 120) => `<div class="u-empty" style="height:${h}px">${esc(t)}</div>`;
  const bucket = (pts, n) => {   // series -> n slots of min value (status strips)
    if (!pts.length) return Array(n).fill(null);
    const t0 = pts[0][0], t1 = pts[pts.length - 1][0], span = (t1 - t0) || 1, out = Array(n).fill(null);
    pts.forEach(([t, v]) => { const i = Math.min(n - 1, Math.floor(((t - t0) / span) * n)); out[i] = out[i] == null ? v : Math.min(out[i], v); });
    return out;
  };
  const rangeSec = (r) => (U.RANGES[r] || U.RANGES['1D']).s;
  const promDur = (r) => ({ '1H': '1h', '1D': '24h', '1W': '7d', '1M': '30d' }[r] || '24h');

  // ================================================================== DASHBOARD
  U.pages.dashboard = async () => {
    const st = S('dashboard'), range = st.range || '1D', tab = st.tab || 'overview', dur = promDur(range === '1M' ? '1W' : range);
    const m = await U.core();
    const [act, cl, health, appsD, appsU, wexp, wcnt, conn24, dnsA, blocked, malBlocked, wanDay, wanRange, dsk] = await Promise.all([
      Promise.all([QR('rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8', range), QR('rate(node_network_transmit_bytes_total{device="eth0"}[5m]) * 8', range)]),
      st.clients ? QR('count(asus_router_client_info)', range) : Promise.resolve([]),
      QR('min_over_time(asus_router_wan_connected[5m])', '1D'),
      QS(`topk(12, sum by (app) (increase(asus_router_app_receive_bytes_total[${dur}])))`, undefined, 120000),
      QS(`sum by (app) (increase(asus_router_app_transmit_bytes_total[${dur}]))`, undefined, 120000),
      QR(U.EXP_Q, range),
      QR('count(asus_router_wifi_client_rssi_dbm)', range),
      QS('sum by (event) (increase(asus_router_wifi_events_total[24h]))', undefined, 120000),
      QS('sum by (answer) (asus_router_pihole_queries_5m)'),
      QS('sum(asus_router_pihole_list_blocked_24h)', undefined, 60000),
      QS(`sum(asus_router_pihole_list_blocked_24h{list=~"${U.THREAT_LISTS}"})`, undefined, 60000),
      QS('increase(node_network_receive_bytes_total{device="eth0"}[24h]) + increase(node_network_transmit_bytes_total{device="eth0"}[24h])', undefined, 120000),
      QS(`sum(increase(node_network_receive_bytes_total{device="eth0"}[${promDur(range)}]) + increase(node_network_transmit_bytes_total{device="eth0"}[${promDur(range)}]))`, undefined, 120000),
      // SSD summary for the Storage section (one query per value, cached like the other slow series)
      Promise.all(['asus_router_usb_smart_passed', 'asus_router_usb_disk_temperature_celsius', 'asus_router_usb_disk_percentage_used', 'asus_router_usb_disk_info',
        'node_filesystem_size_bytes{mountpoint="/tmp/mnt/asus"}', 'node_filesystem_free_bytes{mountpoint="/tmp/mnt/asus"}', 'asus_router_backup_last_success_timestamp_seconds{kind="daily"}', 'asus_router_usb_disk_critical_warning', 'asus_router_usb_disk_media_errors_total',
        'asus_router_usb_disk_available_spare_percent', 'asus_router_usb_disk_available_spare_threshold_percent'].map((x) => QS(x, undefined, 60000))),
    ]);
    const hv = (health[0] || { p: [] }).p, hb = bucket(hv, 48), upPct = hv.length ? sum(hv.map((p) => p[1])) / hv.length : null;
    const downT = (act[0][0] || { p: [] }).p, upT = (act[1][0] || { p: [] }).p;
    // same counter and method as the ISP Performance total, so both figures agree
    const totAct = one(wanRange);
    // ---------- left column
    const wifiN = m.wifi.length, otherN = m.clients.length - wifiN, portsUp = m.ports.filter((p) => p.up).length;
    const st0 = m.st, lastSt = st0.timestamp_seconds ? st0.timestamp_seconds * 1000 : null;
    const lat = m.ping.map((p) => `<span title="${esc(p.target)}">${ic('globe', 14)}${esc(p.name)} <b>${p.rtt != null ? Math.round(p.rtt * 1000) + ' ms' : '—'}</b></span>`).join('');
    const sp = U.speed || {};
    const left = `<aside class="u-dl">
      <section><div class="u-gw">${U.routerImg(46)}<h2><a data-act="open:device:router">${esc(host(m))}</a></h2>
        <div class="u-mut" style="font-size:12px">${esc(fwName(m))}</div>
        <div class="u-cnt" title="Ports up · Radios · WiFi clients · Other clients"><span>${ic('ports', 16)}${portsUp}</span><em></em><span>${ic('radios', 16)}${m.radios.filter((r) => r.up).length}</span><em></em><span>${ic('wifi', 16)}${wifiN}</span><em></em><span>${ic('clients', 16)}${otherN}</span></div></div></section>
      <section><div class="u-kv">
        <span>WAN IP (Port W0)</span><span title="Public ${esc(m.wan.public_ip || '')}">${esc(m.wan.ip || '—')}</span>
        <span>Public IP</span><span>${esc(m.wan.public_ip || '—')}</span>
        <span>Gateway IP</span><span>${esc(m.info.lan_ip || '—')}</span>
        <span>System Uptime</span><span>${fmtDur(m.uptime)}</span></div></section>
      <section><div class="u-kv">
        <span>Internet</span><span class="u-lnk">${esc(m.isp || (wanIsUp(m) ? 'Connected' : 'Disconnected'))}</span>
        <span>Uptime</span><span style="color:${upPct == null ? 'inherit' : upPct >= 0.999 ? C.green : upPct >= 0.98 ? C.yellow : C.red}">${upPct == null ? '—' : (upPct * 100).toFixed(upPct >= 0.9995 ? 0 : 1) + '%'}</span>
        <span>Monthly Data Usage</span><span>${fmtBytes((m.monthWan.download || 0) + (m.monthWan.upload || 0))}</span>
        </div><div class="u-row" style="justify-content:space-between;margin-top:7px"><span class="u-mut">Activity</span>${udW(m.wanRx, m.wanTx)}</div>
        <div class="u-lat" style="margin-top:12px">${lat}</div></section>
      <section><div class="u-sh" style="margin-bottom:8px"><h3>Internet Health</h3></div>${strip(hb, 7)}
        <div class="u-row u-mut3" style="font-size:11px;margin-top:5px"><span>${fmtTime(Date.now() - 86400000)}</span><span style="margin-left:auto">Now</span></div>
        <a class="u-lnk" style="font-size:12.5px;display:inline-block;margin-top:8px" data-act="set:insights:tab:internet" data-nav="insights">Internet Quality</a></section>
      <section><div class="u-sh" style="margin-bottom:6px"><h3>Speed Test</h3><span class="u-sp"></span>${speedBtn()}</div>
        ${lastSt ? `<div class="u-row" style="justify-content:space-between"><span class="u-mut" style="font-size:12px">${esc(fmtTime(lastSt, true))}</span><span class="u-ud" style="flex-direction:column;gap:0;text-align:right"><span class="d">↓ ${fmtBps(st0.download_bps)}</span><span class="u">↑ ${fmtBps(st0.upload_bps)}</span></span></div>
        <div class="u-mut3" style="font-size:11.5px;margin-top:4px">${esc(m.stInfo.server || '')}${st0.latency_seconds != null ? ' · ' + Math.round(st0.latency_seconds * 1000) + ' ms' : ''}</div>` : '<div class="u-mut">No speed test yet</div>'}
        ${sp.msg ? `<div class="u-mut" style="font-size:12px;margin-top:6px">${esc(sp.msg)}</div>` : ''}</section>
      <section><div class="u-sh" style="margin-bottom:8px"><h3>${ic('shield', 16)}CyberSecure</h3><span class="u-sp"></span><a class="u-lnk" style="font-size:12px" data-act="set:settings:sec:security" data-nav="settings">Settings</a></div>
        <div class="u-kv"><span>Intrusion Prevention</span><span>${m.ai.ips ? pill('On', C.green) : pill('Off', C.grey)}</span>
        <span>Malicious Sites${!m.ai.malicious_sites && malOn(m) ? ' (Pi-hole)' : ''}</span><span title="${esc(malTitle(m) + (malOn(m) && !m.ai.malicious_sites ? '. ' + MAL_NOTE : ''))}">${!malOn(m) ? pill('Off', C.grey) : m.ai.malicious_sites ? pill('On', C.green) : fmtNum(one(malBlocked) || 0) + ' / 24h'}</span>
        <span>Ad Blocking (Pi-hole)</span><span title="Queries blocked by Pi-hole in the last 24 hours">${fmtNum(one(blocked))} / 24h</span></div></section>
      <section><div class="u-sh" style="margin-bottom:8px"><h3>WiFi</h3><span class="u-sp"></span><a class="u-lnk" style="font-size:12px" data-act="set:settings:sec:wifi" data-nav="settings">Settings</a></div>
        ${m.radios.map((r) => `<div class="u-row" style="justify-content:space-between;margin:4px 0"><span>${dot(bandColor(r.band))} ${esc(r.label)}</span><span class="u-mut">Ch ${esc(r.channel || '—')} · ${r.width || '—'} MHz · ${nCl(r.clients.length)}</span></div>`).join('')}</section>
      ${storageBox(dsk)}
    </aside>`;
    // ---------- right column
    const tabs = `<div class="u-seg">${[['overview', 'Overview'], ['wifi', 'WiFi'], ['flows', 'Flows']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="${k === 'flows' ? 'set:insights:tab:flows' : 'set:dashboard:tab:' + k}" ${k === 'flows' ? 'data-nav="insights"' : ''}>${l}</a>`).join('')}</div>`;
    const actChart = chart([
      { name: 'Download', color: C.down, p: downT },
      { name: 'Upload', color: C.up, p: upT, fill: 0.18 },
    ].concat(cl.length ? [{ name: 'Clients', color: '#8a8d94', p: cl[0].p, right: true, fmt: (v) => Math.round(v) }] : []), { h: 230, fmt: (v) => U.fmtShort(v) + 'bps', rightFmt: cl.length ? (v) => Math.round(v) : null, rint: true });
    const head = `<section><div class="u-sh">${tabs}<span class="u-sp"></span>
      <span class="u-mut" style="display:flex;align-items:center;gap:6px">${dot(C.down)}Internet Activity <b style="color:var(--tx)">${fmtBytes(totAct)}</b></span>
      <a class="u-row u-mut" data-act="set:dashboard:clients:__toggle" style="gap:6px"><span class="u-cb ${st.clients ? 'on' : ''}"></span>Clients</a>
      ${ranges('dashboard', 'range', range)}</div>${tab === 'wifi' ? wifiTab(m, wexp, wcnt, range) : actChart}</section>`;
    const isp = `<section style="padding-top:12px;padding-bottom:12px"><a class="u-row" data-act="set:insights:tab:internet" data-nav="insights">${strip(hb, 6).replace('class="u-strip"', 'class="u-strip" style="flex:1;height:6px"')}</a>
      <div class="u-row" style="margin-top:8px"><span class="u-mut">ISP Performance</span><span>Uptime <b style="color:${C.green}">${upPct == null ? '—' : (upPct * 100).toFixed(1) + '%'}</b></span><span class="u-sp" style="flex:1"></span><span class="u-mut3" style="font-size:12px">${fmtBytes(one(wanDay))} in the last 24h</span>${ic('chevron', 16, 'u-mut3')}</div></section>`;
    // traffic overview
    const upBy = {}; appsU.forEach((r) => { upBy[r.m.app] = r.v; });
    const apps = appsD.map((r) => ({ app: r.m.app, d: r.v, u: upBy[r.m.app] || 0 })).map((a) => ({ ...a, t: a.d + a.u })).sort(by('t')).slice(0, 5);
    const allApps = sum(appsD.map((r) => r.v)) + sum(appsU.map((r) => r.v));
    const appRows = apps.map((a, i) => `<span>${dot(C.series[i])}</span><span>${esc(appName(a.app))}</span><span style="color:${C.down}">${fmtBytes(a.d)}</span><span style="color:${C.up}">${fmtBytes(a.u)}</span><span>${fmtBytes(a.t)}</span>`).join('');
    const traffic = `<section><div class="u-sh"><h3>Traffic Overview</h3><span class="u-sp"></span><span class="u-ud"><span class="d">↓ ${fmtBytes(sum(appsD.map((r) => r.v)))}</span><span class="u">↑ ${fmtBytes(sum(appsU.map((r) => r.v)))}</span></span><a class="u-lnk" style="font-size:12.5px" data-act="set:insights:tab:traffic" data-nav="insights">View all Traffic</a></div>
      <div class="u-row" style="gap:26px;align-items:center">${donut(apps.map((a, i) => ({ v: a.t, color: C.series[i], name: appName(a.app) })).concat([{ v: Math.max(0, allApps - sum(apps.map((a) => a.t))), color: '#7e8188', name: 'Other' }]), 150, 14, `Identified Traffic<b>${fmtBytes(allApps)}</b>`)}
      <div class="u-mini" style="flex:1"><span class="h"></span><span class="h">Title</span><span class="h">Down</span><span class="h">Up</span><span class="h">Traffic</span>${appRows || '<span></span><span class="u-mut">No application data</span><span></span><span></span><span></span>'}</div></div></section>`;
    // client device types
    const ctab = st.ctype || 'all', pool = m.clients.filter((c) => ctab === 'all' || (ctab === 'wireless' && c.medium === 'wifi') || (ctab === 'wired' && c.medium === 'wired') || (ctab === 'guest' && c.guest));
    const tot = sum(pool.map((c) => (c.down || 0) + (c.up || 0))) || 1, kinds = {};
    pool.forEach((c) => { const k = (kinds[c.kind] = kinds[c.kind] || { n: 0, a: 0, e: [] }); k.n++; k.a += (c.down || 0) + (c.up || 0); if (c.exp != null) k.e.push(c.exp); });
    const kl = Object.entries(kinds).sort((a, b) => b[1].n - a[1].n).slice(0, 5);
    const types = `<section><div class="u-sh"><h3>Client Device Types</h3><span class="u-sp"></span>${seg('dashboard', 'ctype', [['all', 'All'], ['wired', 'Wired'], ['wireless', 'Wireless'], ['guest', 'Guest']], ctab, 'blue')}<a class="u-lnk" style="font-size:12.5px" data-nav="clients">View all Clients</a></div>
      <div class="u-row" style="gap:26px">${donut(kl.map(([k, v], i) => ({ v: v.n, color: ['#4fb3ff', '#3e8eff', '#2f6fd0', '#7cc4ff', '#1f4f99'][i], name: KIND_LABEL[k] })), 150, 14, `Total Clients<b>${pool.length}</b>`)}
      <div class="u-mini" style="flex:1;grid-template-columns:auto 1fr 110px auto auto"><span class="h"></span><span class="h">Type</span><span class="h on">Activity</span><span class="h">Experience</span><span class="h">Total</span>
      ${kl.map(([k, v], i) => `<span>${dot(['#4fb3ff', '#3e8eff', '#2f6fd0', '#7cc4ff', '#1f4f99'][i])}</span><span class="u-row" style="gap:6px">${ic(k, 15)}${esc(KIND_LABEL[k])}</span><span>${bar(v.a / tot, C.blue, 100)}</span><span style="color:${expColor(v.e.length ? sum(v.e) / v.e.length : null)}">${v.e.length ? Math.round(sum(v.e) / v.e.length) + '%' : '—'}</span><span>${v.n}</span>`).join('') || '<span></span><span class="u-mut">No clients</span><span></span><span></span><span></span>'}</div></div></section>`;
    // most active
    const topC = m.clients.slice().sort((a, b) => ((b.down || 0) + (b.up || 0)) - ((a.down || 0) + (a.up || 0))).slice(0, 8);
    const most = `<div class="u-split" style="border-bottom:1px solid var(--line)"><section><div class="u-sh"><h3>Most Active Access Points</h3><span class="u-sp"></span><a class="u-lnk" style="font-size:12.5px" data-nav="devices">View all Devices</a></div>
      <div class="u-tiles">${m.radios.slice().sort((a, b) => b.clients.length - a.clients.length).map((r) => `<a class="u-tile" data-act="open:radio:${esc(r.radio)}">${U.avatar('radios', 40, bandColor(r.band))}<span>${esc(host(m))}</span><span class="u-mut3">${esc(r.label)} · ${r.clients.length}</span></a>`).join('')}</div></section>
      <section><div class="u-sh"><h3>Most Active Clients</h3><span class="u-sp"></span><a class="u-lnk" style="font-size:12.5px" data-nav="clients">View all Clients</a></div>
      <div class="u-tiles">${topC.map((c) => `<a class="u-tile" data-act="open:client:${esc(c.mac)}" title="${esc(c.name)} · ↓ ${fmtBps(c.down)} ↑ ${fmtBps(c.up)}">${U.avatar(c.kind, 40)}<span>${esc(c.name)}</span></a>`).join('') || '<span class="u-mut">No active clients</span>'}</div></section></div>`;
    // wireless clients + experience
    const wl = `<section><div class="u-sh"><h3>Wireless Clients</h3><span class="u-mut" style="font-size:12px"><b style="color:${C.green}">${wifiN} Now</b> / ${m.clients.length + m.offline.filter((o) => Date.now() / 1000 - o.last < 86400).length} Total (24h)</span><span class="u-sp"></span>
      <span class="u-mut" style="font-size:12px">WiFi Experience <b style="color:${expColor(avgExp(m.wifi))}">${avgExp(m.wifi) == null ? '—' : avgExp(m.wifi) + '% Now'}</b></span></div>
      ${chart([{ name: 'Wireless clients', color: '#3a73c4', p: (wcnt[0] || { p: [] }).p, op: 0.75 }, { name: 'WiFi Experience', color: C.green, p: (wexp[0] || { p: [] }).p, right: true, fmt: (v) => Math.round(v) + '%' }], { h: 170, bars: true, int: true, fmt: (v) => Math.round(v), rightFmt: (v) => Math.round(v) + '%', rmax: 100 })}</section>`;
    // retries + connectivity + density
    const band = st.rband || 'all', rc = m.wifi.filter((c) => band === 'all' || c.band === band);
    const bk = [0.3, 0.25, 0.2, 0.15, 0.1, 0.05, 0].map((t, i, a) => rc.filter((c) => c.retry != null && c.retry >= t && (i === 0 || c.retry < a[i - 1])).length);
    const ev = {}; conn24.forEach((r) => { ev[r.m.event] = r.v; });
    const assoc = ev.connect != null ? ev.connect / ((ev.connect || 0) + (ev.mlo_assoc_fail || 0) || 1) : null;
    const dnsT = sum(dnsA.map((r) => r.v)), dnsBad = sum(dnsA.filter((r) => /fail|error|servfail|refused/i.test(r.m.answer)).map((r) => r.v));
    const conn = [['Association', assoc], ['Authentication', null], ['DHCP', m.clients.length ? m.clients.filter((c) => c.ip).length / m.clients.length : null], ['DNS', dnsT ? 1 - dnsBad / dnsT : null]];
    const dens = m.wifi.filter((c) => c.rssi != null);
    const bottom = `<section><div class="u-grid2" style="gap:30px"><div><div class="u-sh"><h3>AP Radio TX Retries</h3><span class="u-sp"></span>${seg('dashboard', 'rband', [['all', 'All'], ['2.4GHz', '2.4 GHz'], ['5GHz', '5 GHz'], ['6GHz', '6 GHz']], band)}</div>
      <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:3px">${bk.map((n, i) => `<div style="height:22px;border-radius:3px;display:flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:600;background:${n ? ['#5a2226', '#5a3a22', '#5a4c22', '#3c5a22', '#245a32', '#1f7a3d', '#21944a'][i] : 'var(--seg)'};color:${n ? '#fff' : 'transparent'}">${n || ''}</div>`).join('')}</div>
      <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:3px;margin-top:4px" class="u-mut3">${['30%+', '25%', '20%', '15%', '10%', '5%', '0%'].map((l) => `<span style="font-size:11px;text-align:center">${l}</span>`).join('')}</div></div>
      <div><div class="u-sh"><h3>WiFi Connectivity</h3><span class="u-mut" style="font-size:12px">Success <b style="color:${C.green}">${assoc == null ? '—' : pct(assoc)}</b></span></div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px">${conn.map(([l, v]) => `<div><div class="u-mut" style="font-size:12px;margin-bottom:5px">${l}</div><div style="height:4px;border-radius:2px;background:${v == null ? 'var(--track)' : v >= 0.98 ? C.green : v >= 0.9 ? C.yellow : C.red}"></div><div style="font-size:12px;margin-top:5px;color:${v == null ? 'var(--tx3)' : C.green}">${v == null ? 'Not reported' : pct(v, v < 1 ? 1 : 0)}</div></div>`).join('')}</div></div></div>
      <div style="margin-top:22px"><div class="u-sh"><h3>WiFi Signal Density</h3><span class="u-mut" style="font-size:12px">${dens.length} wireless clients by signal strength</span></div>
      <div style="position:relative;height:44px"><div style="position:absolute;left:0;right:0;top:26px;height:5px;border-radius:3px;background:linear-gradient(90deg,#f0525a,#f5b43d 35%,#9bd35a 65%,#38cc65)"></div>
      ${dens.map((c) => `<a data-act="open:client:${esc(c.mac)}" title="${esc(c.name)} ${Math.round(c.rssi)} dBm" style="position:absolute;top:8px;left:calc(${clamp((c.rssi + 90) / 60, 0, 1) * 100}% - 9px);width:18px;height:18px;border-radius:50%;border:1.5px solid ${sigColor(c.rssi)};background:var(--card)"></a>`).join('')}</div>
      <div class="u-row u-mut3" style="justify-content:space-between;font-size:11px">${[-90, -80, -70, -60, -50, -40, -30].map((v) => `<span>${v}</span>`).join('')}</div></div></section>`;
    return `<div class="u-dash">${left}<div class="u-dr">${head}${isp}<div class="u-split" style="border-bottom:1px solid var(--line)">${traffic.replace('<section>', '<section>')}${types}</div>${most}${wl}${bottom}</div></div>`;
  };
  // Malicious site blocking: ASUS AiProtection when it is on, otherwise Pi-hole with a list that covers malware/phishing
  const malOn = (m) => !!m.ai.malicious_sites || m.dnsProt.mal.length > 0;
  const malTitle = (m) => (m.ai.malicious_sites ? 'ASUS AiProtection malicious sites blocking' : m.dnsProt.mal.length ? `Pi-hole DNS block lists with phishing and malware domains: ${m.dnsProt.mal.map((l) => l.name).join(', ')}` : 'Off in AiProtection and no Pi-hole malware list enabled');
  // Pi-hole credits each blocked query to ONE list; threat domains that are also on Pro++/OISD are credited there
  const MAL_NOTE = 'Count = queries blocked in the last 24 h by the threat lists (HaGeZi TIF, DynDNS, Phishing Army). Pi-hole credits each block to one list, so threat domains that are also on Pro++ or OISD are counted there: this is a minimum';
  U.malOn = malOn; U.malTitle = malTitle; U.MAL_NOTE = MAL_NOTE;
  const EXP_LBL = { phy: 'PHY rate', retries: 'TX retries', disconnects: 'disconnects' };
  const avgExp = (l) => { const e = l.map((c) => c.exp).filter((x) => x != null); return e.length ? Math.round(sum(e) / e.length) : null; };
  const fmtNum = (v) => (v == null ? '—' : v >= 1e6 ? (v / 1e6).toFixed(1) + 'M' : v >= 1e4 ? (v / 1e3).toFixed(1) + 'K' : Math.round(v).toLocaleString('en-US'));
  U.fmtNum = fmtNum;
  const APPN = { youtube: 'YouTube', others: 'Others', 'TLS/SSL': 'SSL/TLS', netflix: 'Netflix', google: 'Google', facebook: 'Facebook', instagram: 'Instagram', whatsapp: 'WhatsApp', tiktok: 'TikTok', spotify: 'Spotify', apple: 'Apple', microsoft: 'Microsoft', amazon: 'Amazon', disney: 'Disney+' };
  const appName = (a) => APPN[a] || (a ? a.charAt(0).toUpperCase() + a.slice(1) : 'Unknown');
  U.appName = appName;
  // Drive status as UniFi consoles name it (help.ui.com "Understanding Drive and Storage Health"): at risk when the drive's
  // SMART says failed, a critical warning is set or the spare area is exhausted; failure detected on uncorrectable media
  // errors (bad blocks) or an SSD past 70% of its rated endurance; otherwise optimal.
  U.driveStatus = (x) => {
    // UniFi lists SMART failures, bad sectors / uncorrectable errors and SSDs at 70% of their rated life as "Drive Failure
    // Detected"; the NVMe critical-warning flags and a spare area at or below its threshold are treated as high risk.
    const risk = (x.crit != null && x.crit > 0) || (x.spare != null && x.spareT != null && x.spare <= x.spareT);
    const fail = x.smart === 0 || (x.media != null && x.media > 0) || (x.used != null && x.used >= 70);
    return x.smart == null && x.used == null ? { label: 'Unknown', color: C.grey } : risk ? { label: 'Drive at Risk of Failure', short: 'At Risk', color: C.red }
      : fail ? { label: 'Drive Failure Detected', short: 'Failure Detected', color: C.yellow } : { label: 'Optimal', short: 'Optimal', color: C.green };
  };
  function storageBox(dsk) {   // left-column summary of the external SSD, links to the Storage page
    const v = (i) => (dsk[i] && dsk[i][0] ? dsk[i][0].v : null), info = (dsk[3] && dsk[3][0] || {}).m || {};
    if (!dsk[3] || !dsk[3].length) return '';
    const size = v(4), used = size != null && v(5) != null ? size - v(5) : null, t = v(1), ok = v(0);
    return `<section><div class="u-sh" style="margin-bottom:8px"><h3>${ic('storage', 16)}Storage</h3><span class="u-sp"></span><a class="u-lnk" style="font-size:12px" data-nav="storage">View</a></div>
      <div class="u-mut" style="font-size:12px;margin-bottom:6px">${esc(`${info.vendor || ''} ${info.model || ''}`.trim() || 'External disk')}</div>
      ${size ? `<div class="u-row" style="gap:8px">${bar(used / size, used / size >= 0.9 ? C.red : used / size >= 0.75 ? C.yellow : C.blue, 150)}<span class="u-mut" style="font-size:12px;margin-left:auto">${fmtBytes(used)} / ${fmtBytes(size)}</span></div>` : ''}
      <div class="u-kv" style="margin-top:8px"><span>Health</span><span>${(() => { const hs = U.driveStatus({ smart: ok, used: v(2), crit: v(7), media: v(8), spare: v(9), spareT: v(10) }); return pill(hs.short || hs.label, hs.color); })()}</span>
      <span>Temperature</span><span style="color:${t == null ? 'inherit' : t >= 70 ? C.red : t >= 60 ? C.yellow : 'inherit'}">${t == null ? '—' : Math.round(t) + ' °C'}</span>
      <span>Endurance Used</span><span>${v(2) == null ? '—' : v(2) + '%'}</span><span>Last Backup</span><span>${v(6) ? esc(ago(v(6))) : '—'}</span></div></section>`;
  }
  function wifiTab(m, wexp, wcnt, range) {
    const rows = m.radios.map((r) => `<div class="u-card" style="padding:12px 14px"><div class="u-row"><b>${dot(bandColor(r.band))} ${esc(r.label)}</b><span class="u-sp" style="flex:1"></span>${pill(r.up ? 'Online' : 'Off', r.up ? C.green : C.grey)}</div>
      <div class="u-kv" style="margin-top:10px"><span>Channel</span><span>${esc(r.chanspec || r.channel)}</span><span>Width</span><span>${r.width || '—'} MHz</span><span>Utilization</span><span>${r.busy == null ? '—' : pct(r.busy)}</span><span>Clients</span><span>${r.clients.length}</span><span>Experience</span><span style="color:${expColor(r.exp)}">${r.exp == null ? '—' : r.exp + '%'}</span></div></div>`).join('');
    return `<div class="u-grid3" style="margin-bottom:14px">${rows}</div>${chart([{ name: 'WiFi Experience', color: C.green, p: (wexp[0] || { p: [] }).p }, { name: 'Wireless clients', color: C.blue, p: (wcnt[0] || { p: [] }).p, right: true, area: false, fmt: (v) => Math.round(v) }], { h: 150, max: 100, fmt: (v) => Math.round(v) + '%', rightFmt: (v) => Math.round(v), rint: true })}${legend([{ name: 'WiFi Experience (left axis)', color: C.green }, { name: 'Wireless clients (right axis)', color: C.blue }])}`;
  }
  function speedBtn() {
    const sp = U.speed || {};
    if (sp.running) return '<span class="u-mut" style="font-size:12px">Running…</span>';
    if (sp.confirm) return '<span class="u-row" style="gap:6px"><a class="u-btn" style="height:26px;padding:0 10px;font-size:12px" data-act="speedrun">Start (~8 GB)</a><a class="u-btn sec" style="height:26px;padding:0 10px;font-size:12px" data-act="speedcancel">Cancel</a></span>';
    return '<a class="u-lnk" style="font-size:12.5px" data-act="speedask">Run Now</a>';
  }
  const ST_URL = `${location.protocol}//${location.hostname}:9620`;
  U.actions.speedask = () => { U.speed = { confirm: true }; U.render(true); };
  U.actions.speedcancel = () => { U.speed = {}; U.render(true); };
  U.actions.speedrun = async () => {
    U.speed = { running: true, msg: 'Speed test started on the router (about 1 minute).' }; U.render(true);
    try {
      const r = await fetch(ST_URL + '/run', { method: 'POST', cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const t0 = Date.now();
      const poll = async () => {
        try {
          const s = await (await fetch(ST_URL + '/status', { cache: 'no-store' })).json();
          if (s && (s.running || s.state === 'running') && Date.now() - t0 < 180000) { setTimeout(poll, 4000); return; }
        } catch (e) { /* keep polling a little */ }
        U.speed = { msg: 'Speed test finished. Results appear after the next collector run (≤ 1 min).' };
        U.cache.clear(); U.render(true);
      };
      setTimeout(poll, 5000);
    } catch (e) { U.speed = { msg: 'Speed test service unreachable (port 9620): ' + e.message }; U.render(true); }
  };

  // ================================================================== TOPOLOGY
  U.pages.topology = async () => {
    const st = S('topology'), tm = +(st.tm || 0), time = tm ? Math.floor(Date.now() / 1000 - tm * 60) : undefined;
    const m = await U.core(time), all = st.hideClients !== true;
    const groups = m.radios.map((r) => ({ key: r.radio, label: `${r.label}`, sub: r.ssids.map((s) => s.ssid).filter((s) => s && !/^[0-9a-f]{16,}$/i.test(s)).join(' · '), color: bandColor(r.band), icon: 'radios', clients: r.clients, type: 'radio' }));
    const lan = m.clients.filter((c) => c.medium === 'wired'), unk = m.clients.filter((c) => c.medium !== 'wifi' && c.medium !== 'wired');
    groups.push({ key: 'lan', label: 'LAN Ports', sub: m.ports.filter((p) => p.up && p.role !== 'wan').map((p) => p.port).join(' · ') || 'No wired link', color: C.grey, icon: 'ports', clients: lan, type: 'lan' });
    if (unk.length) groups.push({ key: 'unk', label: 'Link Unknown', sub: 'In ARP, not associated', color: C.grey, icon: 'unknown', clients: unk, type: 'unk' });
    // fit the canvas to the visible width: fewer clients per row, narrower columns and gaps before scrolling sideways
    const mainEl = document.querySelector('#uni-root #u-main'), avail = Math.max(1000, (mainEl ? mainEl.clientWidth : 1400) - 48);
    const fit = (pr, cw, gp) => sum(groups.map((g) => Math.max(1, Math.min(pr, all ? g.clients.length : 1)) * cw)) + gp * (groups.length + 1);
    const opts = [[4, 128, 40], [4, 118, 24], [3, 124, 32], [3, 114, 20], [2, 120, 24], [2, 112, 16]];
    const [perRow, colW, gap] = opts.find(([pr, cw, gp]) => fit(pr, cw, gp) <= avail) || opts[opts.length - 1];
    const widths = groups.map((g) => Math.max(1, Math.min(perRow, all ? g.clients.length : 1)) * colW);
    const W = Math.max(1000, sum(widths) + gap * (groups.length + 1));
    let x = (W - sum(widths) - gap * (groups.length - 1)) / 2;
    const nodes = [], links = [], cx = W / 2;
    nodes.push({ x: cx, y: 30, html: `<div class="u-tn" style="left:${cx}px;top:30px" title="Public IP ${esc(m.wan.public_ip || '')}">${U.avatar('internet', 44, C.blue)}<b>Internet</b><span>${esc(m.isp || '')}</span></div>` });
    nodes.push({ x: cx, y: 150, html: `<div class="u-tn" style="left:${cx}px;top:150px">${U.avatar('modem', 44)}<b>ISP Modem</b><span>${esc(m.wan.gateway || '')}</span></div>` });
    nodes.push({ x: cx, y: 270, html: `<div class="u-tn big" style="left:${cx}px;top:270px" data-act="open:device:router"><span class="u-av">${U.routerImg(30)}</span><b>${esc(host(m))}</b><span>${esc(m.info.lan_ip || '')}</span></div>` });
    links.push([cx, 114, cx, 150, m.wanRx + m.wanTx]); links.push([cx, 234, cx, 270, m.wanRx + m.wanTx]);
    const yG = 440, yC = 630;
    groups.forEach((g, gi) => {
      const gw = widths[gi], gx = x + gw / 2;
      const rate = sum(g.clients.map((c) => (c.down || 0) + (c.up || 0)));
      nodes.push({ html: `<div class="u-tn" style="left:${gx}px;top:${yG}px" ${g.type === 'radio' ? `data-act="open:radio:${esc(g.key)}"` : g.type === 'lan' ? 'data-nav="ports"' : 'data-act="set:clients:filter:other" data-nav="clients"'}>${U.avatar(g.icon, 44, g.color)}<b>${esc(g.label)}</b><span>${esc(g.sub)}</span><span class="u-mut3">${nCl(g.clients.length)}</span></div>` });
      links.push([cx, 378, gx, yG, rate, g.color]);
      if (all) g.clients.forEach((c, i) => {
        const col = i % perRow, row = Math.floor(i / perRow), n = Math.min(perRow, g.clients.length);
        const nx = x + (gw - n * colW) / 2 + col * colW + colW / 2, ny = yC + row * 110;
        nodes.push({ html: `<div class="u-tn" style="left:${nx}px;top:${ny}px" data-act="open:client:${esc(c.mac)}" title="${esc(c.name)} · ${esc(c.ip)}${c.rssi != null ? ' · ' + Math.round(c.rssi) + ' dBm' : ''}">${U.avatar(c.kind, 40)}<b>${esc(c.name)}</b><span>${c.rssi != null ? `<span style="color:${sigColor(c.rssi)}">${Math.round(c.rssi)} dBm</span>` : esc(c.ip)}</span></div>` });
        links.push([gx, yG + 124, nx, ny, (c.down || 0) + (c.up || 0), c.medium === 'wifi' ? g.color : '#5b5e66', c.medium === 'wifi']);
      });
      x += gw + gap;
    });
    const rows = Math.max(1, ...groups.map((g) => Math.ceil((all ? g.clients.length : 0) / perRow)));
    const H = all ? yC + rows * 110 + 20 : yG + 120;
    const path = ([x1, y1, x2, y2, rate, color = '#4797ff', wifi]) => {
      const my = (y1 + y2) / 2, d = `M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}`;
      const act = rate > 20000;
      return `<path d="${d}" fill="none" stroke="${color}" stroke-opacity=".35" stroke-width="2" ${wifi ? 'stroke-dasharray="2 4"' : ''}/>` +
        (act ? `<path class="u-flow" d="${d}" fill="none" stroke="${color}" stroke-width="2" style="animation-duration:${clamp(3 - Math.log10(rate) / 3, 0.4, 2.5)}s"/>` : '');
    };
    const tmLabel = tm ? `${fmtTime(Date.now() - tm * 60000, true)} (${fmtDur(tm * 60, true)} ago)` : 'Live';
    return `<div class="u-page"><div class="u-ph"><h1>Topology</h1><span class="u-mut">${nCl(m.clients.length)} · ${m.radios.length} radios</span><span class="u-sp"></span>
      <a class="u-row u-mut" data-act="set:topology:hideClients:__toggle" style="gap:6px"><span class="u-cb ${all ? 'on' : ''}"></span>All Clients</a>
      <div class="u-row u-card" style="padding:6px 12px;gap:10px">${ic('clock', 16, 'u-mut')}<b style="font-weight:500">Time Machine</b>
        <input type="range" min="0" max="1440" step="15" value="${1440 - tm}" data-tm="1" style="width:220px;accent-color:#4797ff"><span style="min-width:190px" class="${tm ? '' : 'u-lnk'}">${esc(tmLabel)}</span>${tm ? '<a class="u-lnk" data-act="set:topology:tm:0">Live</a>' : ''}</div></div>
      <div class="u-topo" style="height:${H + 30}px"><div style="position:relative;width:${W}px;height:${H}px;margin:0 auto"><svg class="links" width="${W}" height="${H}">${links.map(path).join('')}</svg>${nodes.map((n) => n.html).join('')}</div></div></div>`;
  };
  U.after.topology = (main) => {
    const r = main.querySelector('[data-tm]'); if (!r) return;
    r.addEventListener('change', () => { S('topology').tm = String(1440 - +r.value); U.render(true); });
  };

  // ================================================================== DEVICES
  U.pages.devices = async () => {
    const m = await U.core(), st = S('devices'), range = st.range || '1D';
    const BANDS = ['2.4GHz', '5GHz', '6GHz'];
    const [cpu, mem, temp, rtemp, rx, tx, cl, wired, util, lat, conn, connMax] = await Promise.all([
      QR('(1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))) * 100', range), QR('(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100', range),
      QR('max(node_thermal_zone_temp)', range), QR('max by (band) (asus_router_wifi_radio_temperature_celsius)', range),
      QR('rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8', range), QR('rate(node_network_transmit_bytes_total{device="eth0"}[5m]) * 8', range),
      QR('count by (band) (asus_router_wifi_client_info)', range), QR('count(asus_router_client_info{medium="wired"})', range),
      QR('max by (band) (asus_router_wifi_channel_utilization_ratio{type="busy"}) * 100', range),
      QR('max by (name) (asus_router_ping_rtt_seconds) * 1000', range),
      QR('asus_router_conntrack_entries', range), QS('asus_router_conntrack_limit', undefined, 300000)]);
    // One device, like a UniFi Dream Router: gateway and access point in the same box, counted under both filters.
    const f = st.filter || 'all';
    const show = f === 'all' || f === 'gw' || f === 'ap';
    const fwBadge = m.fwAvail ? pill('Update available', C.blue) : '';
    const radio = (b) => m.radios.find((r) => r.band === b);
    const chCell = (b) => { const r = radio(b); return r && r.up ? `<span title="${esc(r.chanspec || '')}">${esc(r.channel)}<span class="u-mut"> · ${r.width || '?'} MHz</span></span>` : '<span class="u-mut3">Off</span>'; };
    const utilCell = (b) => { const r = radio(b); return r && r.busy != null ? `<span class="u-exp" title="${U.BAND_CH[b]}">${bar(r.busy, bandColor(b), 18)}<span>${Math.round(r.busy * 100)}%</span></span>` : '<span class="u-mut3">—</span>'; };
    const w0 = m.ports.find((p) => p.port === 'W0') || m.ports.find((p) => p.role === 'wan') || {};
    const sp = (v) => (v >= 1000 ? v / 1000 + ' GbE' : v ? v + ' Mbps' : '—');
    const uplink = `${esc(w0.port || 'WAN')} · ${w0.up ? sp(w0.speed) : 'down'}<div class="u-mut" style="font-size:11px">${esc(m.isp || 'ISP')} · ${esc(m.wan.gateway || '')}</div>`;
    const byBand = BANDS.map((b) => `${(m.wifi.filter((c) => c.band === b)).length}`).join(' / ');
    const exp = avgExp(m.wifi), cmax = one(connMax);
    // online but neither associated to a radio nor seen on a wired port (Clients page: "Link Unknown")
    const nUnk = m.clients.length - m.wifi.length - m.wired.length;
    const row = `<tr data-act="open:device:router" title="Open device details"><td><span class="u-nm"><span class="u-av" style="width:44px;height:30px">${U.routerImg(18)}</span><span><b>${esc(host(m))}</b><div class="u-mut" style="font-size:11px">Gateway · Access Point</div></span></span></td>
      <td>${pill('Online', C.green)}</td><td>${esc(host(m))}</td><td>${esc(m.info.lan_ip || '—')}<div class="u-mut" style="font-size:11px">WAN ${esc(m.wan.ip || '—')}</div></td><td>${uplink}</td>
      <td class="r">${m.clients.length}<div class="u-mut" style="font-size:11px" title="2.4 / 5 / 6 GHz">${byBand}${m.wired.length ? ` · ${m.wired.length} wired` : ''}${nUnk ? ` · ${nUnk} unknown` : ''}</div></td><td>${expCell(exp)}</td>
      ${BANDS.map((b) => `<td>${chCell(b)}</td>`).join('')}<td><span class="u-row" style="gap:10px">${BANDS.map((b) => utilCell(b)).join('')}</span></td>
      <td>${fmtDur(m.uptime, true)}</td><td>${esc((m.info.firmware || '').replace(/_/g, ' '))} ${fwBadge}</td>
      <td class="r">${m.cpu == null ? '—' : pct(m.cpu)}</td><td class="r">${m.mem == null ? '—' : pct(m.mem)}</td><td class="r">${m.temp == null ? '—' : Math.round(m.temp) + ' °C'}</td><td>${udW(m.wanRx, m.wanTx).replace('class="u-ud"', 'class="u-ud" style="flex-direction:column;gap:1px"')}</td></tr>`;
    const bandSeries = (rs, fmt = (v) => v) => BANDS.map((b) => { const x = rs.find((y) => y.m.band === b); return { name: U.BAND_CH[b], color: bandColor(b), p: x ? x.p.map(([t, v]) => [t, fmt(v)]) : [] }; });
    const PING_C = { cloudflare: C.blue, google: C.up, gateway: C.grey };
    const latS = lat.map((x) => ({ name: x.m.name === 'gateway' ? 'ISP modem' : x.m.name.replace(/^./, (c) => c.toUpperCase()), color: PING_C[x.m.name] || C.yellow, p: x.p }));
    const clS = bandSeries(cl).concat((wired[0] && wired[0].p.some(([, v]) => v > 0)) ? [{ name: 'Wired', color: C.grey, p: wired[0].p }] : []);
    const tempS = [{ name: 'SoC', color: C.yellow, p: (temp[0] || { p: [] }).p }].concat(bandSeries(rtemp));
    const card = (t, body, ss, extra = '') => `<div class="u-card"><div class="u-row"><h3 style="margin:0">${t}</h3><span class="u-sp" style="flex:1"></span>${extra}</div>${body}${ss ? legend(ss.filter((s) => s.p && s.p.length)) : ''}</div>`;
    const cpuS = [{ name: 'CPU', color: C.blue, p: (cpu[0] || { p: [] }).p }, { name: 'Memory', color: C.up, p: (mem[0] || { p: [] }).p, fill: 0.12 }];
    const wanS = [{ name: 'Download', color: C.down, p: (rx[0] || { p: [] }).p }, { name: 'Upload', color: C.up, p: (tx[0] || { p: [] }).p, fill: 0.15 }];
    const connS = [{ name: 'Connections', color: C.blue, p: (conn[0] || { p: [] }).p, fill: 0.12 }];
    const face = `<div class="u-row" style="gap:8px;flex-wrap:wrap;margin-top:8px">${m.ports.map((p) => `<a class="u-port ${p.up ? 'up' : ''}" data-nav="ports" title="${esc(p.label)}"><small>${esc(p.port)}</small><span class="sq"></span><b style="color:${p.up ? C.green : 'var(--tx3)'}">${p.up ? sp(p.speed) : '—'}</b></a>`).join('')}</div>`;
    const radiosCard = m.radios.map((r) => `<a class="u-row" data-act="open:radio:${esc(r.radio)}" style="padding:7px 0;border-bottom:1px solid var(--row)">${dot(bandColor(r.band))}<b style="font-weight:500;width:62px">${esc(r.label)}</b><span class="u-mut">Ch ${esc(r.chanspec || r.channel)}</span><span class="u-sp" style="flex:1"></span><span class="u-mut">${r.txpower == null ? '' : r.txpower + ' dBm · '}${r.busy == null ? '' : Math.round(r.busy * 100) + '% busy · '}${nCl(r.clients.length)}</span>${ic('chevron', 14, 'u-mut3')}</a>`).join('');
    const H = 160;
    return `<div class="u-page"><div class="u-ph"><h1>RT-BE92U Devices</h1><span class="u-mut">Select a device for its details</span><span class="u-sp"></span>
      <div class="u-chips">${[['all', 'All'], ['gw', 'Gateways'], ['ap', 'Access Points']].map(([k, l]) => `<a class="${f === k ? 'on' : ''}" data-act="set:devices:filter:${k}">${l} <em>1</em></a>`).join('')}</div></div>
      <div class="u-tw"><table class="u-t"><thead><tr><th>Device Name</th><th>Status</th><th>Model</th><th>IP Address</th><th>Uplink</th><th class="r">Clients</th><th>Experience</th><th>2.4 GHz</th><th>5 GHz</th><th>6 GHz</th><th title="Channel utilization 2.4 / 5 / 6 GHz">Ch. Utilization</th><th>Uptime</th><th>Firmware</th><th class="r">CPU</th><th class="r">Memory</th><th class="r">Temp</th><th>Activity</th></tr></thead><tbody>
      ${show ? row : ''}
      </tbody></table></div>
      <div class="u-ph" style="margin-top:22px"><h1 style="font-size:15px">${esc(host(m))} Insights</h1><span class="u-sp"></span>${ranges('devices', 'range', range, ['1H', '1D', '1W'])}</div>
      <div class="u-grid3">
      ${card('CPU & Memory', chart(cpuS, { h: H, max: 100, fmt: (v) => Math.round(v) + '%' }), cpuS, `<span class="u-mut">Load ${m.load == null ? '—' : m.load.toFixed(2)}</span>`)}
      ${card('Throughput (WAN)', chart(wanS, { h: H, fmt: (v) => U.fmtShort(v) + 'bps' }), wanS, udW(m.wanRx, m.wanTx))}
      ${card('Clients', chart(clS, { h: H, int: true, fmt: (v) => Math.round(v) }), clS, `<span class="u-mut">${nCl(m.clients.length)}</span>`)}
      ${card('Channel Utilization', chart(bandSeries(util), { h: H, max: 100, fmt: (v) => Math.round(v) + '%' }), bandSeries(util))}
      ${card('WAN Latency', chart(latS, { h: H, int: true, fmt: (v) => Math.round(v) + ' ms' }), latS)}
      ${card('Connections', chart(connS, { h: H, int: true, fmt: (v) => U.fmtShort(v) }), null, `<span class="u-mut">${conn[0] && conn[0].p.length ? U.fmtShort(conn[0].p[conn[0].p.length - 1][1]) : '—'}${cmax ? ' of ' + U.fmtShort(cmax) : ''}</span>`)}
      ${card('Temperature', chart(tempS, { h: H, fmt: (v) => Math.round(v) + ' °C' }), tempS)}
      ${card('Radios', radiosCard, null)}
      ${card('Ports', face + `<div class="u-mut" style="margin-top:10px;font-size:12px">${m.ports.filter((p) => p.up).length} of ${m.ports.length} connected · W0 to the ISP modem</div>`, null, `<a class="u-lnk" data-nav="ports">Port Manager</a>`)}
      </div></div>`;
  };

  // ================================================================== PORTS (Port Manager)
  U.pages.ports = async () => {
    const m = await U.core(), st = S('ports'), sel = st.sel || 'W0';
    const [rx, tx] = await Promise.all([QR('rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8', '1D'), QR('rate(node_network_transmit_bytes_total{device="eth0"}[5m]) * 8', '1D')]);
    const sp = (v) => (v >= 1000 ? v / 1000 + ' GbE' : v ? v + ' Mbps' : '—');
    const face = `<div class="u-face">${U.routerImg(34)}<div style="width:1px;align-self:stretch;background:var(--line2)"></div>${m.ports.map((p) => `<a class="u-port ${p.up ? 'up' : ''} ${p.port === sel ? 'sel' : ''}" data-act="set:ports:sel:${esc(p.port)}" title="${esc(p.label)}"><small>${esc(p.port)}</small><span class="sq"></span><b style="color:${p.up ? C.green : 'var(--tx3)'}">${p.up ? sp(p.speed) : 'Down'}</b></a>`).join('')}
      <div style="margin-left:auto;text-align:right"><div class="u-lbl">Ports up</div><div class="u-big">${m.ports.filter((p) => p.up).length} / ${m.ports.length}</div></div></div>`;
    const p = m.ports.find((x) => x.port === sel) || m.ports[0] || {};
    const isWan = p.role === 'wan';
    return `<div class="u-page"><div class="u-ph"><h1>Ports</h1><span class="u-mut">Port Manager · ${esc(host(m))}</span></div>${face}
      <div class="u-tw" style="margin-top:16px"><table class="u-t"><thead><tr><th>Port</th><th>Name</th><th>Status</th><th>Link Speed</th><th>Max Speed</th><th>Role</th><th>Network</th><th>Connected To</th><th>Activity</th></tr></thead><tbody>
      ${m.ports.map((q) => `<tr class="${q.port === sel ? 'sel' : ''}" data-act="set:ports:sel:${esc(q.port)}"><td><b>${esc(q.port)}</b></td><td>${esc(q.label)}</td><td>${pill(q.up ? 'Connected' : 'Disconnected', q.up ? C.green : C.grey)}</td><td>${q.up ? sp(q.speed) + ' FDX' : '—'}</td><td>${sp(q.max)}</td><td>${q.role === 'wan' ? 'WAN (Internet 1)' : 'LAN'}</td><td>${q.role === 'wan' ? 'Internet' : 'Default'}</td><td>${q.role === 'wan' && q.up ? `ISP Modem ${esc(m.wan.gateway || '')}` : '—'}</td><td>${q.role === 'wan' ? ud(m.wanRx, m.wanTx) : '<span class="u-mut3">Not reported per LAN port</span>'}</td></tr>`).join('')}
      </tbody></table></div>
      <div class="u-grid2" style="margin-top:16px"><div class="u-card"><h3>Port ${esc(p.port || '')} · ${esc(p.label || '')}</h3><div class="u-kv"><span>Status</span><span>${p.up ? 'Connected' : 'Disconnected'}</span><span>Link</span><span>${p.up ? sp(p.speed) + ' Full Duplex' : '—'}</span><span>Capability</span><span>${sp(p.max)}</span><span>Role</span><span>${isWan ? 'WAN' : 'LAN'}</span><span>Native Network</span><span>${isWan ? 'Internet 1 (DHCP)' : 'Default (br0)'}</span><span>PoE</span><span>Not available</span></div></div>
      <div class="u-card"><h3>Port Activity (24h)</h3>${isWan ? chart([{ name: 'Download', color: C.down, p: (rx[0] || { p: [] }).p }, { name: 'Upload', color: C.up, p: (tx[0] || { p: [] }).p, fill: 0.15 }], { h: 170, fmt: (v) => U.fmtShort(v) + 'bps' }) : empty('The router does not report traffic per LAN port (L1-L4 share an internal switch).', 170)}</div></div></div>`;
  };

  // ================================================================== RADIOS (Radio Manager)
  U.pages.radios = async () => {
    const m = await U.core(), st = S('radios'), tab = st.tab || 'overview', range = st.range || '1D';
    let body = '';
    if (tab === 'overview') {
      body = `<div class="u-grid3">${m.radios.map((r) => `<a class="u-card" data-act="open:radio:${esc(r.radio)}" style="display:block"><div class="u-row"><b style="font-size:14px">${dot(bandColor(r.band))} ${esc(r.label)}</b><span class="u-sp" style="flex:1"></span>${pill(r.up ? 'Online' : 'Off', r.up ? C.green : C.grey)}</div>
        <div class="u-grid2" style="margin-top:14px;gap:10px"><div class="u-stat"><span class="u-lbl">Channel</span><span class="u-big" style="font-size:18px">${esc(r.chanspec || r.channel)}</span></div><div class="u-stat"><span class="u-lbl">Clients</span><span class="u-big" style="font-size:18px">${r.clients.length}</span></div>
        <div class="u-stat"><span class="u-lbl">Utilization</span><span>${bar(r.busy, r.busy > 0.6 ? C.red : r.busy > 0.35 ? C.yellow : C.green, 90)} ${r.busy == null ? '—' : pct(r.busy)}</span></div><div class="u-stat"><span class="u-lbl">Experience</span><span style="color:${expColor(r.exp)}">${r.exp == null ? '—' : r.exp + '%'}</span></div></div>
        <div class="u-sep"></div><div class="u-kv"><span>Channel Width</span><span>${r.width || '—'} MHz</span><span>Transmit Power</span><span>${r.txpower == null ? '—' : r.txpower + ' dBm'}</span><span>Noise Floor</span><span>${r.noise == null ? '—' : r.noise + ' dBm'}</span><span>Temperature</span><span>${r.temp == null ? '—' : r.temp + ' °C'}</span><span>SSIDs</span><span>${esc(r.ssids.map((s) => s.ssid).filter((s) => s && !/^[0-9a-f]{16,}$/i.test(s)).join(', ') || '—')}</span></div></a>`).join('')}</div>
        <div class="u-tw" style="margin-top:16px"><table class="u-t"><thead><tr><th>Radio</th><th>Band</th><th>Channel</th><th>Width</th><th class="r">TX Power</th><th>Utilization</th><th>TX</th><th>RX / Interference</th><th class="r">Clients</th><th>Experience</th></tr></thead><tbody>
        ${m.radios.map((r) => `<tr data-act="open:radio:${esc(r.radio)}"><td><b>${esc(host(m))}</b> <span class="u-mut3">${esc(r.radio)}</span></td><td>${dot(bandColor(r.band))} ${esc(r.label)}</td><td>${esc(r.chanspec || r.channel)}</td><td>${r.width || '—'} MHz</td><td class="r">${r.txpower == null ? '—' : r.txpower + ' dBm'}</td><td>${bar(r.busy, C.blue, 70)} ${pct(r.busy)}</td><td>${pct(r.util.tx)}</td><td>${pct(r.util.inbss)} / ${pct(r.util.obss != null ? r.util.obss : r.util.nocat)}</td><td class="r">${r.clients.length}</td><td>${expCell(r.exp)}</td></tr>`).join('')}</tbody></table></div>`;
    } else if (tab === 'coverage') {
      const bands = m.radios.map((r) => {
        const cl = r.clients.filter((c) => c.rssi != null).sort((a, b) => b.rssi - a.rssi);
        return `<div class="u-card"><h3>${dot(bandColor(r.band))} ${esc(r.label)} <span class="u-mut" style="font-weight:400">${nCl(cl.length)}</span></h3>${cl.map((c) => `<a class="u-row" data-act="open:client:${esc(c.mac)}" style="padding:5px 0">${U.avatar(c.kind, 26)}<span style="width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.name)}</span>${bar(clamp((c.rssi + 90) / 60, 0, 1), sigColor(c.rssi), 140)}<span style="color:${sigColor(c.rssi)};margin-left:auto">${Math.round(c.rssi)} dBm</span></a>`).join('') || empty('No clients on this band', 60)}</div>`;
      });
      body = `<div class="u-grid3">${bands.join('')}</div>`;
    } else if (tab === 'utilization') {
      // UniFi Radios > Performance: airtime of one radio split into TX, RX and interference
      const sel = m.radios.find((r) => r.radio === st.prad) || m.radios.find((r) => r.band === '5GHz') || m.radios[0];
      const U8 = 'asus_router_wifi_channel_utilization_ratio', rq = (t) => `sum(${U8}{radio="${sel.radio}",type=~"${t}"}) * 100`;
      const [rs, aTx, aRx, aIf] = await Promise.all([QR(`${U8}{type="busy"}`, range), QR(rq('tx'), range), QR(rq('inbss'), range), QR(rq('obss|nocat|nopkt'), range)]);
      const AIR = [['TX', '#8cc2ff', aTx], ['RX', '#0559c9', aRx], ['Interference', '#ff8a3d', aIf]];
      const air = AIR.map(([n, col, r]) => ({ name: n, color: col, p: r[0] ? r[0].p : [] }));
      const now = (k) => sum(k.split('|').map((x) => sel.util[x] || 0));
      const nowRows = [['TX', '#8cc2ff', now('tx')], ['RX', '#0559c9', now('inbss')], ['Interference', '#ff8a3d', now('obss|nocat|nopkt')]];
      const perf = `<div class="u-card" style="margin-bottom:14px"><div class="u-row" style="margin-bottom:10px"><h3 style="margin:0">Airtime Utilization</h3><span class="u-sp" style="flex:1"></span>${seg('radios', 'prad', m.radios.map((r) => [r.radio, r.label]), sel.radio)}</div>
        <div class="u-row" style="gap:26px;margin-bottom:10px">${nowRows.map(([n, col, v]) => `<div class="u-stat"><span class="u-lbl">${dot(col)} ${n}</span><span class="u-big" style="font-size:18px">${pct(v)}</span></div>`).join('')}<div class="u-stat"><span class="u-lbl">Total</span><span class="u-big" style="font-size:18px">${pct(sum(nowRows.map((x) => x[2])))}</span></div></div>
        ${chart(air, { h: 220, bars: true, stack: true, max: 100, fmt: (v) => Math.round(v) + '%' })}${legend(air)}
        <div class="u-mut3" style="font-size:12px;margin-top:6px">TX: this radio transmitting. RX: frames received from its own clients. Interference: other networks (OBSS), non-WiFi energy and unclassified busy time.</div></div>`;
      const rs0 = rs;
      const series = rs0.map((r) => ({ name: U.BAND_CH[r.m.band] || r.m.band, color: bandColor(r.m.band), p: r.p.map(([t, v]) => [t, v * 100]), fill: 0.12 }));
      body = perf + `<div class="u-card"><h3>Channel Utilization <span class="u-mut3" style="font-weight:400;font-size:12px">(airtime busy)</span></h3>${chart(series, { h: 260, max: 100, fmt: (v) => Math.round(v) + '%' })}${legend(series)}</div>
        <div class="u-grid3" style="margin-top:14px">${m.radios.map((r) => `<div class="u-card"><h3>${dot(bandColor(r.band))} ${esc(r.label)} airtime now</h3>${Object.entries(r.util).filter(([k]) => k !== 'idle').sort((a, b) => (b[0] === 'busy') - (a[0] === 'busy') || b[1] - a[1]).map(([k, v]) => `<div class="u-row" style="padding:3px 0"><span class="${k === 'busy' ? '' : 'u-mut'}" style="width:110px${k === 'busy' ? ';font-weight:600' : ''}">${esc(utilName(k))}</span>${bar(v, k === 'busy' ? bandColor(r.band) : k === 'txop' ? 'var(--off)' : C.blue, 160)}<span style="margin-left:auto">${pct(v)}</span></div>`).join('')}</div>`).join('')}</div>`;
    } else {
      const ev = await QR('sum by (band, type) (rate(asus_router_wifi_radio_chanim_events[15m])) * 60', range);
      const evs = ev.sort((a, b) => a.m.band.localeCompare(b.m.band) || a.m.type.localeCompare(b.m.type)).map((r) => ({ name: `${U.BAND_CH[r.m.band] || r.m.band} ${r.m.type === 'glitch' ? 'glitches' : 'bad PLCP'}`, color: bandColor(r.m.band), dash: r.m.type !== 'glitch', area: false, p: r.p }));
      body = channelPlan(m) + `<div class="u-card"><h3>Interference events per minute</h3>${chart(evs, { h: 260 })}${legend(evs)}<div class="u-mut3" style="font-size:12px;margin-top:6px">Glitches: false preamble detections (noise and interference). Bad PLCP: frames with a corrupt header.</div></div>
        <div class="u-note" style="margin-top:14px">${ic('info', 16)}<span>Environment scanning (neighbouring APs) is not exported by the router; this view uses the radio's own interference counters.</span></div>`;
    }
    return `<div class="u-page"><div class="u-ph"><h1>Radios</h1><span class="u-mut">Radio Manager</span><span class="u-sp"></span>${['utilization', 'environment'].includes(tab) ? ranges('radios', 'range', range, ['1H', '1D', '1W']) : ''}</div>
      <div class="u-tabs">${[['overview', 'Overview'], ['coverage', 'Coverage'], ['utilization', 'Performance'], ['environment', 'Environment']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="set:radios:tab:${k}">${l}</a>`).join('')}</div>${body}</div>`;
  };
  // UniFi Radios > Channel AI view: the channel plan of each band, with the block each radio occupies
  const channelPlan = (m) => {
    const CH = { '2.4GHz': Array.from({ length: 13 }, (_, i) => i + 1), '5GHz': [36, 40, 44, 48, 52, 56, 60, 64, 100, 104, 108, 112, 116, 120, 124, 128, 132, 136, 140, 144, 149, 153, 157, 161, 165], '6GHz': Array.from({ length: 59 }, (_, i) => 1 + i * 4) };
    const block = (r) => {
      const c = +r.channel, w = r.width || 20;
      if (!c) return [];
      if (r.band === '2.4GHz') return w >= 40 ? [c, c + 4].filter((x) => x <= 13) : [c];
      const n = Math.max(1, w / 20), base = r.band === '5GHz' ? (c >= 149 ? 149 : 36) : 1, start = base + Math.floor((c - base) / (4 * n)) * 4 * n;
      return Array.from({ length: n }, (_, i) => start + i * 4);
    };
    const rows = m.radios.map((r) => {
      const used = block(r), col = bandColor(r.band), list = CH[r.band] || [];
      const cells = list.map((ch) => { const on = used.includes(ch), pri = String(ch) === String(r.channel), dfs = r.band === '5GHz' && ch >= 52 && ch <= 144;
        return `<span title="Channel ${ch}${dfs ? ' (DFS)' : ''}${on ? (pri ? ' · primary' : ' · in use') : ''}" style="flex:1;min-width:0;height:26px;border-radius:3px;display:flex;align-items:center;justify-content:center;font-size:10px;${on ? `background:${col};color:#fff;opacity:${pri ? 1 : 0.6}` : `background:var(--track);color:var(--tx3)`}${dfs && !on ? ';background-image:repeating-linear-gradient(135deg,transparent 0 4px,rgba(127,127,127,.12) 4px 6px)' : ''}">${list.length > 30 ? (on || ch % 16 === 1 ? ch : '') : ch}</span>`; }).join('');
      return `<div style="margin-bottom:14px"><div class="u-row" style="margin-bottom:6px"><b>${dot(col)} ${esc(r.label)}</b><span class="u-mut">Channel ${esc(r.chanspec || r.channel || '—')} · ${r.width || '—'} MHz</span><span class="u-sp" style="flex:1"></span><span class="u-mut3">Busy ${r.busy == null ? '—' : pct(r.busy)}</span></div><div style="display:flex;gap:2px">${cells}</div></div>`;
    }).join('');
    return `<div class="u-card" style="margin-bottom:14px"><h3>Channel Plan</h3>${rows}<div class="u-mut3" style="font-size:12px">Coloured blocks are the channels each radio uses (solid: primary channel). Hatched 5 GHz channels are DFS. Automatic optimization (Channel AI) needs neighbouring-AP scans, which the router does not export.</div></div>`;
  };
  const utilName = (k) => ({ busy: 'Channel Busy', idle: 'Idle', tx: 'Transmit', inbss: 'Own BSS RX', obss: 'Other BSS', nocat: 'Unclassified', nopkt: 'Non-WiFi', doze: 'Doze', txop: 'TX Opportunity', goodtx: 'Good TX', badtx: 'Bad TX', glitch: 'Glitch', badplcp: 'Bad PLCP' }[k] || k);

  // ================================================================== CLIENT DEVICES
  const CCOLS = [
    ['name', 'Name'], ['conn', 'Connection'], ['net', 'Network'], ['ip', 'IP Address'], ['exp', 'Experience'], ['tech', 'Technology'], ['ch', 'Channel'],
    ['sig', 'Signal'], ['rate', 'TX / RX Rate'], ['act', 'Activity'], ['use', '24H Usage'], ['month', 'Month'], ['uptime', 'Uptime'], ['last', 'Last Seen'], ['mac', 'MAC Address'], ['type', 'Device Type'],
  ];
  const CHIDE = { rate: true, month: true, mac: true, type: true };
  U.pages.clients = async () => {
    const m = await U.core(), st = S('clients'), f = st.filter || 'all', q = (st.q || '').toLowerCase(), sig = st.sig || 'any';
    const hide = Object.assign({}, CHIDE, st.hide || {});
    const all = m.clients.concat(f === 'offline' ? m.offline : []);
    const cnt = { all: m.clients.length, wifi: m.wifi.length, wired: m.clients.filter((c) => c.medium === 'wired').length, other: m.clients.filter((c) => c.medium !== 'wifi' && c.medium !== 'wired').length, guest: m.clients.filter((c) => c.guest).length, vpn: 0, offline: m.offline.length, attention: m.clients.filter((c) => c.attention).length };
    let list = all.filter((c) => (f === 'all' || f === 'offline' ? (f === 'offline' ? !c.online : true) : f === 'wifi' ? c.medium === 'wifi' : f === 'wired' ? c.medium === 'wired' : f === 'other' ? c.medium !== 'wifi' && c.medium !== 'wired' : f === 'guest' ? c.guest : f === 'attention' ? !!c.attention : f === 'vpn' ? false : true));
    if (q) list = list.filter((c) => [c.name, c.ip, c.mac, c.hostname, c.ssid].some((x) => x && String(x).toLowerCase().includes(q)));
    if (sig !== 'any') list = list.filter((c) => c.rssi != null && (sig === 'good' ? c.rssi >= -60 : sig === 'fair' ? c.rssi < -60 && c.rssi >= -72 : c.rssi < -72));
    const key = st.sort || 'act', dir = st.sortDir || -1;
    const val = { name: (c) => c.name.toLowerCase(), conn: (c) => conLabel(c), net: (c) => c.network, ip: (c) => ipNum(c.ip), exp: (c) => c.exp, tech: (c) => c.gen, ch: (c) => c.band, sig: (c) => c.rssi, rate: (c) => c.txr, act: (c) => (c.down || 0) + (c.up || 0), use: (c) => c.use24, month: (c) => c.month ? (c.month.download || 0) + (c.month.upload || 0) : null, uptime: (c) => c.conn, last: (c) => c.last, mac: (c) => c.mac, type: (c) => c.kind }[key] || ((c) => c.name);
    list.sort((a, b) => { const x = val(a), y = val(b); return (x == null) - (y == null) || (x > y ? 1 : x < y ? -1 : 0) * dir; });
    const radioBy = {}; m.radios.forEach((r) => { radioBy[r.band] = r; });
    const cell = {
      name: (c) => `<span class="u-nm">${U.avatar(c.kind, 30)}<span style="min-width:0"><b>${esc(c.name)}</b>${c.attention ? `<small style="color:${C.yellow}">${esc(c.attention)}</small>` : c.hostname && c.hostname !== c.name ? `<small>${esc(c.hostname)}</small>` : ''}</span></span>`,
      conn: (c) => `<span class="u-row" style="gap:6px">${c.medium === 'wifi' ? `<span style="color:${bandColor(c.band)}">${ic('wifi', 15)}</span>` : ic(c.online ? 'wired' : 'clock', 15, 'u-mut')}${esc(conLabel(c))}</span>`,
      net: (c) => esc(c.online ? netLabel(c) : '—'), ip: (c) => esc(c.ip || '—'), exp: (c) => expCell(c.exp), tech: (c) => esc(c.gen || (c.medium === 'wifi' ? 'WiFi' : '—')),
      ch: (c) => esc(c.band ? `${(radioBy[c.band] || {}).channel || ''} (${U.BAND_CH[c.band]})${c.bw ? ' · ' + c.bw + ' MHz' : ''}` : '—'),
      sig: (c) => (c.rssi == null ? '—' : `<span style="color:${sigColor(c.rssi)}">${Math.round(c.rssi)} dBm</span>`),
      rate: (c) => (c.txr == null ? '—' : `${fmtBps(c.txr)} / ${fmtBps(c.rxr)}`), act: (c) => (c.online ? ud(c.down, c.up) : '—'), use: (c) => fmtBytes(c.use24),
      month: (c) => (c.month ? fmtBytes((c.month.download || 0) + (c.month.upload || 0)) : '—'), uptime: (c) => (c.online ? fmtDur(c.conn, true) : '—'),
      last: (c) => (c.online ? '<span style="color:' + C.green + '">Online</span>' : esc(ago(c.last))), mac: (c) => `<span class="u-mut">${esc(c.mac)}</span>`, type: (c) => esc(KIND_LABEL[c.kind] || '—'),
    };
    const cols = CCOLS.filter(([k]) => !hide[k]);
    const chips = [['all', 'All'], ['wifi', 'WiFi'], ['wired', 'Wired'], ['vpn', 'VPN'], ['other', 'Link Unknown'], ['guest', 'IoT / Guest'], ['attention', 'Needs Attention'], ['offline', 'Offline']].map(([k, l]) => `<a class="${f === k ? 'on' : ''}" data-act="set:clients:filter:${k}">${l} <em>${cnt[k]}</em></a>`).join('');
    const colMenu = `<div style="position:relative"><button class="u-ibtn" data-act="colmenu" title="Columns">${ic('cols', 17)}</button><div class="u-colmenu ${U._colOpen ? 'open' : ''}">${CCOLS.filter(([k]) => k !== 'name').map(([k, l]) => `<a data-act="col:${k}"><span class="u-cb ${hide[k] ? '' : 'on'}"></span>${esc(l)}</a>`).join('')}</div></div>`;
    return `<div class="u-page"><div class="u-ph"><h1>Client Devices</h1><span class="u-mut">${m.clients.length} online</span><span class="u-sp"></span>
      <input class="u-input" id="u-cq" data-filter="q" placeholder="Search name, IP or MAC" value="${esc(st.q || '')}">
      <select class="u-input" data-select="clients:sig" title="Signal"><option value="any" ${sig === 'any' ? 'selected' : ''}>All signals</option><option value="good" ${sig === 'good' ? 'selected' : ''}>Good (≥ -60 dBm)</option><option value="fair" ${sig === 'fair' ? 'selected' : ''}>Fair (-60…-72)</option><option value="poor" ${sig === 'poor' ? 'selected' : ''}>Poor (&lt; -72)</option></select>${colMenu}</div>
      <div class="u-chips" style="margin-bottom:12px">${chips}</div>
      <div class="u-tw"><table class="u-t"><thead><tr>${cols.map(([k, l]) => `<th data-act="sort:${k}" class="${key === k ? 'on' : ''}">${esc(l)}${key === k ? (dir < 0 ? ' ↓' : ' ↑') : ''}</th>`).join('')}</tr></thead>
      <tbody>${list.map((c) => `<tr class="${U.panel && U.panel.id === c.mac ? 'sel' : ''}" data-act="open:client:${esc(c.mac)}">${cols.map(([k]) => `<td>${cell[k](c)}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${cols.length}" class="u-mut" style="text-align:center;padding:30px">No clients match the filter${f === 'vpn' ? ' (no VPN clients are reported by the router)' : ''}</td></tr>`}</tbody></table></div>${f === 'offline' && m.offlineFolded ? `<div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>${m.offlineFolded} older private (randomized) MAC addresses were folded into the device with the same name. Phones and laptops rotate their WiFi MAC, so each rotation looks like a new client.</span></div>` : ''}</div>`;
  };
  U.actions.csv = () => {
    const d = U._csv; if (!d) return;
    const cell = (v) => { const t = String(v == null ? '' : v); return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; };
    const blob = new Blob([[d.head].concat(d.rows).map((r) => r.map(cell).join(',')).join('\n') + '\n'], { type: 'text/csv' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `${d.name}-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '')}.csv`;
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  };
  // Historical Flows refresh interval (UniFi 11.1): the 30 s page refresh waits for the chosen interval
  U.skipRefresh = () => {
    if (U.page !== 'insights' || U.panel) return false;
    const st = S('insights');
    if ((st.tab || 'tmon') !== 'flows' || (st.fmode || 'live') !== 'history' || (st.fview || 'all') !== 'all') return false;
    const iv = { off: Infinity, '1m': 55000, '5m': 295000 }[st.fri || '5m'] || 295000;
    return Date.now() - (U._fr || 0) < iv;
  };
  U.actions.colmenu = () => { U._colOpen = !U._colOpen; U.render(true); };
  const ipNum = (ip) => (ip ? ip.split('.').reduce((a, b) => a * 256 + (+b || 0), 0) : null);

  // ------------------------------------------------------------------ client side panel
  U.panels.client = async (p) => {
    const m = await U.core(), c = m.clients.find((x) => x.mac === p.id) || (m.offlineAll || m.offline).find((x) => x.mac === p.id);
    if (!c) return '<div class="u-phd"><h2>Client not found</h2></div>';
    const tab = p.tab || 'overview';
    const head = `<div class="u-phd">${U.avatar(c.kind, 64)}<h2>${esc(c.name)}</h2><div class="u-mut">${esc(KIND_LABEL[c.kind] || '')}${c.online ? ' · <span style="color:' + C.green + '">Online</span>' : ' · Offline ' + esc(ago(c.last))}</div>
      ${c.online ? `<div class="u-row" style="gap:18px;margin-top:4px">${ud(c.down, c.up)}</div>` : ''}</div>
      <div class="u-ptabs">${[['overview', 'Overview'], ['insights', 'Insights'], ['settings', 'Settings']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="ptab:${k}">${l}</a>`).join('')}</div>`;
    if (tab === 'overview') {
      return head + `<div class="u-pbody"><div class="u-psec"><h4>Connection</h4><div class="u-kv">
        <span>Status</span><span>${c.online ? 'Connected' : 'Disconnected'}</span>
        <span>Connection</span><span>${esc(conLabel(c))}</span>${c.medium === 'wifi' ? `<span>Uplink</span><span>${esc(host(m))} (${esc(c.iface)})</span>` : ''}
        <span>Network</span><span>${esc(c.online ? netLabel(c) : '—')}</span><span>IP Address</span><span>${esc(c.ip || '—')}</span><span>MAC Address</span><span>${esc(c.mac)}${c.privateMac ? ' <span class="u-mut3">(private)</span>' : ''}</span>
        ${c.hostname ? `<span>Hostname</span><span>${esc(c.hostname)}</span>` : ''}<span>Uptime</span><span>${c.online ? fmtDur(c.conn) : '—'}</span>
        <span>First Seen</span><span>${c.first ? esc(fmtDate(c.first * 1000)) : '—'}</span><span>Last Seen</span><span>${c.online ? 'Now' : esc(ago(c.last))}</span>
        ${c.lease ? `<span>DHCP Lease</span><span>${fmtDur(c.lease.rem, true)} left</span>` : ''}</div></div>
        ${c.medium === 'wifi' ? `<div class="u-psec"><h4>WiFi</h4><div class="u-kv"><span>Experience</span><span style="color:${expColor(c.exp)}" title="${esc(Object.entries(c.expSub || {}).map(([k, v]) => `${EXP_LBL[k]} ${Math.round(v)}`).join(' · '))}">${c.exp == null ? '—' : c.exp + '%'}${c.expBy ? ` <span class="u-mut" style="font-size:12px">limited by ${EXP_LBL[c.expBy]}</span>` : ''}</span>
        <span>Signal</span><span style="color:${sigColor(c.rssi)}">${sigTxt(c.rssi)}</span><span>Noise</span><span>${c.noise == null ? '—' : c.noise + ' dBm'}</span>
        <span>Technology</span><span>${esc(c.gen || '—')}${c.mlo ? ' · MLO' : c.mloCap ? ' · MLO capable' : ''}</span><span>Channel Width</span><span>${c.bw ? c.bw + ' MHz' : '—'}</span>
        <span>TX / RX Rate</span><span>${fmtBps(c.txr)} / ${fmtBps(c.rxr)}</span><span>TX Retries</span><span>${c.retry == null ? '—' : pct(c.retry, 1)}</span><span>Disconnects (1h)</span><span>${c.disc1h || 0}</span><span>Security</span><span>${esc(c.auth || '—')}</span></div></div>` : ''}
        <div class="u-psec"><h4>Usage</h4><div class="u-kv"><span>24 Hours</span><span>${fmtBytes(c.use24)}</span><span>This Month</span><span>${c.month ? `↓ ${fmtBytes(c.month.download)} · ↑ ${fmtBytes(c.month.upload)}` : '—'}</span>
        <span>DNS Queries (24h)</span><span>${c.dns ? fmtNum((c.dns.allowed || 0) + (c.dns.blocked || 0)) : '—'}</span><span>Blocked (24h)</span><span>${c.dns ? `<span style="color:${C.red}">${fmtNum(c.dns.blocked)}</span>` : '—'}</span></div></div>
        <div class="u-pacts"><button class="u-btn sec" disabled title="Read-only: the router is managed from its own web UI">Block</button><button class="u-btn sec" disabled title="Read-only">Reconnect</button><button class="u-btn sec" disabled title="Read-only">Forget</button></div></div>`;
    }
    if (tab === 'insights') {
      const mac = (c.macs || [c.mac]).map((x) => x.replace(/[^0-9A-Fa-f:]/g, '')).join('|');
      // Pi-hole per-client series carry the MAC when the collector could match it, else only the IP
      const ipSel = c.ip ? ` or asus_router_pihole_%s{client_ip="${String(c.ip).replace(/[^0-9a-fA-F.:]/g, '')}"}` : '';
      const pq = (mt) => `asus_router_pihole_${mt}{mac=~"${mac}"}${ipSel.replace('%s', mt)}`;
      const [d, u, apps, sig, dBlk, dTop, dNx] = await Promise.all([
        QR(`sum(rate(asus_router_app_receive_bytes_total{mac=~"${mac}"}[10m])) * 8`, '1D'), QR(`sum(rate(asus_router_app_transmit_bytes_total{mac=~"${mac}"}[10m])) * 8`, '1D'),
        QS(`topk(8, sum by (app) (increase(asus_router_app_receive_bytes_total{mac=~"${mac}"}[24h]) + increase(asus_router_app_transmit_bytes_total{mac=~"${mac}"}[24h])))`, undefined, 120000),
        c.medium === 'wifi' ? QR(`max(asus_router_wifi_client_rssi_dbm{mac=~"${mac}"})`, '1D') : Promise.resolve([]),
        QS(`topk(6, max by (domain) (${pq('client_blocked_domain_queries_24h')}))`, undefined, 120000), QS(`topk(6, max by (domain) (${pq('client_domain_queries_24h')}) unless on (domain) max by (domain) (${pq('client_blocked_domain_queries_24h')}))`, undefined, 120000),
        QS(`sum(max by (client_ip) (${pq('client_nxdomain_24h')}))`, undefined, 120000)]);
      const at = sum(apps.map((a) => a.v)) || 1;
      const dRows = (rs, color) => { const s = rs.slice().sort((a, b) => b.v - a.v), mx = (s[0] || {}).v || 1; return s.map((r) => `<div class="u-row" style="padding:4px 0"><span style="width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(r.m.domain)}">${esc(r.m.domain)}</span>${bar(r.v / mx, color, 90)}<span style="margin-left:auto">${fmtNum(r.v)}</span></div>`).join(''); };
      const dnsSec = c.dns || dBlk.length || dTop.length ? `<div class="u-psec"><h4>DNS (24h)</h4><div class="u-kv"><span>Queries</span><span>${c.dns ? fmtNum((c.dns.allowed || 0) + (c.dns.blocked || 0)) : '—'}</span><span>Blocked</span><span style="color:${C.red}">${c.dns ? fmtNum(c.dns.blocked || 0) : '—'}</span><span title="Lookups answered NXDOMAIN (name does not exist)">Failed Lookups</span><span>${fmtNum(one(dNx) || 0)}</span></div>
          ${dBlk.length ? `<div class="u-mut" style="font-size:12px;margin:10px 0 2px">Top blocked domains</div>${dRows(dBlk, C.red)}` : ''}
          ${dTop.length ? `<div class="u-mut" style="font-size:12px;margin:10px 0 2px">Top allowed domains</div>${dRows(dTop, C.blue)}` : ''}</div>` : '';
      return head + `<div class="u-pbody"><div class="u-psec"><h4>Traffic (24h)</h4>${chart([{ name: 'Download', color: C.down, p: (d[0] || { p: [] }).p }, { name: 'Upload', color: C.up, p: (u[0] || { p: [] }).p, fill: 0.15 }], { padL: 150, xt: 3, h: 130, fmt: (v) => U.fmtShort(v) + 'bps', noX: false })}</div>
        <div class="u-psec"><h4>Top Applications (24h)</h4>${apps.sort((a, b) => b.v - a.v).map((a, i) => `<div class="u-row" style="padding:4px 0">${dot(C.series[i % 9])}<span style="width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(appName(a.m.app))}">${esc(appName(a.m.app))}</span>${bar(a.v / at, C.series[i % 9], 120)}<span style="margin-left:auto">${fmtBytes(a.v)}</span></div>`).join('') || '<span class="u-mut">No application data</span>'}</div>
        ${sig.length ? `<div class="u-psec"><h4>Signal (24h)</h4>${chart([{ name: 'Signal', color: C.green, p: sig[0].p, area: false }], { padL: 150, xt: 3, h: 110, min: -95, max: -30, fmt: (v) => Math.round(v) + ' dBm' })}</div>` : ''}${dnsSec}</div>`;
    }
    return head + `<div class="u-pbody"><div class="u-note">${ic('lock', 16)}<span>Read-only. Names, fixed IPs and blocking are managed in the ASUS web interface; this app only reflects them.</span></div>
      <div class="u-psec"><h4>Client Settings</h4><div class="u-kv"><span>Alias</span><span>${esc(c.name)}</span><span>Fixed IP Address</span><span>${c.lease && c.lease.rem > 86400 * 30 ? 'Yes' : 'Not reported'}</span><span>Network</span><span>${esc(c.online ? netLabel(c) : '—')}</span><span>Device Type</span><span>${esc(KIND_LABEL[c.kind])} <span class="u-mut3">(${esc(c.kindRaw || 'auto')})</span></span></div></div></div>`;
  };

  // ------------------------------------------------------------------ device / radio side panels
  U.panels.device = async (p) => {
    const m = await U.core(), tab = p.tab || 'overview';
    const head = `<div class="u-phd">${U.routerImg(56)}<h2>${esc(host(m))}</h2><div class="u-mut">${esc(fwName(m))} · <span style="color:${C.green}">Online</span></div>
      <div class="u-row" style="gap:18px;margin-top:4px">${udW(m.wanRx, m.wanTx)}</div></div>
      <div class="u-ptabs">${[['overview', 'Overview'], ['ports', 'Ports'], ['radios', 'Radios'], ['settings', 'Settings']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="ptab:${k}">${l}</a>`).join('')}</div>`;
    if (tab === 'overview') return head + `<div class="u-pbody"><div class="u-psec"><h4>Device</h4><div class="u-kv"><span>Model</span><span>${esc(host(m))}</span><span>Firmware</span><span>${esc((m.info.firmware || '').replace(/_/g, ' '))}</span><span>Build</span><span>${esc(m.info.buildno || '—')}</span><span>Kernel</span><span>${esc(m.info.kernel || '—')}</span><span>Latest Stable</span><span>${esc((m.fw.latest || '—').replace(/_/g, '.'))}</span><span>LAN IP</span><span>${esc(m.info.lan_ip || '—')}</span><span>Uptime</span><span>${fmtDur(m.uptime)}</span></div></div>
      <div class="u-psec"><h4>System</h4><div class="u-kv"><span>CPU</span><span>${bar(m.cpu, C.blue, 90)} ${pct(m.cpu)}</span><span>Memory</span><span>${bar(m.mem, C.up, 90)} ${pct(m.mem)}</span><span>Load (1 min)</span><span>${m.load == null ? '—' : m.load.toFixed(2)}</span><span>Temperature</span><span>${m.temp == null ? '—' : Math.round(m.temp) + ' °C'}</span></div></div>
      <div class="u-psec"><h4>Internet</h4><div class="u-kv"><span>WAN</span><span>${wanIsUp(m) ? 'Connected' : 'Disconnected'} (${esc(m.wan.proto || '')})</span><span>WAN IP</span><span>${esc(m.wan.ip || '—')}</span><span>Gateway</span><span>${esc(m.wan.gateway || '—')}</span><span>Public IP</span><span>${esc(m.wan.public_ip || '—')}</span><span>DNS</span><span>${esc(m.wan.dns || '—')}</span></div></div>
      <div class="u-pacts"><button class="u-btn sec" disabled title="Read-only">Restart</button><button class="u-btn sec" disabled title="Read-only">Locate</button><a class="u-btn sec" href="${location.protocol}//${esc(m.info.lan_ip || location.hostname)}" target="_blank" rel="noopener">Open Router UI</a></div></div>`;
    if (tab === 'ports') return head + `<div class="u-pbody">${m.ports.map((q) => `<div class="u-row" style="padding:7px 0;border-bottom:1px solid var(--row)"><span class="u-dot" style="background:${q.up ? C.green : 'var(--off)'}"></span><b style="width:36px">${esc(q.port)}</b><span class="u-mut" style="flex:1">${esc(q.label)}</span><span>${q.up ? (q.speed >= 1000 ? q.speed / 1000 + ' GbE' : q.speed + ' Mbps') : 'Down'}</span></div>`).join('')}<a class="u-lnk" data-nav="ports">Open Port Manager</a></div>`;
    if (tab === 'radios') return head + `<div class="u-pbody">${m.radios.map((r) => `<a class="u-row" data-act="open:radio:${esc(r.radio)}" style="padding:8px 0;border-bottom:1px solid var(--row)">${dot(bandColor(r.band))}<b style="width:64px;font-weight:500">${esc(r.label)}</b><span class="u-mut" style="flex:1">Ch ${esc(r.chanspec || r.channel)} · ${r.width} MHz</span><span>${nCl(r.clients.length)}</span></a>`).join('')}</div>`;
    return head + `<div class="u-pbody"><div class="u-note">${ic('lock', 16)}<span>Device settings are read-only here. Use the ASUS web interface to change them.</span></div><div class="u-kv"><span>Hardware Acceleration</span><span>${(await QS('asus_router_hw_acceleration_enabled', undefined, 300000)).map((r) => `${r.m.engine === 'flow_cache' ? 'Flow Cache' : r.m.engine === 'runner' ? 'Runner' : esc(r.m.engine)} ${r.v === 1 ? 'On' : 'Off'}`).join(' · ') || '—'}</span><span>Name</span><span>${esc(host(m))}</span>${await (async () => { const cf = await U.rcfg(); const ssh = cf.set.ssh;
        return `<span>Management</span><span title="Device SSH and web interface access">${ssh ? `SSH ${ssh === 2 ? 'LAN' : 'LAN+WAN'}:${cf.set.ssh_port ?? 22}` : 'SSH off'} · ${esc(['HTTP', 'HTTPS', 'HTTP+HTTPS'][cf.set.web_protocol] || 'Web')}${cf.set.web_access_from_wan ? ' · WAN on' : ''}</span>
        <span>NTP</span><span>${esc([cf.info.ntp_server0, cf.info.ntp_server1].filter(Boolean).join(', ') || '—')}${cf.set.ntp_synced == null ? '' : cf.set.ntp_synced ? ' · Synced' : ' · Not synced'}</span><span>Time Zone</span><span>${U.tzLabel ? U.tzLabel(cf.info.time_zone) : esc(cf.info.time_zone || '—')}</span>`; })()}</div><a class="u-lnk" data-act="set:settings:sec:system" data-nav="settings">Open System settings</a></div>`;
  };
  U.panels.radio = async (p) => {
    const m = await U.core(), r = m.radios.find((x) => x.radio === p.id);
    if (!r) return '<div class="u-phd"><h2>Radio not found</h2></div>';
    const util = await QR(`asus_router_wifi_channel_utilization_ratio{type="busy",radio="${r.radio}"}`, '1D');
    return `<div class="u-phd">${U.avatar('radios', 60, bandColor(r.band))}<h2>${esc(host(m))} · ${esc(r.label)}</h2><div class="u-mut">${esc(r.radio)} · Channel ${esc(r.chanspec || r.channel)}</div></div>
      <div class="u-pbody"><div class="u-psec"><h4>Radio</h4><div class="u-kv"><span>Status</span><span>${r.up ? 'Online' : 'Off'}</span><span>Channel</span><span>${esc(r.chanspec || r.channel)}</span><span>Channel Width</span><span>${r.width || '—'} MHz</span><span>Transmit Power</span><span>${r.txpower == null ? '—' : r.txpower + ' dBm'}</span><span>Noise Floor</span><span>${r.noise == null ? '—' : r.noise + ' dBm'}</span><span>Temperature</span><span>${r.temp == null ? '—' : r.temp + ' °C'}</span><span>Utilization</span><span>${pct(r.busy)}</span></div></div>
      <div class="u-psec"><h4>Utilization (24h)</h4>${chart(util.map((x) => ({ name: 'Busy', color: bandColor(r.band), p: x.p.map(([t, v]) => [t, v * 100]) })), { padL: 150, xt: 3, h: 120, max: 100, fmt: (v) => Math.round(v) + '%' })}</div>
      <div class="u-psec"><h4>SSIDs</h4>${r.ssids.filter((s) => !/^[0-9a-f]{16,}$/i.test(s.ssid)).map((s) => `<div class="u-row" style="padding:4px 0"><span class="u-dot" style="background:${s.up ? C.green : 'var(--off)'}"></span><span style="flex:1">${esc(/^[0-9a-f]{16,}$/i.test(s.ssid) ? 'Backhaul (hidden)' : s.ssid)}</span><span class="u-mut">${esc(s.ifname)} · ${nCl(s.clients)}</span></div>`).join('')}</div>
      <div class="u-psec"><h4>Clients (${r.clients.length})</h4>${r.clients.map((c) => `<a class="u-row" data-act="open:client:${esc(c.mac)}" style="padding:4px 0">${U.avatar(c.kind, 24)}<span style="flex:1">${esc(c.name)}</span><span style="color:${sigColor(c.rssi)}">${sigTxt(c.rssi)}</span></a>`).join('') || '<span class="u-mut">No clients</span>'}</div></div>`;
  };

  // ================================================================== INSIGHTS
  U.pages.insights = async () => {
    const st = S('insights'), tab = st.tab || 'tmon';
    const tabs = `<div class="u-tabs">${[['tmon', 'Traffic Monitor'], ['flows', 'Flows'], ['traffic', 'Traffic'], ['internet', 'Internet'], ['dns', 'DNS'], ['wifi', 'WiFi']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="set:insights:tab:${k}">${l}</a>`).join('')}</div>`;
    const body = await (INS[tab] || INS.flows)(st);
    return `<div class="u-page"><div class="u-ph"><h1>Insights</h1><span class="u-sp"></span>${body.tools || ''}</div>${tabs}${body.html}</div>`;
  };
  const INS = {};
  INS.flows = async (st) => {
    const mode = st.fmode || 'live', range = st.frange || '1H', q = (st.fq || '').toLowerCase(), view = st.fview || 'all';
    U._fr = Date.now();
    const views = seg('insights', 'fview', [['all', 'All Flows'], ['blocked', 'Blocked'], ['threats', 'Threats']], view);
    const exportBtn = '<a class="u-tbtn" data-act="csv:flows" title="Download the rows shown as a CSV file">' + ic('download', 15) + 'Export</a>';
    if (view === 'blocked' || view === 'threats') {
      const thr = view === 'threats';
      const [bl, m0] = await Promise.all([QS(`asus_router_pihole_client_blocked_list_queries_24h${thr ? '{threat="1"}' : ''}`, undefined, 60000), U.core()]);
      const byMac0 = {}; m0.clients.concat(m0.offlineAll || m0.offline).forEach((c) => { (c.macs || [c.mac]).forEach((x) => { byMac0[x] = c; }); });
      let bls = bl.map((r) => ({ mac: r.m.mac, name: r.m.name, ip: r.m.client_ip, domain: r.m.domain, list: r.m.list, threat: r.m.threat === '1', n: r.v })).filter((r) => r.n > 0);
      if (q) bls = bls.filter((r) => [r.name, r.ip, r.domain, r.list].some((x) => x && String(x).toLowerCase().includes(q)));
      const pol = (r) => (r.threat ? 'Threat feed' : 'Content Filter') + ' · ' + (r.list || 'Pi-hole');
      bls.sort((a, b) => b.n - a.n);
      U._csv = { name: `${thr ? 'threat' : 'blocked'}-flows-24h`, head: ['Source', 'Source IP', 'MAC', 'Destination', 'Action', 'Policy', 'List', 'Queries (24h)'], rows: bls.map((r) => [r.name || '', r.ip || '', r.mac || '', r.domain, 'Blocked', r.threat ? 'Threat feed' : 'Content Filter', r.list || '', r.n]) };
      return {
        tools: exportBtn,
        html: `<div class="u-row" style="margin-bottom:12px">${views}<input class="u-input" id="u-fq" data-filter="fq" placeholder="Filter by client, IP or domain" value="${esc(st.fq || '')}"><span class="u-mut">${bls.length} ${thr ? 'threat' : 'blocked'} destinations · ${U.fmtNum(sum(bls.map((r) => r.n)))} queries in 24 h</span></div>
        <div class="u-tw"><table class="u-t"><thead><tr><th>Source</th><th>Source IP</th><th>Destination</th><th>Action</th><th>Policy</th><th class="r">Queries (24h)</th></tr></thead><tbody>
        ${bls.slice(0, 300).map((r) => { const c = byMac0[r.mac] || {}; return `<tr data-act="open:client:${esc(r.mac)}"><td><span class="u-nm">${U.avatar(c.kind || 'unknown', 26)}<b>${esc(r.name || r.mac)}</b></span></td><td>${esc(r.ip || '—')}</td><td>${esc(r.domain)}</td><td>${pill('Blocked', C.red)}</td><td class="${r.threat ? '' : 'u-mut'}" ${r.threat ? `style="color:${C.red}"` : ''}>${esc(pol(r))}</td><td class="r">${U.fmtNum(r.n)}</td></tr>`; }).join('') || `<tr><td colspan="6" class="u-mut" style="text-align:center;padding:30px">${thr ? 'No threats blocked in the last 24 h' : 'No blocked flows'}</td></tr>`}</tbody></table></div>
        <div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>${thr ? 'Threats are lookups blocked by the threat-feed lists (TIF, Phishing Army, DynDNS abuse), per client and domain in the last 24 h.' : 'Blocked flows are DNS lookups that Pi-hole answered with a block, with the list that matched (top destinations per client, last 24 h).'} The router's firewall drops are counted in System Log, not per flow.</span></div>`,
      };
    }
    const rx = mode === 'live' ? 'rate(asus_router_service_receive_bytes_total[2m]) * 8' : `increase(asus_router_service_receive_bytes_total[${promDur(range)}])`;
    const tx = mode === 'live' ? 'rate(asus_router_service_transmit_bytes_total[2m]) * 8' : `increase(asus_router_service_transmit_bytes_total[${promDur(range)}])`;
    const [d, u, m, flows] = await Promise.all([QS(rx, undefined, 15000), QS(tx, undefined, 15000), U.core(), QS('asus_router_service_flows')]);
    const key = (r) => r.m.mac + '|' + r.m.service, rows = {};
    d.forEach((r) => { rows[key(r)] = { mac: r.m.mac, name: r.m.name, service: r.m.service, d: r.v, u: 0 }; });
    u.forEach((r) => { const k = key(r); (rows[k] = rows[k] || { mac: r.m.mac, name: r.m.name, service: r.m.service, d: 0, u: 0 }).u = r.v; });
    const byMac = {}; m.clients.concat(m.offlineAll || m.offline).forEach((c) => { (c.macs || [c.mac]).forEach((x) => { byMac[x] = c; }); });
    let list = Object.values(rows).filter((r) => r.d + r.u > (mode === 'live' ? 100 : 1000));
    if (q) list = list.filter((r) => [r.name, r.service, (byMac[r.mac] || {}).ip].some((x) => x && String(x).toLowerCase().includes(q)));
    list.sort((a, b) => (b.d + b.u) - (a.d + a.u));
    const f = mode === 'live' ? fmtBps : fmtBytes;
    U._csv = { name: `flows-${mode === 'live' ? 'live' : range}`, head: ['Source', 'Source IP', 'MAC', 'Destination / Service', 'Network', mode === 'live' ? 'Download (bit/s)' : 'Download (bytes)', mode === 'live' ? 'Upload (bit/s)' : 'Upload (bytes)'],
      rows: list.map((r) => { const c = byMac[r.mac] || {}; return [r.name || '', c.ip || '', r.mac, r.service, c.guest ? U.guest.name : c.network ? 'Default' : '', Math.round(r.d), Math.round(r.u)]; }) };
    return {
      tools: `${seg('insights', 'fmode', [['live', 'Live'], ['history', 'History']], mode)}${mode === 'history' ? ranges('insights', 'frange', range, ['1H', '1D', '1W']) + `<select class="u-input" style="width:auto;height:30px" data-select="insights:fri" title="Refresh Interval">${[['1m', 'Refresh: 1 min'], ['5m', 'Refresh: 5 min'], ['off', 'Refresh: Off']].map(([v, l]) => `<option value="${v}" ${(st.fri || '5m') === v ? 'selected' : ''}>${l}</option>`).join('')}</select>` : ''}${exportBtn}`,
      html: `<div class="u-row" style="margin-bottom:12px">${views}<input class="u-input" id="u-fq" data-filter="fq" placeholder="Filter by client, IP or destination" value="${esc(st.fq || '')}"><span class="u-mut">${list.length} flow groups · <span title="Client-to-Internet connections in the router's connection tracking (LAN traffic to the router itself, such as DNS, is not included)">${one(flows) == null ? '—' : one(flows)} Internet connections now</span></span>${mode === 'live' ? `<span class="u-row u-mut3" style="margin-left:auto;gap:6px">${dot(C.green)}Live · refreshes every 30 s</span>` : ''}</div>
      <div class="u-tw"><table class="u-t"><thead><tr><th>Source</th><th>Source IP</th><th>Destination / Service</th><th>Network</th><th class="r">Download</th><th class="r">Upload</th><th class="r">Total</th><th>Share</th></tr></thead><tbody>
      ${(() => { const tot = sum(list.map((r) => r.d + r.u)) || 1; return list.slice(0, 200).map((r) => { const c = byMac[r.mac] || {}; return `<tr data-act="open:client:${esc(r.mac)}"><td><span class="u-nm">${U.avatar(c.kind || 'unknown', 26)}<b>${esc(r.name || r.mac)}</b></span></td><td>${esc(c.ip || '—')}</td><td>${esc(r.service)}</td><td>${esc(c.guest ? U.guest.name : c.network ? 'Default' : '—')}</td><td class="r" style="color:${C.down}">${f(r.d)}</td><td class="r" style="color:${C.up}">${f(r.u)}</td><td class="r">${f(r.d + r.u)}</td><td>${bar((r.d + r.u) / tot, C.blue, 80)}</td></tr>`; }).join(''); })() || '<tr><td colspan="8" class="u-mut" style="text-align:center;padding:30px">No flows</td></tr>'}</tbody></table></div>
      <div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>Flows are grouped per client and destination service from the router's connection tracking (byte deltas each minute). Individual sessions cannot be terminated from here.</span></div>`,
    };
  };
  INS.traffic = async (st) => {
    const range = st.trange || '1D', dur = promDur(range);
    let apps;
    if (range === '1W' || range === '1M') {
      const days = range === '1W' ? 7 : 30, cut = new Date(Date.now() - days * 86400000).toISOString().slice(0, 10);
      const rs = await QS('asus_router_app_daily_bytes', undefined, 300000), o = {};
      rs.filter((r) => r.m.date >= cut).forEach((r) => { const a = (o[r.m.app] = o[r.m.app] || { app: r.m.app, d: 0, u: 0 }); a[r.m.direction === 'upload' ? 'u' : 'd'] += r.v; });
      apps = Object.values(o);
    } else {
      const [d, u] = await Promise.all([QS(`sum by (app) (increase(asus_router_app_receive_bytes_total[${dur}]))`, undefined, 120000), QS(`sum by (app) (increase(asus_router_app_transmit_bytes_total[${dur}]))`, undefined, 120000)]);
      const o = {}; d.forEach((r) => { o[r.m.app] = { app: r.m.app, d: r.v, u: 0 }; }); u.forEach((r) => { (o[r.m.app] = o[r.m.app] || { app: r.m.app, d: 0, u: 0 }).u = r.v; });
      apps = Object.values(o);
    }
    apps.forEach((a) => { a.t = a.d + a.u; }); apps.sort(by('t'));
    const tot = sum(apps.map((a) => a.t)) || 1;
    const [svc] = await Promise.all([QS(`topk(15, sum by (service) (increase(asus_router_service_receive_bytes_total[${range === '1H' ? '1h' : '24h'}]) + increase(asus_router_service_transmit_bytes_total[${range === '1H' ? '1h' : '24h'}])))`, undefined, 120000)]);
    const stot = sum(svc.map((s) => s.v)) || 1;
    return {
      tools: ranges('insights', 'trange', range),
      html: `<div class="u-grid2"><div class="u-card"><h3>Applications</h3><div class="u-row" style="gap:24px;align-items:flex-start">${donut(apps.slice(0, 8).map((a, i) => ({ v: a.t, color: C.series[i], name: appName(a.app) })), 170, 16, `Total<b>${fmtBytes(tot)}</b>`)}
        <div style="flex:1;min-width:0">${apps.slice(0, 12).map((a, i) => `<div class="u-row" style="padding:5px 0;border-bottom:1px solid var(--row)">${dot(C.series[i] || C.grey)}<span style="flex:1">${esc(appName(a.app))}</span><span style="color:${C.down};width:80px;text-align:right">${fmtBytes(a.d)}</span><span style="color:${C.up};width:80px;text-align:right">${fmtBytes(a.u)}</span><span style="width:50px;text-align:right" class="u-mut">${pct(a.t / tot)}</span></div>`).join('') || '<span class="u-mut">No data</span>'}</div></div></div>
        <div class="u-card"><h3>Destinations (services) · ${range === '1H' ? '1 hour' : '24 hours'}</h3>${svc.sort((a, b) => b.v - a.v).map((s, i) => `<div class="u-row" style="padding:5px 0">${dot(C.series[i % 9])}<span style="width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(s.m.service)}</span>${bar(s.v / stot, C.series[i % 9], 160)}<span style="margin-left:auto">${fmtBytes(s.v)}</span></div>`).join('') || '<span class="u-mut">No data</span>'}</div></div>
        <div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>Application identification comes from the router's Traffic Analyzer (DNS-based); destinations come from connection tracking with DNS names from Pi-hole.</span></div>`,
    };
  };
  // WAN data usage as the router's own traffic meter (rstats) counts it: the same source as Monthly Data Usage.
  // daily: bar chart of the last 30 days (table: also the per-day rows, as the ASUS Traffic Monitor lists them)
  const localDay = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const usageRow = (label, v, mx, note = '') => { const t = v.download + v.upload;
    return `<tr><td><b>${label}</b>${note}</td><td style="width:45%"><div style="display:flex;height:8px;border-radius:4px;overflow:hidden;background:var(--row);width:${Math.max(2, (t / mx) * 100).toFixed(1)}%"><i style="flex:${v.download};background:${C.down}"></i><i style="flex:${v.upload};background:${C.up}"></i></div></td><td class="r">${fmtBytes(v.download)}</td><td class="r">${fmtBytes(v.upload)}</td><td class="r"><b>${fmtBytes(t)}</b></td></tr>`; };
  function wanUsage(use, umode, table) {
    const ukey = umode === 'monthly' ? 'month' : 'date', ub = {};
    use.forEach((r) => { const k = r.m[ukey]; if (!k) return; ub[k] = ub[k] || { download: 0, upload: 0 }; ub[k][r.m.direction] = r.v; });
    const ukeys = Object.keys(ub).sort().slice(umode === 'monthly' ? -12 : -30);
    if (!ukeys.length) return '<div class="u-empty" style="height:160px">No usage data from the router</div>';
    const mx = Math.max(...ukeys.map((k) => ub[k].download + ub[k].upload)) || 1;
    if (umode === 'monthly') {
      return `<div class="u-tw" style="border:0"><table class="u-t"><thead><tr><th>Month</th><th></th><th class="r">Download</th><th class="r">Upload</th><th class="r">Total</th></tr></thead><tbody>${ukeys.slice().reverse().map((k, i) => { const [y, mo] = k.split('-');
        return usageRow(`${MN[+mo - 1] || mo} ${y}`, ub[k], mx, i === 0 ? ' <span class="u-mut3">(so far)</span>' : ''); }).join('')}</tbody></table></div>`;
    }
    const pt = (dir) => ukeys.map((k) => [new Date(k + 'T12:00:00').getTime(), ub[k][dir] || 0]);
    const tD = sum(ukeys.map((k) => ub[k].download)), tU = sum(ukeys.map((k) => ub[k].upload));
    return `${chart([{ name: 'Download', color: C.down, p: pt('download') }, { name: 'Upload', color: C.up, p: pt('upload') }], { h: 180, bars: true, stack: true, fmt: (v) => fmtBytes(v, 0) })}
        <div class="u-legend" style="margin-top:8px"><span><i style="background:${C.down}"></i>Download ${fmtBytes(tD)}</span><span><i style="background:${C.up}"></i>Upload ${fmtBytes(tU)}</span><span class="u-mut3">last ${ukeys.length} days · ${fmtBytes((tD + tU) / ukeys.length)} per day</span></div>
        ${table ? `<div class="u-tw" style="border:0;margin-top:12px"><table class="u-t"><thead><tr><th>Date</th><th></th><th class="r">Download</th><th class="r">Upload</th><th class="r">Total</th></tr></thead><tbody>${ukeys.slice().reverse().map((k, i) => { const d = new Date(k + 'T12:00:00');
          return usageRow(`${MN[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`, ub[k], mx, i === 0 && k === localDay() ? ' <span class="u-mut3">(so far)</span>' : ''); }).join('')}</tbody></table></div>` : ''}`;
  }

  // ------------------------------------------------------------------ Insights > Traffic > Traffic Monitor
  // The ASUS router's Traffic Monitor page, same interface classes as the firmware's netdev_calc() (shared/misc.c):
  // Internet = WAN eth0, LAN = bridge br0, Wired = the other LAN interface (eth1, uplink of the LAN ports switch),
  // Wireless N = radio wlN plus its SSIDs wlN.x. In = bytes the router receives on it, Out = bytes it sends (as ASUS).
  // Real-time reads rt_network_* (Prometheus job node_rt, every 2 s); Last 24 Hours the node job (1 min);
  // Daily and Monthly the router's own traffic meter (rstats), which, like the ASUS page, keeps Internet only.
  const TM_RE = 'eth0|eth1|br0|wl[0-2]|wl[0-2][.][0-9]', TM_WIN = 180, TM_STEP = 2;
  const TM = [
    { k: 'INTERNET', name: 'Internet', sub: 'WAN · eth0', ck: 'green', t: (d) => d === 'eth0' },
    { k: 'BRIDGE', name: 'LAN', sub: 'bridge · br0', ck: 'cyan', t: (d) => d === 'br0' },
    { k: 'WIRED', name: 'Wired', sub: 'LAN ports · eth1', ck: 'grey', t: (d) => d === 'eth1' },
    { k: 'WIRELESS0', name: 'Wireless 2.4 GHz', sub: 'wl0 + SSIDs', band: '2.4GHz', t: (d) => /^wl0([.]\d)?$/.test(d) },
    { k: 'WIRELESS1', name: 'Wireless 5 GHz', sub: 'wl1 + SSIDs', band: '5GHz', t: (d) => /^wl1([.]\d)?$/.test(d) },
    { k: 'WIRELESS2', name: 'Wireless 6 GHz', sub: 'wl2 + SSIDs', band: '6GHz', t: (d) => /^wl2([.]\d)?$/.test(d) },
  ];
  // per-device series -> one summed series per class (query_range aligns every series to the same steps)
  const tmGroup = (rs) => TM.map((g) => { const acc = new Map();
    rs.filter((r) => r.m.device && g.t(r.m.device)).forEach((r) => r.p.forEach(([t, v]) => { if (isFinite(v)) acc.set(t, (acc.get(t) || 0) + v); }));
    return [...acc.entries()].sort((a, b) => a[0] - b[0]); });
  async function tmLive() {
    const end = Math.floor(Date.now() / 1000), start = end - TM_WIN;
    const q = (d) => U.prom('query_range', { query: `irate(rt_network_${d}_bytes_total{device=~"${TM_RE}"}[10s]) * 8`, start, end, step: TM_STEP })
      .then((rs) => rs.map((r) => ({ m: r.metric, p: r.values.map(([t, v]) => [t * 1000, +v]) })));
    const [rx, tx] = await Promise.all([q('receive'), q('transmit')]);
    return { rx: tmGroup(rx), tx: tmGroup(tx) };
  }
  const tmStats = (p) => { const v = p.map((x) => x[1]); return v.length ? { cur: v[v.length - 1], avg: sum(v) / v.length, max: Math.max(...v) } : { cur: null, avg: null, max: null }; };
  // stepS: seconds per point, to add up a Total (Last 24 Hours)
  const hms = (t) => { const d = new Date(t); return fmtTime(t).replace(' ', `:${String(d.getSeconds()).padStart(2, '0')} `); };
  function tmCard(g, rx, tx, stepS) {
    const col = g.band ? bandColor(g.band) : C[g.ck], a = tmStats(rx), b = tmStats(tx), f = (v) => (v == null ? '—' : fmtBps(v));
    const tot = (p) => fmtBytes(sum(p.map((x) => x[1])) / 8 * stepS);
    // colours by meaning, as everywhere else in the app (blue = download, purple = upload): on Internet In is the
    // download; on LAN, Wired and Wireless Out (router -> clients) is what the clients download
    const wan = g.k === 'INTERNET', cIn = wan ? C.down : C.up, cOut = wan ? C.up : C.down;
    const lIn = wan ? 'In · download' : 'In · from clients', lOut = wan ? 'Out · upload' : 'Out · to clients';
    // idle interfaces stay flat: the axis never goes below 1 Mbps, so a few Kbps of background chatter do not fill the chart
    const peak = Math.max(0, ...rx.map((x) => x[1]), ...tx.map((x) => x[1]));
    const row = (lbl, color, s, p) => `<tr><td><span class="u-row" style="gap:6px">${dot(color)}${lbl}</span></td><td class="r"><b>${f(s.cur)}</b></td><td class="r">${f(s.avg)}</td><td class="r">${f(s.max)}</td>${stepS ? `<td class="r">${rx.length || tx.length ? tot(p) : '—'}</td>` : ''}</tr>`;
    const ch = rx.length || tx.length ? chart([{ name: lIn, color: cIn, p: rx }, { name: lOut, color: cOut, p: tx }], { h: 170, xt: 4, max: peak < 1e6 ? 1e6 : undefined, fmt: (v) => U.fmtShort(v) + 'bps', xfmt: stepS ? undefined : hms }) : empty('No data from this interface', 170);
    return `<div class="u-sh" style="margin-bottom:6px"><h3 style="margin:0">${dot(col)} ${esc(g.name)} <span class="u-mut3" style="font-weight:400;font-size:12px">${esc(g.sub)}</span></h3></div>${ch}
      <table class="u-t" style="margin-top:8px"><thead><tr><th></th><th class="r">Current</th><th class="r">Average</th><th class="r">Peak</th>${stepS ? '<th class="r">Total</th>' : ''}</tr></thead>
      <tbody>${row(lIn, cIn, a, rx)}${row(lOut, cOut, b, tx)}</tbody></table>`;
  }
  // live loop: only while Real-time is on screen (2 s, like the ASUS page's 1 s chart as close as the router allows)
  U.timers.push(setInterval(async () => {
    if (U.page !== 'insights' || document.hidden || !U.root || U.root.style.display === 'none' || U._tmBusy) return;
    if (!U.root.querySelector('[data-tm-live]')) return;
    U._tmBusy = true;
    try {
      const d = await tmLive();
      TM.forEach((g, i) => {
        const el = U.root.querySelector(`[data-tmk="${g.k}"]`); if (!el) return;
        if (el.querySelector('.u-tip') && el.querySelector('.u-tip').style.display === '') return;   // keep a tooltip the user is reading
        el.querySelectorAll('[data-chart]').forEach((c) => { delete U.charts[c.dataset.chart]; });
        el.innerHTML = tmCard(g, d.rx[i], d.tx[i]);
      });
    } catch (e) { /* the last frame stays on screen */ } finally { U._tmBusy = false; }
  }, TM_STEP * 1000));
  INS.tmon = async (st) => {
    const v = st.tmv || 'realtime';
    const views = seg('insights', 'tmv', [['realtime', 'Real-time'], ['24h', 'Last 24 Hours'], ['daily', 'Daily'], ['monthly', 'Monthly']], v);
    const note = (t) => `<div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>${t}</span></div>`;
    const inout = 'In is what the router receives on that interface and Out what it sends, as on the ASUS page. Colours follow the rest of the app: blue is download (Internet In, and Out towards the clients on LAN, Wired and Wireless), purple is upload. Charts never scale below 1 Mbps, so an idle interface stays flat.';
    let html;
    if (v === 'daily' || v === 'monthly') {
      const use = await QS(v === 'monthly' ? 'asus_router_rstats_monthly_bytes' : 'asus_router_rstats_daily_bytes', undefined, 600000);
      html = `<div class="u-card"><div class="u-sh"><h3>${dot(C.green)} Internet <span class="u-mut3" style="font-weight:400;font-size:12px">${v === 'monthly' ? 'per month' : 'per day'} · router traffic meter</span></h3></div>${wanUsage(use, v, true)}</div>
        ${note('The router keeps daily and monthly history for Internet only (its rstats traffic meter), so the ASUS Daily and Monthly pages show Internet only too. LAN, Wired and Wireless have Real-time and Last 24 Hours.')}`;
    } else if (v === '24h') {
      const q = (d) => QR(`sum by (device) (rate(node_network_${d}_bytes_total{device=~"${TM_RE}"}[5m])) * 8`, '1D');
      const [rx, tx] = await Promise.all([q('receive'), q('transmit')]), R = tmGroup(rx), T = tmGroup(tx);
      html = `<div class="u-grid2">${TM.map((g, i) => `<div class="u-card">${tmCard(g, R[i], T[i], 300)}</div>`).join('')}</div>${note(inout + ' One point every 5 minutes.')}`;
    } else {
      let d = null;
      try { d = await tmLive(); } catch (e) { /* shown below */ }
      const none = !d || TM.every((g, i) => !d.rx[i].length && !d.tx[i].length);
      html = none ? `<div class="u-card">${empty('Live counters are not available yet (Prometheus job node_rt).', 200)}</div>`
        : `<div class="u-grid2">${TM.map((g, i) => `<div class="u-card" data-tmk="${g.k}">${tmCard(g, d.rx[i], d.tx[i])}</div>`).join('')}</div>${note(inout + ' Last 3 minutes, a point every 2 s.')}`;
    }
    const live = v === 'realtime' ? `<span class="u-row u-mut3" data-tm-live="1" style="gap:6px">${dot(C.green)}Live · every 2 s</span>` : '';
    return { tools: views, html: `${live ? `<div class="u-row" style="margin-bottom:12px"><span class="u-sp"></span>${live}</div>` : ''}${html}` };
  };
  INS.internet = async (st) => {
    const range = st.irange || '1D';
    const umode = st.iuse || 'daily';
    const [ping, loss, up, out, stD, stU, use] = await Promise.all([
      QR('asus_router_ping_rtt_seconds * 1000', range), QR('asus_router_ping_packet_loss_ratio * 100', range), QR('min_over_time(asus_router_wan_connected[5m])', range),
      QS('asus_router_wan_outage_start_timestamp_seconds', undefined, 120000), QR('asus_router_speedtest_download_bps', range === '1H' ? '1D' : range), QR('asus_router_speedtest_upload_bps', range === '1H' ? '1D' : range),
      QS(umode === 'monthly' ? 'asus_router_rstats_monthly_bytes' : 'asus_router_rstats_daily_bytes', undefined, 600000)]);
    const usage = wanUsage(use, umode);
    const upv = (up[0] || { p: [] }).p, upPct = upv.length ? sum(upv.map((p) => p[1])) / upv.length : null;
    const outs = out.slice().sort((a, b) => b.v - a.v).slice(0, 12);
    return {
      tools: ranges('insights', 'irange', range),
      html: `<div class="u-grid3" style="margin-bottom:14px"><div class="u-card"><span class="u-lbl">Availability</span><div class="u-big" style="color:${upPct == null ? 'inherit' : upPct >= 0.999 ? C.green : C.yellow}">${upPct == null ? '—' : (upPct * 100).toFixed(2) + '%'}</div><div style="margin-top:10px">${strip(bucket(upv, 60), 8)}</div></div>
        <div class="u-card"><span class="u-lbl">Latency now</span><div class="u-big">${(await U.core()).ping.map((p) => `<span style="font-size:15px;margin-right:12px">${esc(p.name)} <b>${p.rtt != null ? Math.round(p.rtt * 1000) : '—'} ms</b></span>`).join('')}</div></div>
        <div class="u-card"><span class="u-lbl">Outages recorded</span><div class="u-big">${out.length}</div><div class="u-mut" style="font-size:12px">${outs[0] ? 'Last: ' + esc(outs[0].m.start) + ' (' + esc(outs[0].m.reason) + ')' : 'None'}</div></div></div>
        <div class="u-grid2"><div class="u-card"><h3>Latency</h3>${chart(ping.map((r, i) => ({ name: r.m.name, color: C.series[i], p: r.p, area: false })), { h: 200, fmt: (v) => Math.round(v) + ' ms' })}${legend(ping.map((r, i) => ({ name: `${r.m.name} (${r.m.target || ''})`, color: C.series[i] })))}</div>
        <div class="u-card"><h3>Packet Loss</h3>${chart(loss.map((r, i) => ({ name: r.m.name, color: C.series[i], p: r.p, area: false })), { h: 200, fmt: (v) => v.toFixed(1) + '%' })}${legend(loss.map((r, i) => ({ name: r.m.name, color: C.series[i] })))}</div>
        <div class="u-card"><h3>Speed Tests</h3>${chart([{ name: 'Download', color: C.down, p: (stD[0] || { p: [] }).p, area: false }, { name: 'Upload', color: C.up, p: (stU[0] || { p: [] }).p, area: false }], { h: 200, fmt: (v) => U.fmtShort(v) + 'bps' })}${legend([{ name: 'Download (last test)', color: C.down }, { name: 'Upload (last test)', color: C.up }])}</div>
        <div class="u-card"><h3>Internet Outages</h3>${outs.map((o) => `<div class="u-row" style="padding:6px 0;border-bottom:1px solid var(--row)">${dot(o.m.reason === 'reboot' ? C.yellow : C.red)}<span style="width:150px">${esc(o.m.start)}</span><span class="u-mut" style="flex:1">${esc(o.m.reason === 'reboot' ? 'Router restart' : 'WAN link down')}</span><span>${esc(o.m.end ? 'until ' + o.m.end.slice(11) : 'ongoing')}</span></div>`).join('') || '<span class="u-mut">No outages</span>'}</div></div>
        <div class="u-card" style="margin-top:14px"><div class="u-sh"><h3>Data Usage <span class="u-mut3" style="font-weight:400;font-size:12px">(WAN, router traffic meter)</span></h3><span class="u-sp"></span>${seg('insights', 'iuse', [['daily', 'Daily'], ['monthly', 'Monthly']], umode)}</div>${usage}</div>`,
    };
  };
  INS.dns = async () => {
    // the router's own lookups (NTP, updates, monitoring) are not a client: shown apart, like UniFi does with the gateway
    const gw = ((await U.core()).info.lan_ip || '10.0.0.2').replace(/[^0-9.]/g, '');
    const [q5, cl, lists, fwd, msgs, own] = await Promise.all([QS('sum by (answer) (asus_router_pihole_queries_5m)'), QS(`sum by (name, status) (asus_router_pihole_client_queries_24h{client_ip!="${gw}"})`, undefined, 120000), QS('asus_router_pihole_list_blocked_24h', undefined, 120000), QR('asus_router_pihole_forward_reply_seconds_5m * 1000', '1D'), QS('asus_router_pihole_dnssec_enabled'), QS(`sum(asus_router_pihole_client_queries_24h{client_ip="${gw}"})`, undefined, 120000)]);
    const tot = sum(q5.map((r) => r.v)) || 1, per = {};
    cl.forEach((r) => { const p = (per[r.m.name] = per[r.m.name] || { name: r.m.name, a: 0, b: 0 }); p[r.m.status === 'blocked' ? 'b' : 'a'] += r.v; });
    const pl = Object.values(per).filter((p) => p.name !== '::' && p.name !== 'pi.hole').sort((a, b) => (b.a + b.b) - (a.a + a.b)).slice(0, 12);
    return {
      html: `<div class="u-grid3" style="margin-bottom:14px">${q5.sort((a, b) => b.v - a.v).slice(0, 3).map((r) => `<div class="u-card"><span class="u-lbl">${esc(r.m.answer)} (5 min)</span><div class="u-big">${fmtNum(r.v)}</div><div style="margin-top:8px">${bar(r.v / tot, r.m.answer === 'blocked' ? C.red : C.blue, 200)}</div></div>`).join('')}</div>
      <div class="u-grid2"><div class="u-card"><h3>DNS Queries per Client (24h)</h3>${pl.map((p) => `<div class="u-row" style="padding:5px 0;border-bottom:1px solid var(--row)"><span style="flex:1">${esc(p.name)}</span><span style="width:90px;text-align:right">${fmtNum(p.a + p.b)}</span><span style="width:110px;text-align:right;color:${p.b ? C.red : 'var(--tx3)'}">${fmtNum(p.b)} blocked</span></div>`).join('') || '<span class="u-mut">No data</span>'}${one(own) ? `<div class="u-mut3" style="font-size:12px;margin-top:8px">Not counted as a client: ${esc(host({ info: {} }))} itself made ${fmtNum(one(own))} queries (NTP, updates, monitoring).</div>` : ''}</div>
      <div class="u-card"><h3>Blocked by List (24h)</h3>${lists.sort((a, b) => b.v - a.v).map((r) => `<div class="u-row" style="padding:5px 0;border-bottom:1px solid var(--row)"><span style="flex:1">${esc(r.m.list)}</span><span>${fmtNum(r.v)}</span></div>`).join('') || '<span class="u-mut">No data</span>'}
        <h3 style="margin-top:16px">Upstream Reply Time</h3>${chart(fwd.map((r, i) => ({ name: r.m.upstream || 'Upstream', color: C.series[i], p: r.p, area: false })), { h: 130, fmt: (v) => Math.round(v) + ' ms' })}
        <div class="u-mut" style="font-size:12px;margin-top:6px">DNSSEC ${one(msgs) ? 'enabled' : 'disabled'} · Encrypted DNS (DoT) via stubby</div></div></div>`,
    };
  };
  INS.wifi = async (st) => {
    const range = st.wrange || '1D';
    const [ev, ret, cnt] = await Promise.all([QR('sum by (event) (increase(asus_router_wifi_events_total[30m]))', range === '1H' ? '1D' : range), QR('sum by (band) (rate(asus_router_wifi_client_transmit_retries_total[10m]) * on(mac) group_left(band) max by (mac, band) (asus_router_wifi_client_info)) / (sum by (band) ((rate(asus_router_wifi_client_transmit_packets_total[10m]) + rate(asus_router_wifi_client_transmit_retries_total[10m])) * on(mac) group_left(band) max by (mac, band) (asus_router_wifi_client_info)) > 0) * 100', range), QR('count by (band) (asus_router_wifi_client_info)', range)]);
    return {
      tools: ranges('insights', 'wrange', range, ['1D', '1W']),
      html: `<div class="u-grid2"><div class="u-card"><h3>WiFi Clients by Band</h3>${chart(cnt.map((r) => ({ name: U.BAND_CH[r.m.band] || r.m.band, color: bandColor(r.m.band), p: r.p, fill: 0.1 })), { h: 200, int: true, fmt: (v) => Math.round(v) })}${legend(cnt.map((r) => ({ name: U.BAND_CH[r.m.band] || r.m.band, color: bandColor(r.m.band) })))}</div>
      <div class="u-card"><h3>Connection Events (per 30 min)</h3>${(() => { const es = ev.map((r, i) => ({ name: r.m.event, color: { connect: C.green, disconnect: C.red, inactivity: C.yellow, mlo_assoc_fail: C.up }[r.m.event] || C.series[i], p: r.p, area: false })); return chart(es, { h: 200, int: true, fmt: (v) => Math.round(v) }) + legend(es.map((x) => ({ ...x, name: x.name.replace(/_/g, ' ') }))); })()}</div></div>
      <div class="u-card" style="margin-top:14px"><h3>TX Retries by Band <span class="u-mut3" style="font-weight:400;font-size:12px">(retried share of transmit attempts)</span></h3>${ret.length ? chart(ret.map((r) => ({ name: U.BAND_CH[r.m.band] || r.m.band, color: bandColor(r.m.band), p: r.p, area: false })), { h: 180, max: 100, fmt: (v) => v.toFixed(0) + '%' }) + legend(ret.map((r) => ({ name: U.BAND_CH[r.m.band] || r.m.band, color: bandColor(r.m.band) }))) : empty('Not enough data')}</div>`,
    };
  };

  // ================================================================== ALARM MANAGER (Grafana alert rules)
  U.pages.alarms = async () => {
    const st = S('alarms'), f = st.f || 'all';
    let groups = [], err = '';
    try {
      const r = await fetch('/api/prometheus/grafana/api/v1/rules', { credentials: 'same-origin' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      groups = ((await r.json()).data || {}).groups || [];
    } catch (e) { err = e.message; }
    const rules = groups.flatMap((g) => (g.rules || []).map((r) => ({ ...r, group: g.name, folder: g.file })));
    const firing = rules.filter((r) => r.state === 'firing'), pending = rules.filter((r) => r.state === 'pending');
    const list = rules.filter((r) => f === 'all' || (f === 'firing' && r.state === 'firing') || (f === 'normal' && r.state === 'inactive'));
    const stc = (s) => (s === 'firing' ? C.red : s === 'pending' ? C.yellow : C.green), stl = (s) => (s === 'firing' ? 'Triggered' : s === 'pending' ? 'Pending' : 'Normal');
    return `<div class="u-page"><div class="u-ph"><h1>Alarm Manager</h1><span class="u-mut">${rules.length} alarms · ${firing.length} triggered</span><span class="u-sp"></span>
      <a class="u-btn" href="/alerting/new" data-exit="1">Create Alarm</a></div>
      ${err ? `<div class="u-errorbox"><p>Alert rules unavailable: ${esc(err)}</p></div>` : ''}
      <div class="u-grid4" style="margin-bottom:14px"><div class="u-card"><span class="u-lbl">Alarms</span><div class="u-big">${rules.length}</div></div><div class="u-card"><span class="u-lbl">Triggered</span><div class="u-big" style="color:${firing.length ? C.red : 'inherit'}">${firing.length}</div></div><div class="u-card"><span class="u-lbl">Pending</span><div class="u-big">${pending.length}</div></div><div class="u-card"><span class="u-lbl">Notifications</span><div style="margin-top:6px" class="u-mut">Contact point configured in Grafana Alerting</div></div></div>
      <div class="u-chips" style="margin-bottom:12px">${[['all', 'All', rules.length], ['firing', 'Triggered', firing.length], ['normal', 'Normal', rules.length - firing.length - pending.length]].map(([k, l, n]) => `<a class="${f === k ? 'on' : ''}" data-act="set:alarms:f:${k}">${l} <em>${n}</em></a>`).join('')}</div>
      <div class="u-tw"><table class="u-t"><thead><tr><th>Alarm</th><th>Status</th><th>Trigger</th><th>Scope</th><th>Severity</th><th>Last Triggered</th><th>Health</th><th>Last Evaluation</th></tr></thead><tbody>
      ${list.map((r) => { const last = (r.alerts || []).map((a) => Date.parse(a.activeAt)).filter((x) => x > 0).sort((a, b) => b - a)[0]; return `<tr><td><b>${esc(r.name)}</b><div class="u-mut3" style="font-size:11.5px;white-space:normal;max-width:420px">${esc(untpl((r.annotations || {}).summary || (r.annotations || {}).description || ''))}</div></td><td>${pill(stl(r.state), stc(r.state))}</td><td>${esc((r.labels || {}).trigger || (r.duration ? 'for ' + fmtDur(r.duration, true) : 'Immediate'))}</td><td>${esc(r.group)}</td><td>${esc((r.labels || {}).severity || '—')}</td><td>${last ? esc(fmtTime(last, true)) : '—'}</td><td>${pill(r.health || 'ok', r.health === 'ok' ? C.green : C.red)}</td><td class="u-mut">${r.lastEvaluation && !/^0001/.test(r.lastEvaluation) ? esc(ago(Date.parse(r.lastEvaluation) / 1000)) : '—'}</td></tr>`; }).join('') || '<tr><td colspan="8" class="u-mut" style="text-align:center;padding:30px">No alarms</td></tr>'}</tbody></table></div></div>`;
  };

  // ================================================================== SYSTEM LOG
  U.pages.syslog = async () => {
    const st = S('syslog'), cat = st.cat || 'all', range = st.range || '1D', q = (st.q || '').toLowerCase();
    const step = range === '1W' ? '30m' : '5m', R = range === '1W' ? '1W' : '1D', since = Date.now() - rangeSec(R) * 1000;
    const [m, wev, logins, boots, outs, sts, bk, grav, fo, fw, ent, pip, chan, pmsg] = await Promise.all([U.core(),
      QR(`sum by (mac, event, band, ifname) (increase(asus_router_wifi_events_total[${step}])) > 0.5`, R), QR(`sum by (service, method, result, source) (increase(asus_router_logins_total[${step}])) > 0.5`, R),
      QR(`increase(asus_router_boots_total[${step}]) > 0.5`, R), QS('asus_router_wan_outage_start_timestamp_seconds', undefined, 120000),
      QR('asus_router_speedtest_timestamp_seconds', R), QS('asus_router_backup_last_success_timestamp_seconds', undefined, 120000),
      QS('asus_router_pihole_gravity_updated_timestamp_seconds', undefined, 300000), QR('asus_router_dns_failover_active', R), QS('asus_router_firmware_update_available', undefined, 300000), QS('asus_router_entware_upgradable_packages', undefined, 300000),
      QR('max by (public_ip) (asus_router_wan_info{public_ip!=""})', R), QR('asus_router_wifi_radio_channel', R),
      QS('asus_router_pihole_message_timestamp_seconds{type=~"RATE_LIMIT|LOAD"}', undefined, 120000)]);
    const name = {}; m.clients.concat(m.offlineAll || m.offline).forEach((c) => { (c.macs || [c.mac]).forEach((x) => { name[x] = c.name; }); });
    const ssid = {}; m.radios.forEach((r) => r.ssids.forEach((s) => { ssid[s.ifname] = s.ssid; }));
    const E = [];
    const push = (t, cat2, sev, txt, act) => { if (t >= since) E.push({ t, cat: cat2, sev, txt, act }); };
    const evTxt = { connect: 'connected to', disconnect: 'disconnected from', inactivity: 'was disconnected for inactivity from', mlo_assoc_fail: 'failed an MLO association on' };
    wev.forEach((r) => r.p.forEach(([t, v]) => { if (v > 0.5) push(t, 'clients', r.m.event === 'connect' ? 'info' : 'warn', `${name[r.m.mac] || r.m.mac} ${evTxt[r.m.event] || r.m.event} ${ssid[r.m.ifname] || r.m.ifname} (${U.BAND_CH[r.m.band] || r.m.band})${v > 1.5 ? ` · ${Math.round(v)} times` : ''}`, `open:client:${r.m.mac}`); }));
    // UniFi 11.1 "client roaming": a connect on one radio with a disconnect from another radio of the same client within
    // 10 minutes before (or 5 after) is a move between bands/SSIDs, not a new connection
    const conn = {}, disc = {};
    wev.forEach((r) => r.p.forEach(([t, v]) => { if (v <= 0.5) return; const o = r.m.event === 'connect' ? conn : r.m.event === 'disconnect' || r.m.event === 'inactivity' ? disc : null; if (o) (o[r.m.mac] = o[r.m.mac] || []).push({ t, band: r.m.band, ifn: r.m.ifname }); }));
    Object.entries(conn).forEach(([mac, cs]) => cs.forEach((c) => { const d = (disc[mac] || []).find((x) => x.band !== c.band && x.t >= c.t - 600000 && x.t <= c.t + 300000);
      if (d) push(c.t, 'clients', 'info', `${name[mac] || mac} roamed from ${ssid[d.ifn] || d.ifn} (${U.BAND_CH[d.band] || d.band}) to ${ssid[c.ifn] || c.ifn} (${U.BAND_CH[c.band] || c.band})`, `open:client:${mac}`); }));
    logins.forEach((r) => r.p.forEach(([t, v]) => { if (v > 0.5) push(t, 'admin', r.m.result === 'ok' ? 'info' : 'crit', `${r.m.result === 'ok' ? 'Admin login' : 'Failed admin login'} via ${r.m.service === 'ssh' ? 'SSH' : 'Web UI'} (${r.m.method}) from ${r.m.source || 'unknown'}${v > 1.5 ? ` · ${Math.round(v)} times` : ''}`); }));
    boots.forEach((r) => r.p.forEach(([t]) => push(t, 'devices', 'warn', `${host(m)} restarted`, 'open:device:router')));
    outs.forEach((r) => push(r.v * 1000, 'internet', r.m.reason === 'reboot' ? 'warn' : 'crit', r.m.reason === 'reboot' ? `Internet down during router restart (${r.m.start} - ${r.m.end || 'ongoing'})` : `WAN link down from ${r.m.start} to ${r.m.end || 'now'}`));
    // UniFi 11.1 events: public WAN IP changed, AP channel changed
    pip.filter((r) => r.p.length).sort((a, b) => a.p[0][0] - b.p[0][0]).forEach((r, i, a) => { if (i) push(r.p[0][0], 'internet', 'warn', `WAN public IP changed from ${a[i - 1].m.public_ip} to ${r.m.public_ip}`); });
    chan.forEach((r) => { let pv = null; r.p.forEach(([t, v]) => { if (pv != null && v !== pv) push(t, 'devices', 'info', `${U.BAND_CH[r.m.band] || r.m.band} radio changed channel from ${pv} to ${v}`, 'open:device:router'); pv = v; }); });
    const stp = (sts[0] || { p: [] }).p; let lastT = null;
    stp.forEach(([, v]) => { if (v && v !== lastT) { push(v * 1000, 'devices', 'info', 'Speed test completed'); lastT = v; } });
    bk.forEach((r) => push(r.v * 1000, 'devices', 'info', `Backup completed (${r.m.kind || 'daily'})`));
    grav.forEach((r) => push(r.v * 1000, 'updates', 'info', 'Pi-hole block lists updated (gravity)'));
    // Pi-hole diagnosis messages worth an event (latest occurrence of each): a client cut off by the DNS rate limit, router overload
    pmsg.forEach((r) => { const cl = r.m.type === 'RATE_LIMIT' ? m.clients.concat(m.offline).find((c) => r.m.text.startsWith(c.name + ' ')) : null;
      push(r.v * 1000, r.m.type === 'RATE_LIMIT' ? 'clients' : 'devices', 'warn', r.m.type === 'RATE_LIMIT' ? `DNS rate limit: ${r.m.text.replace('Pi-hole stopped answering it for a while', 'Pi-hole stopped answering it until the rate dropped')}` : `Pi-hole: ${r.m.text}`, cl ? `open:client:${cl.mac}` : undefined); });
    let prev = 0; (fo[0] || { p: [] }).p.forEach(([t, v]) => { if (v !== prev) push(t, 'critical', v ? 'crit' : 'info', v ? 'DNS failover activated: Pi-hole not answering, router DNS in use' : 'DNS failover deactivated: Pi-hole answering again'); prev = v; });
    m.clients.concat(m.offline).forEach((c) => { if (c.first) push(c.first * 1000, 'clients', 'info', `New client ${c.name} joined the network for the first time`, `open:client:${c.mac}`); });
    if (one(fw)) E.push({ t: Date.now(), cat: 'updates', sev: 'info', txt: `Firmware update available: ${(fw[0].m.latest || '').replace(/_/g, '.')}` });
    if (one(ent)) E.push({ t: Date.now(), cat: 'updates', sev: 'info', txt: `${one(ent)} Entware packages can be upgraded` });
    E.forEach((e) => { if (e.sev === 'crit' && e.cat !== 'critical') e.crit = true; });
    const cats = [['all', 'All'], ['critical', 'Critical'], ['devices', 'Devices'], ['clients', 'Clients'], ['admin', 'Admin Activity'], ['updates', 'Updates'], ['internet', 'Internet']];
    const inCat = (e, k) => k === 'all' || e.cat === k || (k === 'critical' && e.crit);
    let list = E.filter((e) => inCat(e, cat));
    if (q) list = list.filter((e) => e.txt.toLowerCase().includes(q));
    list.sort((a, b) => b.t - a.t);
    const sevc = { info: C.blue, warn: C.yellow, crit: C.red };
    return `<div class="u-page"><div class="u-ph"><h1>System Log</h1><span class="u-mut">${list.length} events</span><span class="u-sp"></span><input class="u-input" id="u-lq" data-filter="q" placeholder="Search events" value="${esc(st.q || '')}">${ranges('syslog', 'range', range, ['1D', '1W'])}</div>
      <div class="u-chips" style="margin-bottom:12px">${cats.map(([k, l]) => `<a class="${cat === k ? 'on' : ''}" data-act="set:syslog:cat:${k}">${l} <em>${E.filter((e) => inCat(e, k)).length}</em></a>`).join('')}</div>
      <div class="u-tw"><table class="u-t"><thead><tr><th style="width:170px">Time</th><th style="width:130px">Category</th><th>Event</th></tr></thead><tbody>
      ${list.slice(0, 400).map((e) => `<tr ${e.act ? `data-act="${esc(e.act)}"` : ''}><td class="u-mut">${esc(fmtTime(e.t, true))}</td><td>${esc((cats.find((c) => c[0] === e.cat) || ['', e.cat])[1])}</td><td style="white-space:normal"><span class="u-row" style="gap:8px">${dot(sevc[e.sev] || C.grey)}${esc(e.txt)}</span></td></tr>`).join('') || '<tr><td colspan="3" class="u-mut" style="text-align:center;padding:30px">No events in this period</td></tr>'}</tbody></table></div>
      <div class="u-note" style="margin-top:12px">${ic('info', 16)}<span>Events are rebuilt from the router metrics (WiFi association counters, logins, outages, public IP and channel changes, restarts, backups). Times of counter-based events are accurate to ${step}.</span></div></div>`;
  };

  // ================================================================== INTEGRATIONS
  // ================================================================== STORAGE (UniFi OS: Console > Storage)
  U.pages.storage = async () => {
    const st = S('storage'), range = st.range || '1D', m = await U.core();
    const FS = 'fstype!~"tmpfs|ramfs|squashfs|devtmpfs|overlay|proc|sysfs",mountpoint!~"/www.*"';
    const [info, sinfo, size, smart, crit, temp, sens, used, spare, spareT, poh, pcy, unsafe, media, elog, rd, wr, wtm, ctm, fsw, fse, sts,
      fsSize, fsAvail, fsFree, fsFiles, fsFilesFree, fsRo, bkA, bkK, bkS, bkD, bkSt, bkT, boA, boB, boSt, boT, rdR, wrR, ioR, rIops, wIops, tH, wDay, uns30, pcy30, flH, tmpS, tmpF, tmpH] = await Promise.all([
      QS('asus_router_usb_disk_info'), QS('asus_router_usb_smart_info'), QS('asus_router_usb_disk_size_bytes'), QS('asus_router_usb_smart_passed'),
      QS('asus_router_usb_disk_critical_warning'), QS('asus_router_usb_disk_temperature_celsius'), QS('asus_router_usb_disk_sensor_temperature_celsius'),
      QS('asus_router_usb_disk_percentage_used'), QS('asus_router_usb_disk_available_spare_percent'), QS('asus_router_usb_disk_available_spare_threshold_percent'),
      QS('asus_router_usb_disk_power_on_hours'), QS('asus_router_usb_disk_power_cycles_total'), QS('asus_router_usb_disk_unsafe_shutdowns_total'),
      QS('asus_router_usb_disk_media_errors_total'), QS('asus_router_usb_disk_error_log_entries_total'), QS('asus_router_usb_disk_read_bytes_total'),
      QS('asus_router_usb_disk_written_bytes_total'), QS('asus_router_usb_disk_warning_temperature_minutes_total'), QS('asus_router_usb_disk_critical_temperature_minutes_total'),
      QS('asus_router_usb_fs_written_bytes_total'), QS('asus_router_usb_fs_errors'), QS('asus_router_usb_smart_read_timestamp_seconds'),
      QS(`node_filesystem_size_bytes{${FS}}`), QS(`node_filesystem_avail_bytes{${FS}}`), QS(`node_filesystem_free_bytes{${FS}}`),
      QS(`node_filesystem_files{${FS}}`), QS(`node_filesystem_files_free{${FS}}`), QS(`node_filesystem_readonly{${FS}}`),
      QS('asus_router_backup_archives'), QS('asus_router_backup_kept_bytes'), QS('asus_router_backup_last_size_bytes'), QS('asus_router_backup_last_duration_seconds'),
      QS('asus_router_backup_last_status'), QS('asus_router_backup_last_success_timestamp_seconds'), QS('asus_router_backup_offsite_archives'),
      QS('asus_router_backup_offsite_bytes'), QS('asus_router_backup_offsite_last_status'), QS('asus_router_backup_offsite_last_success_timestamp_seconds'),
      QR('rate(node_disk_read_bytes_total{device="sda"}[5m])', range), QR('rate(node_disk_written_bytes_total{device="sda"}[5m])', range),
      QR('rate(node_disk_io_time_seconds_total{device="sda"}[5m]) * 100', range), QR('rate(node_disk_reads_completed_total{device="sda"}[5m])', range),
      QR('rate(node_disk_writes_completed_total{device="sda"}[5m])', range), QR('max(asus_router_usb_disk_temperature_celsius)', range),
      U.prom('query_range', { query: 'asus_router_usb_disk_written_bytes_total', start: Math.floor(Date.now() / 86400000) * 86400 - 31 * 86400 + new Date().getTimezoneOffset() * 60, end: Math.floor(Date.now() / 1000), step: 86400 }).catch(() => []),
      QS('increase(asus_router_usb_disk_unsafe_shutdowns_total[30d])', undefined, 300000), QS('increase(asus_router_usb_disk_power_cycles_total[30d])', undefined, 300000),
      // internal storage: the router's own UBI flash volumes and the RAM disk (/tmp)
      QR('100 * (1 - node_filesystem_free_bytes{fstype="ubifs",mountpoint!~"/www.*"} / node_filesystem_size_bytes{fstype="ubifs",mountpoint!~"/www.*"})', range),
      QS('node_filesystem_size_bytes{mountpoint="/tmp",fstype="tmpfs"}'), QS('node_filesystem_free_bytes{mountpoint="/tmp",fstype="tmpfs"}'),
      QR('100 * (1 - node_filesystem_free_bytes{mountpoint="/tmp",fstype="tmpfs"} / node_filesystem_size_bytes{mountpoint="/tmp",fstype="tmpfs"})', range)]);
    const d = (info[0] || {}).m || {}, sm = (sinfo[0] || {}).m || {};
    const nv = (x) => (x[0] ? x[0].v : null);
    const byMp = (x) => { const o = {}; x.forEach((r) => { o[r.m.mountpoint] = r.v; }); return o; };
    const fS = byMp(fsSize), fA = byMp(fsAvail), fF = byMp(fsFree), fI = byMp(fsFiles), fIF = byMp(fsFilesFree), fR = byMp(fsRo);
    // a volume mounted inside /tmp before the RAM disk was mounted over /tmp is hidden: statfs then returns the RAM disk's
    // numbers (seen with ubi:defaults at /tmp/mnt/defaults). Such a volume cannot be measured, so it is not listed as data.
    const tS = (tmpS[0] || {}).v, tF = (tmpF[0] || {}).v;
    const hidden = fsSize.map((r) => r.m).filter((v) => v.fstype !== 'tmpfs' && tS && fS[v.mountpoint] === tS && fF[v.mountpoint] === tF);
    const vols = fsSize.map((r) => r.m).filter((v) => !hidden.includes(v)).sort((a, b) => (fS[b.mountpoint] || 0) - (fS[a.mountpoint] || 0));
    const mp = d.mountpoint || (vols[0] || {}).mountpoint;
    const tot = fS[mp] || 0, free = fF[mp] || 0, avail = fA[mp] || 0, usedB = Math.max(0, tot - free), resv = Math.max(0, free - avail);
    const hs = U.driveStatus({ smart: nv(smart), crit: nv(crit), media: nv(media), used: nv(used), spare: nv(spare), spareT: nv(spareT) });
    const healthy = hs.label === 'Optimal';
    const hasDisk = !!(info.length || sinfo.length);
    const P = (x) => (x[0] || { p: [] }).p;
    const tcol = (t) => (t == null ? C.grey : t >= 70 ? C.red : t >= 60 ? C.yellow : C.green);
    if (!hasDisk) return `<div class="u-page"><div class="u-ph"><h1>Storage</h1></div>${empty('No external disk is reported by the router', 200)}</div>`;
    const capBar = tot ? `<div style="display:flex;height:10px;border-radius:5px;overflow:hidden;background:var(--track);margin:10px 0 8px"><i style="width:${(usedB / tot * 100).toFixed(2)}%;background:${C.blue}"></i><i style="width:${(resv / tot * 100).toFixed(2)}%;background:${C.grey};opacity:.55"></i></div>
      <div class="u-legend"><span><i style="background:${C.blue};height:8px;width:8px;border-radius:2px"></i>Used ${fmtBytes(usedB)}</span><span><i style="background:${C.grey};height:8px;width:8px;border-radius:2px;opacity:.55"></i>Reserved ${fmtBytes(resv)}</span><span><i style="background:var(--track);height:8px;width:8px;border-radius:2px"></i>Available ${fmtBytes(avail)}</span></div>` : '';
    const stat = (lbl, big, sub, color) => `<div class="u-card"><span class="u-lbl">${esc(lbl)}</span><div class="u-big" style="margin-top:6px${color ? ';color:' + color : ''}">${big}</div><div class="u-mut" style="font-size:12px;margin-top:4px">${sub}</div></div>`;
    const kv = (rows) => `<div class="u-kv">${rows.map(([k, v, t]) => `<span${t ? ` title="${esc(t)}"` : ''}>${esc(k)}${t ? ' ' + ic('info', 12) : ''}</span><span>${v}</span>`).join('')}</div>`;
    const n0 = (v) => (v == null ? '—' : Math.round(v).toLocaleString('en-US'));
    const bk = {}; const put = (arr, key) => arr.forEach((r) => { const k = r.m.kind || 'daily'; (bk[k] = bk[k] || {})[key] = r.v; });
    put(bkA, 'arch'); put(bkK, 'kept'); put(bkS, 'size'); put(bkD, 'dur'); put(bkSt, 'ok'); put(bkT, 'last');
    const offA = {}; boA.forEach((r) => { offA[r.m.kind || 'daily'] = r.v; });
    const maxAge = { daily: 2, system: 8 };
    const bkRow = (k, label, sched) => { const b = bk[k] || {}; const fresh = b.last && Date.now() / 1000 - b.last < (maxAge[k] || 2) * 86400; const ok = b.ok === 1 && fresh;
      return `<tr><td><b>${esc(label)}</b><div class="u-mut3" style="font-size:11.5px">${esc(sched)}</div></td><td class="r">${n0(b.arch)} <span class="u-mut3">/ ${n0(offA[k])}</span></td><td class="r">${fmtBytes(b.kept)}</td><td class="r" title="${b.dur == null ? '' : 'took ' + esc(fmtDur(b.dur))}">${fmtBytes(b.size)}</td><td>${b.last ? esc(ago(b.last)) : '—'}</td><td>${pill(ok ? 'Healthy' : b.ok === 0 ? 'Failed' : 'Overdue', ok ? C.green : b.ok === 0 ? C.red : C.yellow)}</td></tr>`; };
    const offOk = nv(boSt) === 1 && nv(boT) && Date.now() / 1000 - nv(boT) < 2 * 86400;
    return `<div class="u-page">
      <div class="u-ph"><h1>Storage</h1><span class="u-mut">Console storage · ${esc(host(m))}</span><span class="u-sp"></span>${ranges('storage', 'range', range, ['1H', '1D', '1W'])}</div>
      <div class="u-card" style="margin-bottom:14px"><div class="u-row" style="gap:16px;align-items:flex-start">
        <div class="u-av" style="width:56px;height:56px;border-radius:12px">${ic('ssd', 30)}</div>
        <div style="flex:1;min-width:0"><div class="u-row" style="gap:10px"><h2 style="margin:0;font-size:16px;font-weight:600">${esc(`${d.vendor || ''} ${d.model || ''}`.trim() || 'External disk')}</h2>${pill(hs.label, hs.color)}</div>
          <div class="u-mut" style="font-size:12.5px;margin-top:3px">${esc([sm.model, sm.firmware ? 'FW ' + sm.firmware : '', sm.bridge ? 'USB bridge ' + sm.bridge : '', d.device ? '/dev/' + d.device : '', d.fstype, mp].filter(Boolean).join(' · '))}</div>
          ${capBar}</div>
        <div style="text-align:right;flex:none"><div class="u-big">${tot ? pct(usedB / tot) : '—'}</div><div class="u-mut" style="font-size:12px">${fmtBytes(usedB)} of ${fmtBytes(tot)}</div><div class="u-mut3" style="font-size:11.5px">Raw capacity ${fmtBytes(nv(size))}</div></div></div></div>
      <div class="u-grid4" style="margin-bottom:14px">
        ${stat('Drive Health', esc(hs.label), `SMART ${nv(smart) == null ? '—' : nv(smart) ? 'passed' : 'failed'} · critical warning ${nv(crit) ? 'set' : 'none'} · media errors ${n0(nv(media))}`, hs.color)}
        ${stat('Temperature', nv(temp) == null ? '—' : Math.round(nv(temp)) + ' °C', `${sens.map((r) => `Sensor ${esc(r.m.sensor)} ${Math.round(r.v)} °C`).join(' · ') || 'Composite'} · above warning ${n0(nv(wtm))} min`, tcol(nv(temp)))}
        ${stat('Endurance Used', nv(used) == null ? '—' : nv(used) + '%', `Available spare ${nv(spare) ?? '—'}% (threshold ${nv(spareT) ?? '—'}%) · ${fmtBytes(nv(wr))} written`, nv(used) == null ? null : nv(used) >= 90 ? C.red : nv(used) >= 70 ? C.yellow : null)}
        ${stat('Power On', nv(poh) == null ? '—' : n0(nv(poh)) + ' h', `${n0(nv(pcy))} power cycles · ${n0(nv(unsafe))} unsafe shutdowns`)}
      </div>
      ${(() => {
        // Storage Health (UniFi "Understanding Drive and Storage Health"): each condition UniFi checks, then wear and its trend
        const ok = (b) => (b == null ? C.grey : b ? C.green : C.red);
        const chk = (good, name, val, note, warnOnly) => `<div class="u-row" style="gap:10px;padding:7px 0;border-bottom:1px solid var(--row)"><span class="u-dot" style="background:${good == null ? C.grey : good ? C.green : warnOnly ? C.yellow : C.red}"></span><span style="flex:1">${esc(name)}${note ? `<div class="u-mut3" style="font-size:11.5px">${esc(note)}</div>` : ''}</span><span>${val}</span></div>`;
        const u = nv(used), sp = nv(spare), spT = nv(spareT), wtot = nv(wr);
        // exact bytes written each day: the lifetime counter at one local midnight minus the previous one (a day without both ends is left out)
        const wv = wDay[0] ? wDay[0].values : [], days = wv.slice(1).map(([t, v], i) => (t - wv[i][0] === 86400 && +v >= +wv[i][1] ? [(t - 43200) * 1000, +v - +wv[i][1]] : null)).filter(Boolean);
        const avgDay = days.length ? sum(days.map((p) => p[1])) / days.length : null;
        // endurance used is reported in whole percent: the projection is only an order of magnitude
        const rated = u ? wtot / (u / 100) : null, yrs = rated && avgDay ? (rated - wtot) / avgDay / 365 : null;
        const u30 = nv(uns30), p30 = nv(pcy30);
        const lifeBar = u == null ? '' : `<div style="position:relative;height:10px;border-radius:5px;background:var(--track);margin:10px 0 6px"><i style="position:absolute;left:0;top:0;bottom:0;width:${Math.min(100, u)}%;border-radius:5px;background:${u >= 70 ? C.yellow : C.blue}"></i><i title="SSDs are usually replaced at 70% of their rated life" style="position:absolute;left:70%;top:-3px;bottom:-3px;width:2px;background:${C.yellow}"></i></div><div class="u-row u-mut3" style="font-size:11.5px"><span>${u}% used</span><span class="u-sp"></span><span style="color:${C.yellow}">70% replacement point</span></div>`;
        return `<div class="u-grid2" style="margin-bottom:14px">
          <div class="u-card"><div class="u-sh"><h3>Storage Health</h3><span class="u-sp"></span>${pill(hs.label, hs.color)}</div>
            ${chk(nv(smart) == null ? null : nv(smart) === 1, 'SMART self-assessment', nv(smart) == null ? '—' : nv(smart) ? 'Passed' : 'Failed')}
            ${chk(nv(crit) == null ? null : !nv(crit), 'Critical warning flags', nv(crit) == null ? '—' : nv(crit) ? 'Set (' + n0(nv(crit)) + ')' : 'None', 'NVMe spare, temperature, reliability and read-only flags')}
            ${chk(nv(media) == null ? null : !nv(media), 'Bad blocks / uncorrectable errors', n0(nv(media)), 'Media and data integrity errors')}
            ${chk(u == null ? null : u < 70, 'Rated lifespan used', u == null ? '—' : u + '%', 'Replace an SSD at 70% of its rated life')}
            ${chk(sp == null || spT == null ? null : sp > spT, 'Available spare', sp == null ? '—' : `${sp}% <span class="u-mut3">(min ${spT ?? '—'}%)</span>`)}
            ${chk(nv(wtm) == null ? null : !nv(wtm), 'Time above warning temperature', nv(wtm) == null ? '—' : n0(nv(wtm)) + ' min', `now ${nv(temp) == null ? '—' : Math.round(nv(temp)) + ' °C'} · critical ${n0(nv(ctm))} min`, true)}
            ${chk(nv(fse) == null ? null : !nv(fse), 'File system errors (ext4)', n0(nv(fse)), '', true)}
            ${chk(u30 == null ? null : u30 < 1, 'Unexpected shutdowns', `${n0(nv(unsafe))} <span class="u-mut3">(+${n0(u30)} in 30 days)</span>`, 'Power lost without a clean flush. Avoiding them extends drive life', true)}
          </div>
          <div class="u-card"><h3>Lifespan</h3>${lifeBar}
            <div class="u-kv" style="margin-top:10px"><span>Data Written (lifetime)</span><span>${fmtBytes(wtot)}</span><span>Data Read (lifetime)</span><span>${fmtBytes(nv(rd))}</span>
              <span>Average Writes</span><span>${avgDay == null ? '—' : fmtBytes(avgDay) + ' per day'} <span class="u-mut3">(${days.length} days)</span></span>
              <span title="Lifetime writes divided by the rated life used. The drive reports wear in whole percent, so this is an order of magnitude, not a date.">Projected Life Left ${ic('info', 12)}</span><span>${yrs == null ? '—' : yrs >= 50 ? 'over 50 years' : '≈ ' + Math.round(yrs) + ' years'} <span class="u-mut3">at this write rate</span></span>
              <span>Power On</span><span>${nv(poh) == null ? '—' : n0(nv(poh)) + ' h'} · ${n0(nv(pcy))} power cycles${p30 ? ` <span class="u-mut3">(+${n0(p30)} in 30 days)</span>` : ''}</span></div>
            <div style="margin-top:12px"><span class="u-lbl">Data Written per Day</span>${chart([{ name: 'Written', color: C.up, p: days }], { h: 120, bars: true, fmt: (v) => fmtBytes(v, 0) })}</div></div>
        </div>`;
      })()}
      <div class="u-grid2" style="margin-bottom:14px">
        <div class="u-card"><h3>Disk Throughput</h3>${chart([{ name: 'Read', color: C.down, p: P(rdR) }, { name: 'Write', color: C.up, p: P(wrR), fill: 0.15 }], { h: 170, fmt: (v) => fmtBytes(v) + '/s' })}
          <div class="u-legend" style="margin-top:8px"><span><i style="background:${C.down}"></i>Read</span><span><i style="background:${C.up}"></i>Write</span></div></div>
        <div class="u-card"><h3>Disk Activity</h3>${chart([{ name: 'Busy', color: C.cyan, p: P(ioR), fill: 0.12 }], { h: 170, min: 0, max: 100, fmt: (v) => Math.round(v) + '%' })}
          <div class="u-legend" style="margin-top:8px"><span><i style="background:${C.cyan}"></i>Time busy (I/O utilization)</span></div></div>
        <div class="u-card"><h3>Operations</h3>${chart([{ name: 'Reads', color: C.down, p: P(rIops) }, { name: 'Writes', color: C.up, p: P(wIops) }], { h: 150, fmt: (v) => U.fmtShort(v) + ' IOPS' })}</div>
        <div class="u-card"><h3>Temperature</h3>${chart([{ name: 'Composite', color: C.yellow, p: P(tH) }], { h: 150, fmt: (v) => Math.round(v) + ' °C' })}</div>
      </div>
      ${(() => {
        // Internal storage, as UniFi consoles show it next to the external drive: flash volumes plus the RAM disk
        const FL_LBL = { '/jffs': 'JFFS · scripts, settings, syslog', '/data': 'Internal flash' };
        const iv = vols.filter((v) => v.fstype === 'ubifs').map((v) => ({ mp: v.mountpoint, lbl: FL_LBL[v.mountpoint] || 'Internal flash', S0: fS[v.mountpoint] || 0, U0: Math.max(0, (fS[v.mountpoint] || 0) - (fF[v.mountpoint] || 0)) }));
        if (nv(tmpS)) iv.push({ mp: '/tmp', lbl: 'RAM disk · temporary files, cleared on restart', S0: nv(tmpS), U0: Math.max(0, nv(tmpS) - (nv(tmpF) || 0)), ram: true });
        if (!iv.length) return '';
        const col = {}; iv.forEach((v, i) => { col[v.mp] = C.series[i % 9]; });
        const ser = flH.filter((r) => !hidden.some((h) => h.mountpoint === r.m.mountpoint)).map((r) => ({ name: r.m.mountpoint, color: col[r.m.mountpoint] || C.grey, p: r.p, area: false }));
        if (P(tmpH).length) ser.push({ name: '/tmp (RAM)', color: col['/tmp'] || C.grey, p: P(tmpH), area: false, dash: true });
        return `<div class="u-sh"><h3>Internal Storage</h3><span class="u-mut" style="font-size:12px">${esc(host(m))} flash and RAM disk</span></div>
          <div class="u-grid2" style="margin-bottom:14px">
          <div class="u-card"><h3>Usage Over Time</h3>${chart(ser, { h: 170, min: 0, max: 100, fmt: (v) => Math.round(v) + '%' })}${legend(ser.map((x) => ({ name: x.name, color: x.color })))}</div>
          <div class="u-card"><h3>Internal Volumes</h3>${iv.map((v) => { const fr = v.S0 ? v.U0 / v.S0 : 0;
            return `<div style="padding:8px 0;border-bottom:1px solid var(--row)"><div class="u-row" style="gap:8px">${dot(col[v.mp])}<b>${esc(v.mp)}</b><span class="u-mut3" style="font-size:12px">${esc(v.lbl)}</span><span style="margin-left:auto">${fmtBytes(v.U0)} of ${fmtBytes(v.S0)}</span></div>
              <div class="u-row" style="gap:10px;margin-top:6px">${bar(fr, fr >= 0.9 ? C.red : fr >= 0.75 ? C.yellow : C.blue, 300)}<span>${pct(fr)}</span></div></div>`; }).join('')}
            <div class="u-mut3" style="font-size:11.5px;margin-top:8px">The firmware image (read-only squashfs) is always 100% full by design and is not shown.${hidden.length ? ` ${hidden.map((h) => esc(h.mountpoint) + ' (' + esc(h.device) + ')').join(', ')} is mounted under the RAM disk and cannot be measured.` : ''}</div></div></div>`;
      })()}
      <div class="u-sh"><h3>Volumes</h3></div>
      <div class="u-tw" style="margin-bottom:14px"><table class="u-t"><thead><tr><th>Mount Point</th><th>Device</th><th>File System</th><th class="r">Size</th><th class="r">Used</th><th class="r">Available</th><th>Usage</th><th class="r">Inodes Used</th><th>Mode</th></tr></thead><tbody>
        ${vols.map((v) => { const S0 = fS[v.mountpoint] || 0, U0 = Math.max(0, S0 - (fF[v.mountpoint] || 0)), fr = S0 ? U0 / S0 : 0, iu = fI[v.mountpoint] ? 1 - (fIF[v.mountpoint] || 0) / fI[v.mountpoint] : null;
          return `<tr><td><b>${esc(v.mountpoint)}</b>${v.mountpoint === mp ? ' <span class="u-mut3">(external disk)</span>' : v.fstype === 'ubifs' ? ' <span class="u-mut3">(internal flash)</span>' : ''}</td><td class="u-mut">${esc(v.device)}</td><td>${esc(v.fstype)}</td><td class="r">${fmtBytes(S0)}</td><td class="r">${fmtBytes(U0)}</td><td class="r">${fmtBytes(fA[v.mountpoint])}</td><td><span class="u-exp">${bar(fr, fr >= 0.9 ? C.red : fr >= 0.75 ? C.yellow : C.blue, 90)}<span>${pct(fr)}</span></span></td><td class="r">${iu == null ? '—' : pct(iu)}</td><td>${fR[v.mountpoint] ? pill('Read-only', C.yellow) : '<span class="u-mut">Read/Write</span>'}</td></tr>`; }).join('')}
      </tbody></table></div>
      <div class="u-grid2" style="margin-bottom:14px">
        <div class="u-card"><h3>SMART Details <span class="u-mut3" style="font-weight:400;font-size:12px;margin-left:auto">read ${nv(sts) ? esc(ago(nv(sts))) : '—'}</span></h3>${kv([
          ['Model', esc(sm.model || '—')], ['Firmware', esc(sm.firmware || '—')], ['Enclosure', esc(`${d.vendor || ''} ${d.model || ''}`.trim() || '—')],
          ['Data Read (lifetime)', fmtBytes(nv(rd))], ['Data Written (lifetime)', fmtBytes(nv(wr))], ['Written to this file system', fmtBytes(nv(fsw)), 'ext4 lifetime_write_kbytes: everything written since the file system was created'],
          ['Media and Data Integrity Errors', n0(nv(media)), 'Uncorrectable NAND errors. Anything above 0 means damaged media.'],
          ['Error Information Log Entries', n0(nv(elog)), 'Entries in the NVMe error log. This is not a media error count; it also grows with commands the drive rejects.'],
          ['Critical Temperature Time', n0(nv(ctm)) + ' min'], ['File System Errors', nv(fse) == null ? '—' : nv(fse) ? pill(n0(nv(fse)), C.red) : '0'],
        ])}</div>
        <div class="u-card"><h3>Backups</h3><div class="u-tw" style="border:0"><table class="u-t"><thead><tr><th>Type</th><th class="r" title="On the router / copied to the PC">Archives</th><th class="r">Kept</th><th class="r">Last Size</th><th>Last Success</th><th>Status</th></tr></thead><tbody>
          ${bkRow('daily', 'Daily', 'Every day 00:00 · configuration')}${bkRow('system', 'System', 'Sundays · Entware tree and history')}
          <tr><td><b>Off-site copy</b><div class="u-mut3" style="font-size:11.5px">Pulled by the PC</div></td><td class="r">${n0(sum(Object.values(offA)))}</td><td class="r">${fmtBytes(nv(boB))}</td><td class="r">—</td><td>${nv(boT) ? esc(ago(nv(boT))) : '—'}</td><td>${pill(offOk ? 'Healthy' : nv(boSt) === 0 ? 'Failed' : 'Overdue', offOk ? C.green : nv(boSt) === 0 ? C.red : C.yellow)}</td></tr>
          </tbody></table></div></div>
      </div></div>`;
  };

  U.pages.integrations = async () => {
    const [up, src, last, svc, bk, bko, ent, pih, prom, bks] = await Promise.all([QS('up'), QS('asus_router_collector_source_up'), QS('time() - asus_router_collector_last_success_timestamp_seconds'), QS('asus_router_service_up'),
      QS('asus_router_backup_last_success_timestamp_seconds'), QS('asus_router_backup_offsite_last_success_timestamp_seconds'), QS('asus_router_entware_packages'), QS('pihole_domains_blocked'), QS('prometheus_build_info'), QS('asus_router_backup_last_status')]);
    let gh = {}; try { gh = await (await fetch('/api/health', { credentials: 'same-origin' })).json(); } catch (e) { /* ignore */ }
    let pv = ((prom[0] || {}).m || {}).version;
    if (!pv) { try { pv = ((await (await fetch(`/api/datasources/proxy/uid/${CFG.ds}/api/v1/status/buildinfo`, { credentials: 'same-origin' })).json()).data || {}).version; } catch (e) { /* ignore */ } }
    const svcUp = (n) => (svc.find((s) => s.m.service === n) || {}).v;
    const job = (j) => (up.find((u) => u.m.job === j) || {}).v;
    const srcDown = src.filter((s) => s.v !== 1).length;
    const cards = [
      ['Grafana', 'grafana', gh.database === 'ok', `Version ${gh.version || '—'} · database ${gh.database || '—'}`, '/dashboards'],
      ['Prometheus', 'insights', job('prometheus') === 1, `Version ${pv ? String(pv).replace(/^v/, '') : '—'} · ${up.length} scrape targets`, null],
      ['Router Collector', 'router', srcDown === 0 && one(last) != null && one(last) < 180, `${src.length} sources · ${srcDown} failing · last run ${one(last) == null ? '—' : Math.round(one(last)) + ' s ago'}`, null],
      ['Node Exporter', 'gauge', job('node') === 1, 'Linux system metrics (CPU, memory, disks, network)', null],
      ['Pi-hole', 'shield', job('pihole_nbx3') === 1 && svcUp('pihole-FTL') !== 0, `DNS filtering · ${fmtNum(one(pih))} unique domains on block lists`, null],
      ['Encrypted DNS (stubby)', 'lock', svcUp('stubby') === 1, 'DNS-over-TLS upstream for Pi-hole', null],
      ['Speed Test Service', 'gauge', svcUp('asus_speedtest.py') === 1, 'Ookla engine of the firmware, on demand (port 9620)', null],
      ['Backups', 'nas', bk.length > 0 && bk.every((b) => Date.now() / 1000 - b.v < ((b.m.kind || 'daily') === 'system' ? 8 : 2) * 86400) && bks.every((b) => b.v === 1), `${bk.map((b) => `${b.m.kind || 'daily'}: ${ago(b.v)}`).join(' · ') || '—'}${bko.length ? ` · PC copy ${ago(one(bko))}` : ''}`, null],
      ['Entware', 'integrations', ent.length > 0, `${fmtNum(one(ent))} packages installed`, null],
    ];
    return `<div class="u-page"><div class="u-ph"><h1>Integrations</h1><span class="u-mut">Services that feed or extend this application</span></div>
      <div class="u-grid3">${cards.map(([n, i, ok, d, href]) => `<div class="u-card" style="display:flex;gap:14px;align-items:flex-start">${U.avatar(i, 44, ok ? C.blue : C.grey)}<div style="flex:1;min-width:0"><div class="u-row"><b style="font-size:14px">${esc(n)}</b><span class="u-sp" style="flex:1"></span>${pill(ok ? 'Active' : ok === false ? 'Attention' : 'Unknown', ok ? C.green : C.yellow)}</div><div class="u-mut" style="font-size:12.5px;margin-top:4px">${esc(d)}</div>${href ? `<a class="u-lnk" style="font-size:12.5px;display:inline-block;margin-top:8px" href="${href}" data-exit="1">Open</a>` : ''}</div></div>`).join('')}</div>
      <h3 style="margin:22px 0 10px;font-size:14px">Collector Sources</h3><div class="u-tw"><table class="u-t"><thead><tr><th>Source</th><th>Status</th></tr></thead><tbody>${src.sort((a, b) => a.v - b.v || String(a.m.source).localeCompare(b.m.source)).map((s) => `<tr><td>${esc(s.m.source || s.m.name || '—')}</td><td>${pill(s.v === 1 ? 'OK' : 'Failing', s.v === 1 ? C.green : C.red)}</td></tr>`).join('')}</tbody></table></div></div>`;
  };
}

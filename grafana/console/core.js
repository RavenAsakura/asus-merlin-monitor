// Network console application for Grafana (Business Text panel, afterRender).
// One app shared by all dashboards of the "Console" folder: each dashboard only says which page to open (CFG.page).
// The app draws a full-screen shell (top bar, icon sidebar, page, side panel) attached to <body>, and reads
// Prometheus through Grafana's data source proxy. Read-only: it never changes the router.
// Built by tools/build_console.py (concatenates core.js + pages.js + settings.js, injects CFG).
/* global context, CFG */
function uInit() {
  // ------------------------------------------------------------------ utilities
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (v) => (v == null || v === '' || isNaN(+v) ? null : +v);
  const pad = (n) => String(n).padStart(2, '0');
  const fmtBytes = (b, d = 1) => {
    if (b == null || isNaN(b)) return '—';
    const u = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']; let i = 0; b = Math.abs(b);
    while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
    return (i === 0 ? Math.round(b) : b.toFixed(b >= 100 ? 0 : d)) + ' ' + u[i];
  };
  const fmtBps = (b) => {
    if (b == null || isNaN(b)) return '—';
    const u = ['bps', 'Kbps', 'Mbps', 'Gbps']; let i = 0; b = Math.abs(b);
    while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
    return (i === 0 ? Math.round(b) : b.toFixed(b >= 100 ? 0 : 1)) + ' ' + u[i];
  };
  const fmtDur = (s, short) => {
    if (s == null || isNaN(s)) return '—';
    s = Math.max(0, Math.round(s));
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
    if (short) return d ? (h ? `${d}d ${h}h` : `${d}d`) : h ? (m ? `${h}h ${m}m` : `${h}h`) : m ? `${m}m` : `${x}s`;
    return d ? `${d}d ${h}h ${m}m ${x}s` : h ? `${h}h ${m}m ${x}s` : m ? `${m}m ${x}s` : `${x}s`;
  };
  const ago = (ts) => {
    if (!ts) return '—';
    const s = Date.now() / 1000 - ts;
    if (s < 60) return 'Just now';
    if (s < 3600) return `${Math.floor(s / 60)}m ago`;
    if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
    return `${Math.floor(s / 86400)}d ago`;
  };
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const fmtTime = (ms, withDate) => {
    const d = new Date(ms); let h = d.getHours(); const ap = h >= 12 ? 'PM' : 'AM'; h = h % 12 || 12;
    const t = `${h}:${pad(d.getMinutes())} ${ap}`;
    return withDate ? `${MON[d.getMonth()]} ${d.getDate()}, ${t}` : t;
  };
  const fmtDate = (ms) => { const d = new Date(ms); return `${MON[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`; };
  const pct = (v, d = 0) => (v == null || isNaN(v) ? '—' : (v * 100).toFixed(d) + '%');
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const sum = (a) => a.reduce((s, x) => s + (x || 0), 0);
  const by = (k, dir = -1) => (a, b) => ((a[k] ?? -Infinity) > (b[k] ?? -Infinity) ? dir : (a[k] ?? -Infinity) < (b[k] ?? -Infinity) ? -dir : 0);
  Object.assign(U, { esc, num, fmtBytes, fmtBps, fmtDur, ago, fmtTime, fmtDate, pct, clamp, sum, by });

  // ------------------------------------------------------------------ data access (Prometheus via Grafana proxy)
  const BASE = `/api/datasources/proxy/uid/${CFG.ds}/api/v1/`;
  async function prom(path, params) {
    const r = await fetch(BASE + path + '?' + new URLSearchParams(params), { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    if (!r.ok) throw new Error(`Prometheus ${path}: HTTP ${r.status}`);
    const j = await r.json();
    if (j.status !== 'success') throw new Error(j.error || 'query failed');
    return j.data.result;
  }
  function cached(key, ttl, fn) {
    const c = U.cache.get(key), now = Date.now();
    if (c && now - c.t < ttl) return c.p;
    const p = fn().catch((e) => { U.cache.delete(key); throw e; });
    U.cache.set(key, { t: now, p });
    if (U.cache.size > 400) { const k = U.cache.keys().next().value; U.cache.delete(k); }
    return p;
  }
  // Instant query -> [{m: labels, v: number}]. time in seconds (Time Machine) or undefined (now).
  const Q = (expr, time, ttl = 20000) => cached('q|' + expr + '|' + (time || ''), ttl,
    () => prom('query', time ? { query: expr, time: String(time) } : { query: expr }))
    .then((rs) => rs.map((r) => ({ m: r.metric, v: +r.value[1] })));
  // Safe variant: a failing query yields [] and is reported once in the console (the page still renders).
  const QS = (expr, time, ttl) => Q(expr, time, ttl).catch((e) => { console.warn('[console]', expr, e.message); U.errors = (U.errors || 0) + 1; return []; });
  const RANGES = {
    '1H': { s: 3600, step: 30 }, '1D': { s: 86400, step: 300 }, '1W': { s: 604800, step: 1800 }, '1M': { s: 2592000, step: 7200 },
  };
  // Range query -> [{m, p: [[ms, value], ...]}]
  const QR = (expr, range = '1D', ttl) => {
    const R = RANGES[range] || RANGES['1D'];
    const end = Math.floor(Date.now() / 1000 / R.step) * R.step, start = end - R.s;
    // a rate window shorter than the step would sample only part of each interval (bars and totals under-count on 1W/1M):
    // widen it to the step so every point is the exact average of its interval
    const sec = { s: 1, m: 60, h: 3600 };
    expr = expr.replace(/rate\(([^()[\]]*)\[(\d+)([smh])\]\)/g, (all, sel, n, u) => (n * sec[u] < R.step ? `rate(${sel}[${R.step}s])` : all));
    return cached(`r|${expr}|${range}|${end}`, ttl || (R.step * 1000), () => prom('query_range', { query: expr, start, end, step: R.step }))
      .then((rs) => rs.map((r) => ({ m: r.metric, p: r.values.map(([t, v]) => [t * 1000, +v]) })))
      .catch((e) => { console.warn('[console]', expr, e.message); return []; });
  };
  const one = (rs, d = null) => (rs && rs.length ? rs[0].v : d);
  const map = (rs, key = 'mac') => { const o = {}; (rs || []).forEach((r) => { if (r.m[key] != null) o[r.m[key]] = r.v; }); return o; };
  Object.assign(U, { prom, Q, QS, QR, one, map, RANGES });

  // ------------------------------------------------------------------ core model shared by every page
  // One snapshot of the whole network every 30 s; pages derive their tables from it.
  const NX = (m) => `asus_router_${m}`;
  async function core(time) {
    const t = time || undefined;
    const qs = {
      info: QS(NX('info'), t), wan: QS(NX('wan_info'), t), wanUp: QS(NX('wan_connected'), t), uptime: QS(NX('uptime_seconds'), t),
      ci: QS(NX('client_info'), t), assoc: QS(NX('wifi_client_associated'), t), kind: QS(NX('client_device_info'), t), wci: QS(NX('wifi_client_info'), t),
      rssi: QS(`max by (mac) (${NX('wifi_client_rssi_dbm')})`, t), txr: QS(`max by (mac) (${NX('wifi_client_tx_rate_bps')})`, t),
      rxr: QS(`max by (mac) (${NX('wifi_client_rx_rate_bps')})`, t), conn: QS(`max by (mac) (${NX('wifi_client_connected_seconds')})`, t),
      bw: QS(`max by (mac) (${NX('wifi_client_link_bandwidth_mhz')})`, t), mlo: QS(`max by (mac) (${NX('wifi_client_mlo_active')})`, t),
      mloc: QS(`max by (mac) (${NX('wifi_client_mlo_capable')})`, t), noise: QS(`max by (mac) (${NX('wifi_client_noise_dbm')})`, t),
      // share of transmit attempts that were retries: retries / (delivered packets + retries), always 0-1
      disc1h: QS(`round(sum by (mac) (increase(${NX('wifi_events_total')}{event="disconnect"}[1h])))`, t, 60000),
      retry: QS(`sum by (mac) (rate(${NX('wifi_client_transmit_retries_total')}[10m])) / ((sum by (mac) (rate(${NX('wifi_client_transmit_packets_total')}[10m])) + sum by (mac) (rate(${NX('wifi_client_transmit_retries_total')}[10m]))) > 0)`, t),
      wdown: QS(`sum by (mac) (rate(${NX('wifi_client_transmit_bytes_total')}[3m])) * 8`, t),
      wup: QS(`sum by (mac) (rate(${NX('wifi_client_receive_bytes_total')}[3m])) * 8`, t),
      adown: QS(`sum by (mac) (rate(${NX('app_receive_bytes_total')}[5m])) * 8`, t),
      aup: QS(`sum by (mac) (rate(${NX('app_transmit_bytes_total')}[5m])) * 8`, t),
      use24: QS(`sum by (mac) (increase(${NX('app_receive_bytes_total')}[24h]) + increase(${NX('app_transmit_bytes_total')}[24h]))`, t, 300000),
      month: QS(`sum by (mac, direction) (${NX('client_month_bytes')}{period="current"})`, t, 120000),
      lease: QS(NX('dhcp_lease_remaining_seconds'), t), first: QS(NX('client_first_seen_timestamp_seconds'), t, 60000),
      last: QS(NX('client_last_seen_timestamp_seconds'), t, 60000), names: QS(NX('client_current_name'), t, 60000),
      attn: QS(NX('client_attention'), t), dns: QS(`sum by (mac, status) (${NX('pihole_client_queries_24h')})`, t, 120000),
      bss: QS(NX('wifi_bss_info'), t), bssc: QS(NX('wifi_bss_associated_clients'), t), bssup: QS(NX('wifi_bss_up'), t),
      radio: QS(NX('wifi_radio_info'), t), rnoise: QS(NX('wifi_radio_noise_dbm'), t), rtx: QS(NX('wifi_radio_txpower_dbm'), t),
      rtemp: QS(NX('wifi_radio_temperature_celsius'), t), rutil: QS(NX('wifi_channel_utilization_ratio'), t), rup: QS(NX('wifi_radio_up'), t),
      ports: QS(NX('port_up'), t), pspeed: QS(NX('port_link_speed_mbps'), t), pmax: QS(NX('port_max_speed_mbps'), t),
      // live 5 s series when present (same source as the live loop), else the 1-minute node job
      wanRx: QS(t ? 'rate(node_network_receive_bytes_total{device="eth0"}[3m]) * 8' : 'irate(live_network_receive_bytes_total[30s]) * 8 or on() rate(node_network_receive_bytes_total{device="eth0"}[3m]) * 8', t),
      wanTx: QS(t ? 'rate(node_network_transmit_bytes_total{device="eth0"}[3m]) * 8' : 'irate(live_network_transmit_bytes_total[30s]) * 8 or on() rate(node_network_transmit_bytes_total{device="eth0"}[3m]) * 8', t),
      cpu: QS('1 - avg(rate(node_cpu_seconds_total{mode="idle"}[3m]))', t),
      memA: QS('node_memory_MemAvailable_bytes', t), memT: QS('node_memory_MemTotal_bytes', t), load: QS('node_load1', t),
      temp: QS('max(node_thermal_zone_temp)', t), ping: QS(NX('ping_rtt_seconds'), t), pingUp: QS(NX('ping_up'), t),
      loss: QS(NX('ping_packet_loss_ratio'), t),
      st: QS(`{__name__=~"${NX('speedtest_(download_bps|upload_bps|latency_seconds|jitter_seconds|packet_loss_ratio|timestamp_seconds|bufferbloat_seconds|loaded_latency_seconds)')}"}`, t, 60000),
      stInfo: QS(NX('speedtest_info'), t, 60000), monthWan: QS(`${NX('wan_month_bytes')}{period="current"}`, t, 120000),
      fw: QS(NX('firmware_update_available'), t, 300000), ai: QS(NX('aiprotection_feature_enabled'), t, 120000),
      adl: QS(NX('pihole_adlist_domains'), t, 300000), piSvc: QS(`${NX('service_up')}{service="pihole-FTL"}`, t, 60000),
    };
    const k = Object.keys(qs), v = await Promise.all(Object.values(qs)), R = {};
    k.forEach((x, i) => { R[x] = v[i]; });
    return buildModel(R);
  }
  const KIND_LABEL = {
    phone: 'Smartphone', laptop: 'Laptop', desktop: 'Desktop', tv: 'Smart TV', tablet: 'Tablet', watch: 'Wearable', speaker: 'Smart Speaker',
    console: 'Game Console', printer: 'Printer', camera: 'Camera', iot: 'IoT Device', router: 'Network Device', nas: 'Storage',
    streamer: 'Media Player', vm: 'Virtual Machine', unknown: 'Unknown',
  };
  const BAND_CH = { '2.4GHz': '2.4 GHz', '5GHz': '5 GHz', '6GHz': '6 GHz' };
  const kindOf = (k) => {
    k = String(k || '').toLowerCase();
    if (/phone|iphone|android|mobile/.test(k)) return 'phone';
    if (/laptop|notebook|macbook|thinkpad/.test(k)) return 'laptop';
    if (/tv/.test(k)) return 'tv';
    if (/tablet|ipad/.test(k)) return 'tablet';
    if (/watch|wear/.test(k)) return 'watch';
    if (/speaker|echo|homepod|audio/.test(k)) return 'speaker';
    if (/console|playstation|xbox|switch|game/.test(k)) return 'console';
    if (/printer/.test(k)) return 'printer';
    if (/camera|cam/.test(k)) return 'camera';
    if (/desktop|pc|computer|windows|linux/.test(k)) return 'desktop';
    if (/router|switch|ap|network|bridge/.test(k)) return 'router';
    if (/nas|storage/.test(k)) return 'nas';
    if (/stream|chromecast|roku|fire|media/.test(k)) return 'streamer';
    if (/vm|virtual/.test(k)) return 'vm';
    if (/iot|plug|bulb|light|sensor|thermo|smart/.test(k)) return 'iot';
    return k && KIND_LABEL[k] ? k : 'unknown';
  };
  // WiFi Experience as UniFi computes it (community reverse engineering of the UniFi AP stats, not an official spec):
  // the client score is the LOWEST of its sub-scores, clamped to 60-100. Signal strength is not an input.
  //  PHY rate: TX rate x share of airtime left by other networks; always 100 on 2.4 GHz
  //  TX retries: 100 up to 25 % retried attempts, then -0.51 per point; disconnects: -10 per disconnect after the first (last hour)
  const phyScore = (mbps) => (mbps < 1 ? 0 : 60 + (20 / 9) * clamp(mbps - 1, 0, 9) + 2 * clamp(mbps - 10, 0, 5) + 0.5 * clamp(mbps - 15, 0, 10) + 0.04 * clamp(mbps - 25, 0, 125));
  const experience = (c, avail) => {
    if (c.medium !== 'wifi' || !c.band) return null;
    const sub = {};
    if (/^2/.test(c.band)) sub.phy = 100;
    else if (c.txr != null) sub.phy = phyScore(c.txr / 1e6 * (avail == null ? 1 : avail));
    if (c.retry != null) sub.retries = 100 - 0.51 * clamp(100 * c.retry - 25, 0, 80);
    sub.disconnects = 100 - 10 * clamp((c.disc1h || 0) - 1, 0, 10);
    const k = Object.keys(sub).reduce((a, b) => (sub[b] < sub[a] ? b : a));
    c.expSub = sub; c.expBy = sub[k] < 80 ? k : '';
    return Math.round(clamp(sub[k], 60, 100));
  };
  // The same score as a PromQL series (site average, client-weighted) for the WiFi Experience history charts.
  const EXP_Q = (() => {
    const U_ = NX('wifi_channel_utilization_ratio'), WCI = NX('wifi_client_info');
    const avail = `clamp_max(1 + sum by (band) (${U_}{type=~"tx|inbss"}) - sum by (band) (${U_}{type="busy"}), 1)`;
    const x = `(max by (mac, band) (${NX('wifi_client_tx_rate_bps')} * on(mac) group_left(band) max by (mac, band) (${WCI}{band!="2.4GHz"})) / 1e6 * on(band) group_left ${avail})`;
    const phy = `(60 + 20 / 9 * clamp(${x} - 1, 0, 9) + 2 * clamp(${x} - 10, 0, 5) + 0.5 * clamp(${x} - 15, 0, 10) + 0.04 * clamp(${x} - 25, 0, 125))`;
    const p24 = `(0 * max by (mac, band) (${WCI}{band="2.4GHz"}) + 100)`;
    const rt = (m) => `sum by (mac) (rate(${NX(m)}[10m]))`;
    const retry = `(100 - 0.51 * clamp(100 * ${rt('wifi_client_transmit_retries_total')} / ((${rt('wifi_client_transmit_packets_total')} + ${rt('wifi_client_transmit_retries_total')}) > 0) - 25, 0, 80))`;
    const disc = `(100 - 10 * clamp(round(sum by (mac) (increase(${NX('wifi_events_total')}{event="disconnect"}[1h]))) - 1, 0, 10))`;
    const tag = (e, k) => `label_replace(${e}, "sub", "${k}", "", "")`;
    return `avg(clamp(min by (mac) ((${tag(phy, 'phy')} or ${tag(p24, 'phy')} or ${tag(retry, 'retries')} or ${tag(disc, 'disc')}) and on(mac) ${WCI}), 60, 100))`;
  })();
  const wifiGen = (g) => (g ? String(g).replace('Wi-Fi', 'WiFi') : '');
  function buildModel(R) {
    const info = (R.info[0] || {}).m || {}, wan = (R.wan[0] || {}).m || {};
    // a stable release is "3006.102.10_0" (extendno 0): shown as 3006.102.10; betas keep their suffix (_beta3)
    if (info.firmware) info.firmware = String(info.firmware).replace(/_0$/, '');
    const kinds = {}; R.kind.forEach((r) => { kinds[r.m.mac] = r.m.kind; });
    const wci = {}; R.wci.forEach((r) => { wci[r.m.mac] = r.m; });
    const M = (k) => map(R[k]);
    const rssi = M('rssi'), txr = M('txr'), rxr = M('rxr'), conn = M('conn'), bw = M('bw'), mlo = M('mlo'), mloc = M('mloc'), noise = M('noise');
    const retry = M('retry'), wdown = M('wdown'), wup = M('wup'), adown = M('adown'), aup = M('aup'), use24 = M('use24');
    const first = M('first'), last = M('last'), disc1h = M('disc1h');
    // airtime left to this router per band (UniFi: 100 + own rx + own tx - total busy), for the WiFi Experience PHY score
    const availBy = {}; R.radio.forEach((r) => {
      const u = {}; R.rutil.filter((y) => y.m.radio === r.m.radio).forEach((y) => { u[y.m.type] = y.v; });
      if (u.busy != null) availBy[r.m.band] = clamp(1 + (u.tx || 0) + (u.inbss || 0) - u.busy, 0, 1);
    });
    const leases = {}; R.lease.forEach((r) => { leases[r.m.mac] = { ip: r.m.ip, rem: r.v, net: r.m.network }; });
    const month = {}; R.month.forEach((r) => { (month[r.m.mac] = month[r.m.mac] || {})[r.m.direction] = r.v; });
    const dns = {}; R.dns.forEach((r) => { const d = (dns[r.m.mac] = dns[r.m.mac] || { allowed: 0, blocked: 0 }); d[r.m.status] = (d[r.m.status] || 0) + r.v; });
    const attn = {}; R.attn.forEach((r) => { attn[r.m.mac] = r.m.reasons; });
    const bssBy = {}; R.bss.forEach((r) => { bssBy[r.m.ifname] = r.m; });
    // the guest / IoT network is whichever bridge other than br0 carries an SSID; its name is that SSID (not hardcoded)
    const gb = R.bss.find((r) => r.m.bridge && r.m.bridge !== 'br0' && r.m.enabled !== '0');
    U.guest = gb ? { br: gb.m.bridge, name: gb.m.ssid } : (U.guest || { br: 'br57', name: 'Guest' });
    // WiFi 7 MLO clients associate with a per-link MAC; DHCP, ARP, app traffic and history are keyed by the MLD MAC
    const assocOf = {}; (R.assoc || []).forEach((r) => { assocOf[r.m.mac] = r.v; });
    const mldOf = {}; R.wci.forEach((r) => { if (r.m.mld_mac && r.m.mld_mac !== r.m.mac) mldOf[r.m.mac] = r.m.mld_mac; });
    const A = (o, mac) => (o[mac] != null ? o[mac] : mldOf[mac] && o[mldOf[mac]] != null ? o[mldOf[mac]] : null);
    const minOf = (a, b) => (a == null ? b : b == null ? a : Math.min(a, b)), maxOf = (a, b) => (a == null ? b : b == null ? a : Math.max(a, b));
    const clients = R.ci.map((r) => {
      const m = r.m, w = wci[m.mac] || {}, mac = m.mac, mld = mldOf[mac] || '';
      // the firmware client list lags: a "wifi" client missing from every association list is not connected to a radio now
      const stale = m.medium === 'wifi' && ((R.wci.length > 0 && !wci[mac]) || assocOf[mac] === 0);
      const bss = stale ? {} : bssBy[m.interface || w.ifname] || {};
      const c = {
        mac, mld, macs: mld ? [mac, mld] : [mac], name: m.name || m.hostname || mac, hostname: m.hostname || w.hostname || '', ip: m.ip || w.ip || (A(leases, mac) || {}).ip || '',
        medium: stale ? 'unknown' : m.medium || 'unknown', network: m.network || '', iface: stale ? '' : m.interface || w.ifname || '', band: stale ? '' : m.band || w.band || '', lastBand: stale ? m.band || '' : '',
        ssid: bss.ssid || '', radio: bss.radio || '', auth: w.auth || '', gen: wifiGen(w.wifi_generation), group: w.group || '',
        kindRaw: A(kinds, mac) || '', rssi: rssi[mac] ?? null, noise: noise[mac] ?? null, txr: txr[mac] ?? null, rxr: rxr[mac] ?? null,
        conn: conn[mac] ?? null, disc1h: disc1h[mac] ?? 0, bw: bw[mac] ?? null, mlo: mlo[mac] ?? null, mloCap: mloc[mac] ?? null, retry: retry[mac] ?? null,
        down: wdown[mac] ?? A(adown, mac), up: wup[mac] ?? A(aup, mac), use24: A(use24, mac),
        month: A(month, mac), lease: A(leases, mac), first: minOf(first[mac], mld ? first[mld] : null), last: maxOf(last[mac], mld ? last[mld] : null),
        dns: A(dns, mac), attention: A(attn, mac) || '', online: true,
      };
      c.kind = kindOf(c.kindRaw); c.guest = c.network === U.guest.br; c.exp = experience(c, availBy[c.band]);
      c.netName = c.guest ? 'IoT / Guest' : 'Default';
      c.privateMac = /^.[26AEae]/.test(mac);
      return c;
    });
    const onl = new Set(clients.flatMap((c) => c.macs));
    const nameOf = {}; R.names.forEach((r) => { nameOf[r.m.mac] = r.m.name; });
    const offline = R.last.filter((r) => !onl.has(r.m.mac)).map((r) => ({
      mac: r.m.mac, name: r.m.name || nameOf[r.m.mac] || r.m.mac, last: r.v, first: first[r.m.mac] ?? null, online: false,
      kind: kindOf(kinds[r.m.mac]), medium: 'offline', network: '', ip: (leases[r.m.mac] || {}).ip || '', month: month[r.m.mac] || null,
      dns: dns[r.m.mac] || null, use24: use24[r.m.mac] ?? null, exp: null, netName: '—',
    }));
    // Private (randomized) MACs rotate: older offline MACs that carry the name of an online client, or of a newer offline
    // entry, are the same device and are folded into it (kept in offlineAll for name lookups).
    const onName = new Set(clients.map((c) => c.name)), keep = {}, offlineAll = offline.slice();
    let folded = 0;
    const offlineF = offline.sort((a, b) => (b.last || 0) - (a.last || 0)).filter((o) => {
      if (!/^.[26AEae]/.test(o.mac) || !o.name || o.name === o.mac) return true;
      if (onName.has(o.name)) { folded++; return false; }
      if (keep[o.name]) { keep[o.name].rotated = (keep[o.name].rotated || 0) + 1; folded++; return false; }
      keep[o.name] = o; return true;
    });
    const radios = R.radio.map((r) => {
      const b = r.m.band, rd = r.m.radio, f = (rs) => { const x = rs.find((y) => y.m.radio === rd); return x ? x.v : null; };
      const util = {}; R.rutil.filter((y) => y.m.radio === rd).forEach((y) => { util[y.m.type] = y.v; });
      const ssids = R.bss.filter((y) => y.m.radio === rd).map((y) => ({ ...y.m, clients: (R.bssc.find((z) => z.m.ifname === y.m.ifname) || {}).v || 0, up: (R.bssup.find((z) => z.m.ifname === y.m.ifname) || {}).v }));
      const cl = clients.filter((c) => c.band === b);
      return {
        radio: rd, band: b, label: BAND_CH[b] || b, channel: r.m.channel, chanspec: r.m.chanspec, width: num(r.m.width_mhz), enabled: r.m.radio_enabled === '1',
        up: f(R.rup), noise: f(R.rnoise), txpower: f(R.rtx), temp: f(R.rtemp), util, busy: util.busy != null ? util.busy : util.idle != null ? 1 - util.idle : null,
        ssids, clients: cl, exp: ((e) => (e.length ? Math.round(sum(e) / e.length) : null))(cl.map((c) => c.exp).filter((x) => x != null)),
      };
    }).sort((a, b) => a.radio.localeCompare(b.radio));
    const ports = R.ports.map((r) => ({
      port: r.m.port, label: r.m.label, role: r.m.role, up: r.v === 1,
      speed: (R.pspeed.find((x) => x.m.port === r.m.port) || {}).v || 0, max: (R.pmax.find((x) => x.m.port === r.m.port) || {}).v || 0,
    })).sort((a, b) => (a.port === 'W0' ? -1 : b.port === 'W0' ? 1 : a.port.localeCompare(b.port)));
    const st = {}; R.st.forEach((r) => { st[r.m.__name__.replace(NX('speedtest_'), '')] = r.v; });
    const stInfo = (R.stInfo[0] || {}).m || {};
    const ping = R.ping.map((r) => ({ name: r.m.name, target: r.m.target, rtt: r.v, up: (R.pingUp.find((x) => x.m.target === r.m.target) || {}).v, loss: (R.loss.find((x) => x.m.target === r.m.target) || {}).v }));
    const memT = one(R.memT), memA = one(R.memA);
    const monthWan = {}; R.monthWan.forEach((r) => { monthWan[r.m.direction] = r.v; });
    const ai = {}; R.ai.forEach((r) => { ai[r.m.feature] = r.v; });
    // Pi-hole protection by list content: HaGeZi Multi Pro/Pro++/Ultimate document blocking of phishing, malware, scams and trackers, TIF threats and DynDNS abused domains; OISD big covers ads, phishing, malware and tracking;
    // HaGeZi "native.*" lists block device trackers/telemetry. Only enabled, downloaded lists count.
    const lists = (R.adl || []).filter((r) => r.m.enabled === 'yes' && r.m.status !== 'failed' && r.v > 0).map((r) => ({ name: r.m.list, domains: r.v }));
    const malRe = /hagezi (pro|ultimate|tif|dyndns)|oisd|malware|phish|threat|urlhaus|scam/i, trkRe = /hagezi (pro|ultimate|native)|oisd|track|telemetry|privacy/i;
    const piUp = one(R.piSvc) !== 0;
    const dnsProt = { up: piUp, mal: piUp ? lists.filter((l) => malRe.test(l.name)) : [], trk: piUp ? lists.filter((l) => trkRe.test(l.name)) : [] };
    return {
      t: Date.now(), info, wan, wanUp: one(R.wanUp), uptime: one(R.uptime), clients, offline: offlineF, offlineAll, offlineFolded: folded, radios, ports, st, stInfo, ping,
      wanRx: one(R.wanRx), wanTx: one(R.wanTx), cpu: one(R.cpu), mem: memT ? 1 - memA / memT : null, memT, memA, load: one(R.load),
      temp: one(R.temp), monthWan, fw: (R.fw[0] || {}).m || {}, fwAvail: one(R.fw), ai, dnsProt, isp: stInfo.isp || '',
      wifi: clients.filter((c) => c.medium === 'wifi'), wired: clients.filter((c) => c.medium === 'wired'),
    };
  }
  U.core = (time) => (time ? core(time) : cached('core', 25000, () => core()));
  Object.assign(U, { KIND_LABEL, kindOf, experience, EXP_Q, BAND_CH });
  // Pi-hole block lists that only hold threats (malware, phishing, abused DynDNS); used for the Malicious Sites counter
  U.THREAT_LISTS = '(?i).*(tif|dyndns|phishing|malware|threat|urlhaus|ransom).*';

  // ------------------------------------------------------------------ icons (line icons, 24 px grid)
  const P = {
    dashboard: '<path d="M12 4a9 9 0 0 0-7.8 13.5h15.6A9 9 0 0 0 12 4Z"/><path d="m12 13 3.5-4"/><circle cx="12" cy="13" r="1.2"/>',
    topology: '<circle cx="6" cy="12" r="2.2"/><circle cx="18" cy="5.5" r="2.2"/><circle cx="18" cy="12" r="2.2"/><circle cx="18" cy="18.5" r="2.2"/><path d="M8.2 12h7.6M15.8 5.5H12v13h3.8"/>',
    devices: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.5"/>',
    ports: '<rect x="3.5" y="6" width="17" height="12" rx="2"/><path d="M7 10h2.5v4H7zM11 10h2.5v4H11zM15 10h2.5v4H15z"/>',
    radios: '<path d="M5 9a10 10 0 0 1 14 0M7.6 12a6.5 6.5 0 0 1 8.8 0M10.2 15a2.8 2.8 0 0 1 3.6 0"/><circle cx="12" cy="18" r="1"/>',
    clients: '<rect x="3" y="5" width="13" height="9" rx="1.5"/><path d="M7 18h5M9.5 14v4"/><rect x="17" y="9" width="4.5" height="10" rx="1"/>',
    insights: '<path d="M3 13h3l2.5-7 4 14 3-9 1.5 2H21"/>',
    alarms: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15Z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    syslog: '<rect x="5" y="3.5" width="14" height="17" rx="2"/><path d="M8.5 8h7M8.5 12h7M8.5 16h4"/>',
    integrations: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><path d="M16.75 13.5v6.5M13.5 16.75H20"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1Z"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    chevron: '<path d="m9 6 6 6-6 6"/>', down: '<path d="m6 9 6 6 6-6"/>',
    arrowDown: '<path d="M12 5v14M6 13l6 6 6-6"/>', arrowUp: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8h.01"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.6 5.5 3.6 8.5s-1.1 5.9-3.6 8.5c-2.5-2.6-3.6-5.5-3.6-8.5s1.1-5.9 3.6-8.5Z"/>',
    wifi: '<path d="M3.5 9.5a12 12 0 0 1 17 0M6.5 12.5a7.8 7.8 0 0 1 11 0M9.5 15.5a3.6 3.6 0 0 1 5 0"/><circle cx="12" cy="18.5" r="1"/>',
    wired: '<rect x="7" y="3.5" width="10" height="8" rx="1.5"/><path d="M9.5 7.5h5M12 11.5V20.5"/>',
    shield: '<path d="M12 3.5 5 6v5.5c0 4.3 3 7.6 7 9 4-1.4 7-4.7 7-9V6Z"/>',
    lock: '<rect x="5.5" y="10.5" width="13" height="9.5" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
    grafana: '<path d="M4 12h16M14 6l6 6-6 6"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>',
    download: '<path d="M12 4v11M7 10l5 5 5-5M5 19h14"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    gauge: '<path d="M4.5 17a8.5 8.5 0 1 1 15 0"/><path d="m12 13 4-4"/>',
    cols: '<rect x="4" y="4.5" width="16" height="15" rx="1.5"/><path d="M9.5 4.5v15M14.5 4.5v15"/>',
    // device kinds
    phone: '<rect x="7" y="3" width="10" height="18" rx="2.2"/><path d="M11 18h2"/>',
    laptop: '<rect x="5" y="5.5" width="14" height="9.5" rx="1.2"/><path d="M3 18.5h18l-1.5-3.5h-15Z"/>',
    desktop: '<rect x="3.5" y="4.5" width="17" height="11" rx="1.3"/><path d="M9 20h6M12 15.5V20"/>',
    tv: '<rect x="3" y="5" width="18" height="11.5" rx="1.3"/><path d="M8 20h8"/>',
    tablet: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M11 18h2"/>',
    watch: '<rect x="7" y="7" width="10" height="10" rx="2.5"/><path d="M9 7V4h6v3M9 17v3h6v-3"/>',
    speaker: '<rect x="6.5" y="3" width="11" height="18" rx="3"/><circle cx="12" cy="14" r="3"/><circle cx="12" cy="7.5" r=".9"/>',
    console: '<path d="M7 8h10a4 4 0 0 1 3.9 4.9l-.9 3.8a2 2 0 0 1-3.3 1L15 16H9l-1.7 1.7a2 2 0 0 1-3.3-1l-.9-3.8A4 4 0 0 1 7 8Z"/><path d="M8 11v3M6.5 12.5h3"/>',
    printer: '<path d="M7 9V4h10v5"/><rect x="4" y="9" width="16" height="7.5" rx="1.5"/><path d="M7 14h10v6H7Z"/>',
    camera: '<rect x="3" y="7" width="13" height="10" rx="2"/><path d="m16 11 5-3v8l-5-3"/>',
    iot: '<path d="M12 3.5v3M12 17.5v3M3.5 12h3M17.5 12h3"/><rect x="7" y="7" width="10" height="10" rx="2"/><circle cx="12" cy="12" r="2"/>',
    router: '<rect x="3" y="12" width="18" height="6.5" rx="1.6"/><path d="M7 15.2h.01M10 15.2h.01M8 12V8M16 12V8M5.5 6.5a9 9 0 0 1 4-2M18.5 6.5a9 9 0 0 0-4-2"/>',
    nas: '<rect x="5" y="3.5" width="14" height="17" rx="2"/><path d="M8 8h8M8 12h8M8 16h3"/>',
    streamer: '<rect x="4" y="8" width="16" height="8" rx="2"/><path d="m10.5 10.3 3.4 1.7-3.4 1.7Z"/>',
    vm: '<rect x="3.5" y="4.5" width="17" height="11" rx="1.3"/><path d="M8.5 8.5 7 10l1.5 1.5M15.5 8.5 17 10l-1.5 1.5M11 12l2-4M9 20h6M12 15.5V20"/>',
    unknown: '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.6a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.6M12 17h.01"/>',
    modem: '<rect x="4" y="9" width="16" height="9" rx="1.6"/><path d="M8 13.5h.01M11 13.5h.01M14 13.5h4M9 9 7 4M15 9l2-5"/>',
    internet: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.6 5.5 3.6 8.5s-1.1 5.9-3.6 8.5c-2.5-2.6-3.6-5.5-3.6-8.5s1.1-5.9 3.6-8.5Z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
    moon: '<path d="M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10Z"/>',
    ssd: '<rect x="4" y="6" width="16" height="12" rx="2"/><path d="M8 10h5M8 14h3M16.5 10.5v3"/>',
    storage: '<rect x="4" y="6" width="16" height="12" rx="2"/><path d="M8 10h5M8 14h3M16.5 10.5v3"/>',
  };
  const ic = (n, s = 20, cls = '') => `<svg class="u-i ${cls}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || P.unknown}</svg>`;
  U.ic = ic;

  // ------------------------------------------------------------------ colours (UniFi dark)
  const C = {
    blue: '#4797ff', down: '#3e8eff', up: '#a274ff', green: '#38cc65', yellow: '#f5b43d', red: '#f0525a', grey: '#7e8188',
    cyan: '#36c6d3', b24: '#f5b43d', b5: '#4797ff', b6: '#d65ce8', series: ['#4797ff', '#a274ff', '#36c6d3', '#38cc65', '#f5b43d', '#f0525a', '#ff8a3d', '#d65ce8', '#7e8188'],
  };
  const expColor = (e) => (e == null ? C.grey : e >= 80 ? C.green : e >= 70 ? C.yellow : C.red);
  const bandColor = (b) => (/^2/.test(b) ? C.b24 : /^5/.test(b) ? C.b5 : /^6/.test(b) ? C.b6 : C.grey);
  Object.assign(U, { C, expColor, bandColor });

  // ------------------------------------------------------------------ charts (SVG with hover)
  // series: [{name, color, p: [[ms, v], ...], area: bool, dash: bool}]; opts: {h, fmt, bars, stack, min, max, right: [series idx],
  // xfmt: time label of the x axis and tooltip (default h:mm AM)}
  let chartSeq = 0;
  function chart(series, o = {}) {
    const id = 'uc' + (++chartSeq), h = o.h || 200, w = 1000, padL = o.noAxis ? 0 : (o.padL || 58), padR = o.rightFmt ? 52 : 8, padT = 10, padB = o.noX ? 4 : 22;
    const all = series.filter((s) => s.p && s.p.length);
    if (!all.length) return `<div class="u-empty" style="height:${h}px">No data for this period</div>`;
    let xs = [];
    all.forEach((s) => s.p.forEach(([t]) => xs.push(t)));
    xs = [...new Set(xs)].sort((a, b) => a - b);
    let x0 = xs[0], x1 = xs[xs.length - 1] === x0 ? x0 + 1 : xs[xs.length - 1];
    // bars are centred on their time: leave half a bar of room at each end so the first and last bar are not cut off
    const bstep = o.bars && xs.length > 1 ? Math.min(...xs.slice(1).map((t, i) => t - xs[i])) : 0;
    if (bstep) { x0 -= bstep / 2; x1 += bstep / 2; }
    const left = all.filter((s) => !s.right), right = all.filter((s) => s.right);
    const stackVals = {};
    let ymax = o.max != null ? o.max : 0;
    if (o.stack) {
      xs.forEach((t) => { stackVals[t] = sum(left.map((s) => { const p = s.p.find((q) => q[0] === t); return p ? p[1] : 0; })); });
      if (o.max == null) ymax = Math.max(...Object.values(stackVals));
    } else if (o.max == null) left.forEach((s) => s.p.forEach(([, v]) => { if (v > ymax) ymax = v; }));
    if (o.max == null) ymax = o.int ? intMax(ymax) : ymax > 0 ? niceMax(ymax) : 1;
    const ymin = o.min || 0;
    const rraw = right.length ? Math.max(...right.flatMap((s) => s.p.map((q) => q[1]))) : 0;
    const rmax = right.length ? (o.rmax || (o.rint ? intMax(rraw) : niceMax(rraw || 1))) : 1;
    const X = (t) => padL + ((t - x0) / (x1 - x0)) * (w - padL - padR);
    const Y = (v, mx = ymax) => padT + (1 - (v - ymin) / (mx - ymin || 1)) * (h - padT - padB);
    let g = '', labs = '';
    const ticks = 4;
    const lab = (x, y, txt, anchor) => { labs += `<span class="u-axl" style="left:${(x / w * 100).toFixed(2)}%;top:${y}px;transform:translate(${anchor === 'end' ? '-100%' : anchor === 'middle' ? '-50%' : '0'},-50%)">${esc(txt)}</span>`; };
    for (let i = 0; i <= ticks; i++) {
      const v = ymin + ((ymax - ymin) * i) / ticks, y = Y(v);
      g += `<line x1="${padL}" x2="${w - padR}" y1="${y}" y2="${y}" class="u-grid"/>`;
      if (!o.noAxis) lab(padL - 8, y, (o.fmt || fmtShort)(v), 'end');
      if (o.rightFmt) lab(w - padR + 8, y, o.rightFmt((rmax * i) / ticks), 'start');
    }
    if (!o.noX && o.bars && bstep >= 86400000 && xs.length <= 16) {
      // a few daily bars: one date under each bar (evenly spaced labels would repeat the same day)
      xs.forEach((t) => lab(X(t), h - 9, `${MON[new Date(t).getMonth()]} ${new Date(t).getDate()}`, 'middle'));
    } else if (!o.noX) {
      const n = o.xt || 6, span = x1 - x0;
      for (let i = 0; i <= n; i++) {
        const t = x0 + (span * i) / n, lb = i === n && Date.now() - x1 < 600000 ? 'Now' : o.xfmt ? o.xfmt(t) : span > 2 * 86400000 ? `${MON[new Date(t).getMonth()]} ${new Date(t).getDate()}` : fmtTime(t).replace(':00', '');
        lab(X(t), h - 9, lb, i === 0 ? 'start' : i === n ? 'end' : 'middle');
      }
    }
    let paths = '';
    if (o.bars) {
      const bw = Math.max(1.5, ((w - padL - padR) / xs.length) * 0.72);
      xs.forEach((t) => {
        let acc = 0;
        left.forEach((s) => {
          const p = s.p.find((q) => q[0] === t); if (!p) return;
          const v = o.stack ? acc + p[1] : p[1];
          paths += `<rect x="${X(t) - bw / 2}" y="${Y(v)}" width="${bw}" height="${Math.max(0, Y(o.stack ? acc : ymin) - Y(v))}" fill="${s.color}" opacity="${s.op || 0.85}" rx="1"/>`;
          if (o.stack) acc = v;
        });
      });
    } else {
      left.forEach((s, i) => {
        const d = s.p.map(([t, v], j) => `${j ? 'L' : 'M'}${X(t).toFixed(1)},${Y(v).toFixed(1)}`).join('');
        if (s.area !== false) paths += `<path d="${d}L${X(s.p[s.p.length - 1][0]).toFixed(1)},${Y(ymin)}L${X(s.p[0][0]).toFixed(1)},${Y(ymin)}Z" fill="url(#${id}g${i})"/>`;
        paths += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.sw || 1.6}" ${s.dash ? 'stroke-dasharray="4 3"' : ''} vector-effect="non-scaling-stroke"/>`;
      });
    }
    right.forEach((s) => {
      const d = s.p.map(([t, v], j) => `${j ? 'L' : 'M'}${X(t).toFixed(1)},${Y(v, rmax).toFixed(1)}`).join('');
      paths += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.sw || 1.8}" vector-effect="non-scaling-stroke"/>`;
    });
    const defs = left.map((s, i) => `<linearGradient id="${id}g${i}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="${s.color}" stop-opacity="${s.fill || 0.28}"/><stop offset="1" stop-color="${s.color}" stop-opacity="0.02"/></linearGradient>`).join('');
    U.charts[id] = { series: all, xs, X, w, padL, padR, fmt: o.fmt || fmtShort, rightFmt: o.rightFmt, tfmt: (x1 - x0) > 2 * 86400000, xfmt: o.xfmt };
    return `<div class="u-chart" data-chart="${id}" style="height:${h}px"><svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" width="100%" height="${h}"><defs>${defs}</defs>${g}${paths}<line class="u-cross" x1="0" x2="0" y1="${padT}" y2="${h - padB}" style="display:none"/></svg>${labs}<div class="u-tip" style="display:none"></div></div>`;
  }
  // Axis top for counts (clients, events): 4 equal integer steps, so every tick label is a whole number.
  function intMax(v) {
    const step = [1, 2, 3, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000].find((x) => x * 4 >= v) || Math.ceil(v / 4);
    return step * 4;
  }
  function niceMax(v) {
    const e = Math.pow(10, Math.floor(Math.log10(v))), f = v / e;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e;
  }
  const fmtShort = (v) => {
    const a = Math.abs(v);
    return a >= 1e12 ? (v / 1e12).toFixed(1).replace('.0', '') + 'T' : a >= 1e9 ? (v / 1e9).toFixed(1).replace('.0', '') + 'G' : a >= 1e6 ? (v / 1e6).toFixed(1).replace('.0', '') + 'M' : a >= 1e3 ? (v / 1e3).toFixed(1).replace('.0', '') + 'K' : (Math.round(v * 10) / 10).toString();
  };
  function chartHover(e) {
    const el = e.target.closest('.u-chart'); if (!el) return;
    const c = U.charts[el.dataset.chart]; if (!c) return;
    const r = el.getBoundingClientRect(), fx = ((e.clientX - r.left) / r.width) * c.w;
    let best = null, bd = Infinity;
    c.xs.forEach((t) => { const d = Math.abs(c.X(t) - fx); if (d < bd) { bd = d; best = t; } });
    if (best == null) return;
    const cross = el.querySelector('.u-cross'), tip = el.querySelector('.u-tip');
    cross.setAttribute('x1', c.X(best)); cross.setAttribute('x2', c.X(best)); cross.style.display = '';
    const rows = c.series.map((s) => { const p = s.p.find((q) => q[0] === best); return p ? `<div><i style="background:${s.color}"></i>${esc(s.name)}<b>${esc((s.right && c.rightFmt ? c.rightFmt : s.fmt || c.fmt)(p[1]))}</b></div>` : ''; }).join('');
    tip.innerHTML = `<h6>${esc(c.xfmt ? c.xfmt(best) : c.tfmt ? fmtTime(best, true) : fmtTime(best))}</h6>${rows}`;
    tip.style.display = '';
    const px = ((c.X(best)) / c.w) * r.width;
    tip.style.left = (px > r.width - 200 ? px - tip.offsetWidth - 12 : px + 12) + 'px';
  }
  function chartLeave(e) {
    const el = e.target.closest('.u-chart'); if (!el) return;
    const cross = el.querySelector('.u-cross'), tip = el.querySelector('.u-tip');
    if (cross) cross.style.display = 'none'; if (tip) tip.style.display = 'none';
  }
  // donut: parts [{v, color, name}]
  function donut(parts, size = 150, stroke = 14, center = '') {
    const tot = sum(parts.map((p) => p.v)) || 1, r = (size - stroke) / 2, c = 2 * Math.PI * r;
    let off = 0, segs = '';
    parts.filter((p) => p.v > 0).forEach((p) => {
      const len = (p.v / tot) * c, gap = parts.length > 1 ? Math.min(2, len * 0.3) : 0;
      segs += `<circle r="${r}" cx="${size / 2}" cy="${size / 2}" fill="none" stroke="${p.color}" stroke-width="${stroke}" stroke-dasharray="${Math.max(0, len - gap)} ${c}" stroke-dashoffset="${-off}" transform="rotate(-90 ${size / 2} ${size / 2})"><title>${esc(p.name)}</title></circle>`;
      off += len;
    });
    return `<div class="u-donut" style="width:${size}px;height:${size}px"><svg width="${size}" height="${size}"><circle r="${r}" cx="${size / 2}" cy="${size / 2}" fill="none" style="stroke:var(--track)" stroke-width="${stroke}"/>${segs}</svg><div class="u-dc">${center}</div></div>`;
  }
  // status strip: values 0..1 per slot (1 = good), null = no data
  function strip(vals, h = 6) {
    return `<div class="u-strip" style="height:${h}px">${vals.map((v) => `<i style="background:${v == null ? 'var(--track)' : v >= 0.999 ? C.green : v >= 0.9 ? C.yellow : C.red}"></i>`).join('')}</div>`;
  }
  const bar = (v, color = C.blue, w = 100) => `<span class="u-bar" style="width:${w}px"><i style="width:${clamp((v || 0) * 100, 0, 100)}%;background:${color}"></i></span>`;
  const pill = (txt, color) => `<span class="u-pill" style="--c:${color}">${esc(txt)}</span>`;
  const dot = (color) => `<i class="u-dot" style="background:${color}"></i>`;
  Object.assign(U, { chart, donut, strip, bar, pill, dot, fmtShort, niceMax });

  // ------------------------------------------------------------------ device icon tile (UniFi client avatar)
  U.avatar = (kind, size = 36, color) => `<span class="u-av" style="width:${size}px;height:${size}px;${color ? `color:${color}` : ''}">${ic(kind || 'unknown', Math.round(size * 0.58))}</span>`;
  U.routerImg = (h = 40) => (CFG.img ? `<img class="u-rimg" src="${CFG.img}" style="height:${h}px" alt="RT-BE92U">` : ic('router', h));

  // ------------------------------------------------------------------ shell
  const NAV = [
    ['dashboard', 'Dashboard'], ['topology', 'Topology'], ['devices', 'RT-BE92U Devices'], ['ports', 'Ports'], ['radios', 'Radios'],
    ['clients', 'Client Devices'], ['insights', 'Insights'], ['alarms', 'Alarm Manager'],
  ];
  const NAV2 = [['storage', 'Storage'], ['integrations', 'Integrations'], ['syslog', 'System Log'], ['settings', 'Settings']];
  U.NAV = NAV.concat(NAV2);
  U.pages = U.pages || {};
  const root = document.createElement('div');
  root.id = 'uni-root';
  root.innerHTML = `<style>${CSS_TEXT()}</style>
  <header class="u-top">
    <div class="u-console" title="Console">${ic('router', 16)}<span>${esc(CFG.console || 'RT-BE92U')}</span>${ic('down', 14)}</div>
    <a class="u-app on" data-nav="dashboard" title="Network">${appLogo()}<span>Network</span></a>
    <div class="u-search">${ic('search', 16)}<input id="u-q" placeholder="Search clients, devices or IP" autocomplete="off" spellcheck="false"><div class="u-sres" id="u-sres"></div></div>
    <div class="u-topr"><span class="u-upd" id="u-upd"></span><a class="u-ibtn" id="u-theme" data-act="theme" title="Theme"></a><a class="u-tbtn" href="/dashboards" data-exit="1" title="Back to Grafana">${ic('grafana', 16)}<span>Grafana</span></a></div>
  </header>
  <nav class="u-side">
    <div class="u-nav">${NAV.map(([k, l]) => `<a class="u-nl" data-nav="${k}" data-tip="${esc(l)}">${ic(k, 21)}</a>`).join('')}</div>
    <div class="u-nav u-nav2">${NAV2.map(([k, l]) => `<a class="u-nl" data-nav="${k}" data-tip="${esc(l)}">${ic(k, 21)}</a>`).join('')}</div>
  </nav>
  <main class="u-main" id="u-main"></main>
  <aside class="u-panel" id="u-panel"></aside>
  <div class="u-tipbox" id="u-tipbox"></div>`;
  document.body.appendChild(root);
  // ---------- theme: Light / Dark / System (System follows the Grafana theme of the signed-in user); kept per browser
  const grafanaDark = () => {
    try { const t = U.ctx && U.ctx.grafana && U.ctx.grafana.theme; if (t && typeof t.isDark === 'boolean') return t.isDark; } catch (e) { /* no context */ }
    const b = window.grafanaBootData; if (b && b.user && typeof b.user.lightTheme === 'boolean') return !b.user.lightTheme;
    return true;
  };
  U.themePref = () => { try { return window.localStorage.getItem('uni-theme') || 'system'; } catch (e) { return 'system'; } };
  U.applyTheme = () => {
    const p = U.themePref(), light = p === 'light' || (p === 'system' && !grafanaDark());
    const was = root.classList.contains('u-light');
    root.classList.toggle('u-light', light);
    // status colours used inline by the pages: darker variants keep contrast on white
    Object.assign(U.C, light ? { green: '#1a9a45', yellow: '#c98200', red: '#d92d38', b24: '#e09a10', grey: '#8a9099' } : { green: '#38cc65', yellow: '#f5b43d', red: '#f0525a', b24: '#f5b43d', grey: '#7e8188' });
    if (was !== light && U.page && U.render) U.render(true);
    const b = root.querySelector('#u-theme');
    if (b) { b.innerHTML = ic(light ? 'moon' : 'sun', 16); b.title = `Theme: ${p === 'system' ? 'System (' + (light ? 'Light' : 'Dark') + ')' : p === 'light' ? 'Light' : 'Dark'} · click for ${light ? 'Dark' : 'Light'}`; }
  };
  U.setTheme = (v) => { try { window.localStorage.setItem('uni-theme', v); } catch (e) { /* private mode */ } U.applyTheme(); };
  U.actions.theme = (arg) => { U.setTheme(['light', 'dark', 'system'].includes(arg) ? arg : root.classList.contains('u-light') ? 'dark' : 'light'); if (arg) U.render(true); };
  U.applyTheme();
  document.documentElement.classList.add('uni-on');
  const $ = (s) => root.querySelector(s);
  U.root = root; U.$ = $;

  function appLogo() {
    return '<svg width="18" height="18" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10.5" fill="#4797ff"/><circle cx="12" cy="12" r="5.2" fill="none" stroke="#fff" stroke-width="2.2"/></svg>';
  }

  // navigation: show the page at once, then move Grafana to that page's dashboard (bookmarkable URL)
  U.go = (page, o = {}) => {
    if (!U.pages[page]) page = 'dashboard';
    const changed = U.page !== page;
    U.page = page;
    root.querySelectorAll('[data-nav]').forEach((a) => a.classList.toggle('cur', a.dataset.nav === page && !a.classList.contains('u-app')));
    if (changed) { U.panel = null; renderPanel(); $('#u-main').scrollTop = 0; }
    if (!o.fromDashboard) {
      const url = `/d/console-${page}`;
      const loc = U.ctx && U.ctx.grafana && U.ctx.grafana.locationService;
      if (location.pathname.indexOf(url) !== 0) { if (loc) loc.push(url); else history.pushState(null, '', url); }
    }
    root.style.display = '';
    if (changed || !U.rendered) render();
  };
  U.render = render;
  async function render(soft) {
    const gen = ++U.gen, page = U.page, main = $('#u-main');
    if (!soft) main.innerHTML = `<div class="u-loading"><span></span>Loading ${esc((U.NAV.find((n) => n[0] === page) || [])[1] || '')}…</div>`;
    try {
      const html = await U.pages[page](soft);
      if (gen !== U.gen || page !== U.page) return;
      const keep = keepFocus(main);
      U.charts = {};
      main.innerHTML = html;
      keep();
      if (U.after && U.after[page]) U.after[page](main);
      U.rendered = true;
      $('#u-upd').textContent = 'Updated ' + fmtTime(Date.now());
    } catch (e) {
      console.error('[console]', e);
      if (gen === U.gen) main.innerHTML = `<div class="u-errorbox"><h3>Data unavailable</h3><p>${esc(e.message)}</p><p class="u-mut">The app reads Prometheus through Grafana's data source proxy (${esc(BASE)}).</p></div>`;
    }
    if (U.panel) renderPanel(true);
  }
  function keepFocus(main) {
    const a = document.activeElement;
    if (!a || !main.contains(a) || !a.id) return () => {};
    const id = a.id, s = a.selectionStart, en = a.selectionEnd;
    return () => { const b = main.querySelector('#' + id); if (b) { b.focus(); try { b.setSelectionRange(s, en); } catch (e) { /* not text */ } } };
  }
  U.openPanel = (type, id) => { U.panel = { type, id, tab: 'overview' }; renderPanel(); };
  async function renderPanel(soft) {
    const el = $('#u-panel');
    if (!U.panel) { el.classList.remove('open'); el.innerHTML = ''; return; }
    const p = U.panel, fn = U.panels && U.panels[p.type];
    if (!fn) return;
    if (!soft) el.innerHTML = '<div class="u-loading"><span></span></div>';
    el.classList.add('open');
    try {
      const html = await fn(p);
      if (U.panel !== p) return;
      el.innerHTML = `<button class="u-pclose" data-act="closepanel" title="Close">${ic('close', 18)}</button>${html}`;
    } catch (e) { el.innerHTML = `<button class="u-pclose" data-act="closepanel">${ic('close', 18)}</button><div class="u-errorbox"><p>${esc(e.message)}</p></div>`; }
  }
  U.renderPanel = renderPanel;

  // state helpers: per-page persistent UI state (tabs, sort, filters)
  U.S = (page) => (U.st[page] = U.st[page] || {});
  try { Object.assign(U.st, JSON.parse(localStorage.getItem('console-ui') || '{}')); } catch (e) { /* none */ }
  U.save = () => { try { localStorage.setItem('console-ui', JSON.stringify(U.st)); } catch (e) { /* quota */ } };

  // ------------------------------------------------------------------ events (one delegated handler)
  root.addEventListener('click', (e) => {
    const nav = e.target.closest('[data-nav]');
    if (nav) { e.preventDefault(); U.go(nav.dataset.nav); return; }
    const ex = e.target.closest('[data-exit]');
    if (ex) { e.preventDefault(); const loc = U.ctx && U.ctx.grafana && U.ctx.grafana.locationService; root.style.display = 'none'; if (loc) loc.push('/dashboards'); else location.href = '/dashboards'; return; }
    const a = e.target.closest('[data-act]');
    if (!a) { if (!e.target.closest('.u-search')) $('#u-sres').classList.remove('open'); return; }
    const [act, ...args] = a.dataset.act.split(':'), arg = args.join(':');
    e.preventDefault();
    if (act === 'closepanel') { U.panel = null; renderPanel(); return; }
    if (act === 'open') { const [type, ...id] = args; U.openPanel(type, id.join(':')); $('#u-sres').classList.remove('open'); return; }
    if (act === 'ptab') { if (U.panel) { U.panel.tab = arg; renderPanel(); } return; }
    if (act === 'set') {   // set:<page>:<key>:<value>
      const [pg, key, ...v] = args, S = U.S(pg), val = v.join(':');
      S[key] = val === '__toggle' ? !S[key] : val; U.save(); render(true); return;
    }
    if (act === 'sort') { const S = U.S(U.page); S.sortDir = S.sort === arg ? -(S.sortDir || -1) : -1; S.sort = arg; U.save(); render(true); return; }
    if (act === 'col') { const S = U.S(U.page); S.hide = S.hide || {}; S.hide[arg] = !S.hide[arg]; U.save(); render(true); return; }
    if (U.actions && U.actions[act]) U.actions[act](arg, a, e);
  });
  root.addEventListener('mousemove', (e) => {
    if (e.target.closest('.u-chart')) chartHover(e);
    const t = e.target.closest('[data-tip]'), box = $('#u-tipbox');
    if (t) { box.textContent = t.dataset.tip; const r = t.getBoundingClientRect(); box.style.display = 'block'; box.style.left = (r.right + 10) + 'px'; box.style.top = (r.top + r.height / 2 - 13) + 'px'; } else box.style.display = 'none';
  });
  root.addEventListener('mouseout', (e) => { if (e.target.closest('.u-chart') && !e.relatedTarget?.closest?.('.u-chart')) chartLeave(e); });
  root.addEventListener('input', (e) => {
    if (e.target.id === 'u-q') { globalSearch(e.target.value); return; }
    const f = e.target.dataset.filter;
    if (f) { U.S(U.page)[f] = e.target.value; clearTimeout(U._ft); U._ft = setTimeout(() => render(true), 200); }
  });
  root.addEventListener('change', (e) => {
    const f = e.target.dataset.select;
    if (f) { const [pg, key] = f.split(':'); U.S(pg)[key] = e.target.value; U.save(); render(true); }
  });
  document.addEventListener('keydown', U._kd = (e) => { if (e.key === 'Escape' && U.panel) { U.panel = null; renderPanel(); } });

  async function globalSearch(qv) {
    const box = $('#u-sres'); qv = qv.trim().toLowerCase();
    if (!qv) { box.classList.remove('open'); return; }
    const m = await U.core();
    const hits = m.clients.concat(m.offline).filter((c) => [c.name, c.ip, c.mac, c.hostname].some((x) => x && String(x).toLowerCase().includes(qv))).slice(0, 8);
    const dev = 'rt-be92u router gateway asus'.includes(qv) || (m.info.lan_ip || '').includes(qv);
    box.innerHTML = (dev ? `<a data-act="open:device:router">${U.avatar('router', 28)}<span><b>RT-BE92U</b><small>Gateway · ${esc(m.info.lan_ip || '')}</small></span></a>` : '') +
      hits.map((c) => `<a data-act="open:client:${esc(c.mac)}">${U.avatar(c.kind, 28)}<span><b>${esc(c.name)}</b><small>${esc(c.online ? (c.ip || c.mac) : 'Offline · ' + ago(c.last))}</small></span></a>`).join('') ||
      '<div class="u-mut" style="padding:10px 12px">No results</div>';
    box.classList.add('open');
  }

  // ------------------------------------------------------------------ lifecycle: refresh, leave Grafana page
  U.timers.push(setInterval(() => {
    if (document.hidden || root.style.display === 'none') return;
    if (U.skipRefresh && U.skipRefresh()) return;
    U.cache.delete('core');
    render(true);
  }, 30000));
  // live WAN activity: Prometheus job node_live scrapes the eth0 byte counters every 5 s (live_network_*)
  U.timers.push(setInterval(async () => {
    const els = root.querySelectorAll('[data-live="wan"]');
    if (!els.length || document.hidden || root.style.display === 'none' || U.liveBusy) return;
    U.liveBusy = true;
    try {
      const [rx, tx] = await Promise.all(['receive', 'transmit'].map((d) => prom('query', { query: `irate(live_network_${d}_bytes_total[30s]) * 8` })));
      if (rx.length && tx.length) {
        const d = +rx[0].value[1], u = +tx[0].value[1];
        els.forEach((el) => { el.querySelector('.d').textContent = '↓ ' + fmtBps(d); el.querySelector('.u').textContent = '↑ ' + fmtBps(u); });
      }
    } catch (e) { /* the minute snapshot stays on screen */ } finally { U.liveBusy = false; }
  }, 5000));
  U.timers.push(setInterval(() => {
    const onApp = /\/d\/console-/.test(location.pathname);
    root.style.display = onApp ? '' : 'none';
    document.documentElement.classList.toggle('uni-on', onApp);
  }, 500));
  U.destroy = () => {
    U.timers.forEach(clearInterval);
    document.removeEventListener('keydown', U._kd);
    root.remove(); document.documentElement.classList.remove('uni-on');
  };
}

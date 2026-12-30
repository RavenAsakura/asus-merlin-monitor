// Settings page: settings tree, filled with the router's real configuration where the collector
// reports it. Everything is read-only (the router is configured from the ASUS web interface).
function uSettings() {
  const { esc, fmtBytes, fmtDur, ago, fmtDate, pct, sum, QS, one, pill, dot, bar, ic, C, bandColor } = U;
  const MENU = [
    ['wifi', 'WiFi', 'wifi'], ['networks', 'Networks', 'topology'], ['internet', 'Internet', 'globe'], null,
    ['vpn', 'VPN', 'lock'], ['security', 'CyberSecure', 'shield'], ['policy', 'Policy Table', 'cols'], ['zones', 'Zones', 'integrations'], ['routing', 'Routing', 'insights'], null,
    ['profiles', 'Profiles', 'clients'], ['system', 'System', 'settings'], 'device', ['control', 'Control Plane', 'router'], ['admins', 'Admins & Users', 'clients'],
  ];
  const on = (v) => `<span class="u-tog ${v ? 'on' : ''}"><i></i></span>`;
  const radio = (opts, cur) => opts.map((o) => `<span class="u-radio ${o === cur ? 'on' : ''}"><i></i>${esc(o)}</span>`).join('');
  const na = (t = 'Not reported by the router') => `<span class="u-na">${esc(t)}</span>`;
  const form = (rows) => `<div class="u-form">${rows.map(([k, v, info]) => `<div>${esc(k)}${info ? `<span title="${esc(info)}" class="u-mut3">${ic('info', 14)}</span>` : ''}</div><div class="u-ro">${v}</div>`).join('')}</div>`;
  const sec = (t, extra = '') => `<div class="u-sec-h"><h2>${esc(t)}</h2>${extra}</div>`;
  const hiddenSsid = (s) => /^[0-9a-f]{16,}$/i.test(s || '');

  // Router and Pi-hole settings exported by the collector (sources router_config and pihole_config)
  U.rcfg = async () => {
    const T = 120000;
    const [bs, bsec, rs, gs, gi, pfr, pfi, ps, pi, pr, grp, gcl, gls, gdm, cg, thr, nets] = await Promise.all([
      QS('asus_router_wifi_bss_setting', undefined, T), QS('asus_router_wifi_bss_security_info', undefined, T), QS('asus_router_wifi_radio_setting', undefined, T),
      QS('asus_router_setting', undefined, T), QS('asus_router_setting_info', undefined, T), QS('asus_router_port_forward_rules', undefined, T), QS('asus_router_port_forward_info', undefined, T),
      QS('asus_router_pihole_setting', undefined, T), QS('asus_router_pihole_setting_info', undefined, T), QS('asus_router_pihole_local_dns_records', undefined, T),
      QS('asus_router_pihole_group_info', undefined, T), QS('asus_router_pihole_group_clients', undefined, T), QS('asus_router_pihole_group_lists', undefined, T),
      QS('asus_router_pihole_group_domains', undefined, T), QS('asus_router_pihole_client_group', undefined, T), QS('asus_router_pihole_list_threat', undefined, T), QS('asus_router_network_info', undefined, T)]);
    const kv = (rows, k, v = (r) => r.v) => { const o = {}; rows.forEach((r) => { o[r.m[k]] = v(r); }); return o; };
    const bss = {}; bs.forEach((r) => { (bss[r.m.ifname] = bss[r.m.ifname] || {})[r.m.setting] = r.v; });
    const radio = {}; rs.forEach((r) => { (radio[r.m.radio] = radio[r.m.radio] || {})[r.m.setting] = r.v; });
    const gn = (rows) => kv(rows, 'group');
    return {
      ok: gs.length > 0, bss, sec: kv(bsec, 'ifname', (r) => r.m), radio, set: kv(gs, 'setting'), info: kv(gi, 'setting', (r) => r.m.value),
      pfRules: one(pfr), pf: pfi.map((r) => r.m), ph: kv(ps, 'setting'), phi: kv(pi, 'setting', (r) => r.m.value), recs: kv(pr, 'type'),
      groups: grp.map((r) => ({ name: r.m.group, enabled: r.m.enabled === 'yes', desc: r.m.description || '', clients: gn(gcl)[r.m.group] || 0, lists: gn(gls)[r.m.group] || 0, domains: gn(gdm)[r.m.group] || 0 })),
      members: cg.map((r) => r.m), threat: kv(thr, 'list'), nets: nets.map((r) => r.m),
    };
  };
  const AUTH = { psk2sae: 'WPA2/WPA3', sae: 'WPA3', psk2: 'WPA2', psk: 'WPA', pskpsk2: 'WPA/WPA2', open: 'Open', owe: 'OWE (Enhanced Open)', wpa2: 'WPA2 Enterprise', wpawpa2: 'WPA/WPA2 Enterprise', wpa3: 'WPA3 Enterprise' };
  const PMF = ['Disabled', 'Optional', 'Required'];
  const onoff = (v, yes = 'On', no = 'Off') => (v == null ? na() : `${on(v > 0)} <span class="u-mut">${v > 0 ? yes : no}</span>`);
  const QOS = { 0: 'Traditional QoS', 1: 'Adaptive QoS', 2: 'Bandwidth Limiter', 9: 'Cake' };
  const TZ = U.tzLabel = (z) => { const x = /^UTC([+-]?\d+)(?:_(\d+))?/.exec(z || ''); return x ? `GMT${+x[1] > 0 ? '-' : '+'}${String(Math.abs(+x[1])).padStart(2, '0')}:00 (${esc(z)})` : esc(z || '—'); };

  U.pages.settings = async () => {
    const st = U.S('settings'), cur = st.sec || 'wifi', q = (st.sq || '').toLowerCase();
    const m = await U.core();
    const menu = MENU.map((x) => {
      if (x === null) return '<hr>';
      if (x === 'device') return `<h5>${esc(m.info.model || 'RT-BE92U')}</h5>`;
      const [k, l, i] = x;
      if (q && !l.toLowerCase().includes(q)) return '';
      return `<a class="${cur === k ? 'on' : ''}" data-act="set:settings:sec:${k}">${ic(i, 18)}${esc(l)}</a>`;
    }).join('');
    const body = await (SEC[cur] || SEC.wifi)(m, st);
    return `<div class="u-set"><aside class="u-sm"><div class="u-search" style="margin:0 0 8px;width:auto">${ic('search', 15)}<input id="u-sq" data-filter="sq" placeholder="Search Settings" value="${esc(st.sq || '')}"></div>${menu}
      <div class="u-ver">${esc((m.info.firmware || '').replace(/_/g, ' '))}</div><a class="u-ver u-lnk" href="https://www.snbforums.com/forums/asuswrt-merlin.42/" target="_blank" rel="noopener">Community Support</a></aside>
      <section class="u-sc"><div class="u-note" style="margin-bottom:16px">${ic('lock', 16)}<span>Read-only view of the router configuration. Changes are made in the ASUS web interface (${esc(m.info.lan_ip || '')}).</span></div>${body}</section></div>`;
  };

  const SEC = {};
  SEC.wifi = async (m) => {
    const cf = await U.rcfg();
    const groups = {};
    m.radios.forEach((r) => r.ssids.filter((s) => !hiddenSsid(s.ssid)).forEach((s) => {
      const name = hiddenSsid(s.ssid) ? 'Backhaul (hidden)' : s.ssid || s.ifname;
      const g = (groups[name] = groups[name] || { name, bands: [], ifs: [], clients: 0, bridge: s.bridge, up: 0, auth: new Set() });
      g.bands.push(r.band); g.ifs.push(s.ifname); g.clients += s.clients || 0; g.up = g.up || s.up;
      m.clients.filter((c) => c.iface === s.ifname && c.auth).forEach((c) => g.auth.add(c.auth));
    }));
    const list = Object.values(groups).sort((a, b) => (hiddenSsid(a.name) - hiddenSsid(b.name)) || b.clients - a.clients);
    return sec('WiFi', `<span class="u-mut">${list.length} WiFi networks</span>`) +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Name</th><th>Network</th><th>WiFi Band</th><th>Security</th><th>Interfaces</th><th class="r">Clients</th><th>Status</th></tr></thead><tbody>
      ${list.map((g) => `<tr><td><b>${esc(g.name)}</b></td><td>${esc(g.bridge !== 'br0' ? U.guest.name : 'Default')}</td><td>${g.bands.map((b) => `<span style="margin-right:8px">${dot(bandColor(b))} ${esc(U.BAND_CH[b] || b)}</span>`).join('')}</td><td>${esc([...new Set(g.ifs.map((i) => AUTH[(cf.sec[i] || {}).auth_mode] || (cf.sec[i] || {}).auth_mode).filter(Boolean))].join(' · ') || [...g.auth].join(', ') || '—')}</td><td class="u-mut">${esc(g.ifs.join(', '))}</td><td class="r">${g.clients}</td><td>${pill(g.up ? 'Broadcasting' : 'Off', g.up ? C.green : C.grey)}</td></tr>`).join('')}</tbody></table></div>` +
      (() => {
        const cols = list.flatMap((g) => g.ifs.map((i, k) => ({ i, name: g.name, band: g.bands[k] }))).filter((c) => cf.bss[c.i]);
        if (!cols.length) return '';
        const v = (c, k) => (cf.bss[c.i] || {})[k], yn = (x, a = 'On', b = 'Off') => (x == null ? '—' : x > 0 ? a : b);
        const ROWS = [
          ['Security Protocol', (c) => esc(AUTH[(cf.sec[c.i] || {}).auth_mode] || (cf.sec[c.i] || {}).auth_mode || '—')],
          ['Encryption', (c) => esc(((cf.sec[c.i] || {}).crypto || '—').toUpperCase())],
          ['Protected Management Frames (PMF)', (c) => (v(c, 'pmf') == null ? '—' : PMF[v(c, 'pmf')] || String(v(c, 'pmf')))],
          ['Hide WiFi Name', (c) => yn(v(c, 'hidden_ssid'))],
          ['Client Device Isolation', (c) => yn(v(c, 'client_isolation'))],
          ['Multicast Enhancement', (c) => yn(v(c, 'multicast_enhancement'))],
          ['BSS Transition / 802.11k', (c) => yn(v(c, 'neighbor_report_80211k'))],
          ['Group Rekey Interval', (c) => (v(c, 'group_rekey_seconds') ? fmtDur(v(c, 'group_rekey_seconds'), true) : '—')],
          ['WiFi Speed Limit', (c) => (v(c, 'speed_limit') > 0 ? `↓ ${v(c, 'speed_limit_down_kbps')} / ↑ ${v(c, 'speed_limit_up_kbps')} Kbps` : yn(v(c, 'speed_limit')))],
          ['MAC Address Filter', (c) => yn(v(c, 'mac_filter'))],
          ['Max Clients', (c) => String(v(c, 'max_clients') ?? '—')],
          ['WPS', (c) => yn(v(c, 'wps'))],
        ];
        return sec('WiFi Network Settings', '<span class="u-mut">per SSID and band, as configured in the router</span>') +
          `<div class="u-tw"><table class="u-t"><thead><tr><th>Setting</th>${cols.map((c) => `<th>${dot(bandColor(c.band))} ${esc(c.name)} <span class="u-mut3" style="font-weight:400">${esc(U.BAND_CH[c.band] || '')}</span></th>`).join('')}</tr></thead><tbody>
          ${ROWS.map(([lab, fn]) => `<tr><td class="u-mut">${esc(lab)}</td>${cols.map((c) => `<td>${fn(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
      })() +
      sec('Global WiFi Settings') + `<div class="u-grid3">${m.radios.map((r) => `<div class="u-card"><h3>${dot(bandColor(r.band))} ${esc(r.label)}</h3><div class="u-kv"><span>Radio</span><span>${r.enabled ? 'Enabled' : 'Disabled'}</span><span>Channel</span><span>${esc(r.channel || '—')}</span><span>Channel Width</span><span>${r.width || '—'} MHz</span><span>Transmit Power</span><span>${r.txpower == null ? '—' : r.txpower + ' dBm'}</span><span>Chanspec</span><span>${esc(r.chanspec || '—')}</span>${(() => { const x = cf.radio[r.radio] || {}; const f = (k, fn) => (x[k] == null ? '—' : fn(x[k]));
        return `<span>Roaming Assistant</span><span>${f('roaming_assistant_dbm', (d) => (d ? `On · disconnect below ${d} dBm` : 'Off'))}</span><span>DTIM Period</span><span>${f('dtim_period', String)}</span><span>Beacon Interval</span><span>${f('beacon_interval_ms', (d) => d + ' ms')}</span>
        <span>UAPSD</span><span>${f('uapsd', (d) => (d ? 'On' : 'Off'))}</span><span>Wi-Fi 7 (802.11be)</span><span>${f('wifi7', (d) => (d ? 'On' : 'Off'))}</span><span>MU-MIMO</span><span>${f('mu_mimo', (d) => (d ? 'On' : 'Off'))}</span><span>OFDMA</span><span>${f('ofdma', (d) => (d ? 'On' : 'Off'))}</span>
        <span>Beamforming</span><span>${f('beamforming', (d) => (d ? 'On' : 'Off'))}</span><span>IGMP Snooping</span><span>${f('igmp_snooping', (d) => (d ? 'On' : 'Off'))}</span><span>WiFi Blackout Scheduler</span><span>${f('wifi_schedule', (d) => (d ? 'On' : 'Off'))}</span>`; })()}</div></div>`).join('')}</div>` +
      form([
        ['Multi-Link Operation (MLO)', (m.clients.some((c) => c.mlo) ? 'In use by some clients' : 'No client currently uses MLO') + ` · ${m.clients.filter((c) => c.mloCap).length} MLO-capable`, 'WiFi 7 MLO state per client from the driver'],
        ['WiFi 7 clients', String(m.wifi.filter((c) => /7/.test(c.gen)).length)],
        ['Band Steering (Smart Connect)', onoff(cf.set.band_steering)], ['Multi-Link Operation (MLO) setting', onoff(cf.set.mlo)],
        ['Channel AI', na('Not available on ASUSWRT')], ['Country / Region', esc(cf.info.wifi_country || '—')],
      ]);
  };
  SEC.networks = async (m) => {
    const cf = await U.rcfg();
    const [pool, used, res, leases, ifs] = await Promise.all([QS('asus_router_dhcp_pool_addresses'), QS('asus_router_dhcp_pool_used'), QS('asus_router_dhcp_reservations'), QS('asus_router_dhcp_leases'), QS('asus_router_interface_info')]);
    const ipsOf = (br) => m.clients.filter((c) => c.network === br && c.ip).map((c) => c.ip);
    const subnet = (ips) => (ips.length ? ips[0].split('.').slice(0, 3).join('.') + '.0/24 (observed)' : '—');
    const nets = [
      { name: 'Default', br: 'br0', gw: m.info.lan_ip, clients: m.clients.filter((c) => c.network === 'br0').length, sub: subnet(ipsOf('br0')), dhcp: true },
      ...(cf.nets.length ? cf.nets : [{ name: U.guest.name, bridge: U.guest.br }]).map((n) => ({ name: n.ssid || n.name, br: n.bridge, gw: n.gateway || '—', vlan: n.vlan, clients: m.clients.filter((c) => c.network === n.bridge).length,
        sub: n.gateway && n.netmask ? `${n.gateway.split('.').slice(0, 3).join('.')}.0/${n.netmask.split('.').map((o) => (+o).toString(2).split('1').length - 1).reduce((a, b) => a + b, 0)}` : subnet(ipsOf(n.bridge)), dhcp: n.dhcp !== 'no' })),
    ];
    const vlans = ifs.filter((r) => r.m.role === 'vlan');
    return sec('Networks', `<span class="u-mut">${nets.length} networks</span>`) +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Name</th><th>Interface</th><th>VLAN ID</th><th>Router</th><th>Gateway IP</th><th>Subnet</th><th class="r">Clients</th><th>DHCP</th></tr></thead><tbody>
      ${nets.map((n) => `<tr><td><b>${esc(n.name)}</b></td><td>${esc(n.br)}</td><td>${esc(n.vlan || (n.br === 'br0' ? '1 (untagged)' : '—'))}</td><td>${esc(m.info.model || 'RT-BE92U')}</td><td>${esc(n.gw || '—')}</td><td>${esc(n.sub)}</td><td class="r">${n.clients}</td><td>${n.dhcp ? 'DHCP Server' : 'None'}</td></tr>`).join('')}</tbody></table></div>` +
      sec('Default Network') + form([
        ['Gateway IP', esc(m.info.lan_ip || '—')], ['DHCP Mode', radio(['DHCP Server', 'DHCP Relay', 'None'], 'DHCP Server')],
        ['DHCP Range', `${one(pool) == null ? '—' : one(pool) + ' addresses'}`], ['Leases in the dynamic range', `${one(used) ?? '—'} of ${one(pool) ?? '—'} ${one(pool) ? bar((one(used) || 0) / one(pool), C.blue, 120) : ''}`],
        ['Active Leases', one(leases) == null ? '—' : `${one(leases)}${one(used) != null && one(leases) > one(used) ? ` <span class="u-mut3">(${one(leases) - one(used)} outside the dynamic range)</span>` : ''}`], ['Fixed IP Reservations', String(one(res) ?? '—')],
        ['DNS Server', 'Pi-hole (DNS filtering) with router fallback', 'All LAN and guest DNS is redirected to Pi-hole; the failover script switches to the router DNS if Pi-hole stops answering'],
        ['Jumbo Frames', onoff(cf.set.jumbo_frames)], ['VLANs', esc(vlans.map((v) => v.m.device).join(', ') || 'None')], ['IPv6', cf.info.ipv6 ? esc(cf.info.ipv6 === 'disabled' ? 'Disabled' : cf.info.ipv6) : na()],
        ['Domain Name', esc(cf.phi['dns.domain.name'] || '—'), 'Local domain Pi-hole appends to hostnames'], ['Multicast DNS', m.clients.length ? 'avahi-daemon running' : '—'],
      ]) + cf.nets.map((n) => sec(n.ssid || n.name) + form([
        ['Network Name', esc(n.name) + (n.ssid ? ` <span class="u-mut">(WiFi ${esc(n.ssid)})</span>` : '')], ['Status', n.enabled === 'yes' ? pill('Enabled', C.green) : pill('Disabled', C.grey)],
        ['VLAN ID', esc(n.vlan || '—')], ['Interface', esc(n.bridge)], ['Gateway IP', esc(n.gateway)], ['Netmask', esc(n.netmask)],
        ['DHCP Mode', radio(['DHCP Server', 'DHCP Relay', 'None'], n.dhcp === 'yes' ? 'DHCP Server' : 'None')], ['DHCP Range', `${esc(n.dhcp_start)} – ${esc(n.dhcp_end)}`],
        ['DHCP Lease Time', n.lease_seconds ? fmtDur(+n.lease_seconds, true) : '—'], ['DNS Server', esc(n.dns || 'Router')],
      ])).join('');
  };
  SEC.internet = async (m) => {
    const cf = await U.rcfg();
    const [mtu, lease, port, upnp, upm] = await Promise.all([QS('asus_router_wan_mtu_bytes'), QS('asus_router_wan_dhcp_lease_seconds'), QS('asus_router_port_link_speed_mbps{role="wan"}'), QS('asus_router_upnp_enabled'), QS('asus_router_upnp_mappings')]);
    const priv = /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(m.wan.ip || '');
    return sec('Internet', `<span class="u-mut">1 WAN</span>`) +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Name</th><th>Status</th><th>Port</th><th>Connection</th><th>IP Address</th><th>Gateway</th><th>ISP</th></tr></thead><tbody>
      <tr><td><b>Internet 1</b></td><td>${pill(m.wanUp === 1 ? 'Connected' : 'Disconnected', m.wanUp === 1 ? C.green : C.red)}</td><td>W0 (${esc(m.wan.ifname || 'eth0')})</td><td>${esc((m.wan.proto || '').toUpperCase())}</td><td>${esc(m.wan.ip || '—')}</td><td>${esc(m.wan.gateway || '—')}</td><td>${esc(m.isp || '—')}</td></tr></tbody></table></div>` +
      sec('Internet 1') + form([
        ['Connection Type', radio(['DHCPv4', 'Static IP', 'PPPoE'], m.wan.proto === 'dhcp' ? 'DHCPv4' : m.wan.proto === 'static' ? 'Static IP' : 'PPPoE')],
        ['IP Address', esc(m.wan.ip || '—')], ['Gateway', esc(m.wan.gateway || '—')], ['DNS Servers', esc(m.wan.dns || '—')],
        ['Public IP', esc(m.wan.public_ip || '—')], ['NAT', priv ? 'Behind another NAT (ISP modem): double NAT' : 'Public address on WAN'],
        ['MTU', one(mtu) == null ? '—' : String(one(mtu))], ['DHCP Lease Time', one(lease) == null ? '—' : fmtDur(one(lease), true)],
        ['Link Speed', one(port) ? (one(port) >= 1000 ? one(port) / 1000 + ' Gbps' : one(port) + ' Mbps') : '—'],
        ['DNS Server Mode', cf.set.wan_dns_automatic == null ? na() : cf.set.wan_dns_automatic ? 'Automatic (from the ISP)' : 'Manual', 'Clients use Pi-hole; these are the router\'s own WAN DNS servers'],
        ['Failover / Load Balance', na('Single WAN')], ['SLA monitoring', `Ping to ${esc(m.ping.map((p) => p.target).join(', '))}`],
        ['IPv6', cf.info.ipv6 ? esc(cf.info.ipv6 === 'disabled' ? 'Disabled' : cf.info.ipv6) : na()],
      ]) + sec('Dynamic DNS') + form([
        ['Dynamic DNS', onoff(cf.set.ddns)], ['Service', esc(cf.info.ddns_provider || '—')], ['Hostname', esc(cf.info.ddns_hostname || '—')],
        ['Status', esc(cf.info.ddns_status || (cf.set.ddns ? '—' : 'Not in use'))],
        ['Requirement', priv ? '<span class="u-mut">The WAN address is private (double NAT): DDNS would publish the ISP modem\'s public IP, and inbound access needs a port forward on that modem too</span>' : 'Public WAN address'],
      ]) + sec('Smart Queues') + form([
        ['Smart Queues (QoS)', onoff(cf.set.qos)], ['Type', cf.set.qos_type == null ? '—' : esc(QOS[cf.set.qos_type] || 'Type ' + cf.set.qos_type)],
        ['Download / Upload Limit', cf.set.qos_download_kbps ? `↓ ${(cf.set.qos_download_kbps / 1000).toFixed(0)} / ↑ ${((cf.set.qos_upload_kbps || 0) / 1000).toFixed(0)} Mbps` : '—'],
        ['Recommendation', '<span class="u-mut">Smart Queues are usually recommended only for links under 300 Mbps; this link is 2.5 Gbps</span>'],
      ]) + sec('UPnP') + form([['UPnP', onoff(one(upnp))], ['Active Mappings', String(one(upm) ?? 0)]]);
  };
  SEC.vpn = async () => {
    const cf = await U.rcfg(), x = cf.set;
    const ovs = (v) => (v == null ? '—' : v === 2 ? pill('Connected', C.green) : v === 1 ? pill('Connecting', C.yellow) : v < 0 ? pill('Error', C.red) : pill('Off', C.grey));
    const rows = [
      ['WireGuard Server', 'VPN Server', x.wireguard_server ? pill('On', C.green) : pill('Off', C.grey), x.wireguard_server_port ? 'UDP ' + x.wireguard_server_port : '—'],
      ['OpenVPN Server 1', 'VPN Server', ovs(x.openvpn_server1_state), x.openvpn_server1_port ? 'Port ' + x.openvpn_server1_port : '—'],
      ['OpenVPN Server 2', 'VPN Server', ovs(x.openvpn_server2_state), '—'],
      ['IPsec / L2TP Server', 'VPN Server', x.ipsec_server ? pill('On', C.green) : pill('Off', C.grey), '—'],
      ...[1, 2, 3, 4, 5].filter((n) => x['wireguard_client' + n] != null).map((n) => [`WireGuard Client ${n}`, 'VPN Client', x['wireguard_client' + n] ? pill('On', C.green) : pill('Off', C.grey), '—']),
      ...[1, 2, 3, 4, 5].filter((n) => x[`openvpn_client${n}_state`] != null).map((n) => [`OpenVPN Client ${n}`, 'VPN Client', ovs(x[`openvpn_client${n}_state`]), '—']),
    ];
    const act = rows.filter((r) => !/>Off</.test(r[2])).length;
    return sec('VPN', `<span class="u-mut">${act ? act + ' active' : 'No VPN in use'}</span>`) +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Name</th><th>Type</th><th>Status</th><th>Port</th></tr></thead><tbody>${rows.map((r) => `<tr><td><b>${esc(r[0])}</b></td><td>${esc(r[1])}</td><td>${r[2]}</td><td class="u-mut">${esc(r[3])}</td></tr>`).join('')}</tbody></table></div>` +
      form([['Site-to-Site VPN', na('Not available on ASUSWRT')], ['Teleport', na('Not available on ASUSWRT')], ['VPN Director (policy routing)', 'Configured in the ASUS web interface (VPN > VPN Director)']]);
  };
  // CyberSecure overview: what Pi-hole (the DNS filter of this network) blocked, for whom, and with which lists
  const THREAT_RE = new RegExp(U.THREAT_LISTS.replace('(?i)', ''), 'i');
  async function secOverview(m, st, lists) {
    const range = st.crange || '1D', { chart, fmtNum } = U;
    const X = (q, ttl = 120000) => QS(q, undefined, ttl);
    const [tot, blk, cached, fwd, uDom, uCli, freq, gravN, enabled, topAds, topQ, topDc, cli, nx, mal, adlE, adlU, upr, ups, qtype, rtype, dsec, slow, msgs, ver, allowN, denyN, groups, dbSize, gstat, gAt, qa, qb] = await Promise.all([
      X('pihole_dns_queries_total'), X('pihole_ads_blocked_total'), X('pihole_queries_cached'), X('pihole_queries_forwarded'), X('pihole_unique_domains'), X('pihole_unique_clients'),
      X('pihole_query_frequency'), X('pihole_domains_blocked', 300000), X('pihole_blocking_enabled'), X('pihole_top_ads'), X('pihole_top_queries'),
      X('count by (domain) (asus_router_pihole_client_blocked_domain_queries_24h)'), X('sum by (name, client_ip, status) (asus_router_pihole_client_queries_24h)'),
      X('sum by (name, client_ip) (asus_router_pihole_client_nxdomain_24h)'), X(`sum(asus_router_pihole_list_blocked_24h{list=~"${U.THREAT_LISTS}"})`, 60000),
      X('asus_router_pihole_adlist_domains{enabled="yes"}', 300000), X('asus_router_pihole_adlist_updated_timestamp_seconds', 300000), X('asus_router_pihole_upstream_reply_24h'),
      X('pihole_upstream_queries'), X('pihole_query_type > 0'), X('pihole_reply_type > 0'), X('asus_router_pihole_dnssec_queries_24h'), X('asus_router_pihole_slow_domain_reply_seconds_24h'),
      X('asus_router_pihole_message_timestamp_seconds', 300000), X('pihole_version_info', 600000), X('pihole_domains_allow_total', 300000), X('pihole_domains_deny_total', 300000),
      X('pihole_groups_total', 600000), X('pihole_database_size_bytes', 300000), X('asus_router_pihole_gravity_last_run_status', 300000), X('asus_router_pihole_gravity_updated_timestamp_seconds', 300000),
      U.QR('sum(asus_router_pihole_queries_5m{answer!="blocked"})', range), U.QR('sum(asus_router_pihole_queries_5m{answer="blocked"})', range),
    ]);
    const T = one(tot) || 0, B = one(blk) || 0;
    // the router's own lookups are not a client device (same rule as Insights > DNS)
    const gw = (m.info.lan_ip || '10.0.0.2').replace(/[^0-9.]/g, ''), isRouter = (r) => ['::', 'pi.hole', 'localhost', '127.0.0.1'].includes(r.m.name) || r.m.client_ip === gw;
    const sub = (t) => `<span class="u-mut3" style="font-weight:400;font-size:12px">${t}</span>`;
    const card = (lbl, val, s2, title = '') => `<div class="u-card"${title ? ` title="${esc(title)}"` : ''}><span class="u-lbl">${esc(lbl)}</span><div class="u-big">${val}</div><div class="u-mut" style="font-size:12px;margin-top:4px">${s2}</div></div>`;
    const stats = `<div class="u-grid4" style="margin-bottom:14px">
      ${card('DNS Queries (24h)', fmtNum(T), `${one(freq) != null ? (one(freq) * 60).toFixed(0) + ' per minute now' : ''}`)}
      ${card('Blocked (24h)', fmtNum(B), T ? pct(B / T, 1) + ' of all queries' : '—')}
      ${card('Malicious Sites (24h)', fmtNum(one(mal) || 0), 'blocked by threat lists · minimum', U.MAL_NOTE)}
      ${card('Domains on Block Lists', fmtNum(one(gravN)), `${adlE.length} lists · blocking ${one(enabled) === 1 ? '<b style="color:' + C.green + '">active</b>' : '<b style="color:' + C.red + '">off</b>'}`)}</div>
      <div class="u-grid4" style="margin-bottom:14px">
      ${card('Answered from Cache', fmtNum(one(cached)), T ? pct((one(cached) || 0) / T, 0) + ' of queries' : '—')}
      ${card('Forwarded Upstream', fmtNum(one(fwd)), T ? pct((one(fwd) || 0) / T, 0) + ' of queries · DNS-over-TLS' : '—')}
      ${card('Unique Domains', fmtNum(one(uDom)), 'different names Pi-hole has seen since it last started')}
      ${card('Active Clients (24h)', fmtNum(one(uCli)), 'addresses that used Pi-hole')}</div>`;
    const rsel = `<div class="u-seg">${['1H', '1D', '1W'].map((r) => `<a class="${r === range ? 'on' : ''}" data-act="set:settings:crange:${r}">${r}</a>`).join('')}</div>`;
    const trend = `<div class="u-card" style="margin-bottom:14px"><div class="u-sh"><h3>DNS Queries ${sub(`(per 5 minutes${range === '1W' ? ', sampled every 30 min' : ''})`)}</h3><span class="u-sp"></span>${rsel}</div>
      ${chart([{ name: 'Allowed', color: C.blue, p: (qa[0] || { p: [] }).p, op: 0.8 }, { name: 'Blocked', color: C.red, p: (qb[0] || { p: [] }).p, op: 0.9 }], { h: 170, bars: true, stack: true, fmt: (v) => fmtNum(v) })}
      <div class="u-legend" style="margin-top:8px"><span><i style="background:${C.blue}"></i>Allowed</span><span><i style="background:${C.red}"></i>Blocked</span></div></div>`;
    const tbl = (title, head, rows, empty = 'No data') => `<div class="u-card"><h3>${title}</h3><div class="u-tw"><table class="u-t"><thead><tr>${head}</tr></thead><tbody>${rows || `<tr><td colspan="6" class="u-mut">${empty}</td></tr>`}</tbody></table></div></div>`;
    const barRow = (v, max, color) => `${bar(v / (max || 1), color, 80)} ${fmtNum(v)}`;
    const dc = {}; topDc.forEach((r) => { dc[r.m.domain] = r.v; });
    const td = (d) => `<td style="max-width:300px;overflow:hidden;text-overflow:ellipsis">${esc(d)}</td>`;
    const aS = topAds.slice().sort((a, b) => b.v - a.v), qS = topQ.slice().sort((a, b) => b.v - a.v);
    const tops = `<div class="u-grid2" style="margin-bottom:14px">
      ${tbl(`Top Blocked Domains ${sub('(24h)')}`, '<th>Domain</th><th class="r">Devices</th><th>Blocked</th>', aS.map((r) => `<tr>${td(r.m.domain)}<td class="r">${dc[r.m.domain] || '—'}</td><td>${barRow(r.v, aS[0].v, C.red)}</td></tr>`).join(''), 'No blocked queries')}
      ${tbl(`Top Allowed Domains ${sub('(24h)')}`, '<th>Domain</th><th>Queries</th>', qS.map((r) => `<tr>${td(r.m.domain)}<td>${barRow(r.v, qS[0].v, C.blue)}</td></tr>`).join(''))}</div>`;
    const per = {}; cli.forEach((r) => { if (isRouter(r)) return; const p = (per[r.m.name] = per[r.m.name] || { name: r.m.name, a: 0, b: 0, nx: 0 }); p[r.m.status === 'blocked' ? 'b' : 'a'] += r.v; });
    nx.forEach((r) => { if (!isRouter(r) && per[r.m.name]) per[r.m.name].nx += r.v; });
    const pl = Object.values(per).sort((a, b) => (b.a + b.b) - (a.a + a.b)), maxQ = Math.max(1, ...pl.map((p) => p.a + p.b));
    const devT = `<div style="margin-bottom:14px">${tbl(`Devices ${sub('(24h · the router\'s own lookups are left out)')}`, '<th>Device</th><th>Queries</th><th class="r">Blocked</th><th class="r">Blocked share</th><th class="r" title="Lookups of names that do not exist (NXDOMAIN): typos, removed services or malware probing">Failed lookups</th>',
      pl.map((p) => `<tr><td><b>${esc(p.name)}</b></td><td>${barRow(p.a + p.b, maxQ, C.blue)}</td><td class="r">${fmtNum(p.b)}</td><td class="r">${p.a + p.b ? pct(p.b / (p.a + p.b), 0) : '—'}</td><td class="r">${fmtNum(p.nx)}</td></tr>`).join(''))}</div>`;
    const share = (x) => (x > 0 && x < 0.001 ? '<0.1%' : pct(x, x < 0.01 ? 1 : 0));
    const listBars = (rs, color, label = (r) => r.m.type) => { const t = sum(rs.map((r) => r.v)) || 1; return rs.slice().sort((a, b) => b.v - a.v).map((r) => `<div class="u-row" style="gap:8px;margin:4px 0"><span style="width:170px;flex:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(label(r))}">${esc(label(r))}</span>${bar(r.v / t, color, 170)}<span class="u-mut" style="font-size:12px;width:52px;text-align:right">${share(r.v / t)}</span><span class="u-mut3" style="font-size:12px">${fmtNum(r.v)}</span></div>`).join(''); };
    const types = `<div class="u-grid2" style="margin-bottom:14px"><div class="u-card"><h3>Query Types ${sub('(24h)')}</h3>${listBars(qtype, C.blue)}</div>
      <div class="u-card"><h3>Reply Types ${sub('(24h)')}</h3>${listBars(rtype, C.cyan)}</div></div>`;
    const upName = (r) => (r.m.upstream === 'blocklist' ? 'Block lists' : r.m.upstream === 'cache' ? 'Cache' : /5453|localhost|127\.0\.0\.1/.test(r.m.upstream + ' ' + r.m.name) ? 'Encrypted upstream (DNS-over-TLS)' : r.m.name || r.m.upstream);
    const lo = (x) => (/^(<|under)/i.test(x) ? 0 : parseFloat(String(x).replace(/^[^0-9]*/, '')) || 0);
    const rep = upr.slice().sort((a, b) => lo(a.m.le) - lo(b.m.le)), repT = sum(rep.map((r) => r.v)) || 1, fast = sum(rep.filter((r) => /^(<|under)/i.test(r.m.le) || lo(r.m.le) < 25).map((r) => r.v));
    const upstream = `<div class="u-card"><h3>Answered By ${sub('(24h · cache, block lists or the upstream resolver)')}</h3>${listBars(ups, C.up, upName)}
      <div class="u-kv" style="margin-top:12px"><span>Forwarded replies under 25 ms</span><span>${pct(fast / repT, 0)}</span></div>
      <div style="margin-top:8px">${rep.map((r) => `<div class="u-row" style="gap:8px;margin:3px 0"><span style="width:170px;flex:none" class="u-mut">${esc(r.m.le)}</span>${bar(r.v / repT, C.blue, 170)}<span class="u-mut3" style="font-size:12px">${pct(r.v / repT, 0)}</span></div>`).join('')}</div></div>`;
    const dsc = { secure: C.green, insecure: C.grey, bogus: C.red, abandoned: C.yellow };
    const dnssec = `<div class="u-card"><h3>DNSSEC ${sub('(24h · validation of signed answers)')}</h3>${dsec.slice().sort((a, b) => b.v - a.v).map((r) => `<div class="u-row" style="gap:8px;margin:4px 0"><span style="width:170px;flex:none">${dot(dsc[r.m.result] || C.grey)} ${esc(r.m.result)}</span>${bar(r.v / (sum(dsec.map((x) => x.v)) || 1), dsc[r.m.result] || C.grey, 170)}<span class="u-mut3" style="font-size:12px">${fmtNum(r.v)}</span></div>`).join('') || '<div class="u-mut">No data</div>'}
      <div class="u-mut3" style="font-size:12px;margin:6px 0 12px">Bogus = the signature did not validate; Pi-hole refused the answer.</div>
      <h3 style="margin-top:6px">Slowest Domains ${sub('(average upstream reply, 24h)')}</h3>${slow.slice().sort((a, b) => b.v - a.v).map((r) => `<div class="u-row" style="justify-content:space-between;margin:3px 0"><span style="overflow:hidden;text-overflow:ellipsis">${esc(r.m.domain)}</span><span class="u-mut">${Math.round(r.v * 1000)} ms · ${esc(r.m.queries)} queries</span></div>`).join('') || '<div class="u-mut">None</div>'}</div>`;
    const upd = {}, bl = {}; adlU.forEach((r) => { upd[r.m.list] = r.v; }); lists.forEach((r) => { bl[r.m.list] = r.v; });
    const catOf = (n) => (THREAT_RE.test(n) ? 'Threats' : /native/i.test(n) ? 'Trackers' : /popup/i.test(n) ? 'Ads' : 'Ads, trackers and threats');
    const rowsL = adlE.map((r) => ({ name: r.m.list, domains: r.v, upd: upd[r.m.list], blk: bl[r.m.list] || 0, cat: catOf(r.m.list) }))
      .concat(lists.filter((r) => !adlE.some((a) => a.m.list === r.m.list) && !/^disabled/i.test(r.m.list)).map((r) => ({ name: r.m.list, domains: /denylist/i.test(r.m.list) ? one(denyN) : null, upd: null, blk: r.v, cat: /denylist/i.test(r.m.list) ? 'Your own rules' : 'Pi-hole' })))
      .sort((a, b) => b.blk - a.blk);
    const catC = { Threats: C.red, 'Your own rules': C.yellow, Trackers: C.cyan, Ads: C.up };
    const listT = `<div class="u-card" style="margin-bottom:14px"><div class="u-sh"><h3>Block Lists</h3><span class="u-sp"></span><span class="u-mut" style="font-size:12px">Updated daily 03:30 · last run ${one(gstat) === 1 ? `<b style="color:${C.green}">OK</b>` : `<b style="color:${C.red}">failed</b>`}${one(gAt) ? ' ' + esc(ago(one(gAt))) : ''}</span></div>
      <div class="u-tw"><table class="u-t"><thead><tr><th>List</th><th>Category</th><th class="r">Domains</th><th>Updated</th><th class="r">Blocked (24h)</th></tr></thead><tbody>
      ${rowsL.map((l) => `<tr><td><b>${esc(l.name)}</b></td><td>${pill(l.cat, catC[l.cat] || C.blue)}</td><td class="r">${l.domains == null ? '—' : fmtNum(l.domains)}</td><td class="u-mut">${l.upd ? esc(ago(l.upd)) : '—'}</td><td class="r">${fmtNum(l.blk)}</td></tr>`).join('')}</tbody></table></div>
      <div class="u-mut3" style="font-size:12px;margin-top:8px">Pi-hole credits each blocked query to one list only. Domains on several lists are counted once in "Domains on Block Lists".</div></div>`;
    const v = (ver[0] || {}).m || {};
    const sys = `<div class="u-card"><h3>Pi-hole</h3><div class="u-kv"><span>Version</span><span>Core ${esc(v.core || '—')} · FTL ${esc(v.ftl || '—')} · Web ${esc(v.web || '—')}</span>
      <span>Blocking</span><span>${one(enabled) === 1 ? pill('Active', C.green) : pill('Off', C.red)}</span><span>Your rules</span><span>${fmtNum(one(denyN))} blocked · ${fmtNum(one(allowN))} allowed domains</span>
      <span>Groups</span><span>${fmtNum(one(groups))}</span><span>Query database</span><span>${one(dbSize) ? fmtBytes(one(dbSize)) : '—'}</span></div></div>`;
    const ms = msgs.slice().sort((a, b) => b.v - a.v).slice(0, 6);
    const msgT = `<div class="u-card"><h3>Diagnosis Messages</h3>${ms.map((r) => `<div style="padding:6px 0;border-bottom:1px solid var(--row)"><div class="u-row" style="gap:8px">${dot(/WARN|ERR/i.test(r.m.type) ? C.yellow : C.blue)}<span class="u-mut" style="font-size:12px">${esc(r.m.type)} · ${esc(ago(r.v))}</span></div><div style="font-size:12.5px;margin-top:2px;white-space:normal">${esc(r.m.text)}</div></div>`).join('') || '<div class="u-mut">No messages</div>'}</div>`;
    return stats + trend + tops + devT + types + `<div class="u-grid2" style="margin-bottom:14px">${upstream}${dnssec}</div>` + listT + `<div class="u-grid2">${sys}${msgT}</div>`;
  }
  SEC.security = async (m, st) => {
    const tab = st.stab || 'overview', cf = await U.rcfg();
    const [dnssec, sig, lists, adl, grav, svc, conn, connMax, flows, malB] = await Promise.all([QS('asus_router_pihole_dnssec_enabled'), QS('asus_router_aiprotection_signature_info'), QS('asus_router_pihole_list_blocked_24h'), QS('sum(asus_router_pihole_adlist_domains{enabled="yes"})'), QS('asus_router_pihole_gravity_updated_timestamp_seconds'), QS('asus_router_service_up'), QS('asus_router_conntrack_entries'), QS('asus_router_conntrack_limit'), QS('asus_router_service_flows'), QS(`sum(asus_router_pihole_list_blocked_24h{list=~"${U.THREAT_LISTS}"})`)]);
    const sv = (n) => (svc.find((s) => s.m.service === n) || {}).v;
    const tabs = `<div class="u-seg" style="margin-bottom:14px">${[['overview', 'Overview'], ['protection', 'Protection'], ['filter', 'Content Filter'], ['logging', 'Traffic Logging']].map(([k, l]) => `<a class="${tab === k ? 'on' : ''}" data-act="set:settings:stab:${k}">${l}</a>`).join('')}</div>`;
    if (tab === 'overview') return sec('CyberSecure') + tabs + await secOverview(m, st, lists);
    if (tab === 'filter') {
      return sec('CyberSecure') + tabs + form([
        ['Content Filtering', 'Pi-hole (DNS level)'], ['Domains on block lists', U.fmtNum(one(adl))], ['Block lists updated', one(grav) ? esc(ago(one(grav))) : '—'],
        ['Blocking', onoff(cf.ph['dns.blocking.active'], 'Active', 'Paused')], ['Blocking Mode', esc(cf.phi['dns.blocking.mode'] || '—'), 'NULL: blocked names resolve to 0.0.0.0 / ::'],
        ['Safe Search', na('Not configured in Pi-hole')],
        ['DNS Redirection (DNS Director)', cf.set.dns_director ? `${on(true)} <span class="u-mut">all clients → ${esc(({ 0: 'No redirection', 11: 'Router', 8: 'User Defined 1', 9: 'User Defined 2', 10: 'User Defined 3' })[cf.set.dns_director_mode] || 'mode ' + cf.set.dns_director_mode)}${cf.set.dns_director_mode === 8 && cf.info.dns_director_server1 ? ' (' + esc(cf.info.dns_director_server1) + ', Pi-hole)' : ''} · ${cf.set.dns_director_client_rules ?? 0} per-client rules</span>` : onoff(cf.set.dns_director), 'The router forces every LAN DNS query to this server, so clients with their own DNS still go through Pi-hole'],
      ]) + sec('Filtering Policies', '<span class="u-mut">Pi-hole groups: which clients get which lists and domain rules</span>') +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Policy (group)</th><th>Status</th><th class="r">Clients</th><th class="r">Lists</th><th class="r">Domain rules</th><th>Description</th></tr></thead><tbody>
      ${cf.groups.sort((a, b) => b.enabled - a.enabled || b.clients - a.clients).map((g) => `<tr><td><b>${esc(g.name)}</b></td><td>${pill(g.enabled ? 'Active' : 'Disabled', g.enabled ? C.green : C.grey)}</td><td class="r">${g.clients}</td><td class="r">${g.lists}</td><td class="r">${g.domains}</td><td class="u-mut">${esc(g.desc || '—')}</td></tr>`).join('') || '<tr><td colspan="6" class="u-mut">—</td></tr>'}</tbody></table></div>` +
      (cf.members.length ? `<details style="margin-top:8px"><summary class="u-lnk" style="cursor:pointer">${cf.members.length} clients assigned to policies</summary><div class="u-tw" style="margin-top:8px"><table class="u-t"><thead><tr><th>Client</th><th>Identifier</th><th>Policy</th></tr></thead><tbody>${cf.members.sort((a, b) => (a.comment || '').localeCompare(b.comment || '')).map((r) => `<tr><td><b>${esc(r.comment || '—')}</b></td><td class="u-mut">${esc(r.client)}</td><td>${esc(r.group)}</td></tr>`).join('')}</tbody></table></div></details>` : '') +
      sec('Block Lists') + `<div class="u-tw"><table class="u-t"><thead><tr><th>List</th><th>Type</th><th class="r">Blocked queries (24h)</th></tr></thead><tbody>${lists.sort((a, b) => b.v - a.v).map((r) => `<tr><td>${esc(r.m.list)}</td><td>${cf.threat[r.m.list] ? pill('Threat feed', C.red) : /^Your /.test(r.m.list) ? 'Your rules' : cf.threat[r.m.list] === 0 ? 'Content / ads' : '—'}</td><td class="r">${U.fmtNum(r.v)}</td></tr>`).join('')}</tbody></table></div>`;
    }
    if (tab === 'logging') {
      return sec('CyberSecure') + tabs + form([
        ['Traffic Identification', 'Device and Traffic (ASUS Traffic Analyzer)'], ['Flow tracking', `${one(conn) ?? '—'} connections now (limit ${U.fmtNum(one(connMax))})`],
        ['Flows grouped by service', String(one(flows) ?? '—')],
        ['DNS Query Logging', onoff(cf.ph['dns.queryLogging'])], ['Query Log Retention', cf.ph['database.maxDBdays'] == null ? '—' : cf.ph['database.maxDBdays'] + ' days'],
        ['Query Log Privacy', cf.ph['misc.privacylevel'] == null ? '—' : esc(['Show everything', 'Hide domains', 'Hide domains and clients', 'Anonymous'][cf.ph['misc.privacylevel']] || String(cf.ph['misc.privacylevel']))],
      ]) + sec('Activity Logging') + form([
        ['SIEM / Remote Syslog', cf.set.remote_syslog ? `${on(true)} <span class="u-mut">${esc(cf.info.remote_syslog_server || '')}:${cf.set.remote_syslog_port ?? 514}</span>` : onoff(cf.set.remote_syslog)],
        ['Log Level', cf.set.syslog_level == null ? '—' : esc(['Emergency', 'Alert', 'Critical', 'Error', 'Warning', 'Notice', 'Info', 'Debug'][cf.set.syslog_level] || String(cf.set.syslog_level))],
      ]) + sec('SNMP') + form([['SNMP', onoff(cf.set.snmp)], ['SNMP from WAN', onoff(cf.set.snmp_wan)]]) + sec('NetFlow (IPFIX)') + form([['NetFlow', na('Not available on ASUSWRT')]]);
    }
    const sigm = (sig[0] || {}).m || {};
    return sec('CyberSecure') + tabs + form([
      ['Content Filtering', '<a class="u-lnk" data-act="set:settings:stab:filter">Pi-hole DNS filtering</a>'],
      ['Ad Blocking', `${on(true)} <span class="u-mut">by Pi-hole · router ad blocking ${m.ai.ad_blocking ? 'on' : 'off'}</span>`],
      ['Region Blocking', na('Not available')], ['DoS Protection', onoff(cf.set.dos_protection)], ['Respond to Ping from WAN', onoff(cf.set.respond_ping_from_wan)],
      ['DNS Rate Limit', cf.ph['dns.rateLimit.count'] ? `${U.fmtNum(cf.ph['dns.rateLimit.count'])} queries per ${cf.ph['dns.rateLimit.interval']} s per client` : '—'],
      ['Encrypted DNS', radio(['Off', 'Auto', 'Predefined', 'Custom'], sv('stubby') ? 'Custom' : 'Off') + (sv('stubby') ? '<span class="u-mut">DNS-over-TLS (stubby)</span>' : '')],
      ['DNSSEC', on(one(dnssec) === 1)], ['Honeypot', na('Not available')],
      ['Identification', radio(['Disabled', 'Device and Traffic'], 'Device and Traffic')],
      ['Intrusion Prevention', `<span class="u-seg"><a class="${m.ai.ips ? '' : 'on'}">Off</a><a class="${m.ai.ips ? 'on' : ''}">On</a></span>`, 'ASUS AiProtection two-way IPS'],
      ['Malicious Sites Blocking', `${on(U.malOn(m))} <span class="u-mut">${m.ai.malicious_sites ? 'ASUS AiProtection' : m.dnsProt.mal.length ? 'by Pi-hole · <b title="' + esc(U.MAL_NOTE) + '">' + U.fmtNum(one(malB) || 0) + ' blocked / 24h</b> · ' + esc(m.dnsProt.mal.map((l) => l.name).join(', ')) + ' (phishing, malware, scams) · AiProtection off' : 'AiProtection off'}</span>`],
      ['Tracker Blocking', `${on(!!m.ai.tracker_blocking || m.dnsProt.trk.length > 0)} <span class="u-mut">${m.ai.tracker_blocking ? 'ASUS AiProtection' : m.dnsProt.trk.length ? 'by Pi-hole · ' + esc(m.dnsProt.trk.map((l) => l.name).join(', ')) + ' · AiProtection off' : 'AiProtection off'}</span>`],
      ['Signature Update', esc(sigm.version || sigm.signature || '—')],
    ]);
  };
  SEC.policy = async () => {
    const cf = await U.rcfg();
    const [en, rules, drops, upnp, upm] = await Promise.all([QS('asus_router_firewall_enabled'), QS('asus_router_firewall_rules'), QS('asus_router_firewall_dropped_packets_total'), QS('asus_router_upnp_enabled'), QS('asus_router_upnp_mappings')]);
    const dr = {}; drops.forEach((r) => { dr[r.m.chain] = r.v; });
    return sec('Policy Table', `<span class="u-mut">Firewall ${one(en) ? 'enabled' : 'disabled'}</span>`) +
      `<div class="u-tw"><table class="u-t"><thead><tr><th>Policy</th><th>Type</th><th>Scope</th><th class="r">Rules</th><th class="r">Dropped packets (since boot)</th><th>Status</th></tr></thead><tbody>
      ${rules.map((r) => `<tr><td><b>${esc(r.m.chain)}</b></td><td>Firewall</td><td>${esc(r.m.chain === 'INPUT' ? 'To the router' : r.m.chain === 'FORWARD' ? 'Through the router' : r.m.chain)}</td><td class="r">${r.v}</td><td class="r">${U.fmtNum(dr[r.m.chain])}</td><td>${pill('Active', C.green)}</td></tr>`).join('')}
      <tr><td><b>UPnP</b></td><td>Port Forwarding</td><td>Automatic</td><td class="r">${one(upm) ?? 0}</td><td class="r">—</td><td>${pill(one(upnp) ? 'On' : 'Off', one(upnp) ? C.green : C.grey)}</td></tr>
      <tr><td><b>Port Forwarding</b></td><td>NAT</td><td>Manual rules</td><td class="r">${cf.pfRules ?? '—'}</td><td class="r">—</td><td>${pill(cf.set.port_forwarding ? 'On' : 'Off', cf.set.port_forwarding ? C.green : C.grey)}</td></tr>
      <tr><td><b>DNS Records</b></td><td>DNS</td><td>Pi-hole local records</td><td class="r">${(cf.recs.A || 0) + (cf.recs.CNAME || 0)}</td><td class="r">—</td><td>${pill('Active', C.green)}</td></tr>
      <tr><td><b>QoS</b></td><td>QoS</td><td>Internet 1</td><td class="r">—</td><td class="r">—</td><td>${pill(cf.set.qos ? 'On' : 'Off', cf.set.qos ? C.green : C.grey)}</td></tr></tbody></table></div>` +
      (cf.pf.length ? sec('Port Forwarding') + `<div class="u-tw"><table class="u-t"><thead><tr><th>Name</th><th>WAN Port</th><th>Forward IP</th><th>Forward Port</th><th>Protocol</th><th>Source</th></tr></thead><tbody>${cf.pf.map((r) => `<tr><td><b>${esc(r.name)}</b></td><td>${esc(r.external_port)}</td><td>${esc(r.internal_ip)}</td><td>${esc(r.internal_port || r.external_port)}</td><td>${esc(r.protocol)}</td><td>${esc(r.source || 'Any')}</td></tr>`).join('')}</tbody></table></div>` : '') +
      sec('DNS Records') + form([['Host (A) records', String(cf.recs.A ?? '—')], ['Alias (CNAME) records', String(cf.recs.CNAME ?? '—')], ['Local domain', esc(cf.phi['dns.domain.name'] || '—')]]) +
      sec('NAT') + form([['NAT', 'Masquerade on Internet 1'], ['DMZ', cf.info.dmz_ip ? esc(cf.info.dmz_ip) : 'Off'],
        ['Port Triggering', `${onoff(cf.set.port_trigger)} <span class="u-mut">· ${cf.set.port_trigger_rules ?? 0} rules</span>`],
        ['NAT Passthrough', ['pptp', 'l2tp', 'ipsec', 'rtsp', 'h323', 'sip'].filter((k) => cf.set['nat_passthrough_' + k] != null).map((k) => `${k.toUpperCase()} ${cf.set['nat_passthrough_' + k] ? 'on' : 'off'}`).join(' · ') || '—'],
        ['ACL', na('Not available on ASUSWRT')]]);
  };
  SEC.zones = async (m) => {
    const ifs = await QS('asus_router_interface_info');
    const z = [['Internal', 'br0', 'Default network', m.clients.filter((c) => c.network === 'br0').length], ['Hotspot / IoT', U.guest.br, `${U.guest.name} (isolated)`, m.clients.filter((c) => c.network === U.guest.br).length], ['External', 'eth0', 'Internet 1', null], ['Gateway', 'lo', 'The router itself', null]];
    return sec('Zones') + `<div class="u-tw"><table class="u-t"><thead><tr><th>Zone</th><th>Interface</th><th>Networks</th><th class="r">Clients</th><th>Present</th></tr></thead><tbody>
      ${z.map(([n, i, d, c]) => `<tr><td><b>${esc(n)}</b></td><td>${esc(i)}</td><td>${esc(d)}</td><td class="r">${c == null ? '—' : c}</td><td>${ifs.some((r) => r.m.device === i) || i === 'lo' ? pill('Yes', C.green) : pill('No', C.grey)}</td></tr>`).join('')}</tbody></table></div>`;
  };
  SEC.routing = async () => {
    const cf = await U.rcfg();
    const [routes, hw] = await Promise.all([QS('asus_router_ipv4_routes'), QS('asus_router_hw_acceleration_enabled')]);
    return sec('Routing') + `<div class="u-tw"><table class="u-t"><thead><tr><th>Interface</th><th class="r">IPv4 Routes</th></tr></thead><tbody>${routes.sort((a, b) => b.v - a.v).map((r) => `<tr><td>${esc(r.m.device)}</td><td class="r">${r.v}</td></tr>`).join('')}</tbody></table></div>` +
      sec('Hardware Acceleration') + form(hw.map((r) => [r.m.engine === 'flow_cache' ? 'Flow Cache' : r.m.engine === 'runner' ? 'Runner' : r.m.engine, on(r.v === 1)])) +
      form([['Static Routes', cf.set.static_routes == null ? na() : `${onoff(cf.set.static_routes)} <span class="u-mut">· ${cf.set.static_route_rules ?? 0} rules</span>`], ['Policy-Based Routes', 'VPN Director (ASUS web interface)'], ['OSPF / BGP', na('Not available')], ['IPTV / ISP VLAN profile', esc(cf.info.iptv_profile || '—')]]);
  };
  SEC.profiles = async (m) => {
    const cf = await U.rcfg();
    const kinds = {}; m.clients.forEach((c) => { kinds[c.kind] = (kinds[c.kind] || 0) + 1; });
    return sec('Profiles') + `<div class="u-card"><h3>Client Groups (by detected device type)</h3>${Object.entries(kinds).sort((a, b) => b[1] - a[1]).map(([k, n]) => `<div class="u-row" style="padding:5px 0">${ic(k, 16)}<span style="flex:1">${esc(U.KIND_LABEL[k])}</span><span>${n}</span></div>`).join('')}</div>` +
      form([['Port Profiles', na('Not available')], ['RADIUS', na()], ['Bandwidth Limits', 'Per SSID (WiFi Network Settings) · QoS off'],
        ['Parental Controls (time scheduling)', `${onoff(cf.set.parental_controls)} <span class="u-mut">· ${cf.set.parental_controls_clients ?? 0} clients scheduled</span>`],
        ['URL / Keyword Filter', `${cf.set.url_filter ? 'URL on' : 'URL off'} · ${cf.set.keyword_filter ? 'keyword on' : 'keyword off'}`],
        ['Wake-on-LAN devices', String(cf.set.wake_on_lan_devices ?? '—')]]);
  };
  SEC.system = async (m) => {
    const cf = await U.rcfg();
    const [bt, chk, nvU, nvF, bk, ent, entU] = await Promise.all([QS('asus_router_firmware_build_timestamp_seconds'), QS('asus_router_firmware_check_enabled'), QS('asus_router_nvram_used_bytes'), QS('asus_router_nvram_free_bytes'), QS('asus_router_backup_last_success_timestamp_seconds'), QS('asus_router_entware_packages'), QS('asus_router_entware_upgradable_packages')]);
    const nt = (one(nvU) || 0) + (one(nvF) || 0);
    return sec('System') + form([
      ['Device Name', esc(m.info.model || 'RT-BE92U')], ['Firmware', esc((m.info.firmware || '').replace(/_/g, ' '))], ['Build Date', one(bt) ? esc(fmtDate(one(bt) * 1000)) : '—'],
      ['Automatic Update Check', on(one(chk) === 1)], ['Latest Stable', esc((m.fw.latest || '—').replace(/_/g, '.'))], ['Update Available', m.fwAvail ? 'Yes' : 'No'],
      ['Kernel', esc(m.info.kernel || '—')], ['Uptime', fmtDur(m.uptime)],
      ['NVRAM', nt ? `${bar((one(nvU) || 0) / nt, C.blue, 120)} ${fmtBytes(one(nvU))} of ${fmtBytes(nt)}` : '—'],
      ['Backups', bk.map((b) => `${esc(b.m.kind || 'daily')}: ${esc(ago(b.v))}`).join(' · ') || '—'],
      ['Entware', `${one(ent) ?? '—'} packages · ${one(entU) ?? 0} upgradable`],
    ]) + sec('Time') + form([
      ['Time Zone', TZ(cf.info.time_zone)], ['NTP Servers', esc([cf.info.ntp_server0, cf.info.ntp_server1].filter(Boolean).join(', ') || '—')],
      ['Time Synchronized', cf.set.ntp_synced == null ? '—' : cf.set.ntp_synced ? pill('Synced', C.green) : pill('Not synced', C.red)],
      ['NTP Server for LAN', cf.ph['ntp.ipv4.active'] ? `${on(true)} <span class="u-mut">Pi-hole answers NTP for the LAN${cf.set.ntp_server ? ' · router ntpd on' : ''}</span>` : onoff(cf.set.ntp_server)],
    ]) + sec('Advanced') + form([
      ['Device SSH', cf.set.ssh == null ? '—' : cf.set.ssh ? `${on(true)} <span class="u-mut">${cf.set.ssh === 2 ? 'LAN only' : 'LAN and WAN'} · port ${cf.set.ssh_port ?? 22}</span>` : onoff(0)],
      ['Web Interface', cf.set.web_protocol == null ? '—' : esc(['HTTP', 'HTTPS', 'HTTP and HTTPS'][cf.set.web_protocol] || '—')], ['Remote Access from WAN', onoff(cf.set.web_access_from_wan)],
      ['WPS', onoff(cf.set.wps)], ['FTP Server', onoff(cf.set.ftp)], ['File Sharing (Samba)', onoff(cf.set.samba)],
    ]) + sec('Interface') + form([
      ['Theme', ['light', 'dark', 'system'].map((o) => `<a class="u-radio ${U.themePref() === o ? 'on' : ''}" data-act="theme:${o}"><i></i>${o === 'system' ? 'System (follow Grafana)' : o[0].toUpperCase() + o.slice(1)}</a>`).join(''), 'Saved in this browser. System uses the theme of your Grafana profile.'],
    ]);
  };
  SEC.control = async (m) => {
    const [disk, smart, dtemp, used, spare, proc, procN] = await Promise.all([QS('asus_router_usb_disk_info'), QS('asus_router_usb_smart_passed'), QS('asus_router_usb_disk_temperature_celsius'), QS('asus_router_usb_disk_percentage_used'), QS('asus_router_usb_disk_available_spare_percent'), QS('count(asus_router_process_count > 0)'), QS('count(asus_router_process_count)')]);
    const d = (disk[0] || {}).m || {};
    return sec('Control Plane') + `<div class="u-grid3"><div class="u-card"><span class="u-lbl">CPU</span><div class="u-big">${pct(m.cpu)}</div>${bar(m.cpu, C.blue, 200)}</div><div class="u-card"><span class="u-lbl">Memory</span><div class="u-big">${pct(m.mem)}</div>${bar(m.mem, C.up, 200)}<div class="u-mut" style="font-size:12px;margin-top:4px">${fmtBytes(m.memA)} available of ${fmtBytes(m.memT)}</div></div><div class="u-card"><span class="u-lbl">Temperature</span><div class="u-big">${m.temp == null ? '—' : Math.round(m.temp) + ' °C'}</div></div></div>` +
      sec('Storage', '<a class="u-lnk" data-nav="storage" style="font-size:12.5px">Open Storage</a>') + form([
        ['Device', esc(`${d.vendor || ''} ${d.model || ''}`.trim() || '—')], ['Mount Point', esc(d.mountpoint || '—')], ['File System', esc(d.fstype || '—')],
        ['SMART', one(smart) == null ? '—' : one(smart) ? pill('Passed', C.green) : pill('Failed', C.red)], ['Temperature', one(dtemp) == null ? '—' : one(dtemp) + ' °C'],
        ['Endurance Used', one(used) == null ? '—' : one(used) + '%'], ['Available Spare', one(spare) == null ? '—' : one(spare) + '%'], ['Monitored Services Running', one(procN) == null ? '—' : `${one(proc) ?? 0} of ${one(procN)}`, 'Key router and monitoring processes the collector watches (Pi-hole, Grafana, Prometheus, stubby, the collector, ...)'],
      ]);
  };
  SEC.admins = async () => {
    const lg = await QS('asus_router_logins_total');
    return sec('Admins & Users') + `<div class="u-tw"><table class="u-t"><thead><tr><th>Access</th><th>Method</th><th>Source</th><th>Result</th><th class="r">Count (recorded)</th></tr></thead><tbody>
      ${lg.sort((a, b) => b.v - a.v).map((r) => `<tr><td>${esc(r.m.service === 'ssh' ? 'SSH' : 'Web UI')}</td><td>${esc(r.m.method)}</td><td>${esc(r.m.source || '—')}</td><td>${pill(r.m.result === 'ok' ? 'Success' : 'Failed', r.m.result === 'ok' ? C.green : C.red)}</td><td class="r">${U.fmtNum(r.v)}</td></tr>`).join('')}</tbody></table></div>` +
      form([['Grafana users', 'Managed in Grafana (Administration > Users)'], ['Router admin', 'ASUS web interface account']]);
  };
}

# asus-merlin-monitor

English | [Español](README.es.md)

Self-contained network monitoring that runs **on the router itself**: an ASUS router with
[Asuswrt-Merlin](https://www.asuswrt-merlin.net/), Entware on a USB drive, Prometheus, node_exporter and Grafana.
No extra machine, container or cloud service.

Developed and tested on an **ASUS RT-BE92U** (Wi-Fi 7, Asuswrt-Merlin 3006.102.10). Other models will probably need
changes: see [Status](#status).

> Not affiliated with or endorsed by ASUS, Asuswrt-Merlin, Ubiquiti or Grafana Labs. Product names are used only to
> describe compatibility and inspiration.

![Console dashboard](docs/screenshots/dashboard.png)

## What it shows

- **Command Center** (Grafana folder "ASUS"): overview, topology, wireless, traffic, Pi-hole, router health, storage
  and a per-device page.
- **Console** (Grafana folder "Console"): a full-screen network-controller-style application with Dashboard, Topology,
  Devices, Ports, Radios, Clients, Insights (Traffic Monitor, Flows, Traffic, Internet, DNS, WiFi), Alarms, Storage,
  Integrations, System Log and Settings.
- **Traffic Monitor** like the router's web UI: Internet, LAN, Wired and Wireless per band, in real time (2 s) and over
  24 h, plus daily and monthly WAN usage.
- Per-client Wi-Fi details (RSSI, rates, MLO links, retries, roaming), traffic per application, DNS per client, a
  device registry with new-device detection (aware of randomized private MACs), speed tests, USB SSD SMART health,
  Pi-hole statistics and alert rules.

## Screenshots

Captured from a real router with every name, MAC address, public IP and provider replaced
(see [Screenshots without personal data](#screenshots-without-personal-data)).

| | |
|---|---|
| ![Topology](docs/screenshots/topology.png) Topology | ![Clients](docs/screenshots/clients.png) Clients |
| ![Traffic Monitor, real time](docs/screenshots/traffic-monitor.png) Traffic Monitor, real time | ![Traffic Monitor, 24 h](docs/screenshots/traffic-monitor-24h.png) Traffic Monitor, last 24 h |
| ![Radios](docs/screenshots/radios.png) Radios | ![Ports](docs/screenshots/ports.png) Ports |
| ![Insights WiFi](docs/screenshots/insights-wifi.png) Insights, WiFi | ![Storage](docs/screenshots/storage.png) Storage (USB SSD health) |

## How it works

```
firmware crond (cru, every minute)
  └─ /opt/bin/asus_exporter.py ──atomic write──> /opt/var/lib/node_exporter/textfile/asus_router.prom
node_exporter --collector.textfile (127.0.0.1:9100)
  └─ Prometheus (127.0.0.1:9090; jobs prometheus, node, node_live 5 s, node_rt 2 s)
       └─ Grafana (https://<router>:3000, data source "ASUS Prometheus", uid asus-prometheus)
```

- `collector/asus_exporter.py`: the collector, Python standard library only. Reads nvram, `wl`, `/proc`, the
  firmware's networkmap and traffic files, dnsmasq leases, Pi-hole, conntrack and SMART data, and writes Prometheus
  textfile metrics. Each source is isolated: one failing source never stops the others
  (`asus_router_collector_source_up`).
- `grafana/ui/*.js` and `grafana/console/*.js`: the pages, drawn with the
  [Business Text](https://grafana.com/grafana/plugins/marcusolsson-dynamictext-panel/) panel (`afterRender`) without
  disabling Grafana's HTML sanitizer.
- `tools/build_*.py`: generate the dashboard JSON. The generated files are committed, so a deploy needs no build step
  on the router.

## Installation

Everything is installed **from a workstation** (Linux or macOS with `python3`, `ssh` and `tar`): `deploy/deploy.sh`
checks the router, builds the dashboards, runs the tests, copies the project to the router over SSH and runs
`deploy/install.sh` there. On the router itself you only install the packages of step 3.

### 1. Router

1. Install [Asuswrt-Merlin](https://www.asuswrt-merlin.net/download) for your model.
2. Administration > System:
   - **Enable JFFS custom scripts and configs**: Yes.
   - **Enable SSH**: LAN only. **Allow password login**: No. **Authorized keys**: paste your workstation's public key
     (for example `~/.ssh/id_ed25519.pub`).
3. Check from the workstation: `ssh admin@192.168.50.1 nvram get productid` (with your router's user, address and
   SSH port).

### 2. USB drive, Entware and swap

Use **one** USB drive, formatted as ext4 and **labelled `asus`**. The router mounts each drive at `/tmp/mnt/<label>`,
and the dashboards, the backup and the shutdown scripts expect `/tmp/mnt/asus`. An SSD is recommended: Prometheus
keeps 180 days of history (capped at 10 GB) and writes every few seconds.

1. Plug in the drive and open the router's SSH console.
2. Run `amtm`. Option `fd` formats the drive (this erases it) and asks for a label: type `asus`.
   If the drive already holds Entware and you want to keep it, rename only the label instead:
   `tune2fs -L asus /dev/sda1` (use your partition), then reboot. amtm links `/opt` to the drive again when it mounts.
3. In `amtm`, option `ep` installs Entware on the drive.
4. In `amtm`, option `sw` creates a swap file on the drive (`myswap.swp`, 2 GB on the development router). Create it:
   with Grafana, Prometheus and the collector running, the router uses the swap for memory that is rarely used.
5. Check: `ls /tmp/mnt` lists `asus`, `readlink /tmp/opt` prints `/tmp/mnt/asus/entware` and `cat /proc/swaps` lists
   `/tmp/mnt/asus/myswap.swp`.

Details: [Entware](https://github.com/RMerl/asuswrt-merlin.ng/wiki/Entware) in the Asuswrt-Merlin wiki.

### 3. Packages and the Grafana plugin

On the router:

```sh
opkg update
opkg install python3 prometheus prometheus-node-exporter grafana
/opt/etc/init.d/S80grafana start          # the first start creates Grafana's database and provisioning folders
/opt/bin/grafana cli --homepath /opt/share/grafana --pluginsDir /opt/var/lib/grafana/plugins \
    plugins install marcusolsson-dynamictext-panel 5.7.0
/opt/etc/init.d/S80grafana restart
```

The dashboards need the
[Business Text](https://grafana.com/grafana/plugins/marcusolsson-dynamictext-panel/) plugin **5.7.0**: the 5.x line
works with Grafana 10 and 11 (Entware's Grafana was 10.4 on the development router), while 6.x needs Grafana 11 or 12.

Optional, used when present: `opkg install smartmontools` (USB SSD health) and `opkg install nmap` (fingerprint of
new devices). The firmware's own `/usr/sbin/ookla` runs the speed tests and `/usr/sbin/sqlite3` reads Grafana's
database (if your firmware has no sqlite3: `opkg install sqlite3-cli`).

### 4. Configuration

On the workstation, in the repository:

```sh
cp config.env.example config.env
```

Set `ROUTER` (`user@address`) and `SSH_PORT`. `PIHOLE_IP`, `GUEST_IF` and `GUEST_IP` are only for the
[optional scripts](#optional-scripts). `config.env` is ignored by Git.

Collector settings (all optional) go to `/opt/etc/asus_exporter.conf` on the router: see
`collector/asus_exporter.conf.example`. The installer never overwrites that file.

### 5. Check and install

```sh
./deploy/deploy.sh --check      # read-only: lists anything missing, with the command that installs it
./deploy/deploy.sh              # install, or update (it is idempotent)
./deploy/deploy_console.sh      # the Console folder and its two Prometheus jobs
```

What `install.sh` does on the router, each step with a backup in `/opt/share/asus-monitor/backup/<time>/` and a
rollback when a service does not come back:

- installs the collector, registers it with the firmware's cron (`cru`, every minute) and runs it once;
- adds the textfile collector to node_exporter and makes it listen on `127.0.0.1:9100`;
- adds the `prometheus` and `node` scrape jobs to `/opt/etc/prometheus/prometheus.yml` when they are missing (checked
  with `promtool`; nothing else in the file changes), sets 180 days / 10 GB of retention and makes Prometheus listen on
  `127.0.0.1:9090`;
- provisions the Grafana data source `ASUS Prometheus` (uid `asus-prometheus`), the dashboards, the alert rules and
  HTTPS with the router's own certificate.

### 6. Open Grafana

`https://<router address>:3000`. First login: user `admin`, password `admin` (Grafana's defaults, unchanged by the
Entware package). Grafana then asks for a new password: choose a strong one, since Grafana shows every device and its
traffic.

The browser warns about the router's self-signed certificate. To remove the warning,
`tools/make_grafana_cert.sh` creates a private CA on the workstation that can only sign for your LAN subnet and the
router's host name (both read from the router), installs a certificate signed by it on the router and tells you which
CA file to import in the browser. Deploy again afterwards so Grafana loads it.

Alerts: the alert rules are provisioned, but no contact point is configured. Add one (e-mail, Telegram, ntfy...) in
Grafana > Alerting > Contact points to get notified.

### Update, remove

- Update: pull the repository and run `./deploy/deploy.sh` and `./deploy/deploy_console.sh` again.
- Remove the Console folder: `./deploy/deploy_console.sh --remove`.
- Remove the rest: `sh /opt/share/asus-monitor/deploy/uninstall.sh` on the router. It keeps the configuration, the
  backups, Prometheus' history and its scrape jobs.

## Optional scripts

Installed by hand in `/jffs/scripts` (they keep working without the USB drive) and hooked into Merlin's
[user scripts](https://github.com/RMerl/asuswrt-merlin.ng/wiki/User-scripts): copy the script, make it executable
(`chmod +x`) and add the line to the hook file (create the file with `#!/bin/sh` as its first line if it does not
exist, and make it executable too). Read each script's header before installing it.

| Script | Line to add | What it does |
|---|---|---|
| `deploy/asus_dns_failover.sh` | `services-start`: `cru a asus_dns_failover "* * * * * /bin/sh /jffs/scripts/asus_dns_failover.sh check"`<br>`firewall-start`: `[ -x /jffs/scripts/asus_dns_failover.sh ] && /jffs/scripts/asus_dns_failover.sh reapply` | When Pi-hole stops answering, sends DNS to the router's own dnsmasq until Pi-hole is back. Needs `PIHOLE_IP` in `config.env` (deploy.sh writes it to `/jffs/asus-monitor.env`). |
| `deploy/asus_guest_block.sh` | `firewall-start`: `[ -x /jffs/scripts/asus_guest_block.sh ] && /jffs/scripts/asus_guest_block.sh` | The guest network (`GUEST_IF`) may only use DNS, DHCP, NTP and ping on the router. |
| `deploy/asus_local_ports.sh` | `firewall-start`: `[ -x /jffs/scripts/asus_local_ports.sh ] && /jffs/scripts/asus_local_ports.sh` | A Pi-hole exporter that always listens on every interface stays reachable from the router only. |
| `deploy/jffs/asus_ssd_safe_stop.sh` | `services-stop`, after the line that stops Entware: `/jffs/scripts/asus_ssd_safe_stop.sh` | Unmounts the USB SSD and sends it a clean stop on reboots and firmware upgrades. |

### Pi-hole (optional)

This project does not install Pi-hole. When `pihole-FTL` runs on the router, the collector reads its data and the DNS
pages fill in; without it those pages stay empty and everything else works.

Pi-hole can run on the router itself from the third-party Entware repository
[jacklul/entware-pi-hole](https://github.com/jacklul/entware-pi-hole) (Entware architectures aarch64-3.10, armv7-3.2
and x64-3.2). Follow its wiki page
[Install on Asuswrt-Merlin](https://github.com/jacklul/entware-pi-hole/wiki/Install-on-Asuswrt%E2%80%90Merlin): it adds
the repository to `/opt/etc/opkg.conf` and installs the `pi-hole` package with `opkg`. For reference, on the
development router (aarch64) the repository line is:

```
src/gz pi-hole https://jacklul.github.io/entware-pi-hole/aarch64-k3.10
```

On the development router Pi-hole has its own LAN address, added to `br0` by a small init script in
`/opt/etc/init.d` (not included here). That address is `PIHOLE_IP` in `config.env`, used by the DNS failover script.

## Development

```sh
python3 -m unittest discover -s tests           # collector and builders
python3 -m unittest discover -s tests/console   # Console builder
python3 tools/build_dashboard.py && python3 tools/build_summary.py && python3 tools/build_sections.py
python3 tools/build_console.py
tools/console_harness/run.sh                    # every Console page in headless Chromium, against a live router
```

### Screenshots without personal data

The harness can serve a live router's data with names replaced, which is how `docs/screenshots` was made:

```sh
# map.json: {"Real device or network name": "Fake name", ...}
python3 tools/console_harness/server.py grafana/console/dashboards /tmp/queries.jsonl \
    --target admin@192.168.50.1 --http-port 18083 --anonymize map.json --dump-labels /tmp/labels.txt &
BASE=http://127.0.0.1:18083 PLAYWRIGHT_CORE=<path to playwright-core> CHROME=<path to chrome> \
    node tools/console_harness/shots.js docs/screenshots
```

`--anonymize` replaces MAC addresses (the vendor part is kept), public IPv4 addresses (with `203.0.113.x`) and every
string in the map. `--dump-labels` writes the original label values it saw, so you can find names that are still
missing from the map. Check every image before publishing it.

## Troubleshooting

Start with `./deploy/deploy.sh --check`: it lists what is missing and the command that installs it.

**The pages are empty or say "No data".**

1. Plugin: `ls /opt/var/lib/grafana/plugins` must list `marcusolsson-dynamictext-panel` (version 5.x with Grafana 10
   or 11). Restart Grafana after installing it.
2. Data source: Grafana > Connections > Data sources must list "ASUS Prometheus" (uid `asus-prometheus`). The
   dashboards look for that uid; `install.sh` provisions it.
3. Prometheus targets, on the router:
   `wget -qO- http://127.0.0.1:9090/api/v1/targets | grep -o '"health":"[a-z]*"' | sort | uniq -c`.
   Every target must be `up`.
4. Collector: `cru l | grep asus_exporter` shows the job, `ls -lL /opt/var/lib/node_exporter/textfile/asus_router.prom`
   must show a time within the last minute (`-L` because the file may be a link to a copy in RAM), and `tail /opt/var/log/asus_exporter.log` shows errors.

**A section is empty and the rest works.** Each data source is read separately. In Grafana Explore, the query
`asus_router_collector_source_up == 0` names the sources that failed. Run the collector by hand to see why:

```sh
/opt/bin/python3 /opt/bin/asus_exporter.py --stdout --verbose | /opt/bin/promtool check metrics
```

Exit codes of the collector: `0` every source read, `1` some sources failed (the metrics are still written), `2` no
usable data (the previous metrics file is kept), `3` another run holds the lock (the cron run of this minute), `64`
error in `/opt/etc/asus_exporter.conf`.

**Grafana or Prometheus does not come back after an install.** `install.sh` restores the previous file and restarts the
service by itself; the copies stay in `/opt/share/asus-monitor/backup/<time>/`. Grafana's log is
`/opt/var/log/grafana/grafana.log`.

**The router runs short of memory.** `free` shows the total and `top` the processes that use it. The Console adds two
fast Prometheus jobs (`node_live` every 5 s, `node_rt` every 2 s) for the real-time charts;
`./deploy/deploy_console.sh --remove` takes the Console folder and those two jobs away. Retention is set in
`deploy/install.sh` (`PROM_RETENTION_TIME`, `PROM_RETENTION_SIZE`).

## Status

A working personal project, published as a reference. Known limits:

- **One USB drive labelled `asus`** (mounted at `/tmp/mnt/asus`, first USB disk `sda`) is expected: see
  [step 2](#2-usb-drive-entware-and-swap).
- **Tested on one router only** (RT-BE92U). Interface names (WAN `eth0`, LAN `eth1`, radios `wl0`..`wl2`, `br0`, guest
  bridge `br57`), the port layout and the radio bands follow that model.
- **A fresh installation from this repository has not been tested end to end yet**: the installer was developed on a
  router that already had the stack.
- **Memory**: on the RT-BE92U (1 GB RAM) the router runs at about 74% memory used with the whole stack.
- **SSD lifespan estimate**: the "rated life" figures of the storage pages use the development drive's rating
  (Kingston NV2 500 GB, 160 TB written: `SSD_TBW` and `SSD_TBW_NOTE` in `tools/build_sections.py`). With another drive, set your drive's
  rated TBW (from its datasheet) there and deploy again, or rely on the drive's own wear counter (SMART "Percentage
  Used"), which the same pages show.
- **Comments and some documentation** are partly in Spanish.

## License

Copyright (C) 2026 [RavenAsakura](https://github.com/RavenAsakura)

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation, version 3 of the License, or (at your option) any later version.
It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE) for the full text.

In short: you may use, study, change and share it. If you distribute it or a modified version, you must keep this
copyright notice and publish the source code under the same license.

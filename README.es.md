# asus-merlin-monitor

[English](README.md) | Español

Monitoreo de red autónomo que corre **en el propio router**: un router ASUS con
[Asuswrt-Merlin](https://www.asuswrt-merlin.net/), Entware en una unidad USB, Prometheus, node_exporter y Grafana.
Sin equipo adicional, contenedores ni servicios en la nube.

Desarrollado y probado en un **ASUS RT-BE92U** (Wi-Fi 7, Asuswrt-Merlin 3006.102.10). Otros modelos probablemente
necesiten cambios: ver [Estado](#estado).

> Sin relación ni respaldo de ASUS, Asuswrt-Merlin, Ubiquiti o Grafana Labs. Los nombres de productos se usan solo para
> describir compatibilidad e inspiración.

![Dashboard de la consola](docs/screenshots/dashboard.png)

## Qué muestra

- **Command Center** (carpeta "ASUS" de Grafana): resumen, topología, inalámbrico, tráfico, Pi-hole, salud del router,
  almacenamiento y una página por dispositivo.
- **Console** (carpeta "Console" de Grafana): una aplicación a pantalla completa al estilo de un controlador de red, con
  Dashboard, Topology, Devices, Ports, Radios, Clients, Insights (Traffic Monitor, Flows, Traffic, Internet, DNS, WiFi),
  Alarms, Storage, Integrations, System Log y Settings.
- **Traffic Monitor** como el de la interfaz web del router: Internet, LAN, cableado e inalámbrico por banda, en tiempo
  real (2 s) y en 24 h, además del consumo WAN diario y mensual.
- Detalle Wi-Fi por cliente (RSSI, tasas, enlaces MLO, reintentos, roaming), tráfico por aplicación, DNS por cliente,
  registro de dispositivos con detección de equipos nuevos (tiene en cuenta las MAC privadas aleatorias), pruebas de
  velocidad, salud SMART del SSD USB, estadísticas de Pi-hole y reglas de alerta.

## Capturas

Tomadas de un router real, con todos los nombres, direcciones MAC, IP públicas y proveedores reemplazados
(ver [Capturas sin datos personales](#capturas-sin-datos-personales)).

| | |
|---|---|
| ![Topology](docs/screenshots/topology.png) Topología | ![Clients](docs/screenshots/clients.png) Clientes |
| ![Traffic Monitor, tiempo real](docs/screenshots/traffic-monitor.png) Traffic Monitor, tiempo real | ![Traffic Monitor, 24 h](docs/screenshots/traffic-monitor-24h.png) Traffic Monitor, últimas 24 h |
| ![Radios](docs/screenshots/radios.png) Radios | ![Ports](docs/screenshots/ports.png) Puertos |
| ![Insights WiFi](docs/screenshots/insights-wifi.png) Insights, WiFi | ![Storage](docs/screenshots/storage.png) Almacenamiento (salud del SSD USB) |

## Cómo funciona

```
crond del firmware (cru, cada minuto)
  └─ /opt/bin/asus_exporter.py ──escritura atómica──> /opt/var/lib/node_exporter/textfile/asus_router.prom
node_exporter --collector.textfile (127.0.0.1:9100)
  └─ Prometheus (127.0.0.1:9090; jobs prometheus, node, node_live 5 s, node_rt 2 s)
       └─ Grafana (https://<router>:3000, data source "ASUS Prometheus", uid asus-prometheus)
```

- `collector/asus_exporter.py`: el colector, solo con la biblioteca estándar de Python. Lee nvram, `wl`, `/proc`, los
  archivos de networkmap y de tráfico del firmware, los leases de dnsmasq, Pi-hole, conntrack y datos SMART, y escribe
  métricas textfile de Prometheus. Cada fuente está aislada: si una falla, las demás siguen
  (`asus_router_collector_source_up`).
- `grafana/ui/*.js` y `grafana/console/*.js`: las páginas, dibujadas con el panel
  [Business Text](https://grafana.com/grafana/plugins/marcusolsson-dynamictext-panel/) (`afterRender`) sin desactivar
  el sanitizador HTML de Grafana.
- `tools/build_*.py`: generan el JSON de los dashboards. Los archivos generados están en el repositorio, así que el
  despliegue no necesita compilar nada en el router.

## Instalación

Todo se instala **desde un equipo de trabajo** (Linux o macOS con `python3`, `ssh` y `tar`): `deploy/deploy.sh` revisa
el router, genera los dashboards, ejecuta las pruebas, copia el proyecto al router por SSH y ejecuta allí
`deploy/install.sh`. En el router solo se instalan a mano los paquetes del paso 3.

### 1. Router

1. Instala [Asuswrt-Merlin](https://www.asuswrt-merlin.net/download) para tu modelo.
2. Administration > System:
   - **Enable JFFS custom scripts and configs**: Yes.
   - **Enable SSH**: LAN only. **Allow password login**: No. **Authorized keys**: pega la clave pública de tu equipo
     (por ejemplo `~/.ssh/id_ed25519.pub`).
3. Comprueba desde el equipo: `ssh admin@192.168.50.1 nvram get productid` (con el usuario, la dirección y el puerto SSH
   de tu router).

### 2. Unidad USB, Entware y swap

Usa **una sola** unidad USB, formateada en ext4 y **con la etiqueta `asus`**. El router monta cada unidad en
`/tmp/mnt/<etiqueta>`, y los dashboards, el backup y los scripts de apagado esperan `/tmp/mnt/asus`. Se recomienda un
SSD: Prometheus guarda 180 días de historial (con un tope de 10 GB) y escribe cada pocos segundos.

1. Conecta la unidad y abre la consola SSH del router.
2. Ejecuta `amtm`. La opción `fd` formatea la unidad (la borra) y pide una etiqueta: escribe `asus`.
   Si la unidad ya tiene Entware y quieres conservarlo, cambia solo la etiqueta:
   `tune2fs -L asus /dev/sda1` (usa tu partición) y reinicia. amtm vuelve a enlazar `/opt` a la unidad al montarla.
3. En `amtm`, la opción `ep` instala Entware en la unidad.
4. En `amtm`, la opción `sw` crea un archivo de swap en la unidad (`myswap.swp`, de 2 GB en el router de desarrollo).
   Créalo: con Grafana, Prometheus y el colector en marcha, el router usa el swap para la memoria que casi no se usa.
5. Comprueba: `ls /tmp/mnt` muestra `asus`, `readlink /tmp/opt` muestra `/tmp/mnt/asus/entware` y `cat /proc/swaps`
   muestra `/tmp/mnt/asus/myswap.swp`.

Detalles: [Entware](https://github.com/RMerl/asuswrt-merlin.ng/wiki/Entware) en la wiki de Asuswrt-Merlin.

### 3. Paquetes y plugin de Grafana

En el router:

```sh
opkg update
opkg install python3 prometheus prometheus-node-exporter grafana
/opt/etc/init.d/S80grafana start          # el primer arranque crea la base de datos y las carpetas de provisioning
/opt/bin/grafana cli --homepath /opt/share/grafana --pluginsDir /opt/var/lib/grafana/plugins \
    plugins install marcusolsson-dynamictext-panel 5.7.0
/opt/etc/init.d/S80grafana restart
```

Los dashboards necesitan el plugin
[Business Text](https://grafana.com/grafana/plugins/marcusolsson-dynamictext-panel/) **5.7.0**: la rama 5.x funciona
con Grafana 10 y 11 (el Grafana de Entware era 10.4 en el router de desarrollo), mientras que la 6.x necesita Grafana
11 o 12.

Opcionales, se usan si están instalados: `opkg install smartmontools` (salud del SSD USB) y `opkg install nmap`
(identificación de equipos nuevos). El propio `/usr/sbin/ookla` del firmware ejecuta las pruebas de velocidad y
`/usr/sbin/sqlite3` lee la base de datos de Grafana (si tu firmware no trae sqlite3: `opkg install sqlite3-cli`).

### 4. Configuración

En el equipo, dentro del repositorio:

```sh
cp config.env.example config.env
```

Define `ROUTER` (`usuario@dirección`) y `SSH_PORT`. `PIHOLE_IP`, `GUEST_IF` y `GUEST_IP` solo se usan en los
[scripts opcionales](#scripts-opcionales). Git ignora `config.env`.

Los ajustes del colector (todos opcionales) van en `/opt/etc/asus_exporter.conf` en el router: ver
`collector/asus_exporter.conf.example`. El instalador nunca sobrescribe ese archivo.

### 5. Revisar e instalar

```sh
./deploy/deploy.sh --check      # solo lectura: lista lo que falta, con el comando que lo instala
./deploy/deploy.sh              # instala o actualiza (es idempotente)
./deploy/deploy_console.sh      # la carpeta Console y sus dos jobs de Prometheus
```

Lo que hace `install.sh` en el router, cada paso con copia de seguridad en `/opt/share/asus-monitor/backup/<hora>/` y
vuelta atrás si un servicio no vuelve a arrancar:

- instala el colector, lo registra en el cron del firmware (`cru`, cada minuto) y lo ejecuta una vez;
- agrega el colector textfile a node_exporter y lo deja escuchando en `127.0.0.1:9100`;
- agrega los jobs `prometheus` y `node` a `/opt/etc/prometheus/prometheus.yml` si faltan (validado con `promtool`; el
  resto del archivo no cambia), fija la retención en 180 días / 10 GB y deja Prometheus escuchando en `127.0.0.1:9090`;
- provisiona el data source de Grafana `ASUS Prometheus` (uid `asus-prometheus`), los dashboards, las reglas de alerta
  y HTTPS con el certificado propio del router.

### 6. Abrir Grafana

`https://<dirección del router>:3000`. Primer acceso: usuario `admin`, contraseña `admin` (los valores por defecto de
Grafana, que el paquete de Entware no cambia). Después Grafana pide una contraseña nueva: elige una segura, porque
Grafana muestra todos los equipos y su tráfico.

El navegador advierte sobre el certificado autofirmado del router. Para quitar la
advertencia, `tools/make_grafana_cert.sh` crea en el equipo una CA privada que solo puede firmar para tu subred LAN y el
nombre del router (ambos leídos del router), instala en el router un certificado firmado por ella e indica qué archivo
de CA importar en el navegador. Después vuelve a desplegar para que Grafana lo cargue.

Alertas: las reglas de alerta quedan provisionadas, pero no hay ningún punto de contacto configurado. Agrega uno
(correo, Telegram, ntfy...) en Grafana > Alerting > Contact points para recibir avisos.

### Actualizar, desinstalar

- Actualizar: descarga los cambios del repositorio y vuelve a ejecutar `./deploy/deploy.sh` y
  `./deploy/deploy_console.sh`.
- Quitar la carpeta Console: `./deploy/deploy_console.sh --remove`.
- Quitar el resto: `sh /opt/share/asus-monitor/deploy/uninstall.sh` en el router. Conserva la configuración, las copias
  de seguridad, el historial de Prometheus y sus jobs.

## Scripts opcionales

Se instalan a mano en `/jffs/scripts` (siguen funcionando sin la unidad USB) y se enganchan en los
[user scripts](https://github.com/RMerl/asuswrt-merlin.ng/wiki/User-scripts) de Merlin: copia el script, hazlo
ejecutable (`chmod +x`) y agrega la línea al archivo del hook (si el archivo no existe, créalo con `#!/bin/sh` en la
primera línea y hazlo ejecutable también). Lee la cabecera de cada script antes de instalarlo.

| Script | Línea a agregar | Qué hace |
|---|---|---|
| `deploy/asus_dns_failover.sh` | `services-start`: `cru a asus_dns_failover "* * * * * /bin/sh /jffs/scripts/asus_dns_failover.sh check"`<br>`firewall-start`: `[ -x /jffs/scripts/asus_dns_failover.sh ] && /jffs/scripts/asus_dns_failover.sh reapply` | Cuando Pi-hole deja de responder, envía el DNS al dnsmasq del propio router hasta que Pi-hole vuelve. Necesita `PIHOLE_IP` en `config.env` (deploy.sh lo escribe en `/jffs/asus-monitor.env`). |
| `deploy/asus_guest_block.sh` | `firewall-start`: `[ -x /jffs/scripts/asus_guest_block.sh ] && /jffs/scripts/asus_guest_block.sh` | La red de invitados (`GUEST_IF`) solo puede usar DNS, DHCP, NTP y ping hacia el router. |
| `deploy/asus_local_ports.sh` | `firewall-start`: `[ -x /jffs/scripts/asus_local_ports.sh ] && /jffs/scripts/asus_local_ports.sh` | Un exporter de Pi-hole que siempre escucha en todas las interfaces queda accesible solo desde el router. |
| `deploy/jffs/asus_ssd_safe_stop.sh` | `services-stop`, después de la línea que detiene Entware: `/jffs/scripts/asus_ssd_safe_stop.sh` | Desmonta el SSD USB y le envía una parada limpia en reinicios y actualizaciones de firmware. |

### Pi-hole (opcional)

Este proyecto no instala Pi-hole. Cuando `pihole-FTL` corre en el router, el colector lee sus datos y se llenan las
páginas de DNS; sin él esas páginas quedan vacías y todo lo demás funciona.

Pi-hole puede correr en el propio router desde el repositorio de Entware de terceros
[jacklul/entware-pi-hole](https://github.com/jacklul/entware-pi-hole) (arquitecturas de Entware aarch64-3.10,
armv7-3.2 y x64-3.2). Sigue su página de la wiki
[Install on Asuswrt-Merlin](https://github.com/jacklul/entware-pi-hole/wiki/Install-on-Asuswrt%E2%80%90Merlin): agrega
el repositorio a `/opt/etc/opkg.conf` e instala el paquete `pi-hole` con `opkg`. Como referencia, en el router de
desarrollo (aarch64) la línea del repositorio es:

```
src/gz pi-hole https://jacklul.github.io/entware-pi-hole/aarch64-k3.10
```

En el router de desarrollo Pi-hole tiene su propia dirección LAN, que agrega a `br0` un pequeño script de arranque en
`/opt/etc/init.d` (no incluido aquí). Esa dirección es `PIHOLE_IP` en `config.env`, y la usa el script de failover de
DNS.

## Desarrollo

```sh
python3 -m unittest discover -s tests           # colector y generadores
python3 -m unittest discover -s tests/console   # generador de Console
python3 tools/build_dashboard.py && python3 tools/build_summary.py && python3 tools/build_sections.py
python3 tools/build_console.py
tools/console_harness/run.sh                    # todas las páginas de Console en Chromium headless, contra un router real
```

### Capturas sin datos personales

El harness puede servir los datos de un router real con los nombres reemplazados; así se hicieron las de
`docs/screenshots`:

```sh
# map.json: {"Nombre real de equipo o red": "Nombre ficticio", ...}
python3 tools/console_harness/server.py grafana/console/dashboards /tmp/queries.jsonl \
    --target admin@192.168.50.1 --http-port 18083 --anonymize map.json --dump-labels /tmp/labels.txt &
BASE=http://127.0.0.1:18083 PLAYWRIGHT_CORE=<ruta a playwright-core> CHROME=<ruta a chrome> \
    node tools/console_harness/shots.js docs/screenshots
```

`--anonymize` reemplaza las direcciones MAC (conserva la parte del fabricante), las IPv4 públicas (por `203.0.113.x`)
y cada texto del mapa. `--dump-labels` escribe los valores originales que vio, para encontrar nombres que aún faltan en
el mapa. Revisa cada imagen antes de publicarla.

## Solución de problemas

Empieza con `./deploy/deploy.sh --check`: lista lo que falta y el comando que lo instala.

**Las páginas están vacías o dicen "No data".**

1. Plugin: `ls /opt/var/lib/grafana/plugins` debe listar `marcusolsson-dynamictext-panel` (versión 5.x con Grafana 10
   u 11). Reinicia Grafana después de instalarlo.
2. Data source: Grafana > Connections > Data sources debe listar "ASUS Prometheus" (uid `asus-prometheus`). Los
   dashboards buscan ese uid; `install.sh` lo provisiona.
3. Targets de Prometheus, en el router:
   `wget -qO- http://127.0.0.1:9090/api/v1/targets | grep -o '"health":"[a-z]*"' | sort | uniq -c`.
   Todos los targets deben estar `up`.
4. Colector: `cru l | grep asus_exporter` muestra el job, `ls -lL /opt/var/lib/node_exporter/textfile/asus_router.prom`
   debe mostrar una hora del último minuto (`-L` porque el archivo puede ser un enlace a una copia en RAM) y
   `tail /opt/var/log/asus_exporter.log` muestra los errores.

**Una sección está vacía y el resto funciona.** Cada fuente de datos se lee por separado. En Grafana Explore, la
consulta `asus_router_collector_source_up == 0` indica qué fuentes fallaron. Ejecuta el colector a mano para ver por qué:

```sh
/opt/bin/python3 /opt/bin/asus_exporter.py --stdout --verbose | /opt/bin/promtool check metrics
```

Códigos de salida del colector: `0` todas las fuentes leídas, `1` algunas fuentes fallaron (las métricas se escriben
igual), `2` no hay datos utilizables (se conserva el archivo de métricas anterior), `3` otra ejecución tiene el bloqueo
(la del cron de este minuto), `64` error en `/opt/etc/asus_exporter.conf`.

**Grafana o Prometheus no vuelve a arrancar después de instalar.** `install.sh` restaura el archivo anterior y reinicia
el servicio por sí solo; las copias quedan en `/opt/share/asus-monitor/backup/<hora>/`. El log de Grafana es
`/opt/var/log/grafana/grafana.log`.

**Al router le falta memoria.** `free` muestra el total y `top` los procesos que la usan. Console agrega dos jobs
rápidos de Prometheus (`node_live` cada 5 s, `node_rt` cada 2 s) para las gráficas en tiempo real;
`./deploy/deploy_console.sh --remove` quita la carpeta Console y esos dos jobs. La retención se define en
`deploy/install.sh` (`PROM_RETENTION_TIME`, `PROM_RETENTION_SIZE`).

## Estado

Proyecto personal funcional, publicado como referencia. Límites conocidos:

- **Se espera una sola unidad USB con la etiqueta `asus`** (montada en `/tmp/mnt/asus`, primer disco USB `sda`): ver
  el [paso 2](#2-unidad-usb-entware-y-swap).
- **Probado en un solo router** (RT-BE92U). Los nombres de interfaces (WAN `eth0`, LAN `eth1`, radios `wl0`..`wl2`,
  `br0`, bridge de invitados `br57`), la distribución de puertos y las bandas de radio corresponden a ese modelo.
- **Todavía no se probó una instalación desde cero con este repositorio**: el instalador se desarrolló en un router que
  ya tenía el stack.
- **Memoria**: en el RT-BE92U (1 GB de RAM) el router queda cerca de 74% de memoria usada con todo el stack.
- **Estimación de vida útil del SSD**: las cifras de "vida nominal" de las páginas de almacenamiento usan la del disco
  de desarrollo (Kingston NV2 500 GB, 160 TB escritos: `SSD_TBW` y `SSD_TBW_NOTE` en `tools/build_sections.py`). Con otro disco, pon
  ahí el TBW nominal de tu disco (de su hoja de datos) y vuelve a desplegar, o guíate por el contador de desgaste del
  propio disco (SMART "Percentage Used"), que muestran las mismas páginas.
- **Los comentarios y parte de la documentación** están en parte en español.

## Licencia

Copyright (C) 2026 [RavenAsakura](https://github.com/RavenAsakura)

Este programa es software libre: puedes redistribuirlo y/o modificarlo según los términos de la Licencia Pública
General de GNU publicada por la Free Software Foundation, versión 3 de la licencia o (a tu elección) cualquier versión
posterior. Se distribuye con la esperanza de que sea útil, pero SIN NINGUNA GARANTÍA; ni siquiera la garantía implícita
de COMERCIABILIDAD o IDONEIDAD PARA UN PROPÓSITO PARTICULAR. El texto completo, en inglés, está en [LICENSE](LICENSE);
es la única versión con validez legal.

En resumen: puedes usarlo, estudiarlo, modificarlo y compartirlo. Si distribuyes el programa o una versión modificada,
debes conservar este aviso de copyright y publicar el código fuente con la misma licencia.

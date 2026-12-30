# Prueba en navegador de la carpeta Console

Recorre las 11 páginas, las 6 pestañas de Insights y 3 paneles laterales (cliente, router, radio) en Chromium headless,
con datos reales del router y sin sesión de Grafana. Solo lectura en el router.

```sh
tools/console_harness/run.sh            # salida en tools/console_harness/out (ignorada por Git)
```

- `server.py` sirve el código `afterRender` de cada dashboard en `/d/console-<página>` y responde el proxy de Prometheus
  de Grafana y la API de reglas de alerta por SSH (`wget` a 127.0.0.1:9090 y `grafana.db` abierto en modo `ro`).
  Limita a 4 sesiones SSH simultáneas con 3 reintentos, porque dropbear corta parte de una ráfaga de sesiones.
- `crawl.js` guarda por vista una captura (`.png`), el texto visible (`.txt`) y `report.json`.
- `run.sh` resume vistas con error, consultas fallidas y consultas vacías, y sale con 1 si hubo vistas o consultas con error.

Variables: `PLAYWRIGHT_CORE` (ruta a playwright-core), `CHROME` (binario de Chromium), `TARGET` (`user@host`),
`SSH_PORT`, `HTTP_PORT`.

Consultas vacías esperadas hoy (2026-12-30): mensajes RATE_LIMIT/LOAD de Pi-hole, port forwards, clientes por cable,
reinicios en los últimos 5 min y `prometheus_build_info` (descartada por relabel; la página usa `status/buildinfo`).

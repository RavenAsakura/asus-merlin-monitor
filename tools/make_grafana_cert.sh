#!/bin/sh
# Certificate for Grafana (https://<router>:3000) and the speed test service (:9620), signed by a private CA that
# can ONLY sign for the LAN (name constraints: the router's LAN subnet and host name, read from its nvram). Trusting this CA in the
# browser cannot be abused to impersonate any other site. The CA private key stays on this PC
# (~/.local/share/asus-grafana-ca, mode 700) and never goes to the router or the repository.
#   tools/make_grafana_cert.sh            create the CA if missing, issue a server cert, install it on the router
#   Then deploy (./deploy/deploy.sh) so Grafana and the speed test service load it.
# Renew: run it again before the date it prints (the CA is reused, the browser keeps trusting it).
set -eu
CA_DIR="${ASUS_CA_DIR:-$HOME/.local/share/asus-grafana-ca}"
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if [ -f "$ROOT/config.env" ]; then . "$ROOT/config.env"; fi
ROUTER="${ROUTER:-admin@192.168.50.1}"
SSH_PORT="${SSH_PORT:-22}"
# The router's LAN address, netmask and host name (nvram), and the LAN network for the CA's name constraints.
set -- $(ssh -p "$SSH_PORT" -o BatchMode=yes "$ROUTER" 'nvram get lan_ipaddr; nvram get lan_netmask; nvram get lan_hostname')
LAN_IP=$1; LAN_MASK=$2; HOST=$(echo "${3:-router}" | tr 'A-Z' 'a-z')
LAN_NET=$(awk -v ip="$LAN_IP" -v m="$LAN_MASK" 'BEGIN { split(ip, a, "."); split(m, b, ".")
    for (i = 1; i <= 4; i++) { x = a[i]; y = b[i]; r = 0; p = 128
        while (p >= 1) { if (int(x / p) % 2 && int(y / p) % 2) r += p; p /= 2 }
        printf "%s%d", (i > 1 ? "." : ""), r } }')
SAN="IP:$LAN_IP${PIHOLE_IP:+, IP:$PIHOLE_IP}, DNS:$HOST"
echo "router $HOST $LAN_IP, LAN $LAN_NET/$LAN_MASK, certificate names: $SAN"
DAYS=825
mkdir -p "$CA_DIR"; chmod 700 "$CA_DIR"
cd "$CA_DIR"
if [ ! -s ca.key ]; then
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out ca.key
  chmod 600 ca.key
  cat > ca.cnf <<CNF
[req]
distinguished_name = dn
prompt = no
x509_extensions = v3
[dn]
CN = $HOST LAN CA ($LAN_NET/$LAN_MASK only)
O = Home network
[v3]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
nameConstraints = critical, permitted;IP:$LAN_NET/$LAN_MASK, permitted;DNS:$HOST, permitted;DNS:.$HOST
CNF
  openssl req -x509 -new -key ca.key -sha256 -days 3650 -config ca.cnf -out ca.crt
  echo "new CA: $CA_DIR/ca.crt"
fi
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out grafana.key
chmod 600 grafana.key
cat > srv.cnf <<CNF
[req]
distinguished_name = dn
prompt = no
[dn]
CN = $HOST
[v3]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = $SAN
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
CNF
openssl req -new -key grafana.key -config srv.cnf -out grafana.csr
openssl x509 -req -in grafana.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days $DAYS -sha256 \
  -extfile srv.cnf -extensions v3 -out grafana.crt
openssl verify -CAfile ca.crt grafana.crt
cat grafana.crt ca.crt > grafana-chain.crt
ssh -p "$SSH_PORT" -o BatchMode=yes "$ROUTER" 'mkdir -p /jffs/ssl && chmod 700 /jffs/ssl'
scp -P "$SSH_PORT" -q grafana-chain.crt "$ROUTER:/jffs/ssl/grafana.crt"
scp -P "$SSH_PORT" -q grafana.key "$ROUTER:/jffs/ssl/grafana.key"
ssh -p "$SSH_PORT" -o BatchMode=yes "$ROUTER" 'chmod 644 /jffs/ssl/grafana.crt; chmod 600 /jffs/ssl/grafana.key'
rm -f grafana.csr
echo "installed on the router: /jffs/ssl/grafana.crt (+ .key). Valid until: $(openssl x509 -in grafana.crt -noout -enddate | cut -d= -f2)"
echo "browser: import $CA_DIR/ca.crt as a trusted certificate authority (websites)"

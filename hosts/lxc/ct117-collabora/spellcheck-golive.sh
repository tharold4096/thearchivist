#!/usr/bin/env bash
# Turn on spelling (Hunspell dictionaries) and grammar (LanguageTool) in Collabora.
# Run as root on thearchivist (the Proxmox host) when nobody is editing a document:
# step 4 restarts coolwsd, which drops open editing sessions.
#
# Already done on 2026-12-03, without touching coolwsd:
#   - snapshot pre-languagetool on CT 117
#   - openjdk-21-jre-headless + LanguageTool 6.6 in /opt/LanguageTool-6.6
#     (zip sha256 53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631)
#   - languagetool.service listening on :8081 (see languagetool/ in this folder)
#
# Rollback: restore /etc/caddy/Caddyfile.bak-<stamp> on CT 103 and reload Caddy,
#           restore /root/coolwsd.xml.bak-<stamp> on CT 117 and restart coolwsd,
#           or `pct rollback 117 pre-languagetool` (also drops the LanguageTool install).
set -euo pipefail

STAMP=$(date +%Y%m%d-%H%M)
LT_URL=https://collabora.home.arpa/languagetool/v2

echo "== 0. CT 117 must resolve collabora.home.arpa to Caddy, not to itself"
# Proxmox writes "<ip> <fqdn> <hostname>" into the CT's /etc/hosts, which pointed
# collabora.home.arpa at 192.168.10.217 (nothing on :443). Fixed 2026-12-03 by keeping
# only the short name and creating /etc/.pve-ignore.hosts so Proxmox leaves it alone.
resolved=$(pct exec 117 -- getent hosts collabora.home.arpa | awk '{print $1}')
if [ "$resolved" != "192.168.10.201" ]; then
  echo "collabora.home.arpa resolves to '$resolved' in CT 117; fix /etc/hosts there first" >&2
  exit 1
fi

echo "== 1. Caddy (CT 103): route /languagetool/* on collabora.home.arpa to LanguageTool"
pct exec 103 -- cp -p /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak-$STAMP"
if ! pct exec 103 -- grep -q 'handle_path /languagetool/\*' /etc/caddy/Caddyfile; then
  pct exec 103 -- python3 - <<'PY'
import pathlib, sys
p = pathlib.Path("/etc/caddy/Caddyfile")
old = "collabora.home.arpa {\n   reverse_proxy 192.168.10.217:9980\n}\n"
new = """collabora.home.arpa {
   # LanguageTool on CT 117 (grammar checker for coolwsd); prefix stripped -> /v2/...
   handle_path /languagetool/* {
      reverse_proxy 192.168.10.217:8081
   }
   handle {
      reverse_proxy 192.168.10.217:9980
   }
}
"""
s = p.read_text()
if s.count(old) != 1:
    sys.exit("collabora.home.arpa block not found exactly once; edit by hand")
p.write_text(s.replace(old, new))
PY
fi
pct exec 103 -- caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
pct exec 103 -- systemctl reload caddy
sleep 2
# Through Caddy, from CT 117, with TLS verified against the Caddy root
pct exec 117 -- curl -fsS "$LT_URL/languages" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)), "languages via Caddy")'
pct exec 117 -- curl -fsS -o /dev/null -w 'coolwsd root via Caddy: %{http_code}\n' https://collabora.home.arpa/

echo "== 2. Dictionaries (CT 117)"
# The apt hook /etc/apt/apt.conf.d/25coolwsd rebuilds /opt/cool/systemplate afterwards.
pct exec 117 -- env DEBIAN_FRONTEND=noninteractive apt-get install -y collaboraoffice-dict-en
pct exec 117 -- ls /opt/collaboraoffice/share/dictionaries/dict-en/ | grep -E '^en_(US|GB|CA)\.dic$'

echo "== 3. coolwsd config (CT 117)"
pct exec 117 -- cp -p /etc/coolwsd/coolwsd.xml "/root/coolwsd.xml.bak-$STAMP"
# Load only the dictionaries that are installed (the default list names ten languages
# with nothing behind them, which logs "can't open ..." at every start).
pct exec 117 -- coolconfig set allowed_languages "en_US en_GB en_CA"
pct exec 117 -- coolconfig set languagetool.enabled true
pct exec 117 -- coolconfig set languagetool.base_url "$LT_URL"
pct exec 117 -- grep -E '<allowed_languages|<enabled .*Remote Spell|<base_url .*HTTPS endpoint' /etc/coolwsd/coolwsd.xml

echo "== 4. Restart coolwsd (drops open editing sessions)"
pct exec 117 -- systemctl restart coolwsd
for _ in $(seq 1 30); do
  pct exec 117 -- curl -fsS -o /dev/null http://localhost:9980/hosting/discovery && break
  sleep 2
done
pct exec 117 -- systemctl is-active coolwsd languagetool
pct exec 117 -- bash -c "journalctl -u coolwsd --since '-2 min' --no-pager | grep -iE \"can't open|languagetool|dictionar\" | grep -v TRC | tail -10 || true"
echo
echo "Now open a .docx in Nextcloud, type 'This are a sentense.' and check:"
echo "  red underline on 'sentense' (spelling), blue on 'This are' (LanguageTool grammar);"
echo "  Tools > Automatic Spell Checking is ticked; right-click offers suggestions."

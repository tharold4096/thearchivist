---
title: ct117-collabora — In-browser office editor for Nextcloud
date: 2026-11-30
type: host
status: running
hosts: [ct117-collabora]
tags: [lxc, collabora, nextcloud, office, wopi, languagetool, spellcheck]
summary: >-
  Collabora Online (CODE) server that lets Nextcloud open and co-edit documents,
  spreadsheets and presentations in the browser, LAN-only behind Caddy.
verified: 2026-12-03
open: 6
---

# ct117-collabora

> Runs Collabora Online Development Edition (CODE), the editor behind Nextcloud's Docs/Sheets/Slides. When it's down, files in [vm105-nextcloud](../../vm/vm105-nextcloud/README.md) still sync and download, but nothing opens in the browser.

## At a glance

| | |
|---|---|
| **Kind** | LXC (unprivileged, `nesting=1`) |
| **Runs on** | [thearchivist](../../physical/thearchivist/README.md) (Proxmox CT 117) |
| **OS** | Debian 13 |
| **App** | `coolwsd 26.04.6.2-1` + `code-brand`, from Collabora's `CODE-deb` apt repo. Also LanguageTool 6.6 (grammar checker, `languagetool.service` on :8081) on OpenJDK 21 |
| **Address** | 192.168.10.217/24 (static), gateway 192.168.10.1, DNS 192.168.10.1 |
| **Resources** | 6 cores · 4 GiB RAM (raised from 2 cores / 2 GiB on 2026-12-02, which cleared the admin console's "insufficient hardware resources" warning: coolwsd wants 4 threads per document) · 512 MiB swap · 8 GB disk (`local-lvm`, 20% used) |
| **Web UI** | `https://collabora.home.arpa` via Caddy. There is no UI at the root, which just returns `OK`. Admin console: `https://collabora.home.arpa/browser/dist/admin/admin.html` (user `admin`, password in Vaultwarden) |
| **Boot** | onboot yes |
| **Monitored by** | **nothing yet** |
| **Backed up by** | vzdump → [Ambry](../../physical/ambry/README.md) nightly 21:00 (the job covers all guests except 150, 210, 211) |

## How it fits together

```text
Browser ── https://nextcloud.home.arpa ──► Caddy ──► Nextcloud VM 105      (page that embeds the editor)
Browser ── https://collabora.home.arpa ──► Caddy CT 103 (.201) ──► http://192.168.10.217:9980  coolwsd
Nextcloud VM 105 ── https://collabora.home.arpa ──► Caddy ──► coolwsd       (fetches /hosting/discovery)
coolwsd kit ── https://collabora.home.arpa/languagetool/v2 ──► Caddy ──► :8081 LanguageTool  (grammar; prefix stripped)
coolwsd ── https://nextcloud.home.arpa ──► Caddy ──► Nextcloud             (WOPI callbacks: load/save)
```

- **Spelling and grammar.** Spelling uses the local Hunspell dictionaries from `collaboraoffice-dict-*` (English only: `en_US en_GB en_CA` in `allowed_languages`). Grammar goes to LanguageTool in this same CT. coolwsd accepts only an `https://` LanguageTool URL, so the checker is reached through Caddy at `https://collabora.home.arpa/languagetool/v2`, which needs no extra DNS name. Document text never leaves the LAN.
- CT 117's `/etc/hosts` maps only the short name `collabora` to .217. Proxmox's default line also mapped `collabora.home.arpa` there, so coolwsd's calls to the LanguageTool route hit the CT itself. `/etc/.pve-ignore.hosts` stops Proxmox rewriting the file.
- Caddy terminates TLS with the lab's internal CA. coolwsd runs plain HTTP (`ssl.enable=false`) but advertises `https://` URLs (`ssl.termination=true`).
- Every hop uses a `home.arpa` name through Caddy. VM 105 and CT 117 both trust the Caddy root CA, and coolwsd verifies the callback's TLS (`ssl_verification=true`).
- coolwsd accepts exactly one WOPI host, `https://nextcloud.home.arpa:443` (`alias_groups mode="groups"`). Nextcloud accepts WOPI requests only from `192.168.10.217` (`richdocuments wopi_allowlist`). That works behind Caddy because Nextcloud's `trusted_proxies` includes 192.168.10.201, so it reads the client address from `X-Forwarded-For`.
- coolwsd's CSP names `https://nextcloud.home.arpa` in `frame-ancestors`; without that the browser refuses to show the editor.
- The original design (2026-11-30, earlier) called back to `http://192.168.10.152` directly. That stopped working when Nextcloud moved behind Caddy and Apache began redirecting :80 → :443. See the [writeup](../../../docs/writeups/builds/2026-11-30-collabora-online.md).

## Ports

Read live with `ss -tlnp` on 2026-11-30:

| Port | Proto | Service | Bound to | Reachable from |
|---|---|---|---|---|
| 22 | tcp | sshd | all | LAN |
| 9980 | tcp | coolwsd (plain HTTP) | all | LAN; meant to be used only through Caddy |
| 8081 | tcp | LanguageTool (`java`, plain HTTP, added 2026-12-03) | all | LAN; meant to be used only through Caddy |
| 25 | tcp | Postfix (Debian default) | localhost | local only |

## Depends on / depended on by

- **Needs:** [sentrygate](../../physical/sentrygate/README.md) (DNS, gateway, Unbound override `collabora.home.arpa → 192.168.10.201`), [ct103-caddy](../ct103-caddy/README.md) (TLS front end for both directions, and its root CA), [vm105-nextcloud](../../vm/vm105-nextcloud/README.md) (WOPI host; documents live there)
- **Needed by:** [vm105-nextcloud](../../vm/vm105-nextcloud/README.md) for in-browser editing

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`caddy-collabora.caddyfile`](caddy-collabora.caddyfile) | appended to `/etc/caddy/Caddyfile` on CT 103 | `collabora.home.arpa` → `192.168.10.217:9980` |
| [`coolwsd.xml.excerpt`](coolwsd.xml.excerpt) | `/etc/coolwsd/coolwsd.xml` (excerpt only) | SSL off with termination on, callback TLS verification, the CSP `frame-ancestors` and the single allowed WOPI host. The full file holds the admin password hash, so it isn't committed. |
| [`languagetool/languagetool.service`](languagetool/languagetool.service) | `/etc/systemd/system/languagetool.service` | LanguageTool server on :8081; heap 1 GiB, `MemoryMax=1536M`, `CPUWeight=50` so it can't starve coolwsd |
| [`languagetool/server.properties`](languagetool/server.properties) | `/etc/languagetool/server.properties` | Cache, text-length and thread limits |
| [`spellcheck-golive.sh`](spellcheck-golive.sh) | run on thearchivist | Caddy route, dictionaries, coolwsd config, coolwsd restart |
| — | `/usr/local/share/ca-certificates/caddy-local-root-2026.crt` | The Caddy root CA ("Caddy Local Authority - 2026 ECC Root"), so coolwsd can verify `https://nextcloud.home.arpa` |

## Operating it

```sh
# From thearchivist
pct exec 117 -- systemctl status coolwsd
pct exec 117 -- journalctl -u coolwsd -n 50 --no-pager
pct exec 117 -- systemctl restart coolwsd        # drops open editing sessions
pct exec 117 -- systemctl status languagetool    # grammar checker; restarting it doesn't drop sessions

# Is LanguageTool answering? (directly, then the way coolwsd reaches it)
pct exec 117 -- curl -s --data 'language=en-US&text=This are wrong.' http://127.0.0.1:8081/v2/check | head -c 300
pct exec 117 -- curl -s https://collabora.home.arpa/languagetool/v2/languages | head -c 100

# Health checks
pct exec 117 -- curl -s http://localhost:9980/hosting/discovery | head -3
curl -s https://collabora.home.arpa/hosting/discovery | grep -o 'urlsrc="[^"]*"' | head -1
#   must start with urlsrc="https://collabora.home.arpa/"

# Nextcloud side (VM 105, as root)
sudo -u www-data php /var/www/nextcloud/occ richdocuments:activate-config \
  --wopi-url=https://collabora.home.arpa --callback-url=https://nextcloud.home.arpa

# Is the browser allowed to embed the editor?
curl -s -D - -o /dev/null https://collabora.home.arpa/browser/x/cool.html | grep -io 'frame-ancestors[^;]*'

# Config edits: back up first, then use coolconfig or edit and restart
pct exec 117 -- cp -p /etc/coolwsd/coolwsd.xml /root/coolwsd.xml.bak-$(date +%Y%m%d)
pct exec 117 -- coolconfig set <key> <value>
pct exec 117 -- coolconfig set-admin-password
```

Snapshots: `pre-config` (packages installed, unconfigured) → `collabora-working` (http callback design, superseded) → `pre-callback-caddy` → **`collabora-working-v2`** (open and save verified) → `pre-agents-2026-12-01` → `pre-languagetool` (2026-12-03, before Java, LanguageTool and dictionaries).

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `activate-config` can't fetch discovery | VM 105 lacks the Caddy CA (system store **and** `occ security:certificates`), or the DNS override is missing |
| "Document loading failed. Failed to load Nextcloud Office" with nothing in either log | The browser refused to frame the editor. The page's origin (e.g. `https://nextcloud.home.arpa`) isn't in coolwsd's `frame-ancestors`. Check the header (see above) and the browser console. |
| "Unauthorized WOPI host" | `alias_groups` host doesn't exactly match `https://nextcloud.home.arpa:443` |
| Editor blank or spinning | `urlsrc` isn't https/hostname, or the browser doesn't trust the Caddy CA |
| Load or save fails with a TLS error in `journalctl -u coolwsd` | CT 117 lost the Caddy root CA, or Caddy's root rotated |
| Save fails, "access denied" | `wopi_allowlist` doesn't match 192.168.10.217, or `trusted_proxies` no longer includes 192.168.10.201 |
| No red underlines at all | No `collaboraoffice-dict-*` package is installed, or its language isn't in `allowed_languages`. coolwsd loads dictionaries only at start, so restart it after installing one. `journalctl -u coolwsd \| grep "can't open"` lists the missing ones. |
| Spelling works but no grammar underlines | `languagetool.service` is down, the Caddy `/languagetool/*` route is missing, or `languagetool.enabled` is false. coolwsd ignores an `http://` base URL. |
| `collabora.home.arpa` shows only `OK` | Normal. That's coolwsd's root health response. Open documents from Nextcloud. |

## History

| Date | Type | Writeup |
|---|---|---|
| 2026-11-30 | build | [Collabora Online for Nextcloud](../../../docs/writeups/builds/2026-11-30-collabora-online.md) |
| 2026-12-03 | build | [Spelling and grammar checking (Hunspell + LanguageTool)](../../../docs/writeups/builds/2026-12-03-collabora-spellcheck-languagetool.md) |

## Known issues / follow-ups

- [ ] **Not monitored.** Enroll the Checkmk agent and a Wazuh agent like the other LXCs, then set `monitored` in `inventory.yml`.
- [x] **Not in `homelab-update`.** Done 2026-12-18 (dry run clean, `wazuh-agent` hold checked). Add `117` to `LXC_IDS` in [`homelab-update`](../../physical/thearchivist/homelab-update/homelab-update) so the Collabora repo gets weekly updates.
- [ ] **Family phones and other browsers need the Caddy root CA** ("Caddy Local Authority - 2026 ECC Root") installed before the editor frame will load.
- [ ] **Port 9980 is open to the whole LAN.** Optionally restrict it to Caddy (.201) with an nftables rule in the CT.
- [x] **Spellcheck go-live.** Done 2026-12-03 with [`spellcheck-golive.sh`](spellcheck-golive.sh). Spelling and grammar confirmed in the browser.
- [ ] **LanguageTool isn't updated by apt or `homelab-update`.** Check languagetool.org/download a few times a year: unzip the new version beside the old one, repoint `/opt/languagetool`, then `systemctl restart languagetool`.
- [ ] **Port 8081 (LanguageTool) is open to the whole LAN**, like 9980. Restrict both to Caddy (.201) and localhost in the same nftables rule.
- [ ] **Root URL shows only `OK`.** Optional: add `redir / /browser/dist/admin/admin.html` to the Caddy route.

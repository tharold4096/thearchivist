---
title: Spelling and grammar checking in Collabora (Hunspell + self-hosted LanguageTool)
date: 2026-12-03
type: build
status: complete
hosts: [ct117-collabora, ct103-caddy]
tags: [collabora, nextcloud, languagetool, spellcheck, caddy]
summary: >-
  Spellcheck in Nextcloud's editor had never worked because CT 117 had no dictionaries at all.
  Installed the English Hunspell dictionaries and ran a self-hosted LanguageTool server in the
  same container, reached through Caddy, so documents get spelling and grammar underlines
  without any text leaving the LAN.
verified: 2026-12-03
open: 2
---

# Spelling and grammar checking in Collabora (Hunspell + self-hosted LanguageTool)

## At a glance

| | |
|---|---|
| **Goal** | Working spellcheck, plus grammar checking, in documents opened from Nextcloud |
| **Stack** | `collaboraoffice-dict-en` (Hunspell) in coolwsd. LanguageTool 6.6 on OpenJDK 21 as `languagetool.service`. Caddy path route |
| **Hosts** | ct117-collabora (192.168.10.217), ct103-caddy (192.168.10.201) |
| **Entry points** | `https://collabora.home.arpa/languagetool/v2` (Caddy → `192.168.10.217:8081`) |
| **Result** | Red spelling and grammar underlines in Writer, confirmed in the browser 2026-12-03. LanguageTool uses about 430 MiB under a 1.5 GiB cap |
| **Config** | [`hosts/lxc/ct117-collabora/`](../../../hosts/lxc/ct117-collabora/): `languagetool/`, `coolwsd.xml.excerpt`, `caddy-collabora.caddyfile`, `spellcheck-golive.sh` |

## Context

Nothing was ever underlined in the browser editor. CT 117 had **no dictionary packages installed**: `dpkg -l` showed no `collaboraoffice-dict-*` and there was no `/usr/share/hunspell`. Yet `allowed_languages` still held the default ten languages, so every coolwsd start logged errors like:

```text
es-ES Error - can't open /opt/collaboraoffice/program/../share/dictionaries/dict-es/th_es_v2.idx ...
```

Spelling only needs the dictionary packages. Grammar needs a checker service. Collabora supports LanguageTool, Duden and Grammalecte as remote checkers. A self-hosted LanguageTool keeps document text on the LAN, where the cloud API would not.

## Design

```text
coolwsd kit (CT 117) ── https://collabora.home.arpa/languagetool/v2/check
      └──► Caddy CT 103 (.201)  handle_path /languagetool/*  ──► 192.168.10.217:8081  LanguageTool
coolwsd kit ── Hunspell en_US / en_GB / en_CA  (/opt/collaboraoffice/share/dictionaries/dict-en)
```

- **Same container as Collabora** (Tobias's call). CT 117 had just been raised to 6 cores and 4 GiB and sat at about 300 MiB used. That avoided a new CT, a new IP and more space on `local-lvm`, which is already tight. LanguageTool runs with `-Xmx1024m`, `MemoryMax=1536M`, `CPUWeight=50` and `Nice=5`, so it can't starve coolwsd.
- **HTTPS through Caddy, as a path on the existing name.** coolwsd ignores an `http://` `base_url`, so the checker has to be reached over HTTPS. A `handle_path /languagetool/*` on `collabora.home.arpa` needs no new DNS override on Sentry (Unbound reloads are what hang the DNSBL bridge) and reuses the Caddy root that the kit jail already trusts. The kits share the CT's network namespace, which was confirmed by comparing `/proc/<pid>/ns/net`.
- **Turned down:** a separate LanguageTool LXC (more disk and another host to patch), the LanguageTool cloud API (sends document text off-site), and LanguageTool's built-in HTTPS with a self-signed cert (one more CA to manage).
- **English only** (`en_US en_GB en_CA`). Each language in `allowed_languages` costs startup time.

## What was built

1. Snapshot `pre-languagetool` on CT 117.
2. `openjdk-21-jre-headless` and `unzip` installed with `/etc/apt/apt.conf.d/25coolwsd` parked, so the coolwsd systemplate wasn't rebuilt under a live editing session. The hook was restored afterwards.
3. LanguageTool 6.6 unpacked to `/opt/LanguageTool-6.6`, symlinked from `/opt/languagetool`. The project publishes no checksum, so this is the SHA-256 of the zip downloaded over HTTPS: `53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631`.
4. [`languagetool.service`](../../../hosts/lxc/ct117-collabora/languagetool/languagetool.service) and [`server.properties`](../../../hosts/lxc/ct117-collabora/languagetool/server.properties) run it as the system user `languagetool` on :8081.
5. [`spellcheck-golive.sh`](../../../hosts/lxc/ct117-collabora/spellcheck-golive.sh), run in a quiet window:
   - added the Caddy route and reloaded Caddy;
   - installed `collaboraoffice-dict-en`;
   - set `allowed_languages`, `languagetool.enabled` and `languagetool.base_url`;
   - restarted coolwsd.

## Issues hit

- **Symptom:** First go-live run: `curl: (7) Failed to connect to collabora.home.arpa port 443` from inside CT 117, even though Caddy was healthy.
  **Cause:** Proxmox writes `192.168.10.217 collabora.home.arpa collabora` into the CT's `/etc/hosts`, so inside CT 117 its own public name pointed at itself, where nothing listens on 443. The kit jail copies `/etc/hosts`, so LanguageTool calls would have failed the same way.
  **Fix:** Changed the line to `192.168.10.217 collabora`, created `/etc/.pve-ignore.hosts` so Proxmox leaves the file alone, and kept a backup at `/root/hosts.bak-20261203`. The script now checks this as step 0.
- **Symptom:** Second run stopped after installing the dictionaries: `ls: cannot access '/opt/collaboraoffice/share/extensions/'`.
  **Cause:** The script was wrong. The dictionaries install to `share/dictionaries/dict-en/`.
  **Fix:** Corrected the check. The script is idempotent, so the third run completed.

## Verification

```text
$ curl -s --data 'language=en-US&text=This are a sentense with mistake.' http://127.0.0.1:8081/v2/check
THIS_NNS | The singular demonstrative pronoun 'this' does not agree with the plural verb 'are'.
PLURAL_VERB_AFTER_THIS | The verb 'are' is plural. Did you mean: "is"?
MORFOLOGIK_RULE_EN_US | Possible spelling mistake found.

$ pct exec 117 -- curl -s https://collabora.home.arpa/languagetool/v2/languages   # TLS verified
60 languages via Caddy

$ grep live config (CT 117, after restart)
<allowed_languages>en_US en_GB en_CA
<enabled type="bool">true</enabled>          (languagetool)
<base_url>https://collabora.home.arpa/languagetool/v2
journalctl -u coolwsd --since -30min | grep -c "can't open"   → 0
systemctl is-active coolwsd languagetool                      → active active
```

In the browser (Nextcloud → .docx), Tobias confirmed on 2026-12-03 that both spelling and grammar underlines appear.

**Rollback:** `/root/coolwsd.xml.bak-20261203-1414` and `systemctl restart coolwsd` on CT 117. `/etc/caddy/Caddyfile.bak-<stamp>` and `systemctl reload caddy` on CT 103. Or `pct rollback 117 pre-languagetool`.

## Follow-ups

- [ ] **Port 8081 is open to the whole LAN** (like 9980). Restrict both to Caddy (.201) and localhost with nftables in CT 117.
- [ ] **LanguageTool isn't updated by apt or `homelab-update`.** Check [languagetool.org/download](https://languagetool.org/download/) a few times a year. To update: unzip the new version beside the old one, repoint `/opt/languagetool`, then `systemctl restart languagetool` (this doesn't drop editing sessions).

## Lessons

- An LXC's `/etc/hosts` maps its own FQDN to its own IP. Any service that calls back to itself through a reverse proxy by that name needs the mapping removed (and `/etc/.pve-ignore.hosts` set).
- Collabora's apt hook rebuilds the systemplate after **every** apt run on the CT, not only coolwsd upgrades. Park it to install unrelated packages under live sessions.

## Resume line

- Added spelling and grammar checking to a self-hosted Collabora/Nextcloud office suite by co-locating a resource-capped LanguageTool server behind the existing Caddy TLS proxy, so no document text leaves the LAN.

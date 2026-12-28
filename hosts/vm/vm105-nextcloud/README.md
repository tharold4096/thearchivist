---
title: "vm105-nextcloud — Self-hosted drive and office suite"
date: 2026-11-30
type: host
status: running
hosts: [vm105-nextcloud]
tags: [vm, nextcloud, turnkey]
summary: "Nextcloud 34 (TurnKey Linux appliance), branded The Archivist — family drive, aiming to replace Google Drive/Docs, kept LAN-only"
verified: 2026-11-30
open: 8
---

# vm105-nextcloud

> Self-hosted file sync and sharing (Nextcloud, branded **The Archivist**) for the family, aiming to replace Google Drive. An in-browser office suite (Collabora, in its own container) is planned. The box is kept LAN-only. When it's down, family files can't be reached from phones or the web, but nothing else in the lab depends on it.

## At a glance

| | |
|---|---|
| **Role** | Family drive (Nextcloud), with Docs/Sheets/Slides via a separate Collabora container to come |
| **Kind** | Virtual machine (VM 105, `nextcloud-vm`, created with the community-scripts helper) |
| **Runs on** | [thearchivist](../../physical/thearchivist/README.md) |
| **OS** | TurnKey Linux Nextcloud 19.0 on Debian 13.6 (trixie) |
| **App** | Nextcloud 34.0.6 (`occ status`, 2026-11-30; upgraded from 34.0.0.12 the same day) |
| **Address** | 192.168.10.152 (DHCP lease, **inside the .100–.200 pool**; reservation pending) |
| **Resources** | 8 cores (`cpu: host`, raised from 2 on 2026-12-02) · 16 GiB RAM (from 2 GiB) · 10 GB root (`local-lvm`) · 200 GB data disk (`archive`, qcow2) |
| **Web UI** | <https://nextcloud.home.arpa> via [ct103-caddy](../../lxc/ct103-caddy/README.md). `https://192.168.10.152` still works directly |
| **Boot** | on boot (`onboot: 1`) |
| **Monitored by** | Checkmk agent (TLS, pull) · Wazuh agent `022` (group `lxc-data`), since 2026-12-18 |
| **Backed up by** | vzdump → [Ambry](../../physical/ambry/README.md) nightly 21:00 (confirmed 2026-12-18) |

## Layout on disk

Read live on 2026-11-30:

| Path | Owner | Mode | Notes |
|---|---|---|---|
| `/var/www/nextcloud` (code) | root:root | 755 | Read-only to the web server, as TurnKey set it up. Keep it that way. This is why upgrades use the tarball method (see Operating it) |
| `/var/www/nextcloud/apps` | root:root | 755 | Built-in apps, `writable: false` |
| `/var/www/nextcloud/custom_apps` | www-data | 755 | Manually installed apps (`writable: true`). Holds `integration_immich` (disabled) |
| `/var/www/nextcloud/config/` | www-data | — | Changed from root on 2026-11-30 (see Decisions) |
| `/var/www/nextcloud-data` | www-data | 770 | `datadirectory`, on `/dev/sdb` (scsi1, 200 GB qcow2 on the `archive` mirror), ext4 `noatime` |

Apache runs a root parent with `www-data` workers. `occ` must be run as `www-data`.

## Ports

Read live with `ss -tlnp` / `ss -ulnp` on 2026-11-30, after the [local-only change](../../../docs/writeups/changes/2026-11-30-nextcloud-local-only.md):

| Port | Proto | Service | Bound to | Status |
|---|---|---|---|---|
| 22 | tcp | sshd | all | in use |
| 80 | tcp | Apache (redirects to 443) | all | in use |
| 443 | tcp | Apache, Nextcloud, TurnKey self-signed cert | all | in use; Caddy's upstream |
| 25 | tcp | Postfix | 127.0.0.1 | local only; outbound delivery disabled |
| 3306 | tcp | MariaDB | 127.0.0.1 | local only |
| 6379 | tcp | Redis (also a unix socket) | 127.0.0.1, ::1 | local only |
| 123 | udp | ntpsec | all | client of Sentry only; `restrict default ignore`, so it serves nobody |
| 12321 | tcp/udp | Webmin | — | **disabled** 2026-11-30 |
| 12322 | tcp | Adminer (Apache vhost) | — | **disabled** 2026-11-30 |

## Outbound (approved)

Everything else should be silent. See the [change writeup](../../../docs/writeups/changes/2026-11-30-nextcloud-local-only.md) for the evidence and what was turned off.

| Destination | Why |
|---|---|
| Debian/TurnKey/Sury apt mirrors | cron-apt, daily 13:21, installs from `security.sources` only |
| `push-notifications.nextcloud.com` | Mobile push proxy (kept on purpose) |
| `connectivity.nextcloud.com` | Admin → Overview internet check, only when that page loads |
| 192.168.10.1 | DNS and NTP (Sentry Gate) |

## Depends on / needed by

- **Needs:** [sentrygate](../../physical/sentrygate/README.md) for DNS (the `nextcloud.home.arpa` override points at Caddy, .201), NTP and the gateway. [ct103-caddy](../../lxc/ct103-caddy/README.md) for the `nextcloud.home.arpa` route. [ct117-collabora](../../lxc/ct117-collabora/README.md) at `https://collabora.home.arpa` for in-browser editing (`richdocuments`).
- **Needed by:** nothing recorded

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`branding/archivist-background.jpg`](branding/archivist-background.jpg) | Nextcloud theming store (`occ theming:config background`) | Burnt-orange instance background; how it was made and deployed: [`branding/README.md`](branding/README.md) |
| [`CLAUDE-CODE-HANDOFF.md`](CLAUDE-CODE-HANDOFF.md) | — | Brief for Claude Code: audit and remove outbound/public integrations, apply branding |

## Operating it

```sh
# On thearchivist
qm status 105
qm snapshot 105 <name>            # before any change. Pauses the guest a few seconds (qcow2 internal snapshot); ntpd catches up
qm shutdown 105 && qm start 105

# In the guest (as root)
alias occ='sudo -u www-data php /var/www/nextcloud/occ'
occ status
occ setupchecks                   # same as Admin → Overview
occ config:system:get trusted_domains
occ app:list --enabled
occ user:resetpassword <user>     # lost password
occ security:bruteforce:reset <ip>

# Install or update an app (the app store is off)
occ config:system:set appstoreenabled --value=true --type=boolean
occ app:install <app>             # or: occ app:update --all
occ config:system:set appstoreenabled --value=false --type=boolean

# Upgrade Nextcloud (update checker is off; check https://nextcloud.com/changelog/)
# Tarball method: verify sha256 + GPG, maintenance on, stage old tree to /root/,
# copy config.php, .htaccess, custom_apps/*, occ upgrade. Full steps in the change writeup.
```

## Decisions

- **Nextcloud over OpenCloud or Seafile.** It's the closest thing to Google Workspace (drive, office, calendar), and the R710 has room for the extra overhead. OpenCloud is the fallback if it feels too heavy.
- **Read-only config permanently unlocked (option B).** TurnKey ships `config/turnkey-read-only.config.php`, which sets `config_is_read_only => true`. That blocks the web UI, `occ config:system:set`, and the updater. It was moved to `/root/turnkey-read-only.config.php.disabled` (not deleted) and `config/` was chowned to www-data. The code and `apps/` stay root-owned. Undo: move the file back and chown `config/` to root.
- **Kept the DHCP address .152** rather than moving to a static .2xx address. Note that .207, which was briefly considered, belongs to Jellyfin.
- **LAN-only (2026-11-30).**
  - Off: the update checker, app store, lookup server, link previews and breached-password check.
  - Disabled: the `federation`, `app_api` and `webhook_listeners` apps, plus Webmin, Adminer, TKLBAM and HubDNS.
  - NTP now comes from Sentry, and Postfix can't send outbound.
  - **Kept:** Debian security updates and mobile push.
  - `has_internet_connection` stays `true`, because setting it to false also disables push (`notifications/lib/Push.php`).
  - Details: [change writeup](../../../docs/writeups/changes/2026-11-30-nextcloud-local-only.md).
- **Collabora runs in its own container** ([ct117-collabora](../../lxc/ct117-collabora/README.md)), not on this VM; the built-in `richdocumentscode` app was skipped. `richdocuments` points at `https://collabora.home.arpa` with callback URL `https://nextcloud.home.arpa`, and `wopi_allowlist = 192.168.10.217`. The Caddy root CA is trusted in both the system store and `occ security:certificates`.
- **Behind Caddy (2026-11-30).**
  - Caddy proxies to Apache's HTTPS port, since port 80 always redirects. It doesn't verify the TurnKey self-signed certificate, and that hop stays on the LAN.
  - `header_up Host {host}` keeps redirects on `nextcloud.home.arpa`.
  - Nextcloud has `trusted_proxies = 192.168.10.201`, so brute-force throttling sees real client IPs. It also has `overwriteprotocol = https` and `overwrite.cli.url = https://nextcloud.home.arpa`.
  - TurnKey's `security.conf` rule `RedirectMatch 404 "/\."` blocked `/.well-known/*`, which broke CalDAV/CardDAV autodiscovery. It now exempts `well-known/`, and other dotfiles still return 404.
  - Details: [change writeup](../../../docs/writeups/changes/2026-11-30-nextcloud-caddy-route.md).
- **Branding:** name "The Archivist", primary colour `#cc5500` (lab burnt orange), empty slogan. The background is a dark-to-burnt-orange gradient image with `background_color = #1c1009` (set 2026-11-30; undo with `occ theming:config background --reset`). New users start with an empty Files view (`skeletondirectory` and `templatedirectory` are empty, `defaultapp = files`, and the dashboard, photos, user_status and first-run wizard are disabled).

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-12-20 | incident | [Weekly patch run fails on nextcloud-vm with grub-pc half-configured](../../../docs/writeups/incidents/2026-12-20-nextcloud-grub-pc-install-devices.md) | complete (reboot test pending) |
| 2026-11-30 | build | [Collabora Online for Nextcloud](../../../docs/writeups/builds/2026-11-30-collabora-online.md) | complete |
| 2026-11-30 | change | [Nextcloud behind Caddy, and .well-known unblocked](../../../docs/writeups/changes/2026-11-30-nextcloud-caddy-route.md) | complete |
| 2026-11-30 | change | [Make Nextcloud LAN-only and apply lab branding](../../../docs/writeups/changes/2026-11-30-nextcloud-local-only.md) | in-progress (24 h DNS evidence pending) |
| 2026-11-30 | build | [Nextcloud VM: deploy and unlock TurnKey config](../../../docs/writeups/builds/2026-11-30-nextcloud-deployment.md) | in-progress |

## Known issues / follow-ups

- [ ] **24 h DNS evidence for the local-only change.** After 2026-12-01 20:00 CST, tally 192.168.10.152 in Sentry's `/var/log/resolver/resolver_YYYYMMDD.log` and paste the result into the [change writeup](../../../docs/writeups/changes/2026-11-30-nextcloud-local-only.md).
- [ ] **Root mail goes nowhere.** Aliases send root to `/var/mail/root`, and Postfix bounces anything addressed outside (`default_transport = error:`). So cron-apt failures go unseen. Decide on a destination (an ntfy pipe alias fits the lab pattern). Also unsubscribe the address TurnKey's firstboot `secalerts` hook registered with `hub.turnkeylinux.org`.
- [ ] **Logo not set** (the background was set 2026-11-30). Supply the Spartan/Lambda asset, then run `occ theming:config logo <file>`. Install `php-imagick` for favicon generation.
- [ ] **Optional Sentry egress rule:** block 192.168.10.152 → WAN except the approved list. Separately, Sentry lets the whole lab send outbound tcp/25 (the firstboot mail reached the recipient's MX before being rejected).
- [ ] **VMID clash in the docs.** `pct list` on 2026-11-30 shows no CT 105, so [ct105-nuclei-scanner](../../lxc/ct105-nuclei-scanner/README.md) is gone. Retire it in `inventory.yml` and mark its README.
- [ ] **Address .152 is inside the DHCP pool.** Add a Sentry DHCP reservation (MAC → .152; read it with `qm config 105 | grep net0`), or move it outside the pool and update `trusted_domains`.
- [ ] **Stray `192.168.10.225` in `trusted_domains`.** Find out what it was (it's not in the inventory), then remove it: `occ config:system:get trusted_domains`, then `occ config:system:delete trusted_domains <index>`. The Caddy route, proxy settings and `.well-known` were done 2026-11-30.
- [x] **Not monitored.** Done 2026-12-18: Checkmk agent (21 services, all OK) and Wazuh agent `022`, Active. Also patched weekly by `homelab-update` (VM list) since 2026-12-18. See [the coverage change](../../../docs/writeups/changes/2026-12-18-monitoring-patching-coverage.md).
- [x] **PBS coverage not confirmed.** Confirmed 2026-12-18: the nightly job is `all 1` (excludes only 150, 210, 211), and PBS holds 20 VM 105 backups, the newest 2026-12-19T03:24Z. The root disk adds 10 GB to the overprovisioned `local-lvm` thin pool (see thinpool-guard).
- [ ] **Housekeeping not finished:**
  - Set a maintenance window (14 UTC, when the host is on) and get Admin → Overview to zero warnings. `memcache.local` is Redis; APCu isn't installed.
  - Once the instance is stable, clean up in /root: `config.php.bak-*` (contains secrets), `nextcloud-34.0.0.12.staged/`, `nc-update/`, and the snapshot chain on VM 105.
  - `db:add-missing-indices` was done 2026-11-30.

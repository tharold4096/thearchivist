---
title: "vm105-nextcloud — Self-hosted drive and office suite"
date: 2026-11-30
type: host
status: running
hosts: [vm105-nextcloud]
tags: [vm, nextcloud, turnkey]
summary: "Nextcloud 34 (TurnKey Linux appliance) — family drive, aiming to replace Google Drive/Docs, kept LAN-only"
verified: 2026-11-30
open: 9
---

# vm105-nextcloud

> Self-hosted file sync and sharing (Nextcloud) for the family, aiming to replace Google Drive. An in-browser office suite (Collabora or Euro-Office) is planned. Everything is meant to stay local. When it's down, family files can't be reached from phones or the web, but nothing else in the lab depends on it.

## At a glance

| | |
|---|---|
| **Role** | Family drive (Nextcloud), with Docs/Sheets/Slides via an office server to come |
| **Kind** | Virtual machine (VM 105) |
| **Runs on** | [thearchivist](../../physical/thearchivist/README.md) |
| **OS** | TurnKey Linux Nextcloud appliance (Debian-based; TurnKey/Debian version not checked) |
| **App** | Nextcloud 34.0.0.12 (`occ status`, 2026-11-30) |
| **Address** | 192.168.10.152 (DHCP lease, **inside the .100–.200 pool**; reservation pending) |
| **Resources** | not checked; run `qm config 105` |
| **Web UI** | `http://192.168.10.152` (Caddy route `nextcloud.home.arpa` not built yet) |
| **Boot** | not checked |
| **Monitored by** | **nothing yet** |
| **Backed up by** | vzdump → PBS nightly 21:00, if VM 105 is in the job (not checked) |

## Layout on disk

Read live on 2026-11-30:

| Path | Owner | Mode | Notes |
|---|---|---|---|
| `/var/www/nextcloud` (code) | root:root | 755 | Read-only to the web server, as TurnKey set it up. Keep it that way. |
| `/var/www/nextcloud/apps` | root:root | 755 | Built-in apps, `writable: false` |
| `/var/www/nextcloud/custom_apps` | www-data | 755 | App-store installs, `writable: true` |
| `/var/www/nextcloud/config/` | www-data | — | Changed from root on 2026-11-30 (see History) |
| `/var/www/nextcloud-data` | www-data | 770 | `datadirectory`. Currently on the VM root disk, **not** on the `archive` mirror |

Apache runs a root parent with `www-data` workers. `occ` must be run as `www-data`.

## Ports

Not checked yet; run `ss -tlnp` in the guest. Expected for a TurnKey Nextcloud appliance:

| Port | Proto | Service | Status |
|---|---|---|---|
| 22 | tcp | sshd | expected |
| 80 | tcp | Apache (Nextcloud) | confirmed in use |
| 443 | tcp | Apache, TurnKey self-signed cert | expected |
| 12320 | tcp | TurnKey Web Shell (shellinabox) | **expected; should be off** |
| 12321 | tcp | Webmin | **expected; should be off** |

## Depends on / needed by

- **Needs:** [sentrygate](../../physical/sentrygate/README.md) for DNS and the gateway. Once the route exists it will also need [ct103-caddy](../../lxc/ct103-caddy/README.md).
- **Needed by:** nothing recorded

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`CLAUDE-CODE-HANDOFF.md`](CLAUDE-CODE-HANDOFF.md) | — | Brief for Claude Code: audit and remove outbound/public integrations, apply branding |

## Operating it

```sh
# On thearchivist
qm status 105
qm snapshot 105 <name>            # before any change
qm shutdown 105 && qm start 105

# In the guest (as root)
alias occ='sudo -u www-data php /var/www/nextcloud/occ'
occ status
occ config:system:get trusted_domains
occ app:list --enabled
occ user:resetpassword <user>     # lost password
occ security:bruteforce:reset <ip>
```

## Decisions

- **Nextcloud over OpenCloud or Seafile.** It's the closest thing to Google Workspace (drive, office, calendar), and the R710 has room for the extra overhead. OpenCloud is the fallback if it feels too heavy.
- **Read-only config permanently unlocked (option B).** TurnKey ships `config/turnkey-read-only.config.php`, which sets `config_is_read_only => true`. That blocks the web UI, `occ config:system:set`, and the updater. It was moved to `/root/turnkey-read-only.config.php.disabled` (not deleted) and `config/` was chowned to www-data. The code and `apps/` stay root-owned. Undo: move the file back and chown `config/` to root.
- **Kept the DHCP address .152** rather than moving to a static .2xx address. Note that .207, which was briefly considered, belongs to Jellyfin.
- **LAN-only.** No public exposure and no phoning home; the handoff covers the audit.

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-11-30 | build | [Nextcloud VM: deploy and unlock TurnKey config](../../../docs/writeups/builds/2026-11-30-nextcloud-deployment.md) | in-progress |

## Known issues / follow-ups

- [ ] **VMID clash in the docs:** [ct105-nuclei-scanner](../../lxc/ct105-nuclei-scanner/README.md) is also recorded as ID 105. Proxmox can't have both, so the scanner CT was presumably destroyed. Confirm with `pct list; qm list` on thearchivist, then retire `ct105-nuclei-scanner` in `inventory.yml` and its README.
- [ ] **Data is not on the mirror.** Add a data disk on the `archive` storage (same pattern as vm106's scsi1) and move `/var/www/nextcloud-data` onto it while it's still empty: `qm set 105 --scsi1 archive:200,format=qcow2,discard=on`, then rsync with maintenance mode on and mount by UUID.
- [ ] **Root disk storage unknown.** If it's `local-lvm`, that thin pool is already 2.35× overprovisioned (see thinpool-guard). Check with `qm config 105 | grep -E 'scsi|virtio|sata'`.
- [ ] **Address .152 is inside the DHCP pool.** Add a Sentry DHCP reservation (MAC → .152), or move it outside the pool and update `trusted_domains`.
- [ ] **Outbound/public integrations not yet audited** (app store, update checks, lookup server, push proxy, link previews, TurnKey Webmin/Web Shell/TKLBAM). See the [handoff](CLAUDE-CODE-HANDOFF.md).
- [ ] **No Caddy route or Unbound override yet** for `nextcloud.home.arpa`. Also set `trusted_proxies`, `overwriteprotocol` and `overwrite.cli.url`. TurnKey may redirect :80 to :443; check with `curl -sI http://192.168.10.152`.
- [ ] **Not monitored.** Enroll the Checkmk agent and a Wazuh agent like the other guests.
- [ ] **PBS coverage not confirmed.** Check that VM 105 is in the nightly vzdump job.
- [ ] **Housekeeping not finished:** background jobs on cron, maintenance window 14 UTC (when the host is on), `db:add-missing-indices`, memcache, zero warnings under Admin → Overview. `~/config.php.bak-*` in /root contains secrets; delete it once the instance is stable.

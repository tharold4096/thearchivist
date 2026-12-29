---
title: "ambry — Proxmox Backup Server on a spare laptop"
date: 2026-12-26
type: host
status: running
hosts: [ambry]
tags: [physical, pbs, backups]
summary: "Proxmox Backup Server on its own hardware; every nightly backup lands here"
verified: 2026-12-28
open: 4
---

# ambry

> Holds every backup of the lab, on hardware that is separate from the server it protects. If it's down, nothing visible breaks, but the nightly backups fail.

## At a glance

| | |
|---|---|
| **Role** | Proxmox Backup Server on its own hardware; every nightly backup lands here |
| **Kind** | Physical machine (HP Pavilion g6 laptop) |
| **OS** | Proxmox Backup Server 4.2 on Debian 13, installed bare metal |
| **Address** | 192.168.10.3/24, `ambry.home.arpa` |
| **Resources** | Core i3-2350M (4 threads), 4 GB RAM, 500 GB Seagate ST9500325AS, 100 Mbit network port |
| **Web UI** | <https://192.168.10.3:8007> |
| **Schedule** | Always on |
| **Power** | On the lab UPS; shuts down through NUT when Sentry Gate says the battery is low |
| **Monitored by** | Nothing yet (see follow-ups) |
| **Backed up by** | Nothing. It holds the only copy of the backups until the offsite copy exists |

## Ports

| Port | Proto | Service | Bound to | Reached via |
|---|---|---|---|---|
| 22 | tcp | sshd | all | direct |
| 111 | tcp/udp | rpcbind | all | direct |
| 8007 | tcp | PBS web UI / API | all | direct |

## Depends on / needed by

- **Needs:** [sentrygate](../sentrygate/README.md) (gateway, DNS, UPS status)
- **Needed by:** [thearchivist](../thearchivist/README.md) (both backup jobs write here)

## What it stores

Datastore `main` at `/backup/main`.

| Source | When | What |
|---|---|---|
| vzdump job `backup-c9510623-7348` | 21:00 | Every guest on the Archivist except 150, 210 and 211 |
| [`pbs-precious`](../thearchivist/pbs-precious/) | 21:45 | Immich library, Takeout documents, DNS logs |

| Job on Ambry | When | Setting |
|---|---|---|
| `main-prune` | 05:00 daily | Keeps 7 daily, 4 weekly, 2 monthly |
| Garbage collection | Sunday 06:00 | |
| `main-verify` | Sunday 09:00 | Re-checks anything not verified for 30 days |

The Archivist's storage entry says `keep-all=1` on purpose: Ambry decides what to delete, not the server being backed up.

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`disk-apm.service`](disk-apm.service) | `/etc/systemd/system/` | Stops the laptop drive from parking its heads every few seconds |
| [`logind-lid.conf`](logind-lid.conf) | `/etc/systemd/logind.conf.d/` | Keeps running with the lid closed |

The NUT client config holds a password, so it stays on the host: `/etc/nut/upsmon.conf`.

## Operating it

```sh
ssh root@192.168.10.3
proxmox-backup-manager task list --limit 20       # recent backups, prunes, verifies
proxmox-backup-manager datastore list
df -h /backup/main                                # space left
smartctl -A /dev/sda | grep -E 'Realloc|Pending|Load_Cycle'
upsc <ups>@192.168.10.1                           # UPS status through Sentry
```

Restore from the Archivist: `pvesm list ambry`, then `pct restore` or `qmrestore` to a spare ID.

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-12-28 | change | [All backups moved to Ambry, VM 150 retired](../../../docs/writeups/changes/2026-12-28-backups-to-ambry.md) | complete |
| 2026-12-26 | build | [Ambry: a backup server from a spare laptop](../../../docs/writeups/builds/2026-12-26-ambry-backup-server.md) | complete |

## Known issues / follow-ups

- [ ] Not in Checkmk or Wazuh, so a dead Ambry shows up only as a failed backup.
- [ ] Not in `homelab-update`; it has to be patched by hand.
- [ ] Remove the unused remote `vm150` when VM 150 is deleted. Its one-time sync job `from-vm150` was removed 2026-12-29.
- [ ] The drive is small: 44% used on 2026-12-28 with 237 GB free. It needs 2 TB or more before the photo and file quotas fill up ([storage layout](../../../docs/todo/2026-12-27-storage-layout.md)).

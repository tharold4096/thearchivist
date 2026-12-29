---
title: "vm150-pbs — Proxmox Backup Server"
date: 2026-09-28
type: host
status: retired
hosts: [vm150-pbs]
tags: [vm]
summary: "Old Proxmox Backup Server, replaced by Ambry; switched off, disk kept"
verified: 2026-12-29
open: 1
---

# vm150-pbs

> Old Proxmox Backup Server, replaced by Ambry; switched off, disk kept.

Its datastore still holds the backups up to 2026-12-27. To bring it back, use the [rollback steps](../../../docs/writeups/changes/2026-12-28-backups-to-ambry.md#rollback).

## At a glance

| | |
|---|---|
| **Role** | Old Proxmox Backup Server, replaced by Ambry; switched off, disk kept |
| **Kind** | Virtual machine (VM 150) |
| **Runs on** | [thearchivist](../../physical/thearchivist/README.md) |
| **OS** | Debian 13 (Proxmox Backup Server) |
| **Address** | 192.168.10.220 |
| **Resources** | 2 cores · 4 GiB RAM · 32 GB root · 1862 GB data disk |
| **Web UI** | <https://192.168.10.220:8007> |
| **Boot** | does not start with the host |
| **Status** | retired 2026-12-28, switched off |
| **Monitored by** | Nothing (removed from Checkmk 2026-12-28) |
| **Backed up by** | Excluded from vzdump |

## Ports

| Port | Proto | Service | Bound to | Reached via |
|---|---|---|---|---|
| 22 | tcp | sshd | all | direct |
| 6556 | tcp | Checkmk agent | all | direct |
| 8007 | tcp | PBS web UI / API | all | direct |

## Depends on / needed by

- **Needs:** [sentrygate](../../physical/sentrygate/README.md)
- **Needed by:** nothing recorded

## Configuration in this repo

_None yet. Anything changed on this host goes here, secrets as `<SET-ON-HOST>`._

## Operating it

```sh
qm status 150                                   # on thearchivist
qm guest exec 150 -- systemctl --failed         # needs the guest agent
qm shutdown 150 && qm start 150                 # disk/CPU changes need a full stop/start
```

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-12-28 | change | [All backups moved to Ambry, VM 150 retired](../../../docs/writeups/changes/2026-12-28-backups-to-ambry.md) | complete |
| 2026-09-28 | build | [Thin-pool guard and ntfy delivery fixes](../../../docs/writeups/builds/2026-09-28-thinpool-guard.md) | complete |

## Known issues / follow-ups

- [ ] After about two weeks of clean Ambry backups (2027-01-10), delete this VM and reuse its 2 TB disk. That destroys the old backup copy.
- [x] Remove Wazuh agent 021 (`pbs`). Done 2026-12-29.

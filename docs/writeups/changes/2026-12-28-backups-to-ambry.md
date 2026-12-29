---
title: "Move every backup to Ambry and retire the old backup VM"
date: 2026-12-28
type: change
status: complete
hosts: [ambry, thearchivist, vm150-pbs, ct115-checkmk]
tags: [pbs, backups, vzdump, restore, immich, decommission]
summary: >-
  Copied all 268 existing backups to Ambry, pointed both nightly jobs at it, and proved it with restores compared against the live data.
  VM 150, the backup server inside the machine it was protecting, is off.
verified: 2026-12-28
open: 3
---

# Move every backup to Ambry and retire the old backup VM

## At a glance

| | |
|---|---|
| **What** | Nightly vzdump and the photo/document backup now write to [Ambry](../../../hosts/physical/ambry/README.md); [VM 150](../../../hosts/vm/vm150-pbs/README.md) is switched off |
| **Why** | The old backups sat in the same chassis as everything they protected |
| **Where** | Archivist `/etc/pve/storage.cfg`, `/etc/pve/jobs.cfg`, `/root/.pbs-precious.env`; Ambry datastore `main` |
| **Risk** | Ambry is now the only active backup target, on one laptop drive, in the same house. Accepted while the off-site copy is being built |
| **Rollback** | See below. VM 150 and its 2 TB disk are untouched |
| **Verified** | First night complete with no errors, and three restores compared with the live data, 2026-12-28 |

## What changed

| | Before | After |
|---|---|---|
| Guest backups, 21:00 | storage `pbs` (VM 150) | storage `ambry` |
| Photos, documents, DNS logs, 21:45 | VM 150 | Ambry |
| Pruning | On VM 150 | On Ambry |
| VM 150 | Running, starts at boot | Off, doesn't start at boot, disk kept |
| Storage `pbs` | Active | Disabled |
| Checkmk host `pbs` | Monitored | Removed |

The existing history came across first: 174.9 GiB in 25 groups. Both sides then listed the same 268 snapshots.

## Verification

**Before switching the jobs** (2026-12-27): CT 102 was backed up to Ambry in 25 seconds and restored to a spare ID in 50. All 17,644 files were there and five compared identical. The spare was deleted.

**First night:** 20 guests in 50 minutes, no errors. The photo and document backup took 11 minutes. Pruning ran at 05:00.

**Restore tests** (2026-12-28), each compared with the live system:

| Restored | Result |
|---|---|
| VM 118, to spare ID 9118 in 1 min 41 s | Filesystem check clean; 1,219 system files identical |
| Documents | 45 of 45 identical |
| Immich | All 20,368 originals are listed in the backup; 50 sampled files restored identical, 27 of them full-size originals |

The test copies were deleted afterwards.

## Rollback

```sh
# on the Archivist; originals are in /root/ambry-switch-20261227/
qm start 150
pvesm set pbs --disable 0
pvesh set /cluster/backup/backup-c9510623-7348 --storage pbs
cp /root/ambry-switch-20261227/.pbs-precious.env /root/.pbs-precious.env
```

VM 150's copy stops at 2026-12-27, so it gets less useful every day.

## Follow-ups

- [ ] Off-site copy. This is the largest remaining gap.
- [ ] Wait for about two weeks of clean nights (to 2027-01-10) before wiping VM 150's 2 TB disk for the [new media pool](../../todo/2026-12-27-storage-layout.md).
- [ ] Remove the last leftover, Ambry's remote `vm150`, when VM 150 is deleted. Wazuh agent 021 (`pbs`) and the sync job `from-vm150` were removed 2026-12-29.
- [x] Take 150 out of `VM_IDS` in `homelab-update`. Done 2026-12-29.

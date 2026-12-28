---
title: "Ambry: a backup server from a spare laptop"
date: 2026-12-26
type: build
status: complete
hosts: [ambry, thearchivist, sentrygate]
tags: [pbs, backups, hardware, ups, nut, smart]
summary: >-
  Installed Proxmox Backup Server on a spare HP laptop so the lab's backups no longer live inside the server they protect.
  Tested its drive, stopped it wearing itself out, and put it on the UPS.
verified: 2026-12-28
open: 2
---

# Ambry: a backup server from a spare laptop

## At a glance

| | |
|---|---|
| **Goal** | Backups that survive the R710 failing |
| **Stack** | Proxmox Backup Server 4.2, bare metal |
| **Hosts** | [ambry](../../../hosts/physical/ambry/README.md) (192.168.10.3) |
| **Entry points** | <https://192.168.10.3:8007> |
| **Result** | A 500 GB datastore with its own prune, clean-up and verify schedule, on separate hardware |
| **Config** | [`hosts/physical/ambry/`](../../../hosts/physical/ambry/) |

An ambry is the cupboard where a church keeps its valuables.

## Context

The old backup server was VM 150, running on the Archivist with its datastore disk in the same chassis. It protected against a bad update or a deleted file, but not against losing the R710. The plan was to move backups to a second gaming PC, which isn't finished. A spare HP Pavilion g6 was available now.

## Design

- **Bare metal, not a hypervisor.** The laptop has 4 GB of RAM. PBS runs comfortably in that; Proxmox VE with a PBS VM on top would not.
- **Ambry does its own pruning.** The Archivist can add backups, but the retention rules live on Ambry.
- **100 Mbit is enough.** The network port is the slow part, but nightly backups only send what changed.

## What was built

1. Installed PBS from USB and gave it 192.168.10.3, `ambry.home.arpa`.
2. Ran a long SMART test on the Seagate ST9500325AS before trusting it. It passed with no bad sectors.
3. Fixed the drive's head parking (below).
4. Created the datastore `main`, with prune at 05:00 (7 daily, 4 weekly, 2 monthly), garbage collection on Sunday 06:00 and verification on Sunday 09:00.
5. Made it a NUT client of Sentry Gate, which is wired to the UPS, so it shuts down cleanly in a long outage. No battery is detected in the laptop, so without the UPS it would lose power instantly.

## Issues hit

- **Symptom:** SQUASHFS read errors during the first install attempt.
  **Cause:** most likely the USB stick or its port; the errors were about the installer's own files, not the laptop's drive.
  **Fix:** a retry completed. All 417 installed packages were then checked, with no damage.
- **Symptom:** the drive's `Load_Cycle_Count` was climbing constantly. It stood at about 178,000.
  **Cause:** laptop power saving parks the heads after a few idle seconds, which wears out a drive that is always on.
  **Fix:** [`disk-apm.service`](../../../hosts/physical/ambry/disk-apm.service) sets APM to 254 at boot. The count then held at 178,354 through the first full night of backups.

## Verification

- SMART long test: completed without error, 0 reallocated sectors.
- The first real copies, the first night and the restore tests are in [the backup move](../changes/2026-12-28-backups-to-ambry.md).

## Follow-ups

- [ ] Add Ambry to Checkmk and Wazuh, including the drive's SMART values and datastore space.
- [ ] Get a second copy off-site. Ambry and the Archivist sit in the same house.

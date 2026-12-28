---
title: "To-do: Second gaming PC as a backup, transcode and always-on node"
date: 2026-12-25
type: reference
status: blocked
hosts: [thearchivist, ambry, vm150-pbs, ct100-jellyfin]
tags: [todo, hardware, backups, pbs, jellyfin, gpu, transcoding]
summary: "Finish the spare gaming PC and use it for Jellyfin GPU transcoding and a few always-on services. Backups went to Ambry instead."
verified: 2026-12-25
open: 6
---

# To-do: Second gaming PC as a backup, transcode and always-on node

> "The unfinished extra gaming PC for transcoding with a GPU and moving a few services to always on … provided I move the backup system to the gaming PC in the future. The gaming PC is currently pinned."

## At a glance

| | |
|---|---|
| **Wanted** | Backups that survive the R710 failing, GPU transcoding, and services that stay up at night |
| **Why** | PBS (VM 150) and its datastore disk sit in the same chassis as everything they protect. Jellyfin transcodes on the CPU. The Archivist powers off 22:55–07:45 |
| **Recommendation** | PBS first: it's the biggest safety gain. Then Jellyfin transcoding. Move always-on services last, one at a time. Run the PC as a **standalone** Proxmox (not clustered with the Archivist: two nodes plus a nightly power-off means no quorum) |
| **Depends on** | [Lab switch](2026-12-25-lab-switch.md); [optical-bay SSD](2026-12-18-root-ssd-optical-bay.md), which frees the PNY CS900 as this PC's boot drive; the PC being finished (pinned) |
| **Blockers** | 2 hardware · 2 software · 2 safety |

> **Changed 2026-12-28:** the backup half of this plan is done without the PC. Backups run on [Ambry](../../hosts/physical/ambry/README.md), and VM 150 is off ([writeup](../writeups/changes/2026-12-28-backups-to-ambry.md)). What's left here is transcoding and the always-on services.

## Current state

Read live on 2026-12-25:

```text
VM 150 pbs: scsi1 = /dev/disk/by-id/wwn-0x6002219082e58100… (PERC VD3, slot 3)
megacli slot 3: PD Type: SAS, SEAGATE ST32000645SS
vzdump job: schedule 21:00, all 1, exclude 150,210,211, storage pbs, keep-all=1
pvesm: pbs 11.49% used of 1.8 TB
```

**Watch out:** the current PBS datastore disk is **SAS**. A desktop motherboard's SATA ports can't take it without a SAS HBA. So "move the backup system to the gaming PC" means a **new SATA disk in the PC** (one of the new 2 TB drives, if they're SATA), and the old SAS disk stays in the R710, wiped and reused. You end up with the same number of drives, but the second new drive goes into the PC, not a bay.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [x] *(Done on Ambry, 2026-12-28.)* **Prove the new PBS before retiring the old one.** Sync the old datastore across (or run both for a retention cycle), and do a test restore of one CT and one VM from the new PBS.
- [ ] **Keep the PBS encryption key and the host's `/etc/pve` copy off both machines.** Otherwise a dead PC or a dead R710 can still take the backups with it.
- [ ] **Move family-facing services carefully** (Vaultwarden, ntfy, Caddy). Take a fresh backup and a Vaultwarden export first, give the family a heads-up, and check them from a family device afterwards.

### Hardware

- [ ] **Finish the build and unpin it.** The boot drive is the Archivist's PNY CS900 250 GB (decided 2026-12-25). It can leave only once the Archivist has booted without it. Wipe its PERC metadata and check its SMART wear first. It's DRAM-less, which is fine for an OS disk, but keep busy VM disks and the PBS datastore off it. Record the CPU, RAM and **GPU model**, and check the GPU against Jellyfin's hardware-acceleration support (NVENC, QSV, VAAPI/AMF). Measure idle power draw, since this box runs 24/7.
- [x] *(Not needed: Ambry has the datastore.)* **A SATA datastore disk for PBS in the PC** (see the warning above). SMART long test first.
- [ ] **Reuse the freed R710 bay.** After PBS has moved, wipe the old SAS datastore disk (VD3) and decide what it becomes, for example a second `hdd-thin` disk or bulk2t's partner.

### Software

- [ ] **Install standalone Proxmox** and give it a static IP, Tailscale, Wazuh and Checkmk. Don't make a cluster.
- [x] *(Done on Ambry, 2026-12-28.)* **Migrate PBS.** Install PBS (VM or bare metal) with a new datastore, add a sync job pulling from the old PBS, repoint the Archivist's `pbs` storage, and include the old PBS VM's root disk in backups again.
- [ ] **Plan Jellyfin transcoding.** Either move Jellyfin to the PC with GPU passthrough and the media mounted from `bulk2t` over NFS (but that share goes away when the Archivist powers off), or keep Jellyfin on the Archivist. Decide first.

## Decisions to make
- **Changed 2026-12-27:** the second new 2 TB drive now goes in the R710 ([to-do 12](2026-12-27-storage-layout.md)), not this PC, and Ambry has taken over the off-box backups. Review what this PC is still needed for.
- **A SAS HBA for this PC?** (added 2026-12-25) The new 2 TB drive in bay 0 turned out to be a SAS Seagate ST32000645SS too, so both new drives are probably SAS. A used LSI 9211-8i or 9207-8i in IT mode (about $30–50, plus SFF-8087 → SAS/SATA breakout cables) would let this PC take the SAS drives, including the current PBS disk as it is. Without one, PBS needs a new SATA disk here.

- Which services become always-on here (candidates: Vaultwarden, ntfy, Caddy, the laptop's alert relay), or whether the Archivist simply stops powering off at night once the PC exists.
- Where Jellyfin's media lives, if Jellyfin moves.
- PBS as a VM on the PC's Proxmox, or bare-metal PBS.

## Plan sketch

1. Finish the PC, record the hardware, and fit the SATA datastore disk.
2. Install Proxmox and PBS, sync, test restores, then repoint the nightly job.
3. Retire VM 150 and reuse its SAS disk in the R710.
4. Jellyfin transcoding, then always-on services one at a time.

## Done when

- With the Archivist powered off, the latest backups can be browsed and restored from the PC, and a 4K stream to a family TV transcodes on the GPU without stutter.

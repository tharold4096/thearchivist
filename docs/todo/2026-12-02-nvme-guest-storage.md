---
title: "To-do: Fast SSD storage for guest disks (NVMe on a PCIe card)"
date: 2026-12-02
type: reference
status: dropped
hosts: [thearchivist, vm150-pbs, vm105-nextcloud, ct104-wazuh, ct108-immich]
tags: [todo, storage, ssd, nvme, local-lvm, hardware]
summary: "Move the local-lvm thin pool off the 250 GB budget SATA SSD behind the PERC 6/i and onto a 1 TB NVMe drive on a PCIe adapter, for space, TRIM and speed as Nextcloud gets more users."
verified: 2026-12-02
open: 5
---

# To-do: Fast SSD storage for guest disks (NVMe on a PCIe card)

> **Dropped 2026-12-25.** Tobias decided against NVMe. The SSD going in the optical bay ([to-do 7](2026-12-18-root-ssd-optical-bay.md)) becomes the only SSD in the Archivist, and it holds both the Proxmox root and every guest disk on SSD. The PNY moves to the spare gaming PC as its boot drive. The blocker list below stays as the record.

> "I was already thinking ssd to relieve the stress from local-lvm for the root fs."

## At a glance

| | |
|---|---|
| **Wanted** | Guest system disks (and their databases) on fast storage with room to grow |
| **Why** | `local-lvm` is 69.5% full with 2.36 GiB free in the VG, and it sits on a DRAM-less SATA SSD that the PERC 6/i links at 1.5 Gb/s and can't TRIM. With Sentry's LAN at gigabit since 2026-12-05, disk is the next limit for multi-user Nextcloud |
| **Recommendation** | A 1 TB TLC NVMe drive with DRAM (or a used enterprise NVMe with power-loss protection) on a ~$10 PCIe adapter in a free PCIe 2.0 x8 slot, as a new thin pool. Proxmox itself stays on the PNY SSD, because the R710 BIOS can't boot from NVMe |
| **Depends on** | — (independent of the Sentry NIC swap) |
| **Blockers** | 2 hardware · 1 software · 2 safety |

## Current state

Read live on 2026-12-02:

```text
$ dmidecode -s system-product-name        → PowerEdge R710 (BIOS 6.6.0)
$ dmidecode -t slot                        → PCI1, PCI2: PCI Express 2 x8, Available; PCI3, PCI4: PCI Express 2, Available
$ megacli -LDInfo -Lall -aALL              → VD0 RAID-0, 1 drive, 232 GB   (sda: PVE root + swap + local-lvm)
                                             VD1 RAID-1, 2 drives, 931 GB  (sdb: archive, Nextcloud data)
                                             VD2/VD3 RAID-0, 1.8 TB each   (sdc: bulk2t; sdd: passed through to PBS VM 150)
$ smartctl -i -d megaraid,5 /dev/sda       → PNY CS900 250GB SSD, "SATA 3.2, 6.0 Gb/s (current: 1.5 Gb/s)"
$ cat /sys/block/sda/queue/discard_max_bytes → 0   (no TRIM reaches the SSD through the PERC)
$ lvs pve/data                             → data 150.11g 69.52%
$ vgs pve                                  → VSize <231.00g  VFree <2.36g
```

Slot 0 in the 6-bay chassis is empty. 37 snapshot LVs live in the thin pool. PBS (VM 150) has its root on `local-lvm` and its datastore on `sdd` in the same server.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **A fresh, verified backup of every guest on local-lvm before any disk moves.** PBS is in the same box, so also confirm the datastore (`sdd`) isn't touched by the move, and do one test restore first (this also clears the restore-test item on the Samba to-do).
- [ ] **PBS's own root disk (VM 150, `local-lvm:vm-150-disk-0`) moves last**, after the others are verified on the new pool, so backups keep working throughout.

### Hardware

- [ ] **Buy the drive and adapter.** 1 TB is about 6× today's pool. Avoid QLC and DRAM-less drives: Wazuh, Immich, Checkmk and MariaDB write constantly. The adapter should support the drive's length (22110 if it's an enterprise M.2) and come with the bracket for the R710 riser (full-height or low-profile).
- [ ] **Install and check the link.** `lspci -vv` shows the NVMe at PCIe 2.0 x4 (`LnkSta: Speed 5GT/s, Width x4`), and `nvme smart-log` is readable.

### Software

- [x] **Prune old snapshots first.** Disks with snapshots can't simply be moved, and 37 snapshots are holding space (see the 2026-12-02 local-lvm diagnosis). Keep the ones you name, such as `collabora-working-v2`. Done 2026-12-19: 36 pruned, only the two `collabora-working-v2` snapshots left on local-lvm (pool 73.7% → 67.0%). See [the cleanup writeup](../writeups/changes/2026-12-19-thearchivist-disk-cleanup.md).
- [ ] **New storage plus a disk-by-disk move.** `pvcreate`/`vgcreate nvme`, a thin pool with discard, `pvesm add lvmthin nvme-thin …`, then `qm disk move` (live) / `pct move-volume` (CT stopped) one guest at a time, and update `hosts/inventory.yml`.

## Decisions to make

- New consumer TLC NVMe (simple, warranty) vs. used enterprise NVMe with power-loss protection (faster `fsync` for databases, far higher endurance, no warranty).
- What to do with the PNY afterwards: keep it as PVE root only, and grow `pve-root`, or reuse the freed space.
- Whether to also fill empty bay 0 later. Any SATA SSD there still goes through the PERC (1.5–3 Gb/s, no TRIM), so it's not the place for the busy disks.

## Plan sketch

1. Prune snapshots, take fresh backups, test one restore.
2. Fit the adapter and drive, check the link and SMART.
3. Create the `nvme-thin` storage.
4. Move the busiest disks first: Wazuh (CT 104), Immich (CT 108), Nextcloud (VM 105), Checkmk (CT 115). Then the rest, then PBS root last.
5. Leave the old pool's `data` LV in place, but empty, for a week. Then shrink it and give the space back to `pve-root`.

## Done when

- `pvesm status` shows every guest disk on `nvme-thin`, `fstrim`/discard reaches the NVMe (`discard_max_bytes` > 0), and a family member uploads a folder of photos to Nextcloud while Collabora is open with no stalls.

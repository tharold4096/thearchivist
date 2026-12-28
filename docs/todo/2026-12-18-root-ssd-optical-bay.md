---
title: "To-do: Proxmox root on an SSD in the optical bay"
date: 2026-12-18
type: reference
status: planned
hosts: [thearchivist]
tags: [todo, storage, ssd, boot, hardware, optical-bay]
summary: "Replace the slim DVD drive with a caddy holding one SATA SSD on the onboard Intel controller, and move the Proxmox root off the PNY SSD behind the PERC 6/i, for working TRIM and direct SMART."
verified: 2026-12-18
open: 8
---

# To-do: Proxmox root on an SSD in the optical bay

> Single drive in the optical bay for the host root disk.

## At a glance

| | |
|---|---|
| **Wanted** | The Proxmox root on a better SSD that the PERC doesn't sit in front of |
| **Why** | The root shares the PNY CS900 (DRAM-less) with `local-lvm`. Behind the PERC 6/i it gets no TRIM (`discard_max_bytes` = 0), it's wrapped in a single-drive RAID-0, and SMART is only readable through `-d megaraid,5` |
| **Recommendation** | A 12.7 mm slimline SATA optical-bay caddy with a used **Intel D3-S4510 960 GB** (SSDSC2KB960G8; ~$175–280 used on 2026-12-18, when new consumer 1 TB SATA drives were $300+). Set onboard SATA to AHCI, then `pvmove` the `pve` VG onto it live |
| **Depends on** | [HDD guest pool](2026-12-25-hdd-guest-pool.md) first (backups must be green). The [NVMe to-do](2026-12-02-nvme-guest-storage.md) was dropped on 2026-12-25, so this SSD is the Archivist's **only SSD from now on**: Proxmox root plus every hot guest disk, with no free bay to add another |
| **Blockers** | 3 hardware · 3 software · 2 safety |

## Current state

Read live on 2026-12-18:

```text
$ lspci -nn | grep -iE "sata|raid"
00:1f.2 IDE interface: Intel 82801IB (ICH9) 2 port SATA Controller [IDE mode]
03:00.0 RAID bus controller: LSI MegaRAID SAS 1078 (PERC 6/i)
$ ls -l /dev/disk/by-path/      → pci-0000:00:1f.2-ata-1 -> sr0 (TSSTcorp DVD-ROM TS-L333A, 12.7 mm slim)
                                   ata2: second onboard port, nothing attached
$ megacli -PDList -aALL         → slots 1–5 filled (two 2 TB SAS, two 1 TB, PNY CS900 in slot 5); slot 0 empty
$ dmidecode -t 8                → INT_USB, INT_SD present (no SD module fitted)
$ [ -d /sys/firmware/efi ]      → legacy BIOS, BIOS 6.6.0
$ df -h /                       → pve-root 67G, 35G used
$ pveversion                    → pve-manager 9.3.1
```

The `pve` VG sits on `sda3` (PERC VD0) and holds `root` (67.7 G), `swap` (8 G) and the `data` thin pool (150 G).

The R710 has no internal drive bay other than the slim optical slot. Anything in it is still a SATA drive, but it's on the onboard ICH9 controller (3 Gb/s), not the PERC.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **A fresh, verified backup of every guest, plus a copy of `/etc/pve` and `/etc` off the box,** before the BIOS change or the `pvmove`. PBS lives on this server, so copy the host config somewhere else too.
- [ ] **A console for the BIOS and boot-order changes.** This needs F2 at POST: either a monitor and keyboard, or the iDRAC virtual console if it's Enterprise. Have a rollback ready: the PNY stays in slot 5 and still holds a bootable copy until `vgreduce`, and it stays first in the boot order until the new disk is proven to boot.

### Hardware

- [ ] **Buy the caddy and the SSD.** The caddy must be **12.7 mm** (to match the TS-L333A), slimline SATA, ideally with a bezel. Chosen size: 960 GB (Intel D3-S4510). It must be at least 232 GB so the whole `pve` VG fits during `pvmove`. Then `local-lvm` grows too, until the NVMe to-do moves the guests off. **Updated 2026-12-25:** because this is now the only SSD, aim for 960 GB–1.92 TB (800 GB at the least). See "Sizing" below. **SSD bought 2026-12-25:** Samsung SM863a 1.92 TB (MZ-7KM1T9N), refurbished, from a surplus store with 30-day returns and a 60-day warranty. When it arrives, check its SMART wear and power-on hours before using it. **The caddy is still needed.** Tick this box once both are in hand.
- [ ] **Fit it and set the BIOS.** In F2 → Integrated Devices, set Embedded SATA to **AHCI** (it's IDE today). Then confirm the drive appears in the hard-disk boot sequence.
- [ ] **Check it from Linux.** `lsblk -o NAME,TRAN,MODEL` shows it on `ata`; `/sys/block/sdX/queue/discard_max_bytes` > 0; `smartctl -a /dev/sdX` works without `-d megaraid`.

### Software

- [ ] **Move the VG live.** `pvcreate /dev/sdX2` → `vgextend pve` → `pvmove /dev/sda3 /dev/sdX2` (thin pool included) → `vgreduce pve /dev/sda3`. Copy the partition layout from `sda` first (BIOS boot partition plus the 1 G partition) so GRUB has somewhere to install. Doing a fresh install onto the new disk is the alternative.
- [ ] **Make the new disk bootable.** `grub-install /dev/sdX`, `update-grub`, `update-initramfs -u`. Put the onboard disk first in the BIOS boot order, then reboot once **with the PNY pulled** to prove the new disk boots by itself.
- [ ] **Size and guard the new pool so the 80% cap can't bite again** (added 2026-12-25, after the 12-24 backup failure). Keep the thin pool at least as big as the virtual disks on it, so it isn't overprovisioned (244 G after the bulk2t-b move, against 340 G on today's 150 G pool). Leave about 15% of the VG unallocated so `thin_pool_autoextend_threshold=80` can actually extend. Turn `trim.sh` into a daily timer. Have `homelab-update` drop its `preupdate` snapshots after a clean run. Route a Checkmk WARN at 70% to ntfy.

## Sizing (2026-12-25)

With NVMe dropped, this drive carries the root (80–100 G), swap (8 G) and every guest disk on SSD: about 244 G of virtual disks after the bulk2t-b move, 340 G if they all came back. Keep the thin pool no smaller than its virtual disks, leave about 15% of the VG free for autoextend, and allow for growth over 5+ years:

| Size | Thin pool after root, swap and 15% headroom | Verdict |
|---|---|---|
| 800 GB | about 560 G | Enough for today plus a few new services |
| 960 GB | about 690 G | Comfortable |
| 1.92 TB | about 1.5 T | Room for years, and it can take everything back from bulk2t-b |

## Disk layout after the move (decided 2026-12-27)

System disks go on the SSD. Disks that store files stay on `archive`, because it's a RAID-1 mirror and this SSD is a single drive. Everything would fit on the SSD (about 1.1 TB of virtual disks in a pool of about 1.5 TB), but the files would lose the mirror for little speed gain. Sizes were read live on 2026-12-27:

| Disk | Goes on | Why |
|---|---|---|
| Every guest disk on `local-lvm` | SSD | Moves with the `pve` VG, including the Nextcloud and Immich databases |
| VM 118 `scsi0`, 20 G (on `archive`) | SSD | The whole system runs from it |
| VM 119 `scsi0`, 16 G (on `bulk2t`) | SSD | System disk, small |
| VM 119 `scsi1`, 100 G flow data | `bulk2t` | Writes constantly and isn't backed up. Move it only if queries feel slow |
| VM 101 `scsi1`, 400 G family share | `archive` | Irreplaceable files; the gigabit network is the likely limit |
| VM 105 `scsi1`, 200 G Nextcloud files | `archive` | Irreplaceable files; its database is already on `local-lvm` |
| VM 106 `scsi1`, 20 G budget backups | `archive` | Keeps the backups off the drive they protect |
| CT 108 Immich library (bind mount) | `archive` | Irreplaceable; not moving to `bulk2t-b`, which is a single disk |
| VMs 210 and 211 (range) | `bulk2t` | Rarely used, easy to rebuild |

## Decisions to make

- ~~Enterprise used or new consumer~~ **Decided 2026-12-25:** used enterprise (Samsung SM863a 1.92 TB: MLC, power-loss protection). With TRIM working, either is fine. Power-loss protection is the tiebreaker, because the PERC has no write-back cache here anyway.
- ~~What happens to the PNY afterwards~~ **Decided 2026-12-25:** it goes to the spare gaming PC as its boot drive ([to-do 11](2026-12-25-gaming-pc-node.md)), but only after the Archivist has booted without it. It was a PERC RAID-0 member, so wipe the PERC metadata (`wipefs -a`, then `blkdiscard`) and check its SMART wear before reusing it. Freeing slot 5 also gives the R710 a bay again.
- Whether a mirror is worth it later. Onboard port `ata2` is free, but using it means a zip-tied drive and a separate power feed, plus a reinstall onto a ZFS mirror. That was declined for now (single drive, backups cover it).

## Plan sketch

1. Back up (see Safety) and order the parts.
2. Power down, swap the DVD drive for the caddy, set AHCI and the boot order at the console.
3. Boot from the PNY as usual, check the new disk (Hardware 3).
4. Partition it, `pvmove`, `vgreduce`, `grub-install`.
5. Reboot without the PNY. Check that every guest starts and that PBS still sees `sdd`.
6. Once that boot is proven, move VM 118 `scsi0` and VM 119 `scsi0` to `local-lvm` as a separate step (see "Disk layout after the move").
7. Write it up in `docs/writeups/changes/` and update `hosts/physical/thearchivist/hardware.md`.

## Done when

- The host boots with the PNY removed, `fstrim -v /` trims on the root, and the family's apps (Nextcloud, Immich, Vaultwarden) come back after a reboot without any manual steps.

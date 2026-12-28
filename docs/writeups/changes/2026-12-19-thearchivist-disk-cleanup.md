---
title: Clean up the root disk and guest pool on thearchivist
date: 2026-12-19
type: change
status: complete
hosts: [thearchivist]
tags: [storage, proxmox, local-lvm, snapshots, kernels]
summary: >-
  Removed 16 old kernels, the apt cache and two unused ISOs from the Proxmox root (35 G → 12 G used), and
  pruned 36 superseded guest snapshots and trimmed every guest, which took local-lvm from 73.7% to 67.0%.
  Merging containers was looked at first and would have saved only 6–7 G.
verified: 2026-12-19
open: 1
---

# Clean up the root disk and guest pool on thearchivist

## At a glance

| | |
|---|---|
| **What** | Host root: 18 kernels → 2, apt cache and two ISOs deleted. `local-lvm`: 38 snapshots → 2, then `fstrim` in every guest |
| **Why** | `pve-root` was 56% full, mostly with old kernels, and `local-lvm` was 73.7% full with 2.36 G free in the VG |
| **Where** | thearchivist · `/usr/lib/modules`, `/boot`, `/var/cache/apt`, `/var/lib/vz/template/iso`, thin pool `pve/data` |
| **Risk** | A broken boot if GRUB lost its entries, and losing a rollback point that was still needed. A fresh PBS backup of every guest (03:00 the same day) covers the second |
| **Rollback** | Kernels: `apt install proxmox-kernel-7.0.14-<n>-pve-signed`. Snapshots: restore the guest from PBS |
| **Verified** | `df -h /`, `/boot` and `grub.cfg` list both kept kernels; `lvs pve/data`; every guest running and its web front end answering |

## Context

The question was which containers could be merged into one to save root-disk space. Measured first:

- Container root disks live in `local-lvm`, not on `pve-root`, so merging frees nothing on the host root.
- Each Debian 13 container's base system costs about 1.2–1.5 G. Folding the five smallest single-app containers into two would save 6–7 G in `local-lvm`.
- Far more space was going to 18 installed kernels (about 1 G each), a 4.5 G apt cache and 38 snapshots, 16 of them on the Nextcloud VM.

So this change did the cleanup, and the merge stayed an option (see Follow-ups).

## What changed

| Item | Before | After |
|---|---|---|
| Installed kernels | 18 (`7.0.2-6`, `7.0.14-12` … `-33`) | 2: `7.0.14-33` (running) and `-32` |
| `/var/cache/apt` | 4.5 G | cleared |
| `local:iso` | Debian netinst, PBS 4.2, TurnKey Nextcloud 19 | Debian netinst only (still attached to VMs 101 and 211) |
| Guest snapshots | 38 on `local-lvm` | 2: `collabora-working-v2` on CT 117 and VM 105 (VM 211's `clean` is on `bulk2t` and was kept) |

```sh
# on thearchivist
apt-get purge -y proxmox-kernel-7.0.2-6-pve-signed proxmox-kernel-7.0.14-{12,14,15,16,17,19,20,23,24,25,26,28,29,30,31}-pve-signed
apt-get clean
rm /var/lib/vz/template/iso/{turnkey-nextcloud-19.0-trixie-amd64,proxmox-backup-server_4.2-1}.iso

# snapshots: check every affected guest has a backup from today, then delete, stopping on the first failure
pct delsnapshot <id> <name>   # CTs 102, 103, 109, 110, 115, 116, 117, 200
qm delsnapshot <id> <name>    # VMs 105 (15 snapshots), 106

# give freed blocks back to the thin pool
pct fstrim <id>               # every running CT
qm guest cmd <id> fstrim      # VMs 105, 106
```

Snapshots deleted:

- `preupdate` on 102, 103, 109, 110, 116 and 200. The patch runner replaces these every week anyway.
- CT 103 `pre-heimdall-2026-11-30` and `pre-games-scores-2026-12-09`. Both installs are live.
- `pre-agents-2026-12-01` on CTs 115, 116 and 117 and VM 106.
- CT 116 `clean-base`, `phase1-rgate`, `pre-phase2` and `pre-phase3` from the October responder build. `clean-base` also held a copy of `claude.env`.
- CT 117 `pre-config`, `collabora-working`, `pre-callback-caddy` and `pre-languagetool`.
- CT 200 `pre-admin-token-2026-11-25`.
- VM 105: every setup step from 2026-11-30 (`fresh-install` through `collabora-working`, `pre-callback-caddy`) and `pre-projects-import-2026-12-01`.

## Verification

```text
$ df -h /
/dev/mapper/pve-root   67G   12G   52G  18% /          (was 35G used, 56%)
$ ls /boot | grep vmlinuz
vmlinuz-7.0.14-32-pve
vmlinuz-7.0.14-33-pve
$ grep -c "menuentry .*7.0.14-3[23]" /boot/grub/grub.cfg
4
$ lvs pve/data            → 67.01%   (was 73.70%; 72.32% after the first trim, 67.05% after the prune)
$ lvs | grep snap_        → snap_vm-105-disk-0_collabora-working-v2, snap_vm-117-disk-0_collabora-working-v2
$ pct list / qm list      → every guest running except the range VMs 210 and 211 (stopped, as before)
$ curl https://{nextcloud,collabora,vaultwarden,jellyfin}.home.arpa/  → 302 200 200 302
```

## Rollback

```sh
apt install proxmox-kernel-7.0.14-31-pve-signed   # or whichever kernel is wanted back
# snapshots are gone: restore the guest from PBS (backups of 2026-12-19 03:00)
```

## Follow-ups

- [ ] Reboot once on the next scheduled power cycle and confirm the host comes up on `7.0.14-33`, the first boot since the kernel purge.

## Tradeoff

The setup snapshots on Nextcloud, Collabora and the responder were the only way back to a precise mid-build state. The PBS backups and the two `collabora-working-v2` snapshots cover the states worth returning to. The VG still has only 2.36 G free, because the thin pool's size didn't change. This freed space inside the pool. Growing the pool is the job of the [NVMe guest-storage to-do](../../todo/2026-12-02-nvme-guest-storage.md).

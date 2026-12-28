---
title: "To-do: 2 TB HDD in bay 0 as a second guest pool"
date: 2026-12-25
type: reference
status: in-progress
hosts: [thearchivist]
tags: [todo, storage, hdd, local-lvm, perc, backups]
summary: "Fit one of the two new 2 TB HDDs in empty bay 0 as an LVM-thin pool, and move the low-I/O containers off local-lvm, which crossed 80% and broke last night's backups."
verified: 2026-12-25
open: 5
---

# To-do: 2 TB HDD in bay 0 as a second guest pool

> "I have acquired two 2 TB HDDs that will fit nicely in the server bays … today I will only install a single drive. … Is moving about half of the root LXC systems to the fresh HDD a good idea?"

## At a glance

| | |
|---|---|
| **Wanted** | Room on `local-lvm` again, so snapshot backups and updates work |
| **Why** | `local-lvm` is at 80.4%. That is LVM's autoextend threshold, and the VG has no space to extend into, so LVM now refuses to create thin snapshots. The 2026-12-24 21:00 backup failed for 16 of 21 guests |
| **Recommendation** | Single-drive RAID-0 VD on the PERC (the same layout as VD2 and VD3), named **bulk2t-b** (mostly bulk storage, since the root SSD goes in the optical bay). One VG `bulk2t-b` with two parts: a thin pool `bulk2t-b-thin` for the moved container roots, and the rest as an ext4 directory storage `bulk2t-b` for bulk files. Move about half the containers to it, **picked by I/O load, not by count**: the quiet ones go to the HDD, and the database-heavy ones stay on the SSD |
| **Depends on** | — (the [NVMe to-do](2026-12-02-nvme-guest-storage.md) was dropped on 2026-12-25; the optical-bay SSD becomes the only SSD) |
| **Blockers** | 1 hardware · 4 software · 1 safety (3 cleared 2026-12-25) |

## Current state

Read live on 2026-12-25:

```text
$ megacli -PDList -aALL     → slots 1–5 Online (two ST32000645SS SAS 2 TB, two HUA721010KLA330 SATA 1 TB, PNY CS900); slot 0 empty
$ megacli BBU               → Battery State: Optimal, isSOHGood: Yes   (WriteBack cache is safe)
$ pvesm status              → local-lvm 80.40%   (it was 72.15% after the 12-18 trim and 67.0% after the 12-19 cleanup)
$ vgs pve                   → VSize <231.00g  VFree <2.36g
$ lvmconfig activation/thin_pool_autoextend_threshold → 80
$ task log, vzdump 2026-12-24 21:00:
  ERROR: Backup of VM 110 failed - lvcreate snapshot 'pve/snap_vm-110-disk-0_vzdump' error:
    Cannot create new thin volume, free space in thin pool pve/data reached threshold.
  failed: 100 102 103 104 107 108 109 110 111 112 113 115 116 117 120 200
  ok:     101 105 106 118 119     (VMs: their disks are either qcow2 on archive/bulk2t or need no LVM snapshot)
```

Actual space used on the pool, from the biggest down: CT 104 Wazuh 27.4 G, CT 100 11.4 G, VM 150 PBS root 11.1 G, CT 108 Immich 11.0 G, VM 101 7.8 G, VM 106 7.6 G, CT 115 6.4 G. There are `preupdate` snapshots on 102, 103, 109, 110, 116, 117 and 200 (from 2026-12-20), plus `collabora-working-v2` on 105/117 and `pre-grubfix` on 105.

## Which containers go to the HDD

The HDD is a 7200 rpm spindle behind the same PERC, so random I/O is about 100× slower than the SSD. Move the containers that mostly sit idle:

| Move to `bulk2t-b-thin` | Stay on the SSD (`local-lvm`) |
|---|---|
| 107 dns-audit (data is on archive/bulk2t mounts) | 104 Wazuh: an indexer that writes constantly |
| 109, 110, 111, 112, 113, 120: media automation (data is already on bulk2t) | 108 Immich: Postgres plus thumbnails |
| 116 responder | 115 Checkmk: thousands of small RRD writes |
| 100 Jellyfin: *decision below* | 200 Vaultwarden, 103 Caddy, 102 ntfy: tiny, and the family notices if they're slow |
| | 117 Collabora, and the VM root disks (105 Nextcloud DB, 150 PBS) |

The left column without Jellyfin is about 19 G actually used, which brings the pool from 80.4% to about 68%. With Jellyfin it drops to about 60%. That is 8 or 9 of the 16 containers, so "about half" is right, as long as the half is chosen this way.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **A good backup of each container right before it moves.** Snapshot-mode backups can't run until the pool is under 80%. `pct move-volume` needs the container stopped anyway, so run `vzdump <id> --mode stop --storage pbs` (stop mode needs no snapshot) first, then move it. Afterwards, re-run the failed guests and check that the next nightly job finishes with 0 errors.
- [x] **Change only the new disk on the PERC.** Before creating the VD, slot 0 must show `Unconfigured(good)`. If the drive came from another array it shows as *foreign*: clear the foreign config (`-CfgForeign -Clear`). **Never import it.** Save `megacli -LDInfo -Lall -aALL` before and after: VD0–VD3 must be unchanged. Done 2026-12-25: Tobias created VD4 `bulk2t-b` in Ctrl+R. Afterwards VD0 `boot-ssd`, VD1 `vm-storage`, VD2 `bulk2t` and VD3 `pbs2t` had the same sizes and cache policies as the morning read, `Foreign State: None` on every disk, and the PBS passthrough WWN `…e617` was still `sdd`.

### Hardware

- [x] **Identify the drive.** Model, SATA or SAS, CMR rather than SMR, power-on hours. Use `megacli -PDInfo -PhysDrv [32:0] -aALL` and `smartctl -a -d megaraid,<devid> /dev/sda`. It must be 2 TB or smaller, because the PERC 6/i can't address bigger drives. Done 2026-12-25: **Seagate ST32000645SS, SAS** 7200 rpm (the same model as bulk2t and the PBS disk; CMR), serial ending QSP4, 22,332 power-on hours, 146 start-stops, `Elements in grown defect list: 0`, 0 uncorrected read/write errors, `SMART Health Status: OK`. It's SAS, so a desktop board can't take it without an HBA (see the gaming PC to-do).
- [x] **Fit it in bay 0** in an R710 3.5" caddy. The PERC sees it as `Unconfigured(good)` (or foreign, see Safety), and hot-add works, so no reboot is needed. Done 2026-12-25: slot 0, `Online, Spun Up`, 37 °C, VD4 → `/dev/sde` (WWN `…13a3`).
- [x] **SMART long self-test passes**, with 0 reallocated, 0 pending and 0 offline-uncorrectable sectors (`smartctl -t long -d megaraid,<devid> /dev/sda`, about 4–5 h for 2 TB). Done 2026-12-25: started 11:05, `Background long   Completed` at 22,337 power-on hours (finished by 15:49, under 5 h; the 546-minute estimate is just the field's maximum value). `SMART Health Status: OK`, `Elements in grown defect list: 0`, 0 uncorrected read/write/verify errors. `Non-medium error count: 47` (not a disk-surface error; no earlier baseline).

### Software

- [ ] **Create the storage.** VD4 `bulk2t-b` exists (created in Ctrl+R on 2026-12-25: RAID-0, WriteBack, ReadAdaptive, Direct; Disk Cache Policy left at "Disk's Default", which means the drive's own cache is **Enabled**, the same as VD0–VD3) → `sgdisk -n1 /dev/sdX` → `pvcreate` → `vgcreate bulk2t-b` → thin pool `lvcreate -L 300G -T bulk2t-b/thin` (grow it later; leave VG headroom so autoextend works) → `pvesm add lvmthin bulk2t-b-thin --vgname bulk2t-b --thinpool thin --content rootdir,images` → an ext4 LV for the rest, mounted at `/mnt/pve/bulk2t-b` → `pvesm add dir bulk2t-b --path /mnt/pve/bulk2t-b --is_mountpoint yes`.
- [ ] **Move the containers.** First delete the `preupdate` snapshots on 109, 110 and 116, because `move-volume` refuses volumes that have snapshots. (Deleted 2026-12-25 with Tobias's OK; local-lvm 74.79% → 74.33%.) Then, one at a time: stop-mode backup → `pct move-volume <id> rootfs bulk2t-b-thin --delete 1` → start, and check the app. Done when `local-lvm` is under 70%.
- [ ] **Backups green again.** The 16 guests that failed on 12-24 are backed up, and the next 21:00 run reports no errors.
- [ ] **Bring the records and tooling up to date.** Add `bulk2t-b-thin` to `hosts/inventory.yml` storage and the host README. Check that `trim.sh` and `homelab-update` cover it: snapshots on the HDD pool count against its own thresholds. Confirm Checkmk alerts on the new pool.

## Decisions to make

- **Jellyfin's root disk.** It holds metadata and the transcode cache. On the HDD, library browsing and the first seconds of a transcode get a little slower, and it frees 11 G. It can move back once the gaming PC takes over transcoding ([gaming PC to-do](2026-12-25-gaming-pc-node.md)).
- **The 2026-12-20 `preupdate` snapshots on the containers staying on the SSD** (102, 103, 117, 200). They're 5 days old and those updates came back clean. Deleting them frees a little more.
- **The second 2 TB drive.** See the gaming PC to-do: the PBS datastore disk is SAS, so it can't simply move to a desktop board.
- **Added 2026-12-27:** [to-do 12](2026-12-27-storage-layout.md) wipes `bulk2t-b` for a RAID-5. Decide whether the containers still move here first.

## Plan sketch

1. Fit the drive, read its identity and SMART, then start the long test.
2. Once the test passes, create the VD, VG, pool and Proxmox storage.
3. Move 107, 116 and the media containers, then decide on Jellyfin.
4. Re-run the failed backups, then watch the 21:00 job.
5. Write it up in `docs/writeups/changes/`.

## Done when

- `pvesm status` shows `local-lvm` under 70% and `bulk2t-b-thin` active, a nightly backup finishes with 0 errors, and the family's Jellyfin and request apps work as before.

---
title: "To-do: Four 2 TB drives as one RAID-5 media pool"
date: 2026-12-27
type: reference
status: planned
hosts: [thearchivist, ambry, vm150-pbs, vm101-samba, vm105-nextcloud, ct108-immich]
tags: [todo, storage, hdd, raid, perc, media, immich, nextcloud, backups]
summary: "Once the SSD frees the last bay, put four 2 TB SAS drives in one RAID-5 for media, and keep the 1 TB mirror for photos and documents."
verified: 2026-12-27
open: 8
---

# To-do: Four 2 TB drives as one RAID-5 media pool

> "I have another 2TB sas hdd drive, which will fill all drive bays on thearchivist. That leaves 4 2TB drives, and 2 1TB sata drives. If I want to optimize my media storage, what is your choice layout?"

## At a glance

| | |
|---|---|
| **Wanted** | One big media pool that survives a drive failure, and enough protected space for four people using Immich and Nextcloud daily |
| **Why** | Media sits on a single drive and isn't backed up. `bulk2t-b` is blank, and the PBS drive is freed once Ambry has taken over the backups |
| **Recommendation** | 4 × 2 TB SAS in RAID-5 (6 TB) for media. The 2 × 1 TB SATA RAID-1 (`archive`) stays as it is for Immich, Nextcloud files and the family share |
| **Depends on** | [Optical-bay SSD](2026-12-18-root-ssd-optical-bay.md), which frees slot 5. The [Samba to-do](2026-11-30-retire-samba.md) shrinks the 400 G disk that the space sums below rely on |
| **Blockers** | 2 hardware · 3 software · 3 safety |

## Current state

Read live on 2026-12-27:

```text
megacli -LDInfo:  VD1 vm-storage RAID-1, 2 drives (archive) · VD2 bulk2t · VD3 pbs2t · VD4 bulk2t-b (each a single-drive RAID-0)
megacli -PDList:  slots 0, 1, 3 = ST32000645SS SAS 2 TB · slots 2, 4 = HUA721010KLA330 SATA 1 TB · slot 5 = PNY CS900
SMART:            all healthy, no bad sectors. Power-on hours: 2 TB drives 22,370 / 36,355 / 36,354; 1 TB pair about 59,400 each
                  (last long self-test on each 1 TB drive: "Aborted by host")
df:               archive 81G of 916G, 788G free · bulk2t 398G of 1.9T · bulk2t-b has no partition or filesystem
bulk2t data:      media and torrents 378G. 182 files (340 GiB) are hardlinked between the two, so they must stay on one filesystem
Ambry:            one 465.8G SATA laptop drive (ST9500325AS), 175G used, 241G free
Immich quotas:    three accounts at 100 GiB, one account with none
Nextcloud:        default_quota 50 GB, one account so far
```

## Target layout

| Drives | Setup | Usable | Holds |
|---|---|---|---|
| 1.92 TB SSD (optical bay) | single | about 1.5 TB for guests | Proxmox and guest system disks |
| 4 × 2 TB SAS | RAID-5 | 6 TB | Media, torrents, AI models, range VMs, flow data, and a nightly copy of the photos and documents |
| 2 × 1 TB SATA | RAID-1 (unchanged) | 1 TB | Immich, Nextcloud files, family share |

RAID-6 or RAID-10 would give 4 TB. Media is replaceable, so RAID-5's extra 2 TB is worth its weak point: a second failure during a rebuild loses the array. The photos' main copy stays off it for that reason.

## Is 1 TB enough for four people?

Yes, with quotas of 100 GB in Immich and 50 GB in Nextcloud (decided 2026-12-27, to be raised only if necessary):

| On `archive` | Most it can take |
|---|---|
| Immich: 4 × 100, plus about 25% for thumbnails and converted video, which the quota doesn't count | about 500 GB |
| Nextcloud data disk (4 × 50 fills it, so it may need a small increase one day) | 200 GB |
| Samba after shrinking (size to be decided; 50 GB assumed) | 50 GB |
| Other VM disks and DNS logs | about 45 GB |
| **Total** | **about 795 GB of 916 GB** |

With Samba's disk left at 400 GB, the total could reach about 1,145 GB and wouldn't fit. Real use is far lower: photos and videos taken in 2026 come to 4.8 GiB across all accounts.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **Prove Ambry before wiping the PBS drive.** It took over the nightly job on 2026-12-27. Wait for about two weeks of clean runs, then test-restore one VM and some Immich photos. Restores passed on 2026-12-28 ([evidence](../writeups/changes/2026-12-28-backups-to-ambry.md)); the two weeks end 2027-01-10. Wiping VD3 destroys the older backup copy.
- [ ] **Copy `bulk2t` to `archive` and verify it before building the array,** because the build erases all four 2 TB drives. Use `rsync -aHAX --sparse` (`-H` keeps the hardlinks; without it the copy nearly doubles). Stop the media containers and VM 119 first. Compare file counts, sizes and checksums, and check free space on the day.
- [ ] **Leave VD1 (`archive`) alone.** Save `megacli -LDInfo -Lall -aALL` and `-PDList` before and after, and match the 2 TB drives by serial number, not slot order.

### Hardware

- [ ] **Fit the fourth 2 TB drive in slot 5** after the server has booted without the PNY. Confirm it's SAS (the PERC can't mix SAS and SATA in one array), then pass a SMART long test.
- [ ] **Give Ambry a bigger disk:** SATA, 2 TB or more. At full quotas the photos and files alone are about 700 GB, against 241 GB free. This is the first thing to run out.

### Software

- [ ] **Set the missing Immich quota.** One account has none.
- [ ] **Alerts:** a degraded PERC array or failed drive (there will be no free bay for a spare), and `archive` at 70%.
- [ ] **Nightly copy of Immich and the Nextcloud files from `archive` to the RAID-5,** with one test restore. Include Immich's database dumps.

## Decisions to make

- **Whether to skip the quiet-container move in [to-do 8](2026-12-25-hdd-guest-pool.md).** `bulk2t-b` gets wiped here, so anything put on it has to move again. Recommended: leave it empty, unless `local-lvm` (74.25% on 2026-12-27) nears 80% before the SSD is in.
- When to retire the 1 TB pair. If they fail or fill up, Immich can move to the RAID-5. Run a long self-test on both in the meantime.

## Plan sketch

1. Finish the SSD move, upgrade Ambry's disk and prove its restores.
2. ~~Retire VM 150~~ (off since 2026-12-28); remove the disabled `pbs` storage entry.
3. Fit and test the fourth drive.
4. Copy `bulk2t` to `archive` and verify it.
5. Delete VD2, VD3 and VD4, build the RAID-5, create the filesystem (GPT, since it's over 2 TB) and mount it at `/mnt/pve/bulk2t`, so no guest config changes.
6. Copy everything back, verify it, start the guests, then remove the temporary copy.
7. Add the nightly copy and alerts, then update `hosts/inventory.yml` and write it up.

## Done when

- Jellyfin plays and a new download imports as a hardlink from the RAID-5, `megacli` shows it Optimal, a test alert arrives, and a photo restores from both Ambry and the nightly copy.

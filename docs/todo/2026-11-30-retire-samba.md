---
title: "To-do: Consider retiring the Samba server"
date: 2026-11-30
type: reference
status: planned
hosts: [vm101-samba, vm105-nextcloud, sentrygate, thearchivist, vm150-pbs]
tags: [todo, samba, nextcloud, family, decommission]
summary: "Decide whether Nextcloud replaces the Samba VM, and if so move the files and shut Samba down without losing anything."
verified: 2026-11-30
open: 8
---

# To-do: Consider retiring the Samba server

> "Considering retiring samba server."

> **Updated 2026-12-27:** the family stops using it soon, but VM 101 stays, with a smaller data disk, for Tobias's own backend development. Where this file says to stop or destroy the VM, shrink it instead.

## At a glance

| | |
|---|---|
| **Wanted** | A decision, then, if the answer is yes, one family file store (Nextcloud) instead of two |
| **Why** | Samba never worked from the family LAN: the router's client isolation drops same-network traffic. Nextcloud (VM 105, deployed 2026-11-30) does the same job over HTTPS, with phone apps, sharing and in-browser editing |
| **Recommendation** | **Yes, retire it, but not yet.** Nextcloud has to be monitored and backed up first, and Samba should stay stopped-but-kept for a month after the move |
| **Depends on** | Nextcloud's own open items (monitoring, PBS coverage) in [vm105-nextcloud](../../hosts/vm/vm105-nextcloud/README.md) |
| **Blockers** | 1 hardware · 4 software · 3 safety |

## Current state

Read live on 2026-11-30:

| | Samba (VM 101) | Nextcloud (VM 105) |
|---|---|---|
| Data disk | 400 GB (`archive`), 4 × 100 GB user quotas | 200 GB (`archive`, qcow2) |
| Data in use | one family folder 26 G, `tobias-share` 6.1 G, the other two empty | new |
| RAM | 2 GiB | 2 GiB |
| Reachable by family | Tailscale only (the LAN is blocked by AP isolation) | Tailscale → Caddy → HTTPS |
| Monitored / backed up | Checkmk, Wazuh, PBS nightly | Checkmk, Wazuh, PBS nightly (all confirmed 2026-12-18; no test restore yet) |

`smbstatus` showed no open sessions at the time of the check. One check isn't proof that nobody uses it.

## Blockers

### Safety

- [ ] **Nextcloud must not become the only copy before it's backed up.** Confirm VM 105 is in the nightly vzdump job, and do one test restore of a file, before anything is deleted from Samba.
- [ ] **Keep a way back.** After migrating: take a final PBS backup of VM 101, mark it protected, then `qm stop 101` (don't destroy it) for at least 30 days. Destroy it only after nobody has asked for a missing file.
- [ ] **Close the doors Samba opened.** Remove the Sentry DNAT rule (WAN → 192.168.10.120:445) and any Tailscale ACL entries for 445, and drop the VM's tailnet node. A stopped VM behind a stale port-forward is a trap for the next thing that gets that IP (.120 is inside the DHCP pool).

### Hardware

- [ ] **Space check on the `archive` mirror.** 32 G fits easily in Nextcloud's 200 GB disk today, but four 100 GB quotas don't. Set Nextcloud per-user quotas (e.g. 50 GB) or grow its data disk *before* the move, and leave the thin-pool guard's headroom intact.

### Software

- [ ] **Find every user of the shares first.** Watch `smbstatus` and the Samba logs for a week, and ask the family: mapped drives, scanner-to-folder and Windows backups would all silently break.
- [x] **Nextcloud monitoring.** Done and verified 2026-12-18: Checkmk host `nextcloud` (21 services OK) and Wazuh agent `022` Active ([coverage change](../writeups/changes/2026-12-18-monitoring-patching-coverage.md)). Was: enroll its Checkmk and Wazuh agents (an open item on VM 105). Samba is monitored and Nextcloud isn't, so the swap would be a step backwards until this is done.
- [ ] **Shared folder.** `tobias-share` needs a Nextcloud equivalent: the Group folders app, or a share from one account. The app store is off, so toggle it for the install, as in the VM 105 runbook.
- [ ] **Shrink the data disk** (added 2026-12-27). Once the family files have moved and been checked, and a protected PBS backup exists: add a new small disk, copy over what stays, switch `/srv/family` to it, then remove the 400 G disk. That is safer than shrinking the raw image in place. 26 G was in use on 2026-12-27, about 25 G of it Takeout zips and extracted photos in one family member's folder; get the owner's OK before removing those.
- [ ] **Clean up after.** *(Only if the VM is ever destroyed; while it stays, update its records instead.)* Remove VM 101 from `homelab-update`, Checkmk, Wazuh, PBS jobs, `hosts/inventory.yml` and the site. Mark its README `status: retired`.

## Decisions to make

- Retire, or keep Samba for one use it does better (fast LAN bulk copies from a desktop). A middle path: Nextcloud's **External storage** app mounts the Samba share inside Nextcloud during the transition.
- Per-user Nextcloud quotas.

## Plan sketch

1. Clear the Nextcloud monitoring and backup items.
2. A week of share-usage observation, and ask the family.
3. Create Nextcloud accounts, then copy each user's folder in on the server side (`rsync` into the user's files dir, then `occ files:scan <user>`), so nothing goes over Wi-Fi.
4. Have each person check their files in Nextcloud.
5. Final PBS backup (protected), stop VM 101, remove the DNAT/ACL entries, and set a 30-day calendar check.
6. Destroy VM 101, free the 400 GB, and write the change writeup.

## Done when

- Every file that was on Samba opens from the owner's Nextcloud account on their phone, VM 101 is stopped with a protected backup, and no firewall rule points at .120.

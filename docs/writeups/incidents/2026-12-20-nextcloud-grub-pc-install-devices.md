---
title: Weekly patch run fails on nextcloud-vm with grub-pc half-configured
date: 2026-12-20
type: incident
status: complete
hosts: [thearchivist, vm105-nextcloud]
tags: [homelab-update, apt, grub, nextcloud, turnkey]
summary: >-
  The 2026-12-20 patch run failed on VM 105 because the grub-pc upgrade stopped at "You must correct
  your GRUB install devices": its debconf install_devices answer was empty. Set it to the scsi0 by-id
  path after a snapshot, and dpkg finished with grub-install success for /dev/sda.
verified: 2026-12-20
open: 2
---

# Weekly patch run fails on nextcloud-vm with grub-pc half-configured

## At a glance

| | |
|---|---|
| **Symptom** | `homelab-update.service` failed; log line `FAIL: nextcloud-vm (105) apt exit 100 … E: Sub-process /usr/bin/dpkg returned an error code (1)` |
| **Impact** | Nextcloud kept running. VM 105's apt was stuck with `grub-pc` half-configured from 08:41 to 16:20 CST, so every apt run on it would fail |
| **Root cause** | debconf `grub-pc/install_devices` was empty, so the non-interactive postinst refused to run `grub-install` |
| **Fix** | Took snapshot `pre-grubfix`, set `install_devices` to `/dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_drive-scsi0` and ran `dpkg --configure -a` |
| **Prevention** | The answer is now set, so later grub-pc upgrades on VM 105 configure without asking |
| **Detected by** | A person: `systemctl --failed` on thearchivist during a "what's abnormal right now" check |

## Timeline

Times are CST. VM 105 logs in UTC (CST + 6 h).

| Time | Event |
|---|---|
| 08:37 | `homelab-update` starts on VM 105, the first weekly run since VM 105 joined the runner on 2026-12-18 |
| 08:41 | dpkg configures `grub-pc` 2.12-9+deb13u4 and leaves it `half-configured` |
| 08:42 | Runner logs `FAIL: nextcloud-vm (105) apt exit 100` and continues with the remaining guests |
| 08:49 | Runner exits 1 and `homelab-update.service` is marked failed |
| 16:18 | Found with `systemctl --failed` on thearchivist |
| 16:20 | Snapshot `pre-grubfix` taken; install device set; `dpkg --configure -a` succeeds |

## Diagnosis

| Hypothesis | Test | Result |
|---|---|---|
| A Nextcloud or PHP package broke the run | `dpkg --audit` on VM 105 | ruled out: the only package listed was `grub-pc`, "only half configured" |
| The grub-pc postinst can't work out where to install | `DEBIAN_FRONTEND=noninteractive dpkg --configure grub-pc` | confirmed: `You must correct your GRUB install devices before proceeding` |
| The debconf answer is missing | `debconf-show grub-pc` | confirmed: `grub-pc/install_devices:` empty, `install_devices_failed_upgrade: true` |
| The VM boots by UEFI, so grub-pc is the wrong target | `qm config 105` and `lsblk` | ruled out: `bios: seabios`, `boot: order=scsi0;ide2`, `sda` has a `dos` partition table |

## Root cause

On a BIOS machine, the grub-pc postinst reinstalls GRUB's boot code to the disks listed in the debconf
answer `grub-pc/install_devices` on every upgrade. VM 105 came from the TurnKey appliance image, which
never set that answer. An empty answer makes the postinst ask which disk to use. The runner runs apt
non-interactively, so nothing could answer and the postinst exited 1, leaving the package
half-configured. This was VM 105's first grub-pc upgrade through the runner, so the gap hadn't shown
before.

The answer is set to the disk's by-id path rather than `/dev/sda`, because `sda` and `sdb` (the 200 G
data disk) can swap names between boots.

## Fix

```sh
# on thearchivist
qm snapshot 105 pre-grubfix --description "before setting grub-pc/install_devices after failed 2026-12-20 patch run"
# inside VM 105 (run through qm guest exec)
echo "grub-pc grub-pc/install_devices multiselect /dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_drive-scsi0" | debconf-set-selections
DEBIAN_FRONTEND=noninteractive dpkg --configure -a
```

## Verification

```text
$ dpkg --configure -a        # tail
  grub-install success for /dev/sda
Generating grub configuration file ...
Found linux image: /boot/vmlinuz-6.12.122+deb13-amd64
Found linux image: /boot/vmlinuz-6.12.118+deb13-amd64
Found linux image: /boot/vmlinuz-6.12.107+deb13-amd64
done
$ dpkg --audit               # no output
$ grep " grub-pc" /var/log/dpkg.log | tail -1
2026-12-20 22:20:28 status installed grub-pc:amd64 2.12-9+deb13u4
$ apt-get -s upgrade | tail -1
0 upgraded, 0 newly installed, 0 to remove and 1 not upgraded.   # wazuh-agent, held on purpose
```

The VM hasn't been rebooted since the fix, so booting from the new GRUB is still unproven (see Follow-ups).

## Rollback

```sh
qm rollback 105 pre-grubfix   # returns VM 105 to the half-configured state from before the fix
```

## Prevention

The debconf answer persists, so later grub-pc upgrades on VM 105 configure without asking. Other
appliance-image VMs could have the same gap. Before adding one to the runner, check that
`debconf-show grub-pc` lists a disk.

The repo copy of `homelab-update` doesn't list VM 105 at all. The live script on thearchivist has
changes from 2026-12-18 that were never committed (see Follow-ups).

## Follow-ups

- [ ] Reboot VM 105 when nobody is using Nextcloud, confirm it boots and serves `https://nextcloud.home.arpa`, then delete the snapshot with `qm delsnapshot 105 pre-grubfix`. The snapshot grows on `local-lvm`, which is 79% full.
- [ ] Bring `hosts/physical/thearchivist/homelab-update/homelab-update` up to date with the live `/usr/local/sbin/homelab-update`: the 2026-12-18 guest additions (117; VMs 105, 118, 119), the `wazuh-agent` holds for them, and `DPkg::Lock::Timeout=600`. Keep `NTFY_URL` and `NTFY_TOKEN` as `<SET-ON-HOST>`. When no lines differ except those two, `diff <(ssh root@192.168.10.202 cat /usr/local/sbin/homelab-update) hosts/physical/thearchivist/homelab-update/homelab-update` closes this item.

## Lessons

When a VM built from an appliance image joins the patch runner, check any package with an interactive
postinst (grub-pc is the usual one) before its first unattended run. The runner failed safely: it
logged the failure, moved on to the next guest, and marked the unit failed.

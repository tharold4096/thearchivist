---
title: Quiet Checkmk's false alarms and let the responder see inside every guest
date: 2026-12-27
type: change
status: complete
hosts: [ct115-checkmk, ct116-responder, thearchivist, ct102-ntfy]
tags: [checkmk, alerting, noise, responder, claude, monitoring]
summary: >-
  161 of the responder's 245 jobs since October were noise (boot-time host-downs, NTP, CPU spikes).
  Checkmk now holds pages during boot, needs three bad checks in a row and averages CPU over 30 minutes.
  The responder waits for blips to clear, stops repeating itself, and can read every guest.
verified: 2026-12-28
open: 1
---

# Quiet Checkmk's false alarms and let the responder see inside every guest

## At a glance

| | |
|---|---|
| **What** | Nine new Checkmk rules and one edited, a notification window, and a read-only gate on the Proxmox host for the responder |
| **Why** | Alerts fired every morning and all day for things that fixed themselves, and the responder could only look inside Jellyfin |
| **Where** | CT 115 (rules, 2 → 4 cores), CT 116 (`/opt/responder`), thearchivist (`/usr/local/sbin/pve-read`) |
| **Risk** | A real failure between 22:50 and 08:05 pages at 08:05, not at once. A clock that stops syncing pages after 6 h, not 1 h |
| **Rollback** | See below; both configs were backed up first |
| **Verified** | 71 unit tests, refusal tests on the gate, a live self-test and one silent live diagnosis, 2026-12-27 |

## What the logs showed

Source: the responder's job database and Checkmk's `nagios.log`, 2026-10-12 to 2026-12-27.

| Responder jobs | Count | Verdict |
|---|---|---|
| Created 07:45–08:05 | 73 | False. Hosts were still down from the nightly power-off when Checkmk started |
| `NTP Time` (pbs, thearchivist) | 39 | False. Chrony polls every 17 min, so two missed polls crossed the limit. Offsets were under 1 ms |
| Proxmox CPU utilization | 19 | Mostly false. Single one-minute samples; but Checkmk's own CT really was short of CPU |
| `Check_MK Discovery` | 16 | Housekeeping, not an outage |
| `Systemd Timesyncd Time` | 13 | False. VM clocks are ~0.5 s off after a restart and correct themselves |
| 22:50 onwards | 1 | Power-off |
| Everything else | 84 | Mostly real, but only a handful of causes: the thin pool filling (16 jobs, 12-24), a backup failure (13, 11-24), the LAN re-cabling (11, 12-05) |

Two faults were hidden by the noise:

- **`budget` had no Proxmox data from 12-02.** Proxmox calls it `budget-vm`, so its backup check was stuck on an old "OK". `nextcloud-vm` had the same mismatch.
- **Responder jobs whose recovery never arrived stayed open for good,** and swallowed every later alert for that check.

## What changed

| Checkmk setting | Before | After |
|---|---|---|
| Notification period, hosts and services | always | `server_awake`, 08:05–22:50. Anything still broken at 08:05 pages then |
| Bad checks in a row before a service problem counts | 1 | 3 |
| Proxmox CPU utilization | one sample, 90/95% | 30-minute average, 90/98% |
| `NTP Time` time since last sync | 30 min / 1 h | 3 h / 6 h (offset limits unchanged) |
| Timesyncd offset | 200 / 500 ms | 1 s / 5 s |
| Threads on thearchivist | 2000 / 4000 | 4000 / 8000 |
| `Check_MK Discovery` | pages | UI only |
| Snapshot age, collabora and nextcloud | 8 / 15 d | 90 / 180 d (kept on purpose) |
| Piggyback names | — | `budget-vm` → `budget`, `nextcloud-vm` → `nextcloud` |

**Responder:**

- Waits 3 minutes before starting Claude, and drops the job if the alert has cleared.
- Diagnoses the same check at most twice a day, and the same check across several hosts once per 30 minutes.
- Gives Claude the other alerts from the same moment, so it can look for one common cause.
- Closes jobs still open after 24 h.
- New tool `pve-read <guest|thearchivist> <summary|errors|time|storage|backups>`, enforced by [`deploy/pve-read`](../../../hosts/lxc/ct116-responder/deploy/pve-read): a forced command on the host, fixed targets and verbs, no write verbs, only from CT 116. Logs of vaultwarden, budget, nextcloud, couple and responder are refused.
- The public journal now also drops email addresses, public IPs, and any record that names an arr-stack host.

CT 102's root disk was at 85%, a real warning: `apt-get clean` took it to 54%.

## Rollback

```sh
# Checkmk rules (on thearchivist)
pct exec 115 -- sh -c 'cd /omd/sites/monitoring && tar xzf /root/cmk-backup-20261227/etc-check_mk.tgz && su - monitoring -c "cmk -R"'
# Responder
pct exec 116 -- sh -c 'tar xzf /root/responder-before-20261227.tgz -C / && systemctl restart responder'
# Gate
rm /usr/local/sbin/pve-read /usr/local/lib/pve-read-guests.py /etc/sudoers.d/pve-read && userdel -r rgate
```

## Follow-ups

- [x] Checked 2026-12-28: no notifications from 18:00 the evening before through the morning. Check the first boot after this change (2026-12-28): no pages before 08:05, and none after it for hosts that came up normally.
- [ ] After a week, recount responder jobs and see what still repeats.

---
title: "Vigil: a hardened always-on node from a 512 MB laptop"
date: 2026-12-27
type: build
status: in-progress
hosts: [vigil, ct115-checkmk, ct104-wazuh, sentrygate]
tags: [monitoring, hardware, debian, hardening, nftables, smart]
summary: >-
  Turned an old 512 MB Acer laptop into a headless Debian 13 node that stays up when the server doesn't.
  The base is hardened and monitored; the checks and the alert path come next.
verified: 2026-12-28
open: 2
---

# Vigil: a hardened always-on node from a 512 MB laptop

## At a glance

| | |
|---|---|
| **Goal** | Something that notices when the Archivist is off, late or broken |
| **Stack** | Debian 13, nftables, Checkmk agent, Wazuh agent |
| **Hosts** | [vigil](../../../hosts/physical/vigil/README.md) (192.168.10.4) |
| **Entry points** | SSH from the lab, keys only |
| **Result** | Base system done, using 137 MB of its 512 MB. The checks and alerts [followed a day later](2026-12-28-ntfy-and-gatus-on-vigil.md) |
| **Config** | [`hosts/physical/vigil/`](../../../hosts/physical/vigil/) |

## Context

ntfy, Checkmk and Wazuh all run on the Archivist, which powers off every night. If it doesn't come back, nothing is left to say so. The [to-do](../../todo/2026-12-25-always-on-monitor-laptop.md) covers the whole project; this is its first half.

## Design

- **64-bit after all.** The Celeron M 520 supports it, so current Debian works.
- **It stays alongside Checkmk.** Checkmk knows the inside of 23 hosts, and 512 MB can't replace that. Vigil will answer a narrower question: is the lab up?
- **No Tailscale.** Its only route out is through Sentry Gate, so its own tailnet link would fail together with Sentry's.
- **Its battery is its UPS.** It holds about 95% of its design capacity, so it needs no slot on the real one.
- **No root over SSH,** including from the admin laptop. Root is `su -` after a normal login.

## What was built

1. Installed Debian 13 without a desktop, after checking the image's signature and checksum.
2. Set a static address, ignored the lid switch and disabled sleep. Tested with the lid closed.
3. Tested the drive: the long SMART test passed, with no reallocated, pending or uncorrectable sectors.
4. Turned off SSH passwords and root login, then added a firewall that drops inbound traffic by default.
5. Turned on unattended security updates, with a reboot at 10:00 when one is needed.
6. Added a clean shutdown at 15% battery.
7. Enrolled it in Wazuh (agent 025) and Checkmk.

## Issues hit

- **Symptom:** the drive parked its heads 16 times in 10 minutes.
  **Cause:** power management level 128, the laptop default.
  **Fix:** [`disk-apm.service`](../../../hosts/physical/vigil/disk-apm.service) sets 254. The next 10 minutes added none.

## Verification

- A password login over SSH is refused.
- From the Archivist, only port 22 answers. The Checkmk agent port opens only to Checkmk.
- Checkmk shows 18 services: 17 OK and one harmless discovery warning.
- The Wazuh agent is active.

## Follow-ups

- [x] Install an ntfy that keeps working while the Archivist is off, and test it that way. (Installed 2026-12-28. Proven 2026-12-28: the Archivist was shut down and left the network at 20:55, and the Gatus alert reached the phone.)
- [x] Add the Gatus checks: Sentry, DNS, the internet, and the Archivist being up by 08:00. Done 2026-12-28.
- [ ] Add an outside dead-man check, so that Vigil or the internet connection failing is noticed too.
- [ ] Test the low-battery shutdown by unplugging it.

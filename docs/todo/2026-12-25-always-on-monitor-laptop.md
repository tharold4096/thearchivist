---
title: "To-do: Always-on monitoring node on the 512 MB laptop"
date: 2026-12-25
type: reference
status: in-progress
hosts: [vigil, sentrygate, thearchivist]
tags: [todo, monitoring, alerting, hardware, laptop]
summary: "Turn the old 512 MB laptop into a tiny always-on watcher that stays up when the Archivist powers off each night and can still raise an alert if the Archivist or Sentry fails."
verified: 2026-12-28
open: 1
---

# To-do: Always-on monitoring node on the 512 MB laptop

> "I still have the 512 MB RAM laptop that was planned to be an always-on node for monitoring."

## At a glance

| | |
|---|---|
| **Wanted** | Something that watches the lab when the Archivist is off or broken |
| **Why** | Every alert path (ntfy CT 102, Checkmk CT 115, Wazuh CT 104) runs **on** the Archivist. The Archivist powers off at 22:55 every night (`/etc/cron.d/archivist-nightly-off`) and wakes on the RTC, so nothing notices if it doesn't come back, or if it dies during the day |
| **Recommendation** | A minimal headless Linux with Gatus (one Go binary, about 30 MB of RAM) rather than Uptime Kuma (Node, 150 MB or more), alerting through a path that doesn't touch the Archivist. A NUT client too, so the laptop's battery acts as its UPS |
| **Depends on** | [Lab switch](2026-12-25-lab-switch.md) |
| **Blockers** | 1 hardware · 0 software · 0 safety |

## Current state

The laptop is [Vigil](../../hosts/physical/vigil/README.md) (192.168.10.4) since 2026-12-27: installed, hardened and monitored ([writeup](../writeups/builds/2026-12-27-vigil-always-on-node.md)). ntfy and the Gatus checks run on it since 2026-12-28 ([writeup](../writeups/builds/2026-12-28-ntfy-and-gatus-on-vigil.md)). What is left is the test with the Archivist off, and the BIOS setting. The July plan scoped Uptime Kuma for Sentry (then called "Arch"). It never went there.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [x] **Harden it like any other lab host.** Lab LAN only, SSH keys only, no DNS or DHCP service, unattended security updates, and enrolled in Wazuh and Checkmk. Done 2026-12-27.
- [x] **An alert path that works with the Archivist off.** ntfy on CT 102 is down whenever the Archivist is. Either publish to a hard-to-guess topic on ntfy.sh with the message text kept generic, or run a second ntfy on the laptop and subscribe to it from your phone over Tailscale. Test it with the Archivist powered off. ntfy moved to Vigil on 2026-12-28 and pushes reach a locked phone. Proven 2026-12-28: the Archivist was shut down and left the network at 20:55, and the Gatus alert reached the phone.

### Hardware

- [x] **Check what the CPU and disk can do.** `grep -wo lm /proc/cpuinfo` from a live USB: if it prints nothing, the CPU is 32-bit, and Debian 13 has dropped i386. Also run SMART on the disk, since an old laptop drive is the likeliest part to die. Done 2026-12-27: 64-bit, and the long SMART test passed.
- [ ] **Make it come back by itself.** (Lid and battery done 2026-12-27; the BIOS setting is left.) Power on after AC loss in the BIOS (or Wake-on-LAN from Sentry), `HandleLidSwitch=ignore`, and a battery that can ride out a short outage.
- [x] **Wire it to the switch** (a 100 Mbit NIC is fine for this) and give it a static IP or DHCP reservation. Done: 192.168.10.4.

### Software

- [x] **Install the OS and remote access.** Done 2026-12-27 with Debian 13 amd64. Tailscale was left out on purpose: its only route is through Sentry, which already provides the tailnet path. Original note: Debian 13 amd64 if the CPU is 64-bit. Otherwise Debian 12 i386 (supported to mid-2028) or Alpine x86. Then Tailscale with a tag that lets the admin laptop reach it, and nothing more.
- [x] **Set up the checks.** Done 2026-12-28: 14 checks, 11 of which page. The Archivist is checked by ping and the Caddy front page, because 8006 is closed to Vigil. Every alert fired in a broken-target test, and one real one reached the phone. Original note: Gatus checks: Sentry (ping, DNS answer, the WAN through to the internet), the Archivist (8006, plus "up by 08:00" after the 07:45 wake, with quiet hours 22:50–07:55), the family apps through Caddy, and the NUT UPS status from Sentry. Then send a test alert of each kind.

## Decisions to make

- ~~Which alert path (see Safety 2).~~ Decided 2026-12-28: ntfy on Vigil, reached over Tailscale through Sentry.
- Whether to trim the Checkmk agent if RAM is tight. Gatus, Tailscale, the Wazuh agent and Checkmk should fit in 512 MB on a minimal install, but leave headroom and add zram swap.

## Plan sketch

1. Check the CPU and disk from a live USB, then pick the OS.
2. Install, harden, add Tailscale, then enroll in Wazuh and Checkmk.
3. Set up Gatus checks and alerts, and test each one with the target actually down.
4. Write it up in `docs/writeups/builds/` and add a host page.

## Done when

- With the Archivist powered off outside the quiet hours, your phone gets an alert within a few minutes, and it gets one if the Archivist isn't up by 08:00.

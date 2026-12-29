---
title: "vigil — always-on watcher"
date: 2026-12-27
type: host
status: running
hosts: [vigil]
tags: [physical, monitoring, alerting]
summary: "Always-on watcher: phone alerts (ntfy) and the checks that notice when the Archivist is down (Gatus)"
verified: 2026-12-28
open: 3
---

# vigil

> The one machine meant to stay up and notice when the server doesn't. It runs the lab's phone alerts and 14 checks. An alert with the Archivist actually off was proven on 2026-12-28.

## At a glance

| | |
|---|---|
| **Role** | Always-on watcher: phone alerts (ntfy) and the checks that notice when the Archivist is down (Gatus) |
| **Kind** | Physical machine (Acer Aspire 3690 laptop) |
| **OS** | Debian 13.8, no desktop |
| **Address** | 192.168.10.4/24 |
| **Resources** | Celeron M 520 (one 64-bit core), 512 MB RAM (about 156 MB in use), 80 GB Toshiba MK8034GSX |
| **Web UI** | <http://192.168.10.4:8080> (Gatus) · <http://ntfy.home.arpa> |
| **Schedule** | Always on |
| **Power** | Its own battery, about 95% of design capacity. Not on the UPS |
| **Monitored by** | Checkmk (18 services), Wazuh agent 025 |
| **Backed up by** | Nothing. The configs are in this folder |

## Ports

| Port | Proto | Service | Bound to | Reached via |
|---|---|---|---|---|
| 22 | tcp | sshd (keys only, no root) | all | lab LAN only |
| 80 | tcp | ntfy | all | lab LAN and Tailscale (through Sentry) |
| 8080 | tcp | Gatus status page | all | lab LAN and Tailscale (through Sentry) |
| 6556 | tcp | Checkmk agent | all | Checkmk (192.168.10.215) only |

## Depends on / needed by

- **Needs:** [sentrygate](../sentrygate/README.md) (gateway, DNS)
- **Needed by:** [ct115-checkmk](../../lxc/ct115-checkmk/README.md), [ct116-responder](../../lxc/ct116-responder/README.md), [thearchivist](../thearchivist/README.md) (patch reports, disk-space alerts)

It has no Tailscale of its own. Its only way out is through Sentry Gate, so a second tailnet path would fail at the same moment as the first.

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`nftables.conf`](nftables.conf) | `/etc/nftables.conf` | Drops everything inbound except SSH, ntfy, the status page and ping from the lab, and the Checkmk agent port from Checkmk |
| [`ntfy/server.yml`](ntfy/server.yml) | `/etc/ntfy/server.yml` | Phone alerts. Logins and tokens live in `/var/lib/ntfy/user.db` |
| [`gatus/config.yaml`](gatus/config.yaml) | `/etc/gatus/config.yaml` | The 14 checks, what pages, and the overnight quiet window |
| [`gatus/gatus.service`](gatus/gatus.service) | `/etc/systemd/system/` | Runs Gatus as its own locked-down user. Topic and token: `/etc/gatus/gatus.env` (`<SET-ON-HOST>`, 600) |
| [`10-keys-only.conf`](10-keys-only.conf) | `/etc/ssh/sshd_config.d/` | SSH keys only, no root login |
| [`low-battery-check`](low-battery-check) | `/usr/local/sbin/` | Shuts down cleanly when unplugged at 15% battery or less |
| [`low-battery.service`](low-battery.service), [`low-battery.timer`](low-battery.timer) | `/etc/systemd/system/` | Runs that check every minute |
| [`disk-apm.service`](disk-apm.service) | `/etc/systemd/system/` | Stops the drive from parking its heads constantly |
| [`logind-lid.conf`](logind-lid.conf) | `/etc/systemd/logind.conf.d/` | Keeps running with the lid closed |
| [`52vigil`](52vigil) | `/etc/apt/apt.conf.d/` | Unattended security updates, with a reboot at 10:00 if one is needed |
| [`interfaces`](interfaces) | `/etc/network/` | Static address |

## Operating it

Root is deliberately not reachable over SSH. Log in as the normal user, then `su -`.

```sh
systemctl list-timers low-battery.timer
DRY=1 LOW=101 /usr/local/sbin/low-battery-check   # shows the decision, never powers off
cat /sys/class/power_supply/BAT1/capacity
journalctl -u unattended-upgrades --since -7d
```

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-12-28 | build | [Vigil starts watching: ntfy and Gatus off the server](../../../docs/writeups/builds/2026-12-28-ntfy-and-gatus-on-vigil.md) | in-progress |
| 2026-12-27 | build | [Vigil: a hardened always-on node from a 512 MB laptop](../../../docs/writeups/builds/2026-12-27-vigil-always-on-node.md) | in-progress |

## Known issues / follow-ups

- [x] Proven 2026-12-28: the Archivist was shut down and left the network at 20:55, and the Gatus alert reached the phone; tracked in the [to-do](../../../docs/todo/2026-12-25-always-on-monitor-laptop.md).
- [ ] After the next reboot, confirm `disk-apm.service` ran and `Load_Cycle_Count` holds near 77,716.
- [ ] Set "power on after AC loss" in the BIOS, if this model has it.
- [ ] The low-battery shutdown hasn't been tested by unplugging it.

---
title: "vigil — always-on watcher"
date: 2026-12-27
type: host
status: running
hosts: [vigil]
tags: [physical, monitoring, alerting]
summary: "Small always-on laptop that will watch the lab while the Archivist is off or broken"
verified: 2026-12-28
open: 4
---

# vigil

> The one machine meant to stay up and notice when the server doesn't. The base system is finished and hardened; the checks and the alert path aren't installed yet, so today it watches nothing.

## At a glance

| | |
|---|---|
| **Role** | Small always-on laptop that will watch the lab while the Archivist is off or broken |
| **Kind** | Physical machine (Acer Aspire 3690 laptop) |
| **OS** | Debian 13.8, no desktop |
| **Address** | 192.168.10.4/24, `vigil.home.arpa` |
| **Resources** | Celeron M 520 (one 64-bit core), 512 MB RAM (137 MB in use), 80 GB Toshiba MK8034GSX |
| **Web UI** | None |
| **Schedule** | Always on |
| **Power** | Its own battery, about 95% of design capacity. Not on the UPS |
| **Monitored by** | Checkmk (18 services), Wazuh agent 025 |
| **Backed up by** | Nothing. The configs are in this folder |

## Ports

| Port | Proto | Service | Bound to | Reached via |
|---|---|---|---|---|
| 22 | tcp | sshd (keys only, no root) | all | lab LAN only |
| 6556 | tcp | Checkmk agent | all | Checkmk (192.168.10.215) only |

## Depends on / needed by

- **Needs:** [sentrygate](../sentrygate/README.md) (gateway, DNS)
- **Needed by:** nothing yet

It has no Tailscale of its own. Its only way out is through Sentry Gate, so a second tailnet path would fail at the same moment as the first.

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`nftables.conf`](nftables.conf) | `/etc/nftables.conf` | Drops everything inbound except SSH and ping from the lab, and the Checkmk agent port from Checkmk |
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
| 2026-12-27 | build | [Vigil: a hardened always-on node from a 512 MB laptop](../../../docs/writeups/builds/2026-12-27-vigil-always-on-node.md) | in-progress |

## Known issues / follow-ups

- [ ] No checks and no alert path yet; tracked in the [to-do](../../../docs/todo/2026-12-25-always-on-monitor-laptop.md).
- [ ] After the next reboot, confirm `disk-apm.service` ran and `Load_Cycle_Count` holds near 77,716.
- [ ] Set "power on after AC loss" in the BIOS, if this model has it.
- [ ] The low-battery shutdown hasn't been tested by unplugging it.

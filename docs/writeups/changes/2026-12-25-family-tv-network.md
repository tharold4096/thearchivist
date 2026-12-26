---
title: Give the family TV its own internet-only network on Sentry igb2
date: 2026-12-25
type: change
status: complete
hosts: [sentrygate]
tags: [network, firewall, dns, iot, opnsense]
summary: >-
  Assigned Sentry's spare I350 port igb2 as a new interface (FamilyTV, 192.168.30.1/24) with its own DHCP range
  and firewall rules, so the family TV gets filtered DNS and the internet but can't reach the lab, the family LAN,
  the range, the tailnet or Sentry's admin pages.
verified: 2026-12-25
open: 0
---

# Give the family TV its own internet-only network on Sentry igb2

## At a glance

| | |
|---|---|
| **What** | `igb2`: unassigned → `opt2` "FamilyTV", `192.168.30.1/24`, DHCP `.100–.200`, five filter rules |
| **Why** | A smart TV is poorly patched and scans its network; it should see neither the lab nor the family devices |
| **Where** | sentrygate · OPNsense web UI (Interfaces, Dnsmasq DNS & DHCP, Firewall → Aliases, Firewall → Rules → FamilyTV) |
| **Risk** | Family-visible: phones on the family Wi-Fi can't cast to the TV, and the TV can't reach Jellyfin (both accepted). Lab risk is low because `igb3` was never touched |
| **Rollback** | Unplug the TV, then disable the FamilyTV interface (or restore the OPNsense config export taken before the change) |
| **Verified** | 2026-12-25 20:00: TV lease `192.168.30.188`, internet traffic NATed out `bge0`, the PrivateNets block rule dropping the TV's LAN scans, blocklisted domains answered `0.0.0.0` |

## Context

Tobias wanted the family's Samsung TV wired in "fully separated from the network", and asked whether it would still
work through Sentry's filter. The [to-do](../../todo/2026-12-25-tv-isolated-network.md) weighed VLAN 30 on `igb3`
through the new switch against a dedicated port. The TV's cable reaches Sentry, so the dedicated port won: no VLAN
config on the switch, and nothing touches the lab's only uplink. Sentry was powered off once for the cabling.

## What changed

| Setting / file | Before | After |
|---|---|---|
| Interfaces → Assignments | `igb2` unassigned | `opt2`, description `FamilyTV`, static `192.168.30.1/24`, IPv6 none |
| Dnsmasq → General → Interface | `lan` | `opt2,lan` |
| Dnsmasq → DHCP ranges | lab only | + `opt2`: `192.168.30.100–192.168.30.200` |
| Firewall → Aliases | — | `PrivateNets` (network): `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10`, `169.254.0.0/16` |
| Firewall → Rules → FamilyTV | default deny | the five rules below |

Rules, source `FamilyTV net` on all, first match wins:

| # | Action | Proto | Destination | Port |
|---|---|---|---|---|
| 1 | Pass | TCP/UDP | FamilyTV address | 53 |
| 2 | Pass | UDP | FamilyTV address | 123 |
| 3 | Block | any | This Firewall | any |
| 4 | Block | any | `PrivateNets` | any |
| 5 | Pass | any | any | any |

Nothing else was needed. Unbound already listens on all interfaces and allows each interface's own subnet. OPNsense
adds the DHCP pass rules automatically, and outbound NAT is in Hybrid mode, so the new subnet is translated out of
`bge0` automatically. The TV gets the default blocklist policy, "Family: ads + trackers" (hgz003, hgz013, hgz009,
hgz010). The stricter policy only applies to three named tailnet addresses.

Two mistakes during setup, both caught before the TV went on:

- The alias form first rejected `10.0.0.0/8`, and the alias was saved but not applied. `pfctl -t PrivateNets -T show`
  came back empty, so rule 4 was blocking nothing. Re-entering `10.0.0.0/8` as its own entry and pressing Apply fixed it.
  `10.0.0.0/8` matters here because Sentry routes `10.10.10.0/24` (the range) to `192.168.10.210`.
- The reboot renumbered Sentry's SNMP interface indexes. Checkmk's Interface 1/2 checks landed on the unused
  `igb0`/`igb1` and went CRIT. `cmk -II sentrygate && cmk -O` rediscovered them as `igb2`, `igb3` and `bge0`.

## Verification

```text
# Sentry, 2026-12-25 ~20:00
/var/db/dnsmasq.leases:  8c:ea:48:c0:63:a9 192.168.30.188 Samsung
pfctl -t PrivateNets -T show:  10.0.0.0/8 100.64.0.0/10 169.254.0.0/16 172.16.0.0/12 192.168.0.0/16
pfctl -ss (TV states to private addresses):  only 192.168.30.1:53
pfctl -vsr:  block ... to <PrivateNets>   Packets: 48     (the TV scanning the LAN)
             block ... to (self)          Packets: 0
             pass  ... to any             Packets: 884
drill @192.168.30.1:  ads.roku.com, samsungacr.com, samsungads.com, pubads.g.doubleclick.net -> 0.0.0.0
                      netflix.com, googlevideo.com, hulu.com -> real addresses
ifconfig igb2:  100baseTX <full-duplex> (the TV's port is 100 Mbit)
Checkmk: Interface 03 [igb2] up, 04 [igb3] up, 06 [bge0] up; NetFlow still exporting to 192.168.10.219:2055
```

Isolation was proven from Sentry's state table and rule counters, not with a test laptop on the port.

## Follow-ups

- Optional: turn on logging for rules 3 and 4 to see what the TV tries to reach.
- If the TV ever needs Jellyfin, add one pass rule above rule 4: `FamilyTV net → 192.168.10.201` TCP 443.

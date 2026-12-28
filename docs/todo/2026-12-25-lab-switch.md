---
title: "To-do: 8-port gigabit switch on the lab LAN"
date: 2026-12-25
type: reference
status: in-progress
hosts: [sentrygate, thearchivist]
tags: [todo, network, switch, hardware]
summary: "Put the new 8-port gigabit switch between Sentry's LAN port and the Archivist, so the monitoring laptop and the second gaming PC can join the lab LAN."
verified: 2026-12-25
open: 2
---

# To-do: 8-port gigabit switch on the lab LAN

> "I have acquired an 8-port gigabit network switch, with ethernet cables to go with it."

## At a glance

| | |
|---|---|
| **Wanted** | More than one wired device on the lab LAN |
| **Why** | Today the lab LAN is one cable, Sentry `igb3` → Archivist `nic0`. The laptop and the gaming PC have nowhere to plug in |
| **Recommendation** | Sentry `igb3` → switch → Archivist `nic0`, with the new machines on other switch ports. Lab side only |
| **Depends on** | — (the [laptop](2026-12-25-always-on-monitor-laptop.md) and the [gaming PC](2026-12-25-gaming-pc-node.md) depend on this) |
| **Blockers** | 2 hardware · 1 software · 2 safety |

## Current state

Read live on 2026-12-25:

```text
Sentry:    igb3 media: autoselect (1000baseT <full-duplex>) status: active;  igb0/1/2: no carrier
Archivist: nic0 Speed: 1000Mb/s Full;  nic1–3 DOWN (unconfigured; vmbr1, the range, has no physical port)
Archivist ip neigh on vmbr0: only 192.168.10.1 (Sentry) plus Proxmox guests (bc:24:11:…)
iDRAC 192.168.10.245: answers ping (shared LOM on nic0)
```

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **Lab side only.** No cable from the switch to the family router, a family-LAN wall jack, or Sentry's WAN (`bge0`). One such cable would put family devices on Sentry's DHCP and route around the firewall. Archivist `nic1`–`nic3` stay unplugged, so the isolated range stays isolated.
- [x] **A short, planned outage with a way back.** Every lab service drops for a few seconds while the link moves. Do it outside family hours and keep the old direct cable on hand. Afterwards, check the WireGuard tunnels on CT 110 and CT 113 (their stale-NAT watchdog timers should recover them) and the Tailscale subnet route. Done 2026-12-25: the cut-over (and a later Sentry power-off for the TV port) recovered cleanly. WireGuard handshakes on CT 110 and CT 113 were fresh within minutes, Tailscale and Caddy answered.

### Hardware

- [x] **Identify the switch.** Unmanaged, or managed/"smart"? If it's managed, change the default admin password, give it a static IP on 192.168.10.0/24 outside the DHCP pool (.100–.200), and add it to Checkmk. 2026-12-25: it's a **TP-Link TL-SG108E**, an "Easy Smart" switch (web UI over plain HTTP, 802.1Q VLANs, port mirroring, static LAG, cable test; no SNMP, so Checkmk can only ping it). Planned address: `192.168.10.2` (unused in the inventory and in Sentry's ARP table on `igb3`). Plugged in 2026-12-25 ~19:08: it took a DHCP lease, `192.168.10.112` (MAC `20:e1:5d:39:82:e2`), and its web UI answers. Done 2026-12-25 (Tobias, in the web UI): admin password changed, firmware checked, loop prevention on, config backed up, static `192.168.10.2` with DHCP off. Verified: `http://192.168.10.2/` → HTTP 200 and `.112` no longer answers. Checkmk ping check still to add (software box).
- [x] **Cable and check the links.** Sentry `igb3` and Archivist `nic0` both still negotiate `1000baseT full-duplex`, so a bad cable shows up as 100 Mbit. iDRAC still answers. Done 2026-12-25: Sentry `igb3` `1000baseT <full-duplex>`, Archivist `nic0` `Speed: 1000Mb/s, Duplex: Full`; iDRAC answers on .245 again (after CT 120 was moved off that address, see the Archivist README).

### Software

- [ ] **Verify and record.** Checkmk is all green, family apps load through Caddy, and Sentry and `hosts/inventory.yml` show the switch. Update the topology on the site.

## Decisions to make

- Where the switch sits physically, and whether iDRAC gets its own cable (the R710 has a dedicated iDRAC port, if the Enterprise card is fitted).

## Plan sketch

1. Read the switch model, and set up its management first if it has any.
2. At a quiet time, move the Sentry and Archivist cables onto the switch and check link speeds.
3. Check services, then write a short change writeup.

## Done when

- A second device plugged into the switch gets a 192.168.10.x lease from Sentry, and the Archivist still links at gigabit.

---
title: "To-do: A separate network for the family TV, behind Sentry"
date: 2026-12-25
type: reference
status: complete
hosts: [sentrygate]
tags: [todo, network, vlan, firewall, iot]
summary: "Give the family TV its own network on Sentry so it gets internet and Sentry's DNS filter but can't reach the lab or the family LAN."
verified: 2026-12-25
open: 0
---

# To-do: A separate network for the family TV, behind Sentry

> **Complete 2026-12-25.** Writeup: [Give the family TV its own internet-only network on Sentry igb2](../writeups/changes/2026-12-25-family-tv-network.md).

> "Can we VLAN now so I can plug my family's TV in and keep it fully separated from the network? And will it work even over the Sentry filter?"

## At a glance

| | |
|---|---|
| **Wanted** | The TV gets internet, filtered by Sentry, and can't see anything else |
| **Why** | Smart TVs are poorly patched and chatty; on the lab LAN it could reach every service, and on the family LAN it can reach every family device |
| **Recommendation** | Put the TV on its own Sentry interface (`192.168.30.0/24`), either on spare port `igb2` with no VLANs, or as VLAN 30 tagged on `igb3` through the TL-SG108E. Block everything private, allow only internet, DNS, DHCP and NTP |
| **Depends on** | [Lab switch](2026-12-25-lab-switch.md), only if the VLAN option is chosen |
| **Blockers** | 1 hardware · 2 software · 3 safety |

## Current state

Read live on 2026-12-25:

```text
Sentry interfaces: igb0 igb1 igb2 igb3 em0 bge0 lo0 enc0 pfsync0 pflog0 tailscale0
  bge0 = WAN 192.168.1.223/24 (family router side); igb3 = LAN 192.168.10.1/24 (lab)
  igb0–igb2 = spare I350 ports, unassigned
DHCP: dnsmasq on Sentry; DNS: Unbound + DNSBL on Sentry
Switch: TL-SG108E at 192.168.10.2, all ports untagged VLAN 1 (factory VLAN layout)
WAN single-stream: ~369 Mbit/s (2026-09-28)
```

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [x] **Really isolated.** Sentry rules on the TV interface: allow DNS (53) and NTP (123) to the TV gateway address and DHCP, block every other destination in 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 and 100.64.0.0/10 (lab, family LAN, range, tailnet, Sentry's own admin pages), then allow the rest out to the internet. Prove it from a test device on the TV port: internet works, `192.168.10.x`, `192.168.1.x` and `https://192.168.30.1` don't. Done 2026-12-25: the TV (Samsung, `192.168.30.188`) is online; `pfctl -t PrivateNets -T show` lists all five networks; the only TV state to a private address is DNS to `192.168.30.1:53`; the PrivateNets block rule had already dropped 48 packets from the TV and the "This Firewall" block 0 (counters from `pfctl -vsr`). Verified from firewall state and counters, not from a test laptop.
- [x] **No lockout of the lab.** With the VLAN option, the change touches `igb3` (the lab's only uplink) and the switch's VLAN table, and a mistake cuts off the lab and remote access together. Do Sentry first, then the switch, keep a monitor and keyboard on Sentry, and keep a config export. The `igb2` option doesn't touch `igb3` at all. Done 2026-12-25: the `igb2` option was chosen, so `igb3` and the switch VLANs were never touched. Sentry was powered off for the cabling and came back with lab, WAN, Tailscale, CT 110/113 WireGuard and Caddy all working.
- [x] **The family knows what changes.** Phones on the family Wi-Fi can't cast (Chromecast, AirPlay) to a TV on a separate network, and the TV can't reach Jellyfin unless an exception is added. Agree this with the family before the TV moves. Decided 2026-12-25 (Tobias): no Jellyfin access for now, and losing casting from family phones is fine.

### Hardware

- [x] **A cable from the TV to Sentry `igb2`, or to a switch port** (VLAN option). Read the link speed on both ends afterwards. Done 2026-12-25: `igb2` links at `100baseTX <full-duplex>` (the TV's port is 100 Mbit; enough for 4K).

### Software

- [x] **Sentry interface, DHCP and DNS.** Assign the interface (`TV`, `192.168.30.1/24`), add a dnsmasq range (`.100–.200`) and let Unbound listen on it, so the TV gets the DNSBL filtering. Done 2026-12-25 by Tobias in the web UI: `opt2` = `igb2`, description `FamilyTV`, `192.168.30.1/24`; dnsmasq on `opt2,lan` with range `.100–.200`; rules DNS → NTP → block self → block `PrivateNets` → pass any. Verified: TV lease `192.168.30.188`; `drill ads.doubleclick.net @192.168.30.1` returns no answer (blocked) while `example.com` resolves.
- [x] **Monitor and record.** Add the TV network to Sentry's README, `hosts/inventory.yml` and the site topology; check that NetFlow and Checkmk still see Sentry normally. Done 2026-12-25: Sentry README, `hosts/README.md`, `hosts/inventory.yml` (network `family-tv`, interface `igb2`) and the site map updated; Checkmk interface services rediscovered after the reboot renumbered them; NetFlow still exporting to `192.168.10.219:2055`.

## Decisions to make

- Dedicated port `igb2` (simplest and safest, no VLAN config on the switch) or VLAN 30 through the switch (needed only if the TV's cable has to end at the switch rather than at Sentry).
- Does the TV get one exception, e.g. `jellyfin.home.arpa` through Caddy on 443? Without it, the TV is internet-only.
- Is losing casting from family phones acceptable?

## Plan sketch

1. Decide port vs VLAN and the Jellyfin exception.
2. On Sentry: create the interface (or VLAN 30 on `igb3`), the DHCP range, the Unbound listener, and the rules. Export the config.
3. VLAN option only: on the switch, enable 802.1Q, add VLAN 30 with the Sentry port tagged and the TV port untagged, set the TV port's PVID to 30, and take the TV port out of VLAN 1.
4. Test with a laptop on the TV port, then plug the TV in.

## Done when

- The TV streams normally, and a test device on the TV port reaches the internet but nothing on the lab, the family LAN or Sentry's admin pages.

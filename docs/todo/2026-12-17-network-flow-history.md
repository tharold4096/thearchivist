---
title: "To-do: Per-device network traffic history (NetFlow collector)"
date: 2026-12-17
type: reference
status: in-progress
hosts: [sentrygate, thearchivist]
tags: [todo, networking, netflow, monitoring]
summary: "Keep searchable history of how much traffic each lab guest moved, to and from where, so spikes and lulls can be investigated after the fact."
verified: 2026-12-18
open: 2
---

# To-do: Per-device network traffic history (NetFlow collector)

> "A detailed network traffic watching tool on thearchivist or sentrygate, that watches how much is being transferred, exactly where it is coming from, and saves logs from the past to investigate spikes, lulls, and others of this type."

## At a glance

| | |
|---|---|
| **Wanted** | For any time window: which guest moved how many bytes, to and from which addresses, networks (ASN), countries and ports, kept for months |
| **Why** | OPNsense Insight shows totals, but it can't name the guest behind a spike, and it keeps only a few days of raw flows |
| **Recommendation** | Sentry stays the **sensor** (NetFlow v9, now also on LAN). VM 119 on the Archivist is the **collector**: Akvorado (ClickHouse pinned to 26.3, no AVX2), data on `bulk2t` |
| **Depends on** | — |
| **Blockers** | 1 hardware · 0 software · 1 safety open |

## Current state

Read live on 2026-12-17:

```text
sentrygate  hw.model → Core 2 Quad Q6600, hw.physmem → 3165769728 (~3 GB), / 191 GB free
            /conf/config.xml <Netflow>:
              <interfaces>opt1,wan</interfaces>   ← LAN (igb3) is NOT captured
              <egress_only>wan</egress_only>
              <version>v9</version>
              <targets>127.0.0.1:2056</targets>    ← only the local Insight collector
              <collect><enable>1</enable>           ← Insight on
            /var/netflow: 116 MB, interface_086400 history 2026-09-18 → 2026-12-17
            /var/log/flowd.log*: ~10 MB per file, 10 kept ≈ 4 days of raw flows
            flowd_aggregate.py: 531 CPU-minutes in 12 days of uptime
thearchivist 24 threads, 94 GB RAM (39 free, 66 available)
            local-lvm 75.71% (was 69.5% on 2026-12-02); bulk2t 20.55% of 1.9 TB; archive 10.26%
```

What that means: WAN is captured after NAT, so every flow's lab-side address is Sentry's own WAN IP. Insight can say "the lab pulled 40 GB at 02:00" but not *which guest*. Capturing LAN shows the real `192.168.10.x` source of each flow.

Limits no flow tool gets past: qBittorrent and Prowlarr go through WireGuard, so Sentry sees one encrypted flow to the VPN endpoint, not the peers or indexers. Tailscale traffic is UDP to peers or DERP relays. Flows give IPs, ASNs and ports, not domain names. Domain names would mean joining with Unbound's query log, which is a possible phase 2.

## Blockers

Raise these before starting. Safety blockers come first.

### Safety

- [ ] **Sentry load.** It's the lab's only firewall on a 2008 Q6600 with 3 GB. Adding LAN capture roughly doubles the flow records. Clears when, a day after the change, load and memory on Sentry are no worse than before (`top`, Insight still current, no dropped packets on igb3).
- [x] **Privacy of the record.** Done 2026-12-17: the console is only at https://flows.home.arpa through Caddy with basic auth (direct 8081 blocked by the VM 119 firewall except from Caddy; checked 401 without and 200 with the password). Retention is set and verified in ClickHouse (raw 90 d, 1-min 30 d, 5-min 1 y, 1-h forever). Flow data lives on `scsi1` (`backup=0`); the repo holds config only. Not on Funnel.

### Hardware

- [ ] **No AVX2 on the Archivist (Xeon E5645, x86-64-v2).** ClickHouse ≥ 26.6 crashes with "Illegal instruction" (tested 2026-12-17). Accepted by Tobias on 2026-12-17: ClickHouse pinned to 26.3 LTS. Clears when, before 26.3 support ends (~spring 2027), the collector moves to ClickHouse's `amd64compat` build or to AVX2 hardware.

### Software

- [x] Done by Tobias 2026-12-17, verified (`<interfaces>lan,wan</interfaces>`, `<activeTimeout>60</activeTimeout>`). Sentry NetFlow: add `lan` to the capture interfaces, and lower **Active timeout** from 1800 s to 60 s so long downloads show up minute by minute instead of in 30-minute chunks. **Tobias makes this change by hand.**
- [x] Done by Tobias 2026-12-17, verified (`<targets>127.0.0.1:2056,192.168.10.219:2055</targets>`; Insight still collecting). Sentry NetFlow: add `192.168.10.219:2055` as a second destination next to `127.0.0.1:2056`, so Insight keeps working. **Tobias makes this change by hand.**
- [x] Done by Tobias 2026-12-17, verified (`drill flows.home.arpa` → 192.168.10.201). Sentry Unbound host override `flows` / `home.arpa` → `192.168.10.201` (Caddy), like `checkmk`. **Tobias makes this change by hand.**
- [x] Collector built (2026-12-17): VM 119 `flows` (a VM, not an LXC, because Docker in unprivileged LXCs keeps breaking on Proxmox updates), Akvorado v2026.12.0, data on `bulk2t`, IPinfo GeoIP/ASN files loaded, all 10 services healthy, UI behind Caddy. See [`hosts/vm/vm119-flows`](../../hosts/vm/vm119-flows/README.md).
- [x] Done and verified 2026-12-18: local check `Akvorado_flows` (newest-flow age from ClickHouse, WARN 10 min / CRIT 30 min) is OK in Checkmk, plus Wazuh agent `024` and weekly `homelab-update`. Writeup: [flows build](../writeups/builds/2026-12-17-flows-akvorado-netflow.md). Was: Monitored: Checkmk check that flows are still arriving (not only that the VM is up). Backup is done: the nightly vzdump job (`all 1`) covers `scsi0` with `/opt/akvorado`; `scsi1` flow data is excluded.
- [x] Verified with real flows 2026-12-17: guest names, country/ASN and sampling rate 1 are correct. Uploads are **not** double-counted: WAN egress (`sentry-wan-nat`) is only Sentry's own traffic. Details in the VM 119 README.

## Decisions to make

- ~~Akvorado or GoFlow2 + ClickHouse + Grafana~~: Akvorado (2026-12-17).
- ~~Retention lengths~~: 90 d raw / 30 d 1-min / 1 y 5-min / forever 1-h (2026-12-17).
- Keep Insight on Sentry anyway? Recommended: yes. It keeps recording while the Archivist is off overnight (22:55–07:45), when tailnet exit-node traffic can still cross Sentry and the collector would miss those flows.

## Plan sketch

1. ~~Build the collector and get its UI up with no data yet.~~ Done 2026-12-17.
2. Tobias: Reporting → NetFlow on Sentry. Interfaces add `LAN`; Destinations add `192.168.10.219:2055` (keep `127.0.0.1:2056`); Active timeout `60`. Apply. Then Unbound host override for `flows.home.arpa`.
3. Check that flows arrive with `192.168.10.x` sources and ASN/country filled in, and that Insight still updates.
4. Watch Sentry for a day (safety blocker 1).
5. ~~Checkmk check. Write it up.~~ Done 2026-12-18.

## Done when

- A past spike can be picked on a graph and broken down to "guest X → ASN Y, Z GB, port N" within a minute or two.
- Data from 30+ days ago is still there.
- Sentry's load is unchanged within noise.

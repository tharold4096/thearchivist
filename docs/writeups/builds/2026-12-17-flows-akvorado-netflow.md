---
title: "Flows: per-guest traffic history with Akvorado and NetFlow from Sentry"
date: 2026-12-17
type: build
status: in-progress
hosts: [vm119-flows, sentrygate, ct103-caddy]
tags: [vm, netflow, akvorado, clickhouse, monitoring, networking]
summary: >-
  Built VM 119 as an Akvorado NetFlow collector fed by Sentry Gate, so any past traffic spike can be broken down by guest, remote network, country and port; the first real spike was traced to qBittorrent seeding within minutes.
verified: 2026-12-18
open: 3
---

# Flows: per-guest traffic history with Akvorado and NetFlow from Sentry

## At a glance

| | |
|---|---|
| **Goal** | For any past time window: which guest moved how much, to and from which addresses, networks, countries and ports |
| **Stack** | OPNsense NetFlow v9 (sensor) → Akvorado v2026.12.0 inlet/outlet + Kafka + ClickHouse 26.3 (collector, Docker on VM 119) → console behind Caddy |
| **Hosts** | sentrygate (192.168.10.1), vm119-flows (192.168.10.219), ct103-caddy (192.168.10.201) |
| **Entry points** | https://flows.home.arpa (basic auth), NetFlow on 2055/udp |
| **Result** | ~29 k flows an hour. The first spike was broken down to one guest, one VPN endpoint and 11.19 GiB in a single query |
| **Config** | [`hosts/vm/vm119-flows/`](../../../hosts/vm/vm119-flows/README.md), to-do [`2026-12-17-network-flow-history`](../../todo/2026-12-17-network-flow-history.md) |

## Context

OPNsense's Insight shows totals, but it captured only WAN, after NAT. Every flow's lab-side address was Sentry's own, so Insight could say "the lab pushed 30 Mbit/s at 18:00" but not which guest did it. It also keeps only about 4 days of raw flows. The goal was months of history at guest level, so that a spike or a quiet spell can be investigated after the fact.

## Design

```text
guests ──► Sentry igb3 (LAN, ingress+egress) ──┐
                                               ├─ NetFlow v9, 60 s active timeout ──► 127.0.0.1:2056  (Insight, kept)
Sentry bge0 (WAN, egress only) ────────────────┘                                  └─► 192.168.10.219:2055 (Akvorado inlet)
                                                                                         │ Kafka
                                                                                   outlet (GeoIP/ASN, guest names) ──► ClickHouse (bulk2t, backup=0)
                                                                                                                          │
                                                               https://flows.home.arpa ──► Caddy (basic auth) ──► console :8081
```

- **Sentry stays the sensor.** It already sees every packet leaving the lab. Adding the LAN interface gives real `192.168.10.x` sources. WAN stays egress-only, so guest uploads aren't counted twice.
- **Akvorado instead of GoFlow2 + ClickHouse + Grafana.** It comes with the enrichment (IPinfo country/ASN, interface classification) and a console built for "break this spike down by X", and it was one compose bundle instead of three projects to glue together.
- **A VM, not an LXC.** Docker inside unprivileged LXCs has broken on Proxmox updates before.
- **Retention:** raw 90 days, 1-minute 30 days, 5-minute 1 year, 1-hour forever. Flow data lives on its own `bulk2t` disk with `backup=0`. The OS and `/opt/akvorado` are on the backed-up disk.
- **Insight stays on.** The Archivist powers off overnight (23:00–07:45). Sentry doesn't, so Insight is the only record for those hours.
- **Firewall** ([`vm119.fw`](../../../hosts/vm/vm119-flows/vm119.fw)): NetFlow only from Sentry, the console only from Caddy, Checkmk on 6556. Outbound to private ranges is dropped except DNS/NTP and Wazuh, the same fence pattern as VM 118.

## What was built

1. VM 119 (Debian 13 genericcloud, 4 vCPU, 8 GB, 16 G OS disk + 100 G data disk on `bulk2t`) with Docker CE and the Akvorado quick-start bundle in `/opt/akvorado`.
2. Config changes ([`config/`](../../../hosts/vm/vm119-flows/config/)): NetFlow-only inlet. The outlet got guest names per IP, static exporter metadata for `sentrygate` (ifindex 4 `igb3` LAN, 6 `bge0` WAN, 11 `tailscale0`) and `default-sampling-rate: 1`. Retention is in `akvorado.yaml`. The ClickHouse image is pinned, and the private endpoints (Kafka UI, Traefik dashboard) are on loopback only.
3. Caddy route `flows.home.arpa` with basic auth. Sentry Unbound override → Caddy.
4. Tobias, on Sentry: added `lan` to the NetFlow interfaces, added `192.168.10.219:2055` as a second target, and lowered the active timeout from 1800 s to 60 s.
5. 2026-12-18: Checkmk agent with an [`akvorado_flows`](../../../hosts/vm/vm119-flows/checkmk/akvorado_flows) local check, Wazuh agent `024`, and the weekly `homelab-update` run. See [the coverage change](../changes/2026-12-18-monitoring-patching-coverage.md).

## Issues hit

- **Symptom:** ClickHouse 26.8 exited with `Illegal instruction (core dumped)`.
  **Cause:** ClickHouse ≥ 26.6 targets x86-64-v3 (AVX2), and the Archivist's Xeon E5645 is x86-64-v2.
  **Fix:** pinned `clickhouse/clickhouse-server:26.3` (LTS, runs). Tobias accepted this on 2026-12-17. 26.3 support ends around spring 2027, so before then the collector moves to the `amd64compat` build or to AVX2 hardware. Tracked as the to-do's hardware blocker.
- **Symptom:** after correcting interface names in `outlet.yaml`, old labels stayed.
  **Cause:** the outlet caches exporter metadata in `metadata.cache` on a volume.
  **Fix:** stop the outlet, delete the cache file, start it again (commands in the VM README).
- **Symptom:** checking that guest uploads weren't double-counted.
  **Finding:** in the first 5 minutes, LAN→WAN from guests was 26.34 MiB, while WAN egress from `sentry-wan-nat` was 1.52 MiB, all of it Sentry's own DNS recursion and Tailscale. Each upload is counted once, under the guest's name.
- **Symptom:** no flows at all from 2026-12-18 05:00 to 13:50 UTC.
  **Cause:** that is 23:00–07:50 CST, the Archivist's nightly power-off. Nothing failed. The new Checkmk check can't fire during the gap, because Checkmk is off too.
- **Symptom:** Checkmk agent registration timed out on this VM.
  **Cause/Fix:** same as VM 118. The fence blocks the web port that registration uses to find the receiver port, so give `--server 192.168.10.215:8000` explicitly and open 8000/1515 outbound only for the enrollment.

## Verification

**The first real investigation, 2026-12-18.** Tobias asked what a spike in the console was. The 5-minute WAN series showed two upload bursts (times UTC):

| Window | Peak | Broken down to |
|---|---|---|
| 18:10–19:10 | 36.6 Mbit/s up | `ct113-qbittorrent` → 204.8.98.82 (AS62744, US), UDP 54607→1637: **11.19 GiB up**, 332 MiB down |
| 23:50–00:20 | ~11 Mbit/s up | the same flow: **2.11 GiB up**. Second was 190 MiB of Tailscale direct traffic from Sentry to a peer on the family LAN |

Both were qBittorrent seeding through its WireGuard tunnel, which is the expected limit of flow data: one encrypted flow to the VPN endpoint, with no peers visible. Over the first ~29 hours, WAN traffic was 37.0 GiB up and 3.2 GiB down. qBittorrent accounted for 92.6 %, Sentry's own traffic (Tailscale, DNS) for 3.7 %, and Wazuh's feed downloads from Cloudflare for 3.2 %. Inside the lab, the largest flow was tailnet clients → Caddy:443 at 8.3 GiB.

**Freshness check, 2026-12-18:**

```text
P Akvorado_flows flows_last_hour=29541|age=2;600;1800 Newest flow 2s old, 29541 flows in the last hour
```

Checkmk: `flows` has 30 services, all OK, including `Akvorado_flows`.

## Follow-ups

- [ ] **Sentry load after LAN capture** (to-do safety blocker): compare load, memory and igb3 drops with the pre-change baseline after a full day.
- [ ] **ClickHouse 26.3 end of support** (~spring 2027): move to `amd64compat` or AVX2 hardware.
- [ ] **"Down" undercounts.** WAN is egress-only and tailscale0 is no longer captured, so inbound tailnet traffic, and which tailnet device made a request, aren't visible. Decide whether that matters before adding capture back (Sentry load).

## Lessons

- "Healthy" containers aren't proof that data is arriving. The useful check asks ClickHouse how old the newest flow is.
- Read a gap against the power schedule before treating it as an outage.

## Resume line

- Built a NetFlow v9 traffic-history pipeline (OPNsense → Akvorado/Kafka/ClickHouse) with guest-level attribution, GeoIP/ASN enrichment and tiered retention up to a year, and used it to trace a 36 Mbit/s upload spike to one container and VPN endpoint in a single query.

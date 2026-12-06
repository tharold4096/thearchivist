---
title: Move the lab LAN to a gigabit Intel I350 on sentrygate
date: 2026-12-05
type: change
status: complete
hosts: [sentrygate, thearchivist]
tags: [networking, opnsense, hardware]
summary: >-
  Moved Sentry Gate's LAN from the onboard 10/100 port (em0) to port 4 of a new Intel I350 quad-port card (igb3),
  which lifts the lab's ~90 Mbit/s cap. The console reassignment dropped the Tailscale interface and left the
  lab route on em0, and both were fixed the same afternoon.
verified: 2026-12-05
open: 1
---

# Move the lab LAN to a gigabit Intel I350 on sentrygate

## At a glance

| | |
|---|---|
| **What** | LAN `em0` (onboard Intel 82562V-2, 100baseTX) → `igb3` (Intel I350 quad-port, PCIe x16 slot, 1000baseT). WAN stays `bge0` (Broadcom BCM5722) |
| **Why** | The 10/100 LAN port capped everything in the lab, including Nextcloud, Immich and Jellyfin, at about 90 Mbit/s |
| **Where** | sentrygate · Interfaces → Assignments (`/conf/config.xml`); hardware in the x16 slot |
| **Risk** | Sentry is the lab's only gateway. While LAN is wrong the lab has no internet, DNS or Tailscale access. The family network is unaffected |
| **Rollback** | Move the cable back to the onboard port and set LAN to `em0` in Interfaces → Assignments, then reboot |
| **Verified** | 2026-12-05, after a reboot: `igb3` 1000baseT full duplex, the Archivist's `nic0` at 1000Mb/s, gateway and DNS OK from all 14 running CTs and 4 running VMs, 137 Mbit/s download from a container host. Mixed-load test (2 streams + Nextcloud uploads + torrent): no new NIC errors, no pinned core |

## Context

The onboard LAN port was always the known bottleneck. It was listed on the [host page](../../../hosts/physical/sentrygate/README.md) as "a gigabit PCIe NIC is undecided". The [NVMe to-do](../../todo/2026-12-02-nvme-guest-storage.md) also named it as the limit that comes before disk. Before the swap the Archivist's uplink negotiated 100Mb/s:

```text
$ ethtool nic0          # on thearchivist, before
	Speed: 100Mb/s
$ ifconfig em0          # on sentrygate, before
	media: Ethernet autoselect (100baseTX <full-duplex>)
```

Read on Sentry before the card went in: the x16 slot (`pcib1`) was empty because the screen uses onboard graphics (`vgapci0` at `0:2:0`), and `bge0` sat behind an x1 root port. The I350 is an x4 card, so the x16 slot was the only one that fit.

## What changed

| Item | Before | After |
|---|---|---|
| NIC hardware | onboard 82562V-2 only (+ `bge0`) | + Intel I350 quad-port (`8086:1521`, subsystem `8086:5001`) in the x16 slot |
| LAN assignment | `em0`, 100baseTX | `igb3` (bottom port), 1000baseT |
| `opt1` TailscaleVPN (`tailscale0`) | assigned | dropped by the console wizard, then re-added by Tobias in the web UI (see Problems) |
| OPNsense | 26.7.8_2 | 26.7.10p1 (read at the console on the day; the update itself isn't part of this change) |
| `em0` | LAN | unassigned, still enabled in the BIOS as a fallback |

Tobias did the hardware and every config change. Claude only ran read-only checks (`ifconfig`, `pciconf`, `netstat`, `pfctl -sr`, config diffs) and verified the result.

1. Exported the config. Powered off and installed the card in the x16 slot. The first power-on gave two beeps and no POST, caused by the card's SMBus pins. Taping over gold fingers B5/B6 fixed it; see the [incident writeup](../incidents/2026-12-05-sentrygate-i350-smbus-no-post.md). Cabled the lab switch to the bottom port.
2. Identified the cabled port by link state. Only `igb3` showed `status: active` at `1000baseT <full-duplex>`, while `igb0`–`igb2` and `em0` showed `no carrier`.
3. Reassigned LAN to `igb3` with console option 1 (Assign interfaces).
4. Re-added `tailscale0` as `opt1` "TailscaleVPN" in Interfaces → Assignments, and enabled it.
5. Rebooted.

## Problems

**1. The console wizard dropped `opt1`.** Console option 1 rebuilds *every* assignment from the answers given. "Optional interface 1" was left blank, so the `opt1` entry for `tailscale0` disappeared. The pre-change backup (`/conf/backup/config-1796446227.1164.xml`) had four `<if>` entries (`bge0`, `em0`, `lo0`, `tailscale0`). The new config had three. The 11 filter rules on `opt1` were still in the config but did nothing, because the interface didn't exist. Symptoms: `sentrygate` (100.116.54.77) stopped answering, and so did the Archivist over the subnet route. Sentry's LAN address still answered SSH and HTTPS. Fix: add `tailscale0` back in the web UI. It got the free name `opt1` again, and the orphaned rules re-attached (17 `tailscale0` lines in `pfctl -sr` afterwards).

**2. The lab route stayed on `em0`.** After the reassignment the connected route for the lab still pointed at the old port:

```text
$ netstat -rn -f inet        # sentrygate, before the reboot
192.168.10.0/24    link#5    U    em0
$ ping 192.168.10.202
ping: sendto: Network is down
```

Traffic from the lab came in on `igb3`, so the ARP table looked healthy. Replies left by the dead `em0` and were lost. The lab effectively had no gateway even though `igb3` was up. A reboot rebuilt the routes from the config. `configctl interface reconfigure lan` from the console shell should also work without a reboot.

**Lesson:** to change the device under an existing interface, use the dropdown in Interfaces → Assignments in the web UI. It changes only that one row. The console wizard is for first setup or recovery. If you have to use it, re-enter every optional interface and then reboot.

## Verification

After the reboot (Sentry up 3 min, 13:49 CST):

```text
$ netstat -rn -f inet                          # sentrygate
default            192.168.1.1        UGS     bge0
192.168.10.0/24    link#4             U       igb3
$ ifconfig igb3
	media: Ethernet autoselect (1000baseT <full-duplex>)
	status: active
$ pfctl -sr | grep -c tailscale0
17

$ ethtool nic0                                 # thearchivist
	Speed: 1000Mb/s
	Duplex: Full
$ ip neigh show 192.168.10.1
192.168.10.1 dev vmbr0 lladdr <igb3 MAC> REACHABLE
$ upsc HomeUPS@192.168.10.1 ups.status
OL

CT 100 102 103 104 108 109 110 111 112 113 115 116 117 200: gw-ok dns-ok
VM 101 105 106 150:                                          gw-ok dns-ok

$ curl -o /dev/null -w '%{speed_download}' https://deb.debian.org/debian/ls-lR.gz
17151715        # bytes/s ≈ 137 Mbit/s on a 16 MB file
```

The 137 Mbit/s figure is a lower bound, since a 16 MB file barely gets past TCP slow start. The remaining limit is the home internet connection (about 170 Mbit/s measured from the laptop the same day), not the lab. A lab-internal test (iperf3 between the Archivist and a host on the same switch) was not run.

### Load test (same afternoon)

Tobias ran a mixed load to stress the new port: two Jellyfin streams playing, several Nextcloud uploads at once, and a qBittorrent download, all at the same time. Monitoring:

```sh
netstat -I igb3 -dh -w 1        # sentrygate: live bytes, packets, errors, drops
sysctl dev.igb.3.mac_stats | grep -Ei 'err|miss|no_buf|jabber|undersize|oversize|xoff'   # before and after
top -aSHP                       # sentrygate: per-core load and igb3 interrupt threads
ping -i 0.2 sentrygate          # laptop, for the whole run
```

Results:

| Check | Result |
|---|---|
| `igb3` hardware counters (`mac_stats`, before vs after) | no new errors: no CRC/alignment errors, no missed packets, no `rx_no_buffer` |
| Sentry CPU (`top -aSHP`) | clearly busy, but no core pinned at 100% |
| Services | streams, uploads and the download all stayed stable |
| Laptop → sentrygate ping | 2007 sent, 2000 received (0.35% loss); rtt min/avg/max/mdev 9.2 / 21.5 / 201.2 / 9.5 ms over about 6.7 min |

The NIC and Sentry's CPU passed. The ping loss and latency are most likely the laptop's Wi-Fi rather than Sentry. A wired hop to the gateway is normally under 1 ms, but the *minimum* here was 9 ms. The laptop was also sending the Nextcloud uploads over the same radio, which explains the spikes, and none of the lost packets show up as drops on `igb3`. That conclusion is an inference. A wired ping from the Archivist to `192.168.10.1` under the same load would confirm it, but it wasn't run. Throughput figures from `netstat -w` weren't recorded.

Note that `igb3` only counts traffic that crosses Sentry. qBittorrent's internet traffic always does. LAN-to-LAN traffic (Nextcloud and Jellyfin to a client on the same switch and subnet) only crosses Sentry if the client is routed through it, so part of this load may have bypassed the card.

qBittorrent (CT 113) was checked during the test and has no speed caps anywhere: global upload `0`, no global download, alt-speed or scheduler limits, all 66 torrents at `-1`/`-1`, and no `tc`, `rate=` or nftables limits. Any download ceiling comes from the AirVPN tunnel or the swarm, not configuration.

Swap was checked while Sentry was open. `/dev/md98` (2 GB) was present before and after the reboot, which closes the old "swap missing" item on the host page.

## Rollback

```sh
# hardware: move the lab cable back to the onboard port
# web UI: Interfaces → Assignments → LAN → em0 → Save (leaves opt1 alone)
# then reboot so the connected route follows (see Problem 2)
```

The config export from before the change still has LAN on `em0`. Restoring it alone would also undo `opt1`'s re-add, so it would put the config back exactly as it was before the swap.

## Follow-ups

- [ ] **Checkmk:** run service discovery on sentrygate. Add the `igb3` interface service and remove or disable `em0`, which now shows no carrier and will alert.

## Tradeoff

None for the lab. `igb0`–`igb2` are spare and could later carry a separate segment, such as the isolated range on `vmbr1`, with no new hardware.

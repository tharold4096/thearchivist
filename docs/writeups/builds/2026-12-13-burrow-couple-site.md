---
title: "Burrow: a fenced, tailnet-only VM for a private site"
date: 2026-12-13
type: build
status: complete
hosts: [vm118-couple, thearchivist]
tags: [vm, tailscale, firewall, web-app, private]
summary: >-
  Built VM 118 to host "Our burrow", a private two-person web app, reachable only on the tailnet through Tailscale Serve, with a Proxmox firewall fence that treats the rest of the lab as hostile.
verified: 2026-12-18
open: 3
---

# Burrow: a fenced, tailnet-only VM for a private site

## At a glance

| | |
|---|---|
| **Goal** | Host a small private web app for two people without giving it a path into the rest of the lab |
| **Stack** | Debian 13 VM, Node + SvelteKit + SQLite under a hardened systemd unit, Tailscale Serve for HTTPS, Proxmox VM firewall |
| **Hosts** | vm118-couple (192.168.10.218) on thearchivist |
| **Entry points** | `https://burrow.<tailnet>.ts.net` (tailnet only) |
| **Result** | Live since 2026-12-16. From inside the VM, Caddy, Proxmox, Checkmk's web port and the family LAN all time out. Only DNS/NTP to Sentry and Wazuh are reachable |
| **Config** | [`hosts/vm/vm118-couple/`](../../../hosts/vm/vm118-couple/README.md) |

This page covers the infrastructure only. The app is personal, and its source and features are kept out of this repo on purpose.

## Context

Everything else in the lab is either family infrastructure (Jellyfin, Nextcloud, Immich) or admin tooling. This app is different. It is custom code, written quickly and handling personal data, and it may later be published to the internet with Tailscale Funnel. That makes it the guest most likely to be compromised. The design question was how to host it so that a compromised app is a dead end.

## Design

```text
phone (tailnet) ──► burrow.<tailnet>.ts.net:443 ──► tailscaled (Serve, TLS) ──► 127.0.0.1:3000 node
                                                            │
                         VM firewall: OUT to 192.168.0.0/16 etc. DROP (except DNS/NTP→Sentry, 1514→Wazuh)
```

Choices and the alternatives turned down:

- **A VM, not an LXC.** Unprivileged containers share the host kernel. For the guest most likely to be compromised, a separate kernel is worth 2 GiB of RAM.
- **Tailscale Serve, not Caddy.** Going through Caddy would mean a LAN path from Caddy to the app and a `*.home.arpa` certificate that phones don't trust. Serve gives a real Let's Encrypt certificate on the `ts.net` name, works the same on and off home Wi-Fi, and keeps the app off the LAN entirely. The app binds to `127.0.0.1:3000`, so nothing on the LAN can reach it even if the firewall is off.
- **Default-deny in both directions.** Most guests in the lab only filter inbound. This one also drops outbound to every private range, CGNAT (the tailnet range) and link-local, with logging. Inbound is limited to SSH from Sentry (the tailnet admin path) and the Proxmox host, and the Checkmk agent port from Checkmk. MAC and IP filtering stop the VM from taking another address.
- **Funnel stays off** until the fence has been checked again. The Proxmox note on the VM says so, so whoever turns Funnel on sees it.
- **Passkeys bound to `ORIGIN`.** Because sign-in is tied to the `ts.net` hostname, the node name is now effectively permanent.

## What was built

1. VM 118 from the Debian 13 genericcloud image with cloud-init: user `admin`, key only, and a vendor snippet that turns off SSH password and keyboard-interactive auth. Disk is 20 GiB qcow2 on `archive`, with the QEMU guest agent, virtio-rng, `onboot=1`.
2. [`vm118.fw`](../../../hosts/vm/vm118-couple/vm118.fw): the fence described above.
3. Node installed in `/opt/node`. The app runs as a dedicated `couple` user from `/opt/couple/current`, a symlink to a dated release directory, so deploying and rolling back are both a symlink swap.
4. A hardened `couple.service`: `ProtectSystem=strict` with only `/var/lib/couple` writable, no capabilities, `@system-service` syscall filter, `RestrictAddressFamilies`, `MemoryMax=768M`, `TasksMax=128`.
5. Tailscale joined as `burrow`, with `tailscale serve` proxying `/` to `http://127.0.0.1:3000`, tailnet only.
6. Covered by the nightly vzdump job (`all 1`). The first PBS backups exist, and there are 5 on 2026-12-18.
7. Monitoring and patching were added on 2026-12-18, in [the coverage change](../changes/2026-12-18-monitoring-patching-coverage.md): Checkmk agent, Wazuh agent `023` and the weekly `homelab-update` run.

## Issues hit

- **Symptom:** Checkmk agent registration on this VM failed with "Failed to discover agent receiver port from Checkmk REST API".
  **Cause:** `cmk-agent-ctl register` first asks Checkmk's web server (port 80/443) for the receiver port, and the fence blocks that.
  **Fix:** give the port explicitly (`--server 192.168.10.215:8000`) and open only 8000/tcp temporarily. The web port stays closed.

## Verification

Read on 2026-12-18 from inside the VM (`qm guest exec 118`):

```text
app 303                      ← 127.0.0.1:3000 answers (redirect to sign-in)
192.168.10.201:443 blocked   ← Caddy
192.168.10.202:8006 blocked  ← Proxmox UI
192.168.10.215:80 blocked    ← Checkmk web
192.168.1.1:80 blocked       ← family router
internet 200                 ← deb.debian.org
tailscale serve status → https://burrow.<tailnet>.ts.net (tailnet only) |-- / proxy http://127.0.0.1:3000
```

Listening sockets: the app only on `127.0.0.1:3000`, Tailscale on the `tailscale0` address, sshd and the Checkmk agent on all addresses (the firewall limits who can reach them).

## Follow-ups

- [ ] A Checkmk local check that the app answers on `127.0.0.1:3000` (today Checkmk sees the VM, not the site).
- [ ] Before turning on Funnel: test the fence again from inside the VM, add rate limiting or fail2ban on sign-in, and decide whether Wazuh should alert on app log patterns.
- [ ] Test a PBS restore of VM 118 to a scratch VMID, then clear out the ad-hoc SQLite backups in `/var/lib/couple`.

## Resume line

- Hosted a custom web app on an isolated Proxmox VM with default-deny egress to all private ranges, tailnet-only HTTPS via Tailscale Serve and a hardened systemd sandbox, and verified that a compromised app couldn't reach any other lab service.

---
title: vm118-couple — "Our burrow", a private site for two
date: 2026-12-13
type: host
status: running
hosts: [vm118-couple]
tags: [vm, web-app, tailscale, private]
summary: >-
  A small private web app for two people, reachable only on the tailnet through Tailscale Serve and fenced off from the rest of the lab LAN.
verified: 2026-12-18
open: 3
---

# vm118-couple

> Runs "Our burrow", a private two-person web app (SvelteKit + SQLite). It is reachable only from the tailnet, and the VM firewall treats the rest of the lab as hostile, so a compromise of the app can't be used to reach other guests. If it is down, only that site is affected.

What the app does is deliberately not documented here. This page covers the infrastructure only.

## At a glance

| | |
|---|---|
| **Kind** | VM |
| **Runs on** | thearchivist (Proxmox VM 118, created 2026-12-13) |
| **OS** | Debian 13 (trixie) genericcloud, cloud-init user `admin` (key only, password SSH off) |
| **Address** | 192.168.10.218/24, gateway/DNS 192.168.10.1 |
| **Resources** | 2 vCPU (`cpu: host`) · 2 GiB RAM · 20 GiB qcow2 on `archive` |
| **Web UI** | `https://burrow.<tailnet>.ts.net` (Tailscale Serve, **tailnet only**; Funnel off) |
| **Boot** | onboot yes |
| **Monitored by** | Checkmk agent (TLS, pull) · Wazuh agent `023` (group `lxc-edge`) |
| **Backed up by** | vzdump → [Ambry](../../physical/ambry/README.md) nightly 21:00 (job `all 1`); the app also writes SQLite snapshots to `/var/lib/couple` |
| **Patched by** | `homelab-update` weekly (VM list since 2026-12-18) + unattended-upgrades |

## Ports

| Port | Proto | Service | Bound to | Reachable from |
|---|---|---|---|---|
| 22 | tcp | sshd | all | Sentry (tailnet admin) and the Proxmox host only |
| 443 | tcp | Tailscale Serve → `127.0.0.1:3000` | tailscale0 | tailnet |
| 3000 | tcp | app (`node build`) | 127.0.0.1 | local only |
| 6556 | tcp | Checkmk agent | all | Checkmk (192.168.10.215) only |

## The fence ([`vm118.fw`](vm118.fw))

Default policy is DROP in both directions, with MAC and IP filtering on `net0` so the VM can't take another address.

- **In:** 22 from 192.168.10.1 and 192.168.10.202, 6556 from Checkmk. Nothing else.
- **Out:** DNS and NTP to Sentry, 1514/tcp to Wazuh. Everything else in 10/8, 172.16/12, 192.168/16, 100.64/10 and 169.254/16 is dropped and logged. The internet is allowed, which Tailscale and apt need.
- **Enrolling agents** needs two more outbound ports for a few minutes: 8000/tcp to Checkmk (agent registration) and 1515/tcp to Wazuh (enrollment). Add them as `# TEMP` rules, enroll, then delete them. Registration also has to be given the port, `--server 192.168.10.215:8000`, because the automatic port lookup goes to Checkmk's web port, which the fence blocks. Both agents keep working without those rules afterwards. Checkmk pulls on 6556, and Wazuh reports on 1514.

The Proxmox note on the VM says it **must stay fenced from the LAN before Funnel is turned on**. Turning Funnel on makes the app reachable from the internet, so check the fence first.

## Depends on / depended on by

- **Needs:** sentrygate (DNS, NTP, gateway), Tailscale coordination.
- **Needed by:** nothing else in the lab.

## Configuration in this repo

| File | Deployed to | What it does |
|---|---|---|
| [`vm118.fw`](vm118.fw) | `/etc/pve/firewall/118.fw` on the Archivist | The fence above |

Not in this repo: the app's source and its environment file (`/etc/couple/env`, holds `SECRET_KEY` and the public origin). The cloud-init vendor snippet `archive:snippets/vm118-vendor.yaml` only turns off SSH password login.

## How it runs

- systemd `couple.service` runs `/opt/node/bin/node build` as user `couple` in `/opt/couple/current`. `current` is a symlink to a dated release in `/opt/couple/releases/`, so a deploy is a new release plus a symlink swap, and rollback means pointing the symlink back.
- Hardened unit: `ProtectSystem=strict` with only `/var/lib/couple` writable, no capabilities, `@system-service` syscall filter, `MemoryMax=768M`.
- Passkey sign-in is tied to the hostname in `ORIGIN`. Renaming the tailnet node means inviting both people again.

## Operating it

```sh
# from the Proxmox host (SSH from the laptop is fenced off)
qm guest exec 118 -- systemctl status couple --no-pager
qm guest exec 118 -- journalctl -u couple -n 50 --no-pager
qm guest exec 118 -- tailscale serve status
qm guest exec 118 -- readlink /opt/couple/current      # which release is live
```

## History

| Date | Type | Writeup |
|---|---|---|
| 2026-12-13 | build | [Burrow: a fenced, tailnet-only VM for a private site](../../../docs/writeups/builds/2026-12-13-burrow-couple-site.md) |
| 2026-12-18 | change | [Checkmk, Wazuh and weekly patching for every running guest](../../../docs/writeups/changes/2026-12-18-monitoring-patching-coverage.md) |

## Known issues / follow-ups

- [ ] **No Checkmk HTTP check of the site itself.** Checkmk can't reach the app (it binds only to loopback and the tailnet). A local check calling `curl -fsS http://127.0.0.1:3000/` would show the app being up, not just the VM.
- [ ] **Six ad-hoc SQLite backups from 2026-12-16** sit in `/var/lib/couple`. Decide on a retention rule, or delete them once a PBS restore of the VM has been tested.
- [ ] **LLMNR (5355) listens on all addresses.** The firewall drops it, but `LLMNR=no` in `resolved.conf` would turn it off.

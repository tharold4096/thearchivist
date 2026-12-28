---
title: Put Jellyfin on the tailnet as its own node in CT 100
date: 2026-12-20
type: change
status: complete
hosts: [thearchivist, ct100-jellyfin]
tags: [tailscale, lxc, jellyfin, sharing]
summary: >-
  Installed Tailscale inside CT 100 (machine `jellyfin`, 100.111.49.77) so the Jellyfin node can be
  shared with a friend outside the household, who then reaches only port 8096 on that one container
  and not Caddy or the other family apps.
verified: 2026-12-20
open: 1
---

# Put Jellyfin on the tailnet as its own node in CT 100

## At a glance

| | |
|---|---|
| **What** | CT 100 gets `/dev/net/tun` and Tailscale 1.106.6; joins the tailnet as `jellyfin` |
| **Why** | Give a friend access to Jellyfin only, via Tailscale node sharing, with no port forward or Funnel |
| **Where** | thearchivist · `/etc/pve/lxc/100.conf`; CT 100 · `/etc/apt/sources.list.d/tailscale.list` |
| **Risk** | A loose tailnet policy would let shared users reach other ports on CT 100 (22, 6556) |
| **Rollback** | See below: remove the package, remove `dev0`, delete the machine in the admin console |
| **Verified** | 2026-12-20: `curl http://100.111.49.77:8096/` from the laptop → 302 to `/web/`; `tailscale ping` direct, 5 ms |

## Context

A friend wants a Jellyfin account. Jellyfin was reachable only on the LAN and the tailnet through Caddy
(`jellyfin.home.arpa`). Sharing the Caddy node would also expose Vaultwarden, Nextcloud and the rest, so
Jellyfin gets its own tailnet node and only that node is shared. This is also the first container in the
lab running Tailscale itself, the same pattern planned for CT 200 in
[the Vaultwarden to-do](../../todo/2026-11-30-vaultwarden-family-users.md).

## What changed

| Setting / file | Before | After |
|---|---|---|
| `/etc/pve/lxc/100.conf` | no device passthrough | `dev0: /dev/net/tun` |
| CT 100 packages | no Tailscale | `tailscale` 1.106.6 from `pkgs.tailscale.com/stable/ubuntu noble` |
| CT 100 Tailscale prefs | — | `--hostname=jellyfin --accept-dns=false`, no routes accepted or advertised |

```sh
# on thearchivist. pct snapshot is refused (bind mount mp0), so back up to PBS instead
cp /etc/pve/lxc/100.conf /root/100.conf.pre-tailscale-2026-12-20
vzdump 100 --storage pbs --mode snapshot --notes-template "pre-tailscale-2026-12-20"
pct set 100 --dev0 /dev/net/tun
pct reboot 100

# inside CT 100
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg -o /usr/share/keyrings/tailscale-archive-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list -o /etc/apt/sources.list.d/tailscale.list
apt-get update && apt-get install -y tailscale
tailscale up --hostname=jellyfin --accept-dns=false   # login approved by Tobias in the browser
```

`--accept-dns=false` keeps the container on Unbound via Sentry (see the
[2026-09-18 resolver change](2026-09-18-lxc-resolver-ipv6-jellyfin-ip.md)).

## Verification

```text
$ pct exec 100 -- tailscale status --self --peers=false
100.111.49.77  jellyfin  <owner>@  linux  -
$ curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" http://100.111.49.77:8096/
302 http://100.111.49.77:8096/web/
$ tailscale ping -c 3 100.111.49.77
pong from jellyfin (100.111.49.77) via 192.168.1.223:11667 in 5ms
```

The MagicDNS name `jellyfin.<tailnet>.ts.net` doesn't resolve on the admin laptop, which runs with
Tailscale DNS off (the DNS guard). A shared user gets the name through their own tailnet's MagicDNS.

## Rollback

```sh
# inside CT 100
tailscale logout; apt-get purge -y tailscale; rm /etc/apt/sources.list.d/tailscale.list
# on thearchivist
pct set 100 --delete dev0 && pct reboot 100
# or restore the PBS backup tagged pre-tailscale-2026-12-20 (container only; media is a bind mount)
```

Then delete the `jellyfin` machine in the Tailscale admin console.

## Follow-ups

- [x] Tailnet policy (Tobias, by hand): `tag:jellyfin` in `tagOwners`, `autogroup:shared → tag:jellyfin:8096` only, and no `*` source rule that also covers shared users. Then tag the machine and send the share invite. _Done and verified 2026-12-20: the packet filter loaded on `jellyfin` allows the one shared-in device TCP 8096 only, and only the owner's five machines get all ports._
- [ ] Add `jellyfin`'s tailnet address to Checkmk, or at least confirm `tailscaled` shows up in the existing `systemctl --failed` check after the next patch run.

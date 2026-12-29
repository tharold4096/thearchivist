---
title: "Vigil starts watching: ntfy and Gatus off the server"
date: 2026-12-28
type: build
status: in-progress
hosts: [vigil, ct102-ntfy, ct115-checkmk, ct116-responder, sentrygate, thearchivist]
tags: [monitoring, alerting, ntfy, gatus, dns]
summary: >-
  Moved phone alerts from a container on the server to the always-on laptop, and added 14 Gatus checks
  there, so the lab can report the server being down.
verified: 2026-12-28
open: 3
---

# Vigil starts watching: ntfy and Gatus off the server

## At a glance

| | |
|---|---|
| **Goal** | An alert that still reaches the phone when the Archivist is off, late or broken |
| **Stack** | ntfy 2.39.0, Gatus 5.38.0, nftables, systemd |
| **Hosts** | [vigil](../../../hosts/physical/vigil/README.md) (192.168.10.4) |
| **Entry points** | `http://ntfy.home.arpa` · <http://192.168.10.4:8080> (status page), lab and Tailscale only |
| **Result** | All six senders and Gatus alert through Vigil. Pushes arrive on a locked iPhone. The whole machine uses about 156 MB of its 512 MB |
| **Config** | [`hosts/physical/vigil/`](../../../hosts/physical/vigil/) |

## Context

ntfy ran in CT 102 on the Archivist, so the one failure that mattered most couldn't be reported. This is the second half of the [always-on monitoring to-do](../../todo/2026-12-25-always-on-monitor-laptop.md); the [first half](2026-12-27-vigil-always-on-node.md) built the machine.

## Design

- **Same name, new machine.** `ntfy.home.arpa` now points at Vigil, so the phone's server address and the iOS relay hash stay valid.
- **Senders use Vigil's IP, not the name.** A DNS fault can still raise an alert, and CT 110 and 113 can't resolve lab names anyway.
- **New topic, new tokens.** Nothing was copied from the old server. Each sender has its own write-only login.
- **Gatus alerts over loopback.** It needs neither DNS nor the Archivist to raise one.
- **No double paging.** Checkmk already checks Immich, Jellyfin and Vaultwarden, so Gatus only displays them. It pages for Nextcloud and Budget, which Checkmk doesn't check.
- **Quiet from 22:50 to 08:00** for everything on the Archivist. A failed morning start pages at about 08:03.
- **The lab CA is trusted by Gatus only**, through `SSL_CERT_DIR` in its unit, not by the whole machine.

## What was built

1. Installed ntfy on Vigil from its own repository, with the old server's settings.
2. Moved the senders: Checkmk, the responder, `homelab-update`, `thinpool-alert` and two WireGuard watchdogs.
3. Changed the `ntfy.home.arpa` override in Unbound to 192.168.10.4.
4. Built Gatus from the v5.38.0 source, because the project publishes no binaries: `CGO_ENABLED=0 GOARCH=amd64 GOAMD64=v1 go build -trimpath -ldflags "-s -w"`.
5. Ran it on Vigil unprivileged before installing it, then installed it as its own locked-down user.

## Issues hit

- **Symptom:** after the switch the phone could neither send nor receive.
  **Cause:** the DNS answer has a one-hour TTL, and the phone was still using the old server's address.
  **Fix:** refreshed on the phone. Lower the TTL before the next move.
- **Symptom:** the WireGuard watchdogs sent alerts without a login to a server that refuses anonymous publishing.
  **Cause:** the script discarded curl's errors, so nothing showed it.
  **Fix:** they log in now, with the token in a root-only file, and log a failed push.
- **Port 8006 on the Archivist isn't reachable from Vigil**, so the check is a ping plus the Caddy front page.

## Verification

- One test from each of the six senders was accepted by Vigil, and the messages showed on the phone.
- The old server's published count stayed at 881 throughout.
- A push arrived on the locked iPhone.
- All 14 checks pass on the installed service.
- With every target broken, on a test copy sending to a stand-in, all 11 alerts fired. Inside the quiet window only the six always-on ones did.
- A deliberately failing check on the installed service paged the phone.
- With the Archivist really off (shut down on 2026-12-28, off the network at 20:55), the "Servers/Archivist" alert reached the phone.

## Rollback

CT 102 has been switched off since 2026-12-29, with its old logins and topic intact.

1. Start it with `pct set 102 --onboot 1 && pct start 102`, and add it back to Checkmk.
2. Restore the `*.bak-20261228-ntfy` copy next to each sender's config (for the watchdogs, in `/root` of CT 110 and 113), and restart `responder`.
3. Point `ntfy.home.arpa` back at 192.168.10.203 in Unbound.
4. Subscribe to the old topic on the phone.

## Follow-ups

- [x] Turn the Archivist off outside the quiet window and confirm the phone gets the alert. Proven 2026-12-28: the Archivist was shut down and left the network at 20:55, and the Gatus alert reached the phone.
- [ ] Delete CT 102 after 2027-01-04 if nothing has needed it, along with its Caddy route, Wazuh agent 004 and its old tokens. Switched off and removed from Checkmk 2026-12-29.
- [ ] Decide how ntfy and Gatus get updated. Vigil's unattended upgrades cover Debian only, and Gatus has to be rebuilt by hand.
- [ ] Add `vigil.home.arpa` to Unbound. It was documented but never resolved.

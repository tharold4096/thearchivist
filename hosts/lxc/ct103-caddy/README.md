---
title: "ct103-caddy — Reverse proxy with an internal CA for every *.home.arpa name"
date: 2026-09-15
type: host
status: running
hosts: [ct103-caddy]
tags: [lxc]
summary: "Reverse proxy with an internal CA for every *.home.arpa name, plus the Heimdall app launcher"
verified: 2026-11-30
open: 3
---

# ct103-caddy

> Reverse proxy with an internal CA for every *.home.arpa name. Also serves the Heimdall app launcher at `apps.home.arpa`.

## At a glance

| | |
|---|---|
| **Role** | Reverse proxy with an internal CA for every *.home.arpa name; Heimdall app launcher (PHP-FPM) |
| **Kind** | LXC container (CT 103) |
| **Runs on** | [thearchivist](../../physical/thearchivist/README.md) |
| **OS** | Debian 13 |
| **Address** | 192.168.10.201 |
| **Resources** | 1 core · 512 MiB RAM · 4 GB root |
| **Boot** | starts with the host |
| **Status** | running (observed 2026-11-30) |
| **Monitored by** | Checkmk, Wazuh agent 005 |
| **Backed up by** | vzdump → [Ambry](../../physical/ambry/README.md) nightly 21:00 |

## Ports

| Port | Proto | Service | Bound to | Reached via |
|---|---|---|---|---|
| 22 | tcp | sshd | all | direct |
| 80 | tcp | Caddy HTTP | all | direct |
| 443 | tcp | Caddy HTTPS (tls internal) | all | direct |
| 6556 | tcp | Checkmk agent | all | direct |

## Reverse-proxy routes

| Name | Upstream | Notes |
|---|---|---|
| `jellyfin.home.arpa` | `192.168.10.207:8096` |  |
| `budget.home.arpa` | `192.168.10.206:3000` |  |
| `vaultwarden.home.arpa` | `192.168.10.205:8000` |  |
| `ntfy.home.arpa` | `192.168.10.203:80` | plain HTTP; unused, the name points at Vigil since 2026-12-28 |
| `wazuh.home.arpa` | `192.168.10.204:443` |  |
| `immich.home.arpa` | `192.168.10.208:2283` |  |
| `checkmk.home.arpa` | `192.168.10.215:80` |  |
| `nextcloud.home.arpa` | `https://192.168.10.152` | Upstream is HTTPS because Apache redirects :80. TurnKey self-signed cert, so `tls_insecure_skip_verify`. `header_up Host {host}`, or Nextcloud builds redirects with the IP. Added 2026-11-30 |
| `collabora.home.arpa` | `192.168.10.217:9980` | Collabora CODE ([ct117](../ct117-collabora/README.md)); upstream plain HTTP |
| `apps.home.arpa` | local PHP-FPM socket | Heimdall app launcher served from this CT (`/opt/Heimdall/public`). Added 2026-11-30 |
| `games.home.arpa` | local files, `/srv/games` | Game Vibes browser games. Static, no login: open to the whole LAN and tailnet subnet. Added 2026-12-08 |
| `actual.home.arpa` | `192.168.10.206:5006` | Stale: Actual Budget retired, nothing listens on 5006 |

_Media-automation routes are documented locally only._

## Depends on / needed by

- **Needs:** [sentrygate](../../physical/sentrygate/README.md)
- **Needed by:** [ct100-jellyfin](../ct100-jellyfin/README.md), [ct108-immich](../ct108-immich/README.md), [ct200-vaultwarden](../ct200-vaultwarden/README.md), [ct117-collabora](../ct117-collabora/README.md), [vm105-nextcloud](../../vm/vm105-nextcloud/README.md), [vm106-budget](../../vm/vm106-budget/README.md)

## Configuration in this repo

- [`caddy-games.caddyfile`](caddy-games.caddyfile): the `games.home.arpa` site block.
- [`games/`](games/): the Game Vibes menu (`index.html`, adapted from Omarchy's launcher) and its game list (`games.json`). The games themselves live in `~/Games/vibes` on the admin laptop and `/srv/games` here. To add one, copy its folder to `/srv/games` and add it to `games.json`.
- [`games-api/scores.php`](games-api/scores.php): the shared high-score board, at `/srv/games-api/scores.php`, run by the existing PHP-FPM pool. Caddy sends only `/api/scores` to it. Scores live in SQLite at `/var/lib/games-scores/scores.sqlite` (dir `www-data` 0750). Saving is opt-in: **S** (or **SCORES** on touch) in the menu opens the board, and people choose whether to post their device's best under a name. A game takes scores only if `games.json` gives it `"best": "time"` or `"points"`. There are no logins, so names and scores are on trust: anyone on the LAN could post any number. Limits: posts only from the `https://games.home.arpa` origin as JSON, names of 1–12 letters/digits/spaces, scores in range, 30 posts an hour per address, 500 names kept per game. Admin on CT 103, as `www-data` (as root, SQLite can leave root-owned journal files PHP-FPM can't write, so the script refuses): `runuser -u www-data -- php /srv/games-api/scores.php list [game]`, `… delete <game> <name>`. The database is covered by the nightly vzdump of this CT.
- [`caddy-heimdall.caddyfile`](caddy-heimdall.caddyfile): the `apps.home.arpa` site block appended to `/etc/caddy/Caddyfile`.
- [`heimdall-seed.php`](heimdall-seed.php): the one-shot script that created the `family` user and seeded both dashboards. It writes generated passwords to `/root/heimdall-initial-passwords.txt` (0600), never to stdout. Media-automation tiles come from a local-only list.
- [`heimdall-add-tiles.php`](heimdall-add-tiles.php) and [`heimdall-tiles.json`](heimdall-tiles.json): add tiles for apps built after the seed. Copy both to the CT and run as `www-data`: `runuser -u www-data -- php heimdall-add-tiles.php /opt/Heimdall heimdall-tiles.json`. Re-runs skip tiles that exist or were deleted. First used 2026-12-25 (Flows, Lab Switch, Games, plus a local-only list).

Heimdall itself is v2.8.4, installed by adapting the [community-scripts](https://github.com/community-scripts/ProxmoxVE) `heimdall-dashboard` install steps, and lives in `/opt/Heimdall`. Its state is `database/app.sqlite`, `.env` (`APP_KEY` <SET-ON-HOST>) and `storage/app/public/icons/`. The PHP 8.4 FPM pool `www` uses `pm = ondemand` and `max_children 4`, and its socket is owned by `caddy`.

## Operating it

```sh
pct status 103                       # on thearchivist
pct exec 103 -- systemctl --failed   # anything broken inside?
pct enter 103                        # shell
pct snapshot 103 pre-change-$(date +%F)   # before you edit anything
```

Heimdall (app launcher):

```sh
pct exec 103 -- systemctl status php8.4-fpm caddy
pct exec 103 -- cat /opt/Heimdall/.release           # installed Heimdall tag
pct exec 103 -- sh -c 'tail -n 50 /opt/Heimdall/storage/logs/laravel-$(date +%F).log'
```

Tiles and users are edited in the web UI: **Switch user → admin**, then the cog (settings), **Items** (tiles) and **Users**. Only the admin user (id 1) can manage users. The `family` user has no password: anyone on the LAN can edit the family tiles, but not the admin dashboard or users.

## History

| Date | Type | Writeup | Status |
|---|---|---|---|
| 2026-11-30 | build | [Heimdall app launcher on the Caddy CT](../../../docs/writeups/builds/2026-11-30-heimdall-app-launcher.md) | in-progress |
| 2026-11-30 | change | [Nextcloud behind Caddy, and .well-known unblocked](../../../docs/writeups/changes/2026-11-30-nextcloud-caddy-route.md) | complete |
| 2026-10-28 | build | [Sure auto-categorization on the responder](../../../docs/writeups/builds/2026-10-28-sure-categorize-responder.md) | complete |
| 2026-10-12 | build | [Checkmk rollout: host, guests, firewall, web UIs, phone alerts](../../../docs/writeups/builds/2026-10-12-checkmk-rollout.md) | complete |
| 2026-10-12 | change | [Netdata removed from the Proxmox host](../../../docs/writeups/changes/2026-10-12-netdata-removal.md) | complete |
| 2026-09-18 | build | [Wazuh agents across the LXC fleet](../../../docs/writeups/builds/2026-09-18-wazuh-lxc-agent-rollout.md) | complete |
| 2026-09-18 | change | [LXC fleet: resolver, IPv6 and Jellyfin address](../../../docs/writeups/changes/2026-09-18-lxc-resolver-ipv6-jellyfin-ip.md) | complete |
| 2026-09-15 | build | [Weekly patch runner: guest coverage, hold gates, thin-pool guard](../../../docs/writeups/builds/2026-09-15-homelab-update-guest-coverage.md) | complete |

## Known issues / follow-ups

- [ ] `actual.home.arpa` route points at 192.168.10.206:5006, where nothing listens (Actual Budget was retired).
- [x] Unbound host override on Sentry, `apps.home.arpa → 192.168.10.201`. Resolves as of 2026-12-25.
- [ ] **HTTP/3 off (2026-12-25, retest confirmed it fixed Immich on cellular).** Global options now hold `servers { protocols h1 h2 }` (backup `/etc/caddy/Caddyfile.bak-20261225-no-h3`). Reason: tailnet clients reach Caddy through Sentry's Tailscale subnet router, which relays connections in userspace (pf shows `192.168.10.1 → 192.168.10.201:443` over TCP and UDP). Immich on a phone over cellular stalled even on 16 KB thumbnails. Keep it off until tailnet clients stop going through Sentry's userspace relay (e.g. Immich gets its own tailnet node); then HTTP/3 can come back. The global `debug` option is also still on.
- [ ] Heimdall isn't covered by homelab-update: Debian patches PHP, but Heimdall only updates when a release is swapped in by hand (see the build writeup).

---
title: "Heimdall app launcher on the Caddy CT"
date: 2026-11-30
type: build
status: in-progress
hosts: [ct103-caddy]
tags: [heimdall, caddy, dashboard, php, family]
summary: >-
  Put a phone-style tile launcher at apps.home.arpa, served by PHP-FPM inside the
  existing Caddy container. The family dashboard is the public front page; the
  full admin dashboard sits behind a password, and tiles are edited in the browser.
verified: 2026-11-30
open: 1
---

# Heimdall app launcher on the Caddy CT

## At a glance

| | |
|---|---|
| **Goal** | One page of app tiles, with a short family layout and a full admin layout, editable in a browser |
| **Stack** | [Heimdall](https://github.com/linuxserver/Heimdall) v2.8.4 (Laravel, SQLite) on Debian 13's PHP 8.4 FPM, served by the existing Caddy |
| **Hosts** | ct103-caddy (192.168.10.201) |
| **Entry point** | `https://apps.home.arpa` |
| **Result** | Anonymous visitors get the 4 family tiles. **Switch user → admin** gives 17 tiles plus item and user management. The family user has no password (changed 2026-11-30 at the owner's request), so anyone on the LAN can rearrange the family tiles; the admin dashboard and user management still need the admin password. |
| **Config** | [`hosts/lxc/ct103-caddy/`](../../../hosts/lxc/ct103-caddy/) (`caddy-heimdall.caddyfile`, `heimdall-seed.php`) |

## Context

Every service already has a `*.home.arpa` name, but nobody in the family remembers them. The requirements:

- a tile grid like a phone home screen
- one layout for the family (Immich, Nextcloud, Vaultwarden, Jellyfin, shown even before their accounts exist) and one for the admin
- a GUI for changing which tiles appear
- running inside CT 103, because Caddy is already the single entry point for all traffic

## Choosing a community script

The candidates were the [community-scripts ProxmoxVE](https://github.com/community-scripts/ProxmoxVE) dashboards that ship with a GUI editor:

| Script | Default size | Per-user layouts | Editing | Fit in CT 103 (512 MiB, 2.4 GB free) |
|---|---|---|---|---|
| **heimdall-dashboard** | 1 core / 512 MiB / 2 GB | yes: each user owns its tiles, and one user can be the public front page | web UI | **yes**: needs only PHP, no build step |
| homarr | 2 cores / 2 GB / 8 GB | yes (boards + group permissions) | drag-and-drop web UI | no: a Node build that needs 4× the RAM |
| homepage, dashy, glance | small | no (one shared config) | YAML / partial GUI | no per-user layouts without extra auth |

Heimdall's own access model already provides the two layouts. `User::currentUser()` falls back to the first user with `public_front = 1`, so making `family` that user turns it into the landing page. Only user id 1 can open user management.

The community scripts create a new container, so they can't run against CT 103 as-is. The install script's steps (PHP 8.4, release tarball, `.env`, `key:generate`) were applied by hand, with two changes:

- **PHP-FPM behind Caddy instead of `php artisan serve` as root.** The script runs Laravel's single-threaded dev server as root on :7990. Here Caddy's `php_fastcgi` talks to an `ondemand` FPM pool running as `www-data`, so the CT doesn't gain a new listening port.
- **No Composer.** The v2.8.4 tarball ships `vendor/`, so `composer dump-autoload` wasn't needed.

## Build steps

1. `pct snapshot 103 pre-heimdall-2026-11-30`.
2. `apt install --no-install-recommends php8.4-fpm php8.4-{sqlite3,mbstring,xml,zip,curl,bcmath,intl,gd}` from Debian trixie (8.4.28).
3. Unpacked the latest `linuxserver/Heimdall` release (v2.8.4) into `/opt/Heimdall` and recorded the tag in `/opt/Heimdall/.release`.
4. Configured Laravel: `.env` from `.env.example` with `APP_ENV=production`, `APP_DEBUG=false`, `APP_URL=https://apps.home.arpa`; then `php artisan key:generate --force`, `touch database/app.sqlite`, and `php artisan migrate --force`. Gave `www-data` ownership of `storage`, `database`, `bootstrap/cache` and `public`.
5. FPM pool `www`: `pm = ondemand`, `pm.max_children = 4`, `pm.process_idle_timeout = 30s`, `listen.owner/group = caddy`. Idle cost is zero workers, and the CT sat at ~110 MiB used afterwards.
6. Appended [`caddy-heimdall.caddyfile`](../../../hosts/lxc/ct103-caddy/caddy-heimdall.caddyfile) (backup `/etc/caddy/Caddyfile.bak-2026-11-30-heimdall`), ran `caddy validate`, then `systemctl reload caddy`.
7. Ran [`heimdall-seed.php`](../../../hosts/lxc/ct103-caddy/heimdall-seed.php) (DB copy first at `/root/app.sqlite.pre-seed`). It set a password on `admin` (id 1), created `family` (id 2, `public_front = 1`, with a password so only the admin can edit it), downloaded tile icons from [homarr-labs/dashboard-icons](https://github.com/homarr-labs/dashboard-icons) into `storage/app/public/icons/`, and pinned the tiles to the dashboard tag (`item_tag.tag_id = 0`). Passwords went to `/root/heimdall-initial-passwords.txt` (0600), not to the terminal.
8. Later the same day, on request: cleared the `family` password (`users.password = NULL`; DB copy at `/root/app.sqlite.pre-family-nopw`) and shredded the passwords file. Heimdall treats a passwordless user as fully open (`CheckAllowed`), so `/items/*/edit` returns 200 anonymously for family tiles, while `/users` and the admin dashboard still redirect to login.

**Family tiles:** Jellyfin, Immich, Nextcloud, Vaultwarden.
**Admin tiles:** Proxmox VE, Proxmox Backup, Sentry Gate, Checkmk, Wazuh, ntfy, Jellyfin, Immich, Nextcloud, Collabora (admin console), Vaultwarden, Sure, and the media-automation apps (listed locally only).

**Added 2026-12-25** with [`heimdall-add-tiles.php`](../../../hosts/lxc/ct103-caddy/heimdall-add-tiles.php): Flows, Lab Switch and Games on the admin dashboard, plus tiles listed locally only. Games had been on the family page since 2026-12-09. The family Jellyfin tile was deleted from that page on 2026-12-10 and was left that way.

## Issues

- **Symptom:** after seeding, every dashboard request returned `500`, with `Attempt to assign property "url" on null` at `app/Item.php:364`.
  **Cause:** the seed put plain captions ("Movies & TV") in `items.description`. Heimdall stores each enhanced app's **JSON config** in that column, and `getconfig()` calls `json_decode()` on any non-empty value.
  **Fix:** `UPDATE items SET description = NULL`, then cleared the caches. The seed script no longer writes that column.

## Verification

Checked with `curl --resolve apps.home.arpa:443:127.0.0.1` inside CT 103 (DNS not yet in place):

```text
anonymous GET /             → 200, tiles: Jellyfin, Immich, Nextcloud, Vaultwarden
anonymous /items/18/edit    → 302 /login      (also pintoggle, /settings)
/storage/icons/jellyfin.png → 200 image/png
admin after login, GET /    → Proxmox VE|Proxmox Backup|Sentry Gate|Checkmk|Wazuh|ntfy|Jellyfin|Immich|Nextcloud|Collabora|Vaultwarden|Sure|…(17)
admin GET /users            → 200
jellyfin.home.arpa          → 302 (existing routes unaffected by the reload)
```

## Operating it

- **Change tiles:** `https://apps.home.arpa` → **Switch user** → `admin` → cog → **Items**. Family tiles can be edited by anyone viewing the family page (no password). A new tile only shows when its pin (thumbtack) is on.
- **Add a person-specific layout later:** **Users** (as admin) → add user → tick *Allow public access to front* only for the user that should be the landing page.
- **Update Heimdall:** snapshot; unpack the new release into a fresh directory; copy `.env`, `database/app.sqlite` and `storage/app/public/` across; run `php artisan migrate --force`; fix ownership; swap the directories; reload FPM. This is what the community script's `update` routine does.

## Follow-ups

- [x] Unbound host override on Sentry: `apps.home.arpa → 192.168.10.201`. Resolves as of 2026-12-25.
- [ ] Heimdall updates are manual (homelab-update covers only the Debian PHP packages). Consider adding a release check to the weekly report.

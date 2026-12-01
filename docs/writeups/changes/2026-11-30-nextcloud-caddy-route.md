---
title: Put Nextcloud behind Caddy and unblock .well-known on vm105-nextcloud
date: 2026-11-30
type: change
status: complete
hosts: [vm105-nextcloud, ct103-caddy]
tags: [nextcloud, caddy, reverse-proxy, turnkey]
summary: >-
  Added the nextcloud.home.arpa route on Caddy, told Nextcloud to trust Caddy as its proxy, and
  narrowed a TurnKey Apache rule that 404'd every /.well-known URL. Calendar and contacts
  autodiscovery now works.
verified: 2026-11-30
open: 0
---

# Put Nextcloud behind Caddy and unblock .well-known on vm105-nextcloud

## At a glance

| | |
|---|---|
| **What** | Caddy route `nextcloud.home.arpa` → `https://192.168.10.152`. Nextcloud `trusted_proxies`, `overwriteprotocol` and `overwrite.cli.url` set. Apache `RedirectMatch 404 "/\."` → `"/\.(?!well-known/)"` |
| **Why** | Give the family drive its lab name and an internal-CA certificate, and fix CalDAV/CardDAV autodiscovery |
| **Where** | ct103-caddy · `/etc/caddy/Caddyfile`. vm105-nextcloud · `config/config.php` and `/etc/apache2/conf-available/security.conf` |
| **Risk** | If Caddy is down, the name stops working, but `https://192.168.10.152` still does. Caddy doesn't verify the upstream certificate (a LAN hop) |
| **Rollback** | `Caddyfile.bak-20261130-nextcloud` on CT 103. `/root/pre-localonly-staged/security.conf.pre-wellknown` on the VM. Snapshots `pre-caddy-route` and `pre-wellknown` |
| **Verified** | 2026-11-30: login 200 by name and by IP, `.well-known/caldav` 301 to the right host, setup checks pass |

## Context

The follow-up came from the [host page](../../../hosts/vm/vm105-nextcloud/README.md), after the [LAN-only change](2026-11-30-nextcloud-local-only.md) the same day. Tobias added the Unbound host override on Sentry: `nextcloud.home.arpa` → 192.168.10.201, which is Caddy, like every other `*.home.arpa` name.

## What changed

### Caddy (CT 103)

TurnKey's Apache vhost on :80 unconditionally redirects to `https://%{HTTP_HOST}`. A plain `http://` upstream would loop, so Caddy talks HTTPS to Apache and skips verification of the TurnKey self-signed certificate. For HTTPS upstreams, Caddy sends the upstream address as `Host`. That made Nextcloud build redirects like `https://192.168.10.152/remote.php/dav/`, so the original host is passed through explicitly:

```caddyfile
nextcloud.home.arpa {
   # Apache on .152 redirects :80 to :443 and serves the TurnKey self-signed cert
   reverse_proxy https://192.168.10.152 {
      header_up Host {host}
      transport http {
         tls_insecure_skip_verify
      }
   }
}
```

```sh
# on CT 103: validate a candidate first, then swap and reload
caddy validate --adapter caddyfile --config /tmp/Caddyfile.candidate
cp -a /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-20261130-nextcloud        # before the route
cp -a /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-20261130-nextcloud-host   # before header_up Host
systemctl reload caddy
```

### Nextcloud (snapshot `pre-caddy-route`)

| Setting | Before | After |
|---|---|---|
| `trusted_proxies` | unset | `[192.168.10.201]`. Without it, every client behind Caddy shares one IP for brute-force throttling |
| `overwriteprotocol` | unset | `https` |
| `overwrite.cli.url` | `http://localhost` | `https://nextcloud.home.arpa` |

`trusted_domains` already included `nextcloud.home.arpa`. Nextcloud uses `X-Forwarded-For` by default, and Caddy sets it.

### Apache `.well-known` (snapshot `pre-wellknown`)

TurnKey's `/etc/apache2/conf-available/security.conf` (enabled) had `RedirectMatch 404 "/\."`. mod_alias applies it before Nextcloud's `.htaccess` rewrites, so every `/.well-known/*` URL returned 404. That included the CalDAV/CardDAV redirects phones use for autodiscovery. It was there from the start, and Caddy didn't cause it.

| File | Before | After |
|---|---|---|
| `security.conf` line 53 | `RedirectMatch 404 "/\."` | `RedirectMatch 404 "/\.(?!well-known/)"` |

## Verification

```text
# through Caddy (name resolves to .201)
.well-known/caldav:  301 https://nextcloud.home.arpa/remote.php/dav/
.well-known/carddav: 301 https://nextcloud.home.arpa/remote.php/dav/
login:               200
# directly
https://192.168.10.152/login: 200
# dotfiles still blocked
/.htaccess  /.git/config  /config/.htaccess: 404
# occ setupchecks
✓ .well-known URLs: Your server is correctly configured to serve `.well-known` URLs.
✓ HTTPS access and URLs: ... your instance is generating secure URLs.
# other routes unaffected
jellyfin.home.arpa: 302 (its normal redirect)
```

`occ setupchecks` still shows "Forwarded for headers: remote address could not be determined". That's expected from the CLI, which has no client request. Check it in the browser under Admin → Overview.

## Rollback

```sh
# CT 103
cp /etc/caddy/Caddyfile.bak-20261130-nextcloud /etc/caddy/Caddyfile && systemctl reload caddy
# vm105-nextcloud
cp /root/pre-localonly-staged/security.conf.pre-wellknown /etc/apache2/conf-available/security.conf \
  && apache2ctl configtest && systemctl reload apache2
occ config:system:delete trusted_proxies
occ config:system:delete overwriteprotocol
occ config:system:set overwrite.cli.url --value=http://localhost
```

## Follow-ups

None from this change. The stray `192.168.10.225` in `trusted_domains` is tracked on the [host page](../../../hosts/vm/vm105-nextcloud/README.md).

## Tradeoff

The Caddy → Apache hop is encrypted but not authenticated. Pinning the TurnKey certificate (`tls_trust_pool file …` + `tls_server_name`) would close that, but it breaks whenever TurnKey regenerates the certificate. For a LAN hop that wasn't worth it.

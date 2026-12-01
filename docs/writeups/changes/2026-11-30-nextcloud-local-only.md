---
title: Make Nextcloud LAN-only and apply lab branding on vm105-nextcloud
date: 2026-11-30
type: change
status: in-progress
hosts: [vm105-nextcloud]
tags: [nextcloud, turnkey, hardening, privacy]
summary: >-
  Updated Nextcloud from 34.0.0 to 34.0.6, turned off its phone-home features, the TurnKey web consoles
  and the cloud cron jobs, pointed NTP at Sentry Gate, stopped outbound mail, and rebranded the UI
  "The Archivist". The aim is a box that only talks to the LAN, apart from a short approved list.
verified: 2026-11-30
open: 4
---

# Make Nextcloud LAN-only and apply lab branding on vm105-nextcloud

## At a glance

| | |
|---|---|
| **What** | Nextcloud 34.0.0.12 → 34.0.6. Update check, app store, lookup server, link previews and breached-password check turned **off**. Webmin, Adminer, TKLBAM and HubDNS turned **off**. NTP switched from the public pool to Sentry Gate. Postfix no longer sends outbound mail. Branding changed from "NextCloud Appliance" to "The Archivist" (#cc5500) |
| **Why** | The family drive should stay LAN-only, with no needless calls out and no root-capable web consoles on the LAN |
| **Where** | vm105-nextcloud · `config/config.php`, app config, `/etc/ntpsec/ntp.conf`, `/etc/postfix/main.cf`, `/etc/aliases`, `/etc/apache2/ports.conf`, `/etc/cron.{daily,hourly}` |
| **Risk** | Apps can no longer be installed or updated from the UI. There's no update banner. System mail never leaves the box. Mobile push is kept on purpose |
| **Rollback** | Per-group Proxmox snapshots (`pre-nc-update-34-0-6`, `pre-localonly`, `pre-localonly-apps`, `pre-localonly-services`, `pre-branding`), or the per-item undo commands below |
| **Verified** | 2026-11-30: `ss -tlnp` (LAN TCP is 22/80/443 only), `occ status`, `occ setupchecks`, NTP step, Postfix bounce test. **24 h of DNS evidence still pending** |

## Context

[vm105-nextcloud](../../../hosts/vm/vm105-nextcloud/README.md) was built on 2026-11-30 from the TurnKey Nextcloud appliance ([build](../builds/2026-11-30-nextcloud-deployment.md)). The work followed the [handoff](../../../hosts/vm/vm105-nextcloud/CLAUDE-CODE-HANDOFF.md): a read-only audit first, then Tobias approved specific items.

The audit was built on Sentry Gate's Unbound query log (`/var/log/resolver/resolver_YYYYMMDD.log`). It covers the VM's whole life so far: 138 queries for 38 names in the first two hours. Notable findings:

- **TurnKey's firstboot `85secalerts` hook** pointed root's mail at a personal address and registered that address with `hub.turnkeylinux.org`. Postfix (no relayhost) then tried to deliver **directly to the recipient's MX on tcp/25**. The provider rejected it (550 5.7.1, unauthenticated sender IP). Sentry does not block outbound tcp/25 from the lab.
- **The update checker had already reported 34.0.6 as available.** The box was six point releases behind on day one.
- **Webmin (12321, including its root `xterm` module)** and **Adminer (12322)** were listening on all interfaces. Port 12320 (shellinabox) was not present.
- **ntpsec used `{0-3}.debian.pool.ntp.org`.** Live pf states on Sentry showed six public NTP servers.
- **Settings and apps that were already off and needed no change:** `skeletondirectory` and `templatedirectory` empty, `defaultapp = files`, and `dashboard`, `photos`, `user_status`, `firstrunwizard`, `recommendations`, `support`, `survey_client`, `weather_status`, `nextcloud_announcements` disabled.

## Decisions

| Item | Decision | Why |
|---|---|---|
| Debian security updates | **Keep** (cron-apt, daily, `dist-upgrade` from `security.sources` only) | Patching is worth the mirror traffic |
| Nextcloud update | **Update to 34.0.6 now**, then turn the checker off | Don't freeze a stale build |
| App store | **Off.** Collabora will run as its own container | Manual installs still work (see Operating notes) |
| Breached-password check (HIBP) | **Off** | Approved by Tobias |
| Mobile push proxy | **Keep** | Family phones get instant notifications |
| Root mail | **Goes nowhere for now** (local mailbox, outbound blocked) | Tracked as a follow-up |
| `has_internet_connection` | **Left `true`** | `apps/notifications/lib/Push.php:307` returns early when it is false, so turning it off would also kill push. Each fetcher was turned off by its own key instead |
| Connectivity check | **Left at default** (`connectivity.nextcloud.com`, only when Admin → Overview loads) | It was pointed at the push proxy as a test, but the proxy's root returns 404, so the check fails. That gave a permanent false warning |

## What changed

### Group 0: Nextcloud 34.0.0.12 → 34.0.6 (snapshot `pre-nc-update-34-0-6`)

The code tree is root-owned (TurnKey layout), so the web updater can't write to it. Running `updater.phar` as root would leave root-owned files in the data directory. This was a manual tarball upgrade instead:

```sh
# on vm105-nextcloud, as root
cd /root/nc-update
curl -fsSLO https://download.nextcloud.com/server/releases/nextcloud-34.0.6.tar.bz2{,.sha256,.asc}
sha256sum -c nextcloud-34.0.6.tar.bz2.sha256            # tarball: OK
gpg --verify nextcloud-34.0.6.tar.bz2.asc               # Good signature, key 2880 6A87 8AE4 23A2 8372 792E D758 99B9 A724 937A
occ maintenance:mode --on
mv /var/www/nextcloud /root/nextcloud-34.0.0.12.staged  # staged, not deleted
mv new/nextcloud /var/www/nextcloud && chown -R root:root /var/www/nextcloud
cp -a /root/nextcloud-34.0.0.12.staged/config/config.php /var/www/nextcloud/config/
cp -a /root/nextcloud-34.0.0.12.staged/.htaccess /var/www/nextcloud/   # rules identical to 34.0.6; keeps TurnKey ErrorDocument lines
cp -a /root/nextcloud-34.0.0.12.staged/custom_apps/integration_immich /var/www/nextcloud/custom_apps/
chown -R www-data:www-data /var/www/nextcloud/{config,custom_apps}
occ upgrade && occ maintenance:mode --off
occ db:add-missing-indices
```

(`occ` = `sudo -u www-data php /var/www/nextcloud/occ`.)

### Group 1: Nextcloud config (snapshot `pre-localonly`)

Every key was checked against this version's `config.sample.php` (and the app source for `password_policy`) before it was set.

| Setting | Before | After | Stops |
|---|---|---|---|
| `updatechecker` | unset (true) | `false` | `updates.nextcloud.com` |
| `appstoreenabled` | unset (true) | `false` | `apps.nextcloud.com`, GitHub release downloads |
| `lookup_server` | unset (`https://lookup.nextcloud.com`) | `''` | `lookup.nextcloud.com`. Uploads also need `gs.enabled` (false) |
| `reference_opengraph` | unset (true) | `false` | Fetching any URL pasted into Text/Talk |
| `password_policy` `enforceHaveIBeenPwned` | unset (true) | `false` | `api.pwnedpasswords.com` |

### Group 2: apps (snapshot `pre-localonly-apps`)

| App | After | Notes |
|---|---|---|
| `federation` | disabled | Trusted-server sync with other instances |
| `app_api` | disabled | No ExApp daemon was registered |
| `webhook_listeners` | disabled | No listeners were registered |
| `lookup_server_connector` | **still enabled** | Core app; `app:disable` refuses it. Made inert by `lookup_server = ''` and `gs.enabled = false` |

`federatedfilesharing` and `cloud_federation_api` were left enabled because core sharing paths touch them. `sharebymail` was left as is; it can't send anyway (see Group 3).

### Group 3: TurnKey and system services (snapshot `pre-localonly-services`)

Originals are staged in `/root/pre-localonly-staged/` on the VM (`ntp.conf`, `ports.conf`, `main.cf`, `aliases`). etckeeper also commits `/etc`.

| Item | Before | After |
|---|---|---|
| Webmin (`miniserv.pl`, 12321 tcp/udp) | enabled, running | `systemctl disable --now webmin` (package kept) |
| Adminer (Apache vhost, 12322) | site enabled, `Listen 12322` | `a2dissite adminer`; `Listen 12322` commented out in `ports.conf` |
| TKLBAM (never initialised) | `/etc/cron.daily/tklbam-backup` | renamed `tklbam-backup.disabled` (run-parts skips names containing a dot) |
| HubDNS (never configured) | `/etc/cron.hourly/hubdns-update` | renamed `hubdns-update.disabled` |
| ntpsec | `pool {0-3}.debian.pool.ntp.org`; `tos minclock 4 minsane 3`; `restrict default kod nomodify noquery limited` | `server 192.168.10.1 iburst`; `tos minclock 1 minsane 1` (otherwise one server never counts as sane); `restrict default ignore` + `restrict 192.168.10.1 nomodify noquery notrap` (serves time to nobody) |
| Postfix | `relayhost` empty → direct-to-MX on tcp/25 | `default_transport` and `relay_transport` = `error:LAN-only - outbound mail disabled` |
| `/etc/aliases` `root:` | external address (TurnKey secalerts) | commented out, so root mail stays in `/var/mail/root` |

ntpd was deliberately **not** bound to loopback only. That would stop it reaching Sentry. `restrict default ignore` gets the same "serve nobody" result.

### Group 4: branding (snapshot `pre-branding`)

| `theming:config` key | Before | After |
|---|---|---|
| `name` | NextCloud Appliance | The Archivist |
| `primary_color` | unset | `#cc5500` (`color` is deprecated in 34) |
| `url` | https://www.turnkeylinux.org/nextcloud | https://nextcloud.home.arpa |
| `slogan` | Powered by TurnKey Linux | (empty) |
| logo / background | unset | **unset. Spartan/Lambda asset not supplied yet** |

## Verification

```text
$ occ status
  - version: 34.0.6.2   - maintenance: false
$ occ integrity:check-core          # no output = clean

$ ss -tlnH | awk '{print $4}' | sort -u     # after Group 3
*:443  *:80  0.0.0.0:22  [::]:22
127.0.0.1:25  127.0.0.1:3306  127.0.0.1:6379  [::1]:6379

$ journalctl -t ntpd                         # after the switch to Sentry
CLOCK: time stepped by 13.503910

$ echo test | mail -s t nobody@example.com   # outbound attempt
postfix/error: ... relay=none, status=bounced (LAN-only - outbound mail disabled)
$ echo test | mail -s t root
postfix/local: ... status=sent (delivered to mailbox)

$ curl -sk -o /dev/null -w '%{http_code}' https://localhost/login    # after every group
200
```

**New-user test:** a throwaway account `lotest` was created. A WebDAV `PROPFIND` of its Files root returned only the root itself, so the view is empty. `firstrunwizard` is disabled and `defaultapp = files`. The account was then deleted. The pop-up check was **not** done in a browser, because no browser was available on the admin laptop.

**Admin → Overview** (`occ setupchecks`) leaves three warnings. All of them predate this change:

| Warning | Why it remains |
|---|---|
| `.well-known/webfinger` | Fixed by the Caddy route and redirects follow-up (out of scope) |
| Errors in the log | 34 before → 36. The two new ones come from the rejected connectivity-check test |
| No maintenance window | Housekeeping follow-up on the host page |

**Clock note:** each Proxmox snapshot pauses the guest briefly. The data disk is a qcow2 on `archive`, so Proxmox takes an internal qemu snapshot. Over four snapshots the VM fell about 13 s behind before ntpd stepped it back. Expect a few seconds of drift after any snapshot of this VM, which ntpd corrects.

## Approved outbound destinations (after this change)

| Destination | Cause | When |
|---|---|---|
| `security.debian.org`, `deb.debian.org` (Fastly), `archive.turnkeylinux.org`, `packages.sury.org` | cron-apt / apt | daily 13:21 |
| `push-notifications.nextcloud.com` | Mobile push proxy | Only once a phone app is registered |
| `connectivity.nextcloud.com` | Internet connectivity setup check | Only when Admin → Overview loads |
| `192.168.10.1` (NTP, DNS) | Sentry Gate | continuous, LAN |

## Rollback

```sh
# Whole group: on thearchivist (VM must be stopped for a rollback)
qm rollback 105 <pre-nc-update-34-0-6|pre-localonly|pre-localonly-apps|pre-localonly-services|pre-branding>

# Per item, in the guest
occ config:system:delete updatechecker            # likewise appstoreenabled, lookup_server, reference_opengraph
occ config:app:delete password_policy enforceHaveIBeenPwned
occ app:enable federation app_api webhook_listeners
systemctl enable --now webmin
a2ensite adminer && sed -i 's/^# Listen 12322.*/Listen 12322/' /etc/apache2/ports.conf && systemctl reload apache2
mv /etc/cron.daily/tklbam-backup{.disabled,} ; mv /etc/cron.hourly/hubdns-update{.disabled,}
cp /root/pre-localonly-staged/ntp.conf /etc/ntpsec/ntp.conf && systemctl restart ntpsec
cp /root/pre-localonly-staged/main.cf /etc/postfix/main.cf && cp /root/pre-localonly-staged/aliases /etc/aliases \
  && newaliases && systemctl reload postfix
occ theming:config name --reset                  # likewise url, slogan, primary_color

# Undo the 34.0.6 upgrade (not supported in place; roll back the snapshot instead)
```

## Follow-ups

- [ ] **24 h DNS evidence.** After 2026-12-01 20:00 CST, tally 192.168.10.152 in Sentry's `resolver_YYYYMMDD.log` and paste the summary here. Expect only the approved list above plus `*.home.arpa`/PTR. Command: `grep -h "info: 192.168.10.152 " /var/log/resolver/resolver_2026120{1,2}.log | awk '{print $(NF-2)}' | sort | uniq -c | sort -rn` (Sentry's root shell is csh, so wrap it in `sh -c`).
- [ ] **Root mail goes nowhere.** Decide where cron-apt and system mail should go (ntfy alerts topic via a pipe alias is the lab pattern). Also unsubscribe the address TurnKey's `secalerts` hook registered with `hub.turnkeylinux.org`. That can't be undone from the box.
- [ ] **Logo/background.** Supply the Spartan/Lambda asset, then `occ theming:config logo /path/to/logo.svg` (and `background`). Install `php-imagick` if favicon generation is wanted (setup check notes it's missing).
- [ ] **Optional Sentry egress rule** (defense in depth). Write up a pf rule that blocks 192.168.10.152 → WAN except the approved list, and block lab-wide outbound tcp/25. Tobias applies it on OPNsense.

## Operating notes

**Installing an app with the store off.** Either open the store briefly:

```sh
occ config:system:set appstoreenabled --value=true --type=boolean
occ app:install <app>          # or app:update --all
occ config:system:set appstoreenabled --value=false --type=boolean
```

or put a verified release tarball into `custom_apps/` (owned by www-data) and run `occ app:enable <app>`.

**Checking for Nextcloud updates with the checker off:** look at <https://nextcloud.com/changelog/>, or open the store window above and run `occ update:check`. Upgrade with the tarball method in Group 0.

## Tradeoff

- No update banner. Releases have to be checked by hand.
- No app installs from the UI.
- No link previews.
- Weak but breached passwords are accepted.
- System mail is silent until the root-mail follow-up is done.

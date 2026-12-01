# Handoff: make vm105-nextcloud local-only and apply the lab's branding

**For:** Claude Code, run from Omarchy (the admin laptop)
**Owner:** Tobias. He approves every change.
**Host:** [vm105-nextcloud](README.md): VM 105 on thearchivist, 192.168.10.152, TurnKey Linux appliance, Nextcloud 34.0.0.12

## Goal

Nextcloud should stay LAN-only, with no needless calls out to the internet. Today it reaches out to the Nextcloud app store, update servers, the lookup server, the push proxy, link previews and other services. TurnKey also adds its own extras (Webmin, a web shell, TKLBAM cloud backup). Tobias wants:

1. **An inventory** of everything on this VM that talks to, or is reachable from, anything outside the LAN.
2. **A proposal** that sorts each item into kill / keep / keep-but-restrict, with the tradeoff spelled out.
3. **After he approves:** apply the changes, verify them with evidence, and update this repo.
4. **Branding:** make the UI the lab's own and strip out the clutter.

## Ground rules (from Tobias; not optional)

- **Snapshot before any change:** `ssh root@192.168.10.202 qm snapshot 105 <descriptive-name>`.
- **Phase 1 is read-only.** Report what you find and stop. Change nothing until Tobias says go.
- **Dry-run first.** Show what a command will touch before running it for real.
- **Never delete, always stage.** Move files to a `.disabled` name or to `/root/`; never `rm`. He has lost files to unstaged renames before.
- **Run `occ` as www-data:** `sudo -u www-data php /var/www/nextcloud/occ …`. Running it as root leaves root-owned files in the data directory.
- **Explain the why, then the how.** Where there's a real tradeoff, give him 2–4 options and name the costs.
- **This repo is public.** Never commit secrets: no `config.php` contents, passwords, `instanceid`, `secret` or `passwordsalt`. Use `<SET-ON-HOST>` as a placeholder.
- **Don't trust key names from memory.** Read `/var/www/nextcloud/config/config.sample.php` on the box; it is authoritative for this exact version. Nextcloud renames and removes settings between releases.

## Phase 1: inspect (read-only)

### A. What listens, and what is reachable
```sh
ss -tlnp; ss -ulnp
systemctl list-units --type=service --state=running
```
On a TurnKey appliance, look specifically for **Webmin (12321)**, **Web Shell / shellinabox (12320)**, **TKLBAM** (a cloud backup client), `stunnel`, `postfix`, and the `confconsole`/`inithooks` services.

### B. What the box actually contacts (ground truth)
Every DNS query from the lab goes through Sentry Gate's Unbound. Pull the queries made by 192.168.10.152 over the last 24 hours or more. Log locations are in `hosts/physical/sentrygate/` and `hosts/lxc/ct107-dns-audit/`. Also capture a short live sample on the VM:
```sh
timeout 300 tcpdump -nn -i any 'not net 192.168.10.0/24 and not net 127.0.0.0/8' -c 200
```
List each external domain and match it to whatever is causing it.

### C. Nextcloud's outbound settings
Dump the current values and check each one against `config.sample.php`:
```sh
occ config:list system --private | grep -v -iE 'secret|salt|password|instanceid'
occ app:list --enabled
```
Candidates to examine (confirm each exists in this version):
- **Internet and update checks:** `has_internet_connection`, `updatechecker`, `connectivity_check_domains`, `check_for_working_wellknown_setup`
- **App store:** `appstoreenabled`, `appstoreurl`
- **Federation and lookup:** `lookup_server`, `gs.enabled`, the `federatedfilesharing` lookup-server settings, apps `federation`, `lookup_server_connector`, `cloud_federation_api`
- **Mobile push proxy:** the `notifications` app forwards to Nextcloud's push service
- **Link previews and the Smart Picker** fetching remote URLs: `reference_opengraph`
- **Phone-home / promotional apps:** `nextcloud_announcements`, `survey_client`, `support`, `firstrunwizard`, `weather_status`, `recommendations`, `app_api`, any `integration_*` app (an `integration_immich` app may have been installed and then abandoned)
- **Mail:** `mail_smtpmode` and related settings (is anything relaying out?)

### D. TurnKey extras
```sh
which tklbam && tklbam-status 2>/dev/null
ls /etc/cron.d /etc/cron.daily
apt-config dump | grep -i unattended
```
Decide what security updates should look like. Debian mirror traffic is the one outbound category Tobias is likely to want to keep. Present it as an explicit choice; don't silently cut it.

### Phase 1 deliverable
Write a single report, as a markdown table: item | what it contacts or exposes | evidence (DNS log line, `ss` output, config value) | proposal (kill / keep / restrict) | what breaks if killed. Then stop and wait for Tobias.

## Known tradeoffs to put in front of him (don't decide them yourself)

| Item | If killed | Notes |
|---|---|---|
| App store | No installing or updating apps from the UI; installs go through occ/tarball | Collabora (`richdocuments`) still needs installing. Do that first, or allow the store temporarily |
| Update checks | No "update available" banner | Add a Checkmk check or a calendar reminder instead |
| Push proxy | iOS/Android apps lose instant notifications and fall back to polling | Matters only if the family relies on share notifications |
| Debian security updates | The VM stops patching | Probably keep. Restrict at Sentry to Debian mirrors only? |
| Webmin / Web Shell | Nothing he uses | A root-capable web UI on the LAN is pure attack surface. Strong kill candidate |

## Phase 2: apply (only after approval)

1. Snapshot `pre-localonly`.
2. Apply the approved items one group at a time: config, then apps, then services. After each group, run `occ status` and confirm the web UI still loads.
3. Disable TurnKey services with `systemctl disable --now`, so they can come back. Don't remove packages.
4. **Optional defense in depth:** propose a Sentry Gate firewall rule that blocks 192.168.10.152 from reaching WAN except for whatever was approved (for example the Debian mirrors). Write it up; Tobias applies it on OPNsense.

## Branding

Use the lab site's palette (`site/src/styles/global.css`):

| Token | Value |
|---|---|
| Burnt orange (fill) | `#cc5500` |
| Burnt orange (dark-mode accent) | `#f2853a` |
| Spartan red | `#9b1c1c` |
| Dark iron surface | `#23272c` |
| Ink (on dark) | `#ece7dd` |

```sh
occ theming:config name "<ask Tobias>"
occ theming:config color "#cc5500"
occ theming:config url "https://nextcloud.home.arpa"
occ theming:config slogan ""
# logo/background: ask Tobias for the Spartan/Lambda asset, then
# occ theming:config logo /path/to/logo.svg
```
Also strip the clutter if it hasn't been done already:
- `occ config:system:set skeletondirectory --value=''` and `occ config:system:set templatedirectory --value=''`, so new users start empty.
- Disable `dashboard`, `photos` (Immich handles photos) and `user_status`, and make Files the start page.

Check every `theming:config` key against `occ theming:config --help` on the box first.

## Definition of done

- [ ] The Phase 1 report is delivered and Tobias has approved specific items.
- [ ] Approved changes are applied, with a snapshot taken before each group.
- [ ] **Evidence:** 24 hours of Sentry DNS logs show 192.168.10.152 querying only approved domains (or none). Paste the summary into the writeup.
- [ ] `ss -tlnp` shows only 22, 80 and 443 (plus the Checkmk agent if enrolled).
- [ ] Admin → Overview has no warnings, or each remaining one is explained (some appear precisely *because* internet checks are off).
- [ ] The branding is applied and a new test user sees no pop-ups and an empty Files view on login. Delete the test user afterwards.
- [ ] This repo is updated: `hosts/vm/vm105-nextcloud/README.md` (ports, follow-ups, `open:` count), `hosts/inventory.yml` (ports, `verified`), and a `docs/writeups/changes/<date>-nextcloud-local-only.md` change writeup from `docs/templates/change.md`.

## Out of scope for this handoff

Moving the data directory onto the `archive` mirror, the Caddy route, Collabora, and monitoring enrollment are tracked as separate follow-ups in the [host README](README.md). Don't bundle them in. Flag it if one of them blocks this work.

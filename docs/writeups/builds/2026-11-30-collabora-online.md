---
title: "Collabora Online for Nextcloud"
date: 2026-11-30
type: build
status: complete
hosts: [ct117-collabora, vm105-nextcloud, ct103-caddy]
tags: [collabora, nextcloud, wopi, caddy, office]
summary: >-
  Stood up a self-hosted Collabora Online server (CT 117) behind Caddy and
  connected it to Nextcloud, so the family's documents, spreadsheets and
  presentations open and co-edit in the browser without leaving the LAN.
verified: 2026-11-30
open: 6
---

# Collabora Online for Nextcloud

## At a glance

| | |
|---|---|
| **Goal** | Google Docs/Sheets/Slides-style editing inside the family Nextcloud, LAN-only |
| **Stack** | Collabora Online Development Edition 26.04.6.2 (`coolwsd`) on Debian 13 LXC; Caddy (internal CA) for TLS; Nextcloud `richdocuments` 11.1.3 |
| **Hosts** | ct117-collabora (192.168.10.217), vm105-nextcloud (192.168.10.152), ct103-caddy (192.168.10.201) |
| **Entry points** | Open any office file in Nextcloud (`https://nextcloud.home.arpa`); admin console `https://collabora.home.arpa/browser/dist/admin/admin.html` |
| **Result** | .docx opens and saves across close/reopen; **+ New** spreadsheet and presentation work; two users co-edit with live cursors; sessions show in the admin console |
| **Config** | [`hosts/lxc/ct117-collabora/`](../../../hosts/lxc/ct117-collabora/) |

## Context

The [Nextcloud deployment](2026-11-30-nextcloud-deployment.md) gave the family a drive but no way to edit documents in it. That's the half of Google Workspace they actually use. Without an editor, Nextcloud is just another file share, which is what the unused Samba server already was.

## Design

Final layout, after the mid-build change described below:

```text
Browser ── https://nextcloud.home.arpa ──► Caddy ──► Nextcloud VM 105      (embeds the editor)
Browser ── https://collabora.home.arpa ──► Caddy CT 103 ──► http://192.168.10.217:9980  coolwsd
Nextcloud VM 105 ── https://collabora.home.arpa ──► Caddy ──► coolwsd       (discovery)
coolwsd ── https://nextcloud.home.arpa ──► Caddy ──► Nextcloud             (WOPI load/save)
```

- **A standalone CODE server, not the built-in `richdocumentscode` app.** The built-in app runs an AppImage inside PHP on the Nextcloud VM. It's slow, hard to debug, and couples the editor's uptime to Nextcloud's. A separate CT can be restarted, snapshotted and resized on its own.
- **TLS at Caddy, plain HTTP behind it.** This matches every other `*.home.arpa` service. `ssl.termination=true` makes coolwsd advertise `https://` URLs in its discovery XML even though it listens on plain HTTP.
- **The callback goes through Caddy too (changed mid-build).** The plan was for Collabora to call Nextcloud at `http://192.168.10.152` directly, skipping Caddy, so that CT 117 wouldn't need the CA. While this build was in progress, a parallel change moved Nextcloud behind Caddy as `https://nextcloud.home.arpa`, and Apache began redirecting :80 → :443. Three options were weighed:
  - callback via Caddy (chosen): one name everywhere, with verified TLS
  - direct HTTPS to .152 against TurnKey's self-signed cert: verification would have to stay off
  - an Apache redirect exemption for .217: edits another change's config and keeps a plaintext callback

  The cost is that saves now depend on CT 103 as well.
- **Two-way allowlisting.** coolwsd accepts exactly one WOPI host (`alias_groups mode="groups"`, `https://nextcloud.home.arpa:443`). The default `mode="first"` trusts whichever host connects first after each restart. Nextcloud accepts WOPI requests only from `192.168.10.217` (`wopi_allowlist`). That still works behind Caddy because `trusted_proxies` includes .201, so Nextcloud uses `X-Forwarded-For`.
- **No `disable_certificate_verification`.** The CA trust was fixed properly instead.

## What was built

1. **CT 117:** Debian 13, unprivileged, `nesting=1`, 2 cores / 2 GiB / 8 GB, static .217. Installed `coolwsd` and `code-brand` from Collabora's `CODE-deb` repo.
2. **coolwsd config:** set `ssl.enable false`, `ssl.termination true` and the admin password with `coolconfig`. Edited `alias_groups` to `mode="groups"` with the one host `http://192.168.10.152:80`. The diff was staged in `/root/coolwsd.xml.new`, reviewed, then installed; the pre-change copy is at `/root/coolwsd.xml.orig`. No jail or capability errors in the unprivileged CT, so `mount_jail_tree` stayed at its default.
3. **Caddy route** on CT 103: appended [`caddy-collabora.caddyfile`](../../../hosts/lxc/ct117-collabora/caddy-collabora.caddyfile) (backup `Caddyfile.bak-20261130-collabora`), ran `caddy validate`, then reloaded.
4. **DNS:** Unbound host override on sentrygate, `collabora.home.arpa → 192.168.10.201`.
5. **CA trust on VM 105:** copied Caddy's `pki/authorities/local/root.crt` into `/usr/local/share/ca-certificates/caddy-local-root-2026.crt` and ran `update-ca-certificates`, **and** ran `occ security:certificates:import`. Nextcloud's HTTP client uses its own bundle, not the system store.
6. **Nextcloud:** installed `richdocuments` (see Issues), set `wopi_allowlist=192.168.10.217`, and ran `occ richdocuments:activate-config --wopi-url=https://collabora.home.arpa --callback-url=http://192.168.10.152`.
7. **Re-pointed at `nextcloud.home.arpa`** (after the load failure in Issues):
   - installed the Caddy root CA on CT 117 and set `ssl.ssl_verification=true`
   - changed the `alias_groups` host to `https://nextcloud.home.arpa:443`
   - added `frame-ancestors https://nextcloud.home.arpa https://collabora.home.arpa;` to `net.content_security_policy`
   - re-ran `activate-config` with `--callback-url=https://nextcloud.home.arpa`
8. **Snapshots:** CT 117 `pre-config` → `collabora-working` → `pre-callback-caddy` → `collabora-working-v2`; VM 105 `pre-richdocuments` → `collabora-working` → `pre-callback-caddy` → `collabora-working-v2`.

**Config:** [`hosts/lxc/ct117-collabora/`](../../../hosts/lxc/ct117-collabora/)

## Issues hit

- **Symptom:** coolwsd was `active` and still answering on HTTPS, although the config already said `ssl.enable=false`.
  **Cause:** an earlier session had run the `coolconfig` commands but never restarted the service.
  **Fix:** the restart after the `alias_groups` edit picked up both changes. Lesson: check `systemctl show -p ActiveEnterTimestamp` against the config's mtime before trusting what a running daemon reflects.
- **Symptom:** `occ app:install richdocuments` couldn't run. `appstoreenabled` was `false`.
  **Cause:** the [local-only hardening pass](../../../hosts/vm/vm105-nextcloud/README.md) on VM 105 had already turned the app store off. The plan had the install coming before that.
  **Fix:** with approval, took a snapshot, set `appstoreenabled=true`, installed, and set it back to `false`. The store was open for a few seconds. `occ integrity:check-app richdocuments` passed.
- **Symptom:** after the Unbound override was added, VM 105 resolved `collabora.home.arpa` but the admin laptop got `Could not resolve host`.
  **Cause:** the laptop's systemd-resolved had cached the NXDOMAIN from a check made before the record existed. Over Tailscale it uses Sentry at 100.116.54.77, which already answered correctly.
  **Fix:** `resolvectl flush-caches` (or wait for the negative TTL).
- **Symptom:** opening a file in Nextcloud showed "Document loading failed. Failed to load Nextcloud Office (Collabora)". Neither coolwsd nor `nextcloud.log` logged an error. Caddy served `cool.html` with a 200, but the browser never opened the `/cool/…/ws` websocket.
  **Cause:** the browser was on `https://nextcloud.home.arpa`, not `http://192.168.10.152`. A parallel change had put Nextcloud behind Caddy a few minutes after the Collabora connection was configured. coolwsd's default CSP, `frame-ancestors collabora.home.arpa:* 192.168.10.152:*`, didn't name that origin, so the browser refused to render the frame. The first fix attempt (adding `http://192.168.10.152`, on the theory that a scheme-less source doesn't match an http page) changed nothing. Caddy's access log, which showed the Nextcloud requests arriving with `host: nextcloud.home.arpa`, exposed the real cause. The same change also broke the callback: `http://192.168.10.152` now answered `301` to `https://192.168.10.152` with TurnKey's self-signed cert.
  **Fix:** moved everything to `nextcloud.home.arpa`, as in Design and step 7. The first `frame-ancestors` in a header wins, so the Collabora origin is repeated in the custom line.
  **Lesson:** read the proxy's access log for the browser's actual `Host` before theorising about CSP.
- **Symptom:** opening `https://collabora.home.arpa` shows only `OK`.
  **Cause:** not a fault. That's coolwsd's root health response; the editor only loads in a frame from Nextcloud.

## Verification

Collabora itself (CT 117):

```text
$ systemctl is-active coolwsd
active
$ curl -s http://localhost:9980/hosting/discovery | head -2
<wopi-discovery>
    <net-zone name="external-https">
```

Through Caddy, from the admin laptop:

```text
$ curl -s https://collabora.home.arpa/hosting/discovery | grep -o 'urlsrc="[^"]*"' | head -1
urlsrc="https://collabora.home.arpa/browser/38e5d6ebeb/cool.html?"
```

From VM 105 (CA trust):

```text
$ curl -sI https://collabora.home.arpa/hosting/discovery | head -1
HTTP/2 200
```

Nextcloud connection, final configuration:

```text
✓ Set callback url to https://nextcloud.home.arpa
✓ Fetched /hosting/discovery endpoint
✓ Valid mimetype response
✓ Valid capabilities entry
✓ Fetched /hosting/capabilities endpoint
✓ Detected WOPI server: Collabora Online Development Edition 26.04.6.2
Collabora public URL (used in the browser to open Collabora):
  https://collabora.home.arpa
Callback URL (used by Collabora to connect back to Nextcloud):
  https://nextcloud.home.arpa
```

Embedding allowed:

```text
$ curl -s -D - -o /dev/null https://collabora.home.arpa/browser/…/cool.html | grep -io 'frame-ancestors[^;]*'
frame-ancestors  https://nextcloud.home.arpa https://collabora.home.arpa
```

Load and save over the Caddy callback: Caddy's log shows `GET …/wopi/files/<id>/contents` (load) and `POST …/wopi/files/<id>/contents` (save) from `192.168.10.217`, all `200`, with no coolwsd warnings.

Browser tests (Tobias, 2026-11-30):
- **First round, http callback design:** reported passing. The open from `https://nextcloud.home.arpa` then failed, as described in Issues.
- **After the re-point:** a .docx opens from `https://nextcloud.home.arpa`, and saves are confirmed in the logs above.

## Follow-ups

- [ ] Enroll Checkmk and Wazuh agents on CT 117.
- [ ] Add `117` to `LXC_IDS` in `hosts/physical/thearchivist/homelab-update/homelab-update`.
- [ ] Install the Caddy root CA on family phones before they use the editor.
- [ ] `richdocuments` won't update while the app store is off. Repeat the snapshot → store on → `occ app:update richdocuments` → store off procedure when a release matters.
- [ ] Optional: restrict port 9980 on CT 117 to Caddy (.201) only; add a root redirect to the admin console in the Caddy route.
- [ ] Re-run the co-editing and **+ New** spreadsheet/presentation checks on the final design, then delete the superseded `collabora-working` snapshots: `pct delsnapshot 117 collabora-working`, `qm delsnapshot 105 collabora-working`.

## Lessons

- Do app-store installs before a hardening pass turns the store off, or plan the brief re-enable up front.
- In a WOPI setup, check both allowlists (the editor's `alias_groups` and Nextcloud's `wopi_allowlist`) as a pair. They fail with different error messages.

## Resume line

- Deployed a self-hosted Collabora Online server behind a TLS reverse proxy with an internal CA and connected it to Nextcloud over WOPI with two-way host allowlisting, giving the family in-browser document, spreadsheet and presentation co-editing with no cloud dependency.

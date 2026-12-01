---
title: "To-do: Add family users to Vaultwarden"
date: 2026-11-30
type: reference
status: planned
hosts: [ct200-vaultwarden, ct103-caddy]
tags: [todo, vaultwarden, family]
summary: "Give each family member their own Vaultwarden account, plus a shared family organization, without a way to lose their vault."
verified: 2026-12-01
open: 6
---

# To-do: Add family users to Vaultwarden

> "Adding users to vaultwarden."

## At a glance

| | |
|---|---|
| **Wanted** | Each family member has their own vault on the lab's Vaultwarden, plus a shared "Family" organization for common logins |
| **Why** | Passwords live in one place the family controls, instead of in browsers or notes |
| **Recommendation** | Invite from the admin panel (`https://vaultwarden.home.arpa/admin`); each person registers with the invited email. Keep `SIGNUPS_ALLOWED=false` |
| **Depends on** | Nothing since 2026-12-01: the phone apps use Tailscale HTTPS (`*.ts.net`) instead of waiting for [Trusted certificates](2026-11-30-trusted-certs-family-devices.md) |
| **Blockers** | 0 hardware · 3 software · 3 safety |
| **Who** | _Not given yet. Tell Claude the names and email addresses when you pick this up; they stay out of this repo._ |

## Current state

Read live on 2026-11-30 from `/opt/vaultwarden/.env` on CT 200: `DOMAIN=https://vaultwarden.home.arpa`, `SIGNUPS_ALLOWED=false`, no `SMTP_*` lines, no `SSO_*` lines. The admin token is an argon2 hash. The version is 1.37.2. CT 200 is in the nightly vzdump → PBS job.

## Blockers

### Safety

- [ ] **A forgotten master password means the vault is gone.** Neither the admin nor the server can recover it. Before anyone stores anything important, each person writes their master password down and keeps it somewhere physical, and sets up **Emergency Access** to a trusted family member. Check that Emergency Access works without SMTP on 1.37.2 before relying on it.
- [ ] **2FA on every account**, with the recovery code printed and stored. Prefer TOTP over WebAuthn until the URL question in the certificates to-do is settled, because WebAuthn keys break if `DOMAIN` changes.
- [ ] **Restore has never been tested.** Restore CT 200's latest PBS backup to a scratch CT (no network), and confirm a known item decrypts, before the family depends on it.

### Hardware

_None._ CT 200 is idle at 1 core / 512 MiB, and a handful of users adds almost nothing.

### Software

- [ ] **No SMTP.** Invites, new-device notices and Emergency Access emails aren't sent. Either accept that (invites still work through the admin panel; tell people in person) or configure an SMTP relay (`<SET-ON-HOST>` app password). Decide before the invites go out.
- [ ] **Phone apps need a trusted certificate.** The Bitwarden app also needs its server URL set to the self-hosted address, and the phone needs Tailscale to sync away from home. (The vault stays readable offline from the cache.)
  - _2026-12-01, bare IP rejected:_ the app worked pointed at the bare IP. Checked over the tailnet: `http://192.168.10.205:8000/alive` → 200, `https://192.168.10.205` refuses. That is plain HTTP straight to Vaultwarden, bypassing Caddy. Tobias is **not willing to accept the unencrypted risk**, so this path is not used. (Tokens and the login hash are cleartext on the Sentry → CT 200 leg, and with Tailscale off, the app would send them to whatever holds `192.168.10.205` on the local Wi-Fi.)
  - _2026-12-01, fix chosen (Tobias: "I think that is good"):_ **Tailscale HTTPS inside CT 200**, so no longer blocked by the certificates to-do. The tailnet already has HTTPS certificates enabled (`tailscale dns status --all` lists `Certificate Domains`). Tailscale gets a Let's Encrypt cert for `vaultwarden.<tailnet>.ts.net` and renews it, phones trust it with nothing installed, and traffic is encrypted all the way to CT 200. Steps are in the plan sketch. Trade-offs: the name appears in public CT logs (still reachable only from the tailnet), and phones need Tailscale DNS on to resolve it, so the DNS blocker below goes first.
- [ ] **The always-on VPN is not reliable on phones, and the cause is DNS.** Tobias, 2026-12-01: sometimes his phone loses all internet, Duo pushes and Instagram messages stop, and only turning the VPN off fixes it (Tailscale still shows "Connected"; no exit node in use). Read the same day: the tailnet sends **all** DNS to `sentrygate` (`Resolvers: 100.116.54.77`, no fallback), not just `home.arpa`. From the admin laptop's network that path is relayed (`via DERP(dfw)`; `netcheck`: `MappingVariesByDestIP: true`). When the path or Unbound stalls, every lookup fails. Tobias confirms DNS is the issue, partly caused by the Sentry DNSBL filtering. Fix the DNS setup before family phones keep Tailscale on all the time.

## Decisions to make

- Who gets an account, and who belongs in the shared "Family" organization (and which collections).
- SMTP or no SMTP.
- Whether to wait for SSO. **Recommended: don't.** Vaultwarden's SSO only replaces the login step, and the master password is still needed to decrypt.

## Plan sketch

1. `pct snapshot 200 pre-users-$(date +%F)`.
2. Admin panel → **Users → Invite** for each person.
3. In person: each one registers with that exact email, sets their master password, enables 2FA, and records the recovery code.
4. Create the "Family" org, invite members, and confirm them by hand (no email).
5. Install the browser extension and phone app with the self-hosted URL, and test sync on and off the LAN.

**HTTPS via Tailscale (chosen 2026-12-01; do before step 2, since it changes `DOMAIN`):**

1. `pct snapshot 200 pre-tailscale-$(date +%F)`.
2. Give CT 200 `/dev/net/tun` and restart it.
3. Install Tailscale in CT 200 with hostname `vaultwarden` and `tag:vaultwarden`, then `tailscale serve --bg 8000`.
4. Set `DOMAIN=https://vaultwarden.<tailnet>.ts.net` and restart Vaultwarden.
5. Close the plain-HTTP port: bind Vaultwarden to `127.0.0.1` and remove the `vaultwarden.home.arpa` route from Caddy (CT 103). Check that `http://192.168.10.205:8000` no longer answers.
6. Tailnet ACL: family devices reach only `tag:vaultwarden:443`.
7. Set the server URL in the phone app and browser extension to the `https://…ts.net` address.

## Done when

- Each family member can log in from their own phone and browser, sees the shared Family collection, and has 2FA and Emergency Access set up. A restore test from PBS has passed.

---
title: "To-do: Add family users to Vaultwarden"
date: 2026-11-30
type: reference
status: planned
hosts: [ct200-vaultwarden, ct103-caddy]
tags: [todo, vaultwarden, family]
summary: "Give each family member their own Vaultwarden account, plus a shared family organization, without a way to lose their vault."
verified: 2026-11-30
open: 5
---

# To-do: Add family users to Vaultwarden

> "Adding users to vaultwarden."

## At a glance

| | |
|---|---|
| **Wanted** | Each family member has their own vault on the lab's Vaultwarden, plus a shared "Family" organization for common logins |
| **Why** | Passwords live in one place the family controls, instead of in browsers or notes |
| **Recommendation** | Invite from the admin panel (`https://vaultwarden.home.arpa/admin`); each person registers with the invited email. Keep `SIGNUPS_ALLOWED=false` |
| **Depends on** | [Trusted certificates](2026-11-30-trusted-certs-family-devices.md) for the Bitwarden **phone apps**. The web vault and browser extension work once the root is trusted in the browser |
| **Blockers** | 0 hardware · 2 software · 3 safety |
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
- [ ] **Phone apps need a trusted certificate**, so this is blocked by the certificates to-do. The Bitwarden app also needs its server URL set to the self-hosted address, and the phone needs Tailscale to sync away from home. (The vault stays readable offline from the cache.)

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

## Done when

- Each family member can log in from their own phone and browser, sees the shared Family collection, and has 2FA and Emergency Access set up. A restore test from PBS has passed.

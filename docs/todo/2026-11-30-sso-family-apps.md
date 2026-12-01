---
title: "To-do: Single sign-on for the family apps"
date: 2026-11-30
type: reference
status: planned
hosts: [thearchivist, ct103-caddy, vm105-nextcloud, ct108-immich, ct100-jellyfin, vm106-budget, ct200-vaultwarden, sentrygate]
tags: [todo, sso, oidc, identity, family]
summary: "One family login, with 2FA, for Nextcloud, Immich, the budget app and (where supported) Jellyfin and Vaultwarden, run by an identity provider on the Archivist."
verified: 2026-11-30
open: 8
---

# To-do: Single sign-on for the family apps

> "An SSO for family apps on the archivist."

## At a glance

| | |
|---|---|
| **Wanted** | Each family member has one account with 2FA that logs them into every family app |
| **Why** | Today every app has its own users and passwords. Adding a person, or removing one, means N places |
| **Recommendation** | **Authelia** in a new small LXC: OpenID Connect provider plus Caddy `forward_auth`, with users in its file backend (no LDAP for ~5 people). Alternative: **Pocket ID** (passkey-only), if everyone is happy with passkeys |
| **Depends on** | [Trusted certificates](2026-11-30-trusted-certs-family-devices.md): OIDC needs every app, server-side, and every phone to trust the IdP's HTTPS. Do the [Vaultwarden users](2026-11-30-vaultwarden-family-users.md) first, without SSO |
| **Blockers** | 0 hardware · 4 software · 4 safety |

## Which apps can use it

| App | SSO support | Notes |
|---|---|---|
| Nextcloud (VM 105) | `user_oidc` app | App store is off; toggle it for the install. Collabora rides the Nextcloud session |
| Immich (CT 108) | Built-in OAuth | Mobile app supports it |
| Budget / Sure (VM 106) | Check | Confirm OIDC support in the installed version before planning on it |
| Jellyfin (CT 100) | Third-party SSO plugin only | TV and casting clients can't do SSO. They keep passwords or Quick Connect |
| Vaultwarden (CT 200) | Native OIDC in recent releases (check against 1.37.2's docs) | Replaces only the login step. The master password still decrypts. Optional |
| Heimdall (`apps.home.arpa`) | None | Can sit behind Caddy `forward_auth` |
| Checkmk, Wazuh, Proxmox, PBS | — | **Admin tools stay off the family IdP** |

## Blockers

### Safety

- [ ] **One login becomes the key to everything.** Require 2FA (TOTP or WebAuthn) for every IdP account from day one. Brute-force regulation on, and the IdP reachable only from the LAN and tailnet: no port forward, no Funnel.
- [ ] **Break-glass accounts.** Each app keeps one local admin that doesn't depend on the IdP, with its password in Vaultwarden. Test logging in with the IdP container stopped before moving anyone over.
- [ ] **The IdP is now a dependency of every family app.** Put it in Checkmk as a parent of those services, in the nightly PBS job, and in `homelab-update` with a hold gate. Its secrets (JWT, session, storage-encryption keys, OIDC client secrets) are `<SET-ON-HOST>` and are never in the repo.
- [ ] **Account linking can merge or hijack users.** When an app matches OIDC users to existing accounts by email or username, an IdP account with the same email can take over an existing account. Turn off auto-linking, or link each existing account by hand.

### Hardware

_None._ The host had 69 GiB of RAM available on 2026-11-30, and Authelia needs about 100 MiB. Note that the Archivist powers off overnight, so the family can't log into anything then. That's already true for the apps themselves.

### Software

- [ ] **Trusted HTTPS first** (the certificates to-do). Each app's server-side HTTP client must trust the IdP's certificate. Nextcloud needed `occ security:certificates:import` for Caddy's root; expect the same per app.
- [ ] **A notifier for password resets and 2FA enrollment.** Authelia needs SMTP or its filesystem notifier (the admin reads the file and passes the link on). Pick one.
- [ ] **New CT + DNS + route.** A new VMID, an Unbound override and a Caddy route for `auth.<domain>`, plus inventory and host docs.
- [ ] **Per-app migration plan.** For each app: register the OIDC client, link existing users, test on a phone, then (optionally) turn off password login. One app at a time, Nextcloud or Immich first.

## Decisions to make

- Authelia vs Pocket ID vs Authentik. (Authentik is the most capable, but runs Python + PostgreSQL + Redis, which is heavier to patch and back up than this family needs.)
- Whether apps keep password login as a fallback for family members (recommended at first).
- Whether Jellyfin is in scope, given TV clients can't use it.

## Plan sketch

1. Certificates to-do done.
2. Create the CT, install Authelia, file users with 2FA, Caddy route, Checkmk/Wazuh/PBS.
3. Immich via OIDC, then test with one family member.
4. Nextcloud `user_oidc`, linking existing accounts by hand.
5. Budget app, Heimdall `forward_auth`, then Jellyfin if wanted.
6. Writeup, and move this to-do to done.

## Done when

- A family member logs into Nextcloud, Immich and the budget app with one account and a 2FA prompt. Removing that account from the IdP locks them out of all three. Each app's break-glass admin still works with the IdP stopped.

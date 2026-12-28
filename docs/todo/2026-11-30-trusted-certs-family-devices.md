---
title: "To-do: Trusted certificates on every family device"
date: 2026-11-30
type: reference
status: paused
hosts: [ct103-caddy, sentrygate, ct200-vaultwarden, vm105-nextcloud, ct117-collabora, ct102-ntfy, ct115-checkmk]
tags: [todo, tls, caddy, pki, desec, family]
summary: "Make every family phone and computer trust the lab's HTTPS with no per-device setup: a free deSEC subdomain plus a Let's Encrypt wildcard via DNS-01."
verified: 2026-11-30
open: 7
---

# To-do: Trusted certificates on every family device

> "A way to get trusted certificates on all their devices effectively." Then: "What if I don't want to pay for a domain?", which led to "yeah lets do deSEC".

## At a glance

| | |
|---|---|
| **Wanted** | Family devices open the lab's apps (and their phone apps connect) with no certificate warnings |
| **Why** | Today only devices that have imported Caddy's root CA trust the lab. The Bitwarden, Nextcloud and Immich phone apps are the ones that fail hardest |
| **Decided (2026-11-30)** | **deSEC for DNS** and a Let's Encrypt wildcard issued by Caddy over DNS-01. Nothing is opened to the internet and nothing is installed on any device |
| **Paused (2026-11-30)** | Tobias: "For now we will plan on just continuing to use home.arpa, and taking the certificate warnings." Family devices keep `*.home.arpa` with warnings. The admin laptop already trusts the Caddy root (checked the same day: SKI `0E:85:57:99…`, curl verifies). When this is picked up again, start with the name question below |
| **Status of the name** | **Blocked.** Free `dedyn.io` registration is **suspended**: the deSEC FAQ, read 2026-11-30, says "registration under dedyn.io is suspended". Tobias saw it greyed out. deSEC still hosts domains you bring ("Configure your own domain"), so a name has to come from elsewhere. See "Where the name comes from" |
| **Depends on** | — (this is the foundation for the Vaultwarden and SSO to-dos) |
| **Blockers** | 0 hardware · 4 software · 3 safety |

## Current state

Read live on 2026-11-30 from CT 103:

```text
subject=CN=Caddy Local Authority - 2026 ECC Root
notAfter=Jun 12 17:27:52 2036 GMT
No extensions in certificate        # no nameConstraints
v2.11.9                             # caddy version
tls.ech.publishers.dns              # the only "dns" module: no DNS-provider plugin is built in
```

- Every route uses `tls internal`. Leaf certs last about 12 h and the intermediate 7 days. Only the root is long-lived (to 2036).
- The root has already been installed by hand on VM 105, CT 117 and the admin laptop.
- Family devices reach the lab over Tailscale. Sentry advertises 192.168.10.0/24, and split DNS sends `home.arpa` to .1.

## Why deSEC (options considered)

| Option | Cost | Device setup | Why not / why |
|---|---|---|---|
| **deSEC `dedyn.io` subdomain + LE wildcard** | $0 | None | **Chosen.** A nonprofit DNS host with an API. Tokens can be scoped by domain, subname and type (default-deny policies, [docs](https://desec.readthedocs.io/en/latest/auth/tokens.html)). [`caddy-dns/desec`](https://github.com/caddy-dns/desec) is a listed Caddy module (`dns.providers.desec`) |
| Bought domain + Cloudflare | ~$10–12/yr | None | Same result, and you own the name. Fallback if deSEC ever goes away |
| DuckDNS | $0 | None | Small operation with outages; a single all-powerful token; no CAA |
| Tailscale `*.ts.net` certs | $0 | Tailscale DNS on | One name per tailnet node, no wildcard. Ports or one Tailscale node per service |
| Own root constrained to `home.arpa` | $0 | Every device, by hand | Android apps mostly ignore user CAs; iOS needs a manual trust toggle |

### Where the name comes from (open, 2026-11-30)

| Source | Cost | Catch |
|---|---|---|
| **eu.org** free domain (`<name>.eu.org`), DNS hosted on deSEC | $0 | Volunteer-run. Approval has taken anywhere from a day to more than a year. Free and never expires once granted |
| **DuckDNS** (`<name>.duckdns.org`) | $0 | Works today (`caddy-dns/duckdns`). But one token controls the whole name, there are no CAA records, and it's a small operation |
| Buy a domain, DNS on deSEC or Cloudflare | ~$10–12/yr | You own it outright |
| ~~deSEC `dedyn.io`~~ | — | Suspended. Even before that, deSEC deleted `dedyn.io` names that weren't IP-updated for six months, which would have bitten a cert-only setup |

The rest of this file says `<name>.dedyn.io`. Read it as whatever domain is chosen; the plan is otherwise the same.

## Blockers

### Safety

- [ ] **The deSEC token is a key to the name.** Turn on 2FA for the deSEC account. Create a token whose policies are default-deny plus **write only `_acme-challenge` / TXT on `<name>.dedyn.io`**. Store it in `/etc/caddy/desec.env` (root:caddy 0640) on CT 103 only, read through `{env.DESEC_TOKEN}`, never in the repo or chat. Add a **CAA** record that allows only `letsencrypt.org`, bound to Caddy's ACME account (`accounturi`).
- [ ] **Changing the Vaultwarden URL breaks WebAuthn/passkey 2FA.** Security keys are bound to the domain. Before changing `DOMAIN`, every user needs TOTP or a recovery code enrolled. Vaultwarden moves last.
- [ ] **Stop spreading Caddy's unconstrained root.** It can vouch for any site, not just the lab's. Install it on no more devices. Once nothing uses `home.arpa`, remove it from the laptop, VM 105 and CT 117, and switch those to the public chain.
  - **Risk accepted 2026-12-19 (Tobias):** four more `home.arpa` sites were added on Caddy for one media container while this to-do is paused. Caddy's root was not installed on any new device for them. Browsers that don't trust it yet see a warning.

### Hardware

_None._

### Software

- [ ] **Caddy needs the `dns.providers.desec` module.** Snapshot CT 103, `caddy add-package github.com/caddy-dns/desec`, check `caddy list-modules | grep desec`. Then `apt-mark hold caddy`, so `homelab-update` doesn't install a stock binary without it. Plugin upgrades become a manual step, so record them in the host README.
- [ ] **Sentry DNS for the new names.**
  - Unbound host overrides: `*.<name>.dedyn.io → 192.168.10.201`.
  - A Tailscale split-DNS entry for `<name>.dedyn.io → 192.168.10.1`.
  - Confirm OPNsense's DNS-rebind check doesn't strip private answers for a public name; add it as a private-domain if it does.
  - Public deSEC DNS gets **no** A records; only the CAA record and the transient challenge TXT.
- [ ] **Every service that knows its own URL:**
  - Nextcloud `trusted_domains` / `overwrite.cli.url`.
  - Collabora `alias_groups` + the `richdocuments` URLs.
  - Vaultwarden `DOMAIN`.
  - Immich's external URL.
  - The Checkmk HTTPS checks.
  - The Heimdall tiles.
  - ntfy `base-url`. Its relay topic hash changes, so iOS phones must resubscribe.

  Keep the `home.arpa` names as redirects for a transition period.
- [ ] **Alert before a renewal failure turns into an outage.** With a free provider in the chain, add a Checkmk check on the wildcard's expiry (warn below 21 days left). Caddy renews at about 30 days, so a warning means renewal has been failing for over a week.

## Decisions to make

- **The name.** Short enough to type into a phone app once, with no personal name, surname or town (it shows up in public certificate logs and in this public repo). Example pattern: `archivist-<4 random chars>`. There's one wildcard level, so services become `immich.<name>.dedyn.io`.
- How long the `home.arpa` redirects stay (suggest 4 weeks).

## Plan

1. **Tobias:** create a deSEC account with 2FA, register `<name>.dedyn.io`, create the scoped token, and put it in `/etc/caddy/desec.env` on CT 103 (Claude can create the empty file with the right permissions first).
2. `pct snapshot 103 pre-desec-$(date +%F)`. Add the module, hold the package, add `EnvironmentFile=/etc/caddy/desec.env` in a systemd drop-in.
3. Add the CAA record. Add one wildcard site next to the existing `home.arpa` blocks:
   ```
   *.<name>.dedyn.io {
     tls { dns desec { token {env.DESEC_TOKEN} } }
     @immich host immich.<name>.dedyn.io
     handle @immich { reverse_proxy 192.168.10.208:2283 }
   }
   ```
   Confirm the issued cert is a wildcard from Let's Encrypt.
4. Add the Unbound overrides, the tailnet split DNS and the rebind check. Test Immich from a family phone on and off home Wi-Fi.
5. Migrate one service at a time: Immich, Jellyfin, Heimdall, Nextcloud + Collabora, ntfy, Checkmk checks, and **Vaultwarden last** (after the 2FA check). `home.arpa` names redirect.
6. Add the expiry check, write the writeup, remove the old root from the machines that have it, and move this to Done.

## Done when

- A family phone that has never had a CA installed opens the Nextcloud, Immich and Bitwarden apps against the lab with no warnings, on and off the home Wi-Fi.

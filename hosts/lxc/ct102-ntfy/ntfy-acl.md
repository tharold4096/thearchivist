# ntfy users/ACL relevant to CheckMK (CT 102)

> Replaced 2026-12-28 by the ntfy on [Vigil](../../physical/vigil/README.md), which has a new topic and new
> tokens for `checkmk`, `homelab`, `responder`, `watchdog` and `gatus` (all write-only). The reasons below still apply.

Topic names are **unguessable and kept off git** (`<SET-ON-HOST>`). ntfy's iOS
relay wakes phones on `sha256(base-url/topic)` at ntfy.sh. With a common pair
like `http://ntfy.home.arpa` + `homelab-alerts`, strangers' servers wake our
phone (phantom empty "New message" pushes; confirmed 2026-10-12 18:06:12),
and anyone who knows the name can do the same on purpose.

| User | Access | Credential / topic lives at |
|---|---|---|
| `checkmk` | write-only `homelab-alerts-<SET-ON-HOST>` | token -> CT 115 `~monitoring/etc/ntfy-token` (600); URL -> `~monitoring/etc/ntfy-url` (600) |
| `homelab` | write-only `homelab-alerts-<SET-ON-HOST>` (since 2026-10-13; updates-topic access revoked) | `/usr/local/sbin/homelab-update` and `/etc/thinpool-alert.conf` on thearchivist |
| `tobias` | admin | phone app (subscription on `http://ntfy.home.arpa`) |

Since 2026-10-13 every publisher posts to the alerts topic. The updates topic has no publishers.
`/var/lib/ntfy/user.db` holds tokens: keep it `ntfy:ntfy 600`.

Recreate:
    NTFY_PASSWORD=<random> ntfy user add checkmk
    ntfy access checkmk homelab-alerts-<suffix> write-only
    ntfy token add --label "checkmk notifications" checkmk
Suffix: `tr -dc 'a-z0-9' < /dev/urandom | head -c 10` (letters/digits only).

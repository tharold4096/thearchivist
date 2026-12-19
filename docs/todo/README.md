# To-dos

Things Tobias wants to build or change but hasn't started. One file per idea, with what's in the way sorted into **hardware**, **software** and **safety** blockers.

## How it works

1. **Adding one.** Tell Claude "add a to-do: …" (or just describe something you want to build). Claude writes `docs/todo/YYYY-MM-DD-short-topic.md` from [`../templates/todo.md`](../templates/todo.md), checks the live system for the facts the blockers depend on, and adds a row to the table below.
2. **Picking one up.** When you start work on anything that matches a to-do here, Claude reads the file first and lists the open blockers before changing anything. Safety blockers are raised first and are not skipped silently. If one is accepted as a risk, the file records who accepted it and when.
3. **Finishing one.** The work gets a normal writeup (`docs/writeups/builds/` or `changes/`), and the to-do gets `status: complete` plus a link to that writeup. It isn't deleted, because the blocker list is part of the record.

Blockers are checkboxes, so they show on the site's follow-ups page, and `open` in the front matter equals the number of unticked boxes. A blocker is ticked only when the thing that clears it has been done and checked, not when it's planned.

## Open to-dos

Suggested order, because the later ones depend on the earlier ones:

| # | To-do | Status | Hardware | Software | Safety | Depends on |
|---|---|---|---|---|---|---|
| 1 | [Trusted certificates on every family device](2026-11-30-trusted-certs-family-devices.md) (decided: deSEC + Let's Encrypt wildcard; paused 2026-11-30, staying on home.arpa with warnings until a free or paid name is chosen) | paused | 0 | 4 | 3 | — |
| 2 | [Add family users to Vaultwarden](2026-11-30-vaultwarden-family-users.md) | planned | 0 | 3 | 3 | — (phone apps use Tailscale HTTPS instead of 1) |
| 3 | [Consider retiring the Samba server](2026-11-30-retire-samba.md) | planned (decision) | 1 | 3 | 3 | Nextcloud monitored and backed up |
| 4 | [Single sign-on for the family apps](2026-11-30-sso-family-apps.md) | planned | 0 | 4 | 4 | 1, and 2 should be finished first |
| 5 | [Fast SSD storage for guest disks (NVMe on a PCIe card)](2026-12-02-nvme-guest-storage.md) | planned | 2 | 2 | 2 | — |
| 6 | [Per-device network traffic history (NetFlow collector)](2026-12-17-network-flow-history.md) (collecting since 2026-12-17, monitored and written up 2026-12-18; watching Sentry load) | in-progress | 1 | 0 | 1 | — |

## Done

_None yet._

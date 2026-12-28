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
| 3 | [Consider retiring the Samba server](2026-11-30-retire-samba.md) (family use ends soon; VM stays with a smaller disk) | planned | 1 | 4 | 3 | Nextcloud monitored and backed up |
| 4 | [Single sign-on for the family apps](2026-11-30-sso-family-apps.md) | planned | 0 | 4 | 4 | 1, and 2 should be finished first |
| 6 | [Per-device network traffic history (NetFlow collector)](2026-12-17-network-flow-history.md) (collecting since 2026-12-17, monitored and written up 2026-12-18; watching Sentry load) | in-progress | 1 | 0 | 1 | — |
| 7 | [Proxmox root on an SSD in the optical bay](2026-12-18-root-ssd-optical-bay.md) (single drive on onboard SATA, off the PERC; **the only SSD from now on**) | planned | 3 | 3 | 2 | 8 |
| 8 | [2 TB HDD in bay 0 as a second guest pool](2026-12-25-hdd-guest-pool.md) (**urgent:** local-lvm hit 80.4% and the 12-24 backup failed for 16 guests; drive fitted as `bulk2t-b`, long test passed) | in-progress | 0 | 4 | 1 | — |
| 9 | [8-port gigabit switch on the lab LAN](2026-12-25-lab-switch.md) (in place since 12-25 ~19:08 at `192.168.10.2`) | in-progress | 0 | 1 | 1 | — |
| 10 | [Always-on monitoring node on the 512 MB laptop](2026-12-25-always-on-monitor-laptop.md) (Vigil: ntfy and Gatus running since 2026-12-28; test with the Archivist off left) | in-progress | 1 | 0 | 1 | — |
| 11 | [Second gaming PC as a transcode and always-on node](2026-12-25-gaming-pc-node.md) (PC pinned; backups went to Ambry instead) | blocked | 2 | 2 | 2 | 7, 9, PC finished |
| 12 | [Four 2 TB drives as one RAID-5 media pool](2026-12-27-storage-layout.md) (1 TB mirror stays for photos and documents; Ambry needs a bigger disk) | planned | 2 | 3 | 3 | 7, 3 |

Hardware deployment order from 2026-12-25: **8 → 7 → 9 → 10 → 11**. The PNY moves from the Archivist to the PC only after 7 is verified. The second 2 TB drive goes in the Archivist with 12, after 7 (changed 2026-12-27).

## Done

| To-do | Outcome |
|---|---|
| [Separate network for the family TV, behind Sentry](2026-12-25-tv-isolated-network.md) | **Complete** 2026-12-25: Sentry `igb2` as FamilyTV (`192.168.30.0/24`), internet only, family DNS blocklist. [Writeup](../writeups/changes/2026-12-25-family-tv-network.md) |
| [Fast SSD storage for guest disks (NVMe on a PCIe card)](2026-12-02-nvme-guest-storage.md) | **Dropped** 2026-12-25: the optical-bay SSD (7) is the only SSD instead, and the PNY goes to the gaming PC |

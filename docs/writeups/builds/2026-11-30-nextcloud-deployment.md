---
title: "Nextcloud VM: deploy and unlock TurnKey config"
date: 2026-11-30
type: build
status: in-progress
hosts: [vm105-nextcloud]
tags: [nextcloud, turnkey, self-hosting]
summary: >-
  Deployed Nextcloud 34 as a TurnKey appliance (VM 105) as a self-hosted Google
  Drive replacement, then traced a hidden read-only config lock to a TurnKey
  drop-in file and unlocked it without loosening the code's permissions.
verified: 2026-11-30
open: 3
---

# Nextcloud VM: deploy and unlock TurnKey config

## At a glance

| | |
|---|---|
| **Goal** | A self-hosted Google Drive for the family: sync, mobile access, and later browser editing of documents, spreadsheets and slides |
| **Stack** | Nextcloud 34.0.0.12 on a TurnKey Linux appliance; Apache + PHP; office server (Collabora / Euro-Office) planned |
| **Hosts** | vm105-nextcloud (192.168.10.152) |
| **Entry points** | `http://192.168.10.152` (Caddy route pending) |
| **Result** | Running; `occ` works as www-data; config writable; admin login restored |
| **Config** | [`hosts/vm/vm105-nextcloud/`](../../../hosts/vm/vm105-nextcloud/) |

## Context

The family's files sat on a Samba share they don't actually use, and nothing in the lab covered "Drive plus Docs, on a phone." GenOffice was considered first and ruled out: it is a single-user Electron desktop app that stores files locally, not a server.

## Design

Three candidates were weighed: Nextcloud, OpenCloud and Seafile, each paired with Collabora/OnlyOffice for editing.

- **Nextcloud (chosen):** the closest match to Google Workspace, with drive, office editing and a bonus CalDAV calendar. The heaviest of the three, but the R710 has room for it.
- **OpenCloud:** lighter and faster, and stores plain files on disk, but has a smaller ecosystem and younger mobile apps. It is the fallback if Nextcloud feels too heavy.
- **Seafile:** fastest sync, but stores files as chunks, which makes manual recovery harder. Rejected.

Deployed with a community-scripts helper, which produced a TurnKey Linux appliance VM.

## What was built

1. Deployed VM 105 with the helper; it got the DHCP address 192.168.10.152, which was kept.
2. Diagnosed why `occ` wouldn't run, recorded the permission layout, and unlocked the config (see Issues hit).
3. Made `occ` run as www-data (`alias occ='sudo -u www-data php /var/www/nextcloud/occ'` in root's `.bashrc`).
4. Reset the admin password with `occ user:resetpassword`. The password chosen at TurnKey's first boot had been lost.

## Issues hit

- **Symptom:** `alias occ='sudo -u #0 www-data …'` failed with `sudo: option requires an argument -- 'u'`.
  **Cause:** a stray `#0` in the alias. When bash expands the alias it treats `#` as the start of a comment, so `-u` ends up with no user.
  **Fix:** remove it.
- **Symptom:** running `/var/www/nextcloud/occ` directly gave "Permission denied"; `sudo occ` gave "command not found".
  **Cause:** `occ` is a PHP script (mode 644, not executable).
  **Fix:** run it through `php`.
- **Symptom:** `config.php` was owned by `root:www-data 640`, so `occ` would only run as root. Yet `config_is_read_only` came back `true`, and `grep` found no such key in `config.php`.
  **Cause:** TurnKey ships a drop-in file, `config/turnkey-read-only.config.php`, and Nextcloud merges every `*.config.php` in `config/`. The code and `apps/` were deliberately left root-owned and read-only; `custom_apps/` and the data directory were already owned by www-data.
  **Fix:** chose permanent unlock (option B) over re-locking after setup. Moved the drop-in to `/root/turnkey-read-only.config.php.disabled` (staged, not deleted) and ran `chown -R www-data:www-data config/`. The code stays root-owned, so most of the hardening is kept.
- **Symptom:** "Access through untrusted domain."
  **Cause:** the address in use was missing from `trusted_domains`.
  **Fix:** `occ config:system:set trusted_domains N --value=…`.

## Verification

- `php occ status` → `installed: true`, `version: 34.0.0.12`, `maintenance: false`.
- `occ config:system:set default_phone_region --value=US` succeeded as www-data, confirming the config is writable.

## Follow-ups

- [x] Move `/var/www/nextcloud-data` onto a data disk on the `archive` mirror before real data arrives (see the host README). Done: `scsi1` = `archive:105/vm-105-disk-0.qcow2`, 200 GB, ext4, mounted at the datadirectory (verified live 2026-12-02: 182 GB free).
- [ ] Make it LAN-only and apply the branding: [Claude Code handoff](../../../hosts/vm/vm105-nextcloud/CLAUDE-CODE-HANDOFF.md).
- [ ] Caddy route, Collabora, monitoring, and confirming PBS coverage (see the host README).

## Lessons

- On a TurnKey appliance, check `config/*.config.php` before assuming `config.php` is the only config file.
- Read the whole permission layout before changing ownership. Here the "broken" root ownership was deliberate hardening, and only one directory needed to change.

## Resume line

- Deployed a self-hosted Nextcloud file and office platform on Proxmox, tracing an appliance's hidden read-only config lock to a drop-in file and unlocking it with a single scoped ownership change that kept the core code read-only.

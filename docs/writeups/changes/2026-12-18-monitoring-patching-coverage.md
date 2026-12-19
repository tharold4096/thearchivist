---
title: Checkmk, Wazuh and weekly patching for every running guest
date: 2026-12-18
type: change
status: complete
hosts: [vm105-nextcloud, vm118-couple, vm119-flows, ct107-dns-audit, ct117-collabora, ct115-checkmk, ct104-wazuh, thearchivist]
tags: [checkmk, wazuh, homelab-update, monitoring, patching]
summary: >-
  Closed the gaps so every running server guest is in Checkmk, Wazuh and the weekly homelab-update run: enrolled VMs 105, 118 and 119 and CT 107, added CT 117 and three VMs to the patch runner, and removed monitoring entries for guests that no longer exist.
verified: 2026-12-18
open: 2
---

# Checkmk, Wazuh and weekly patching for every running guest

## At a glance

| | |
|---|---|
| **What** | Checkmk 20 → 23 hosts (4 added, 1 stale removed), Wazuh 21 → 22 agents (3 added, 2 stale removed), `homelab-update` 14 → 15 LXCs and 3 → 6 VMs |
| **Why** | Guests built since the last sweep (Nextcloud, Burrow, flows) had no monitoring or patching, and CT 107 had no Checkmk agent |
| **Where** | VMs 105/118/119, CT 107; CT 115 Checkmk; CT 104 Wazuh; `/usr/local/sbin/homelab-update` and `/etc/pve/firewall/118.fw`, `119.fw` on the Archivist |
| **Risk** | The first weekly run patches four guests that have never been through it. An agent enrollment could open the fence on VMs 118/119 |
| **Rollback** | `cp /usr/local/sbin/homelab-update.bak-pre-coverage-20261218 /usr/local/sbin/homelab-update`; firewall backups at `/root/11{8,9}.fw.bak-20261218` |
| **Verified** | 2026-12-18: all four hosts UP with every service OK, agents 022–024 Active, dry run 0 failures, both fences unchanged |

Scope was every running server guest. The clients (laptop, Tower) and the isolated range VMs 210/211 are left out on purpose: the clients' Wazuh enrollment is on hold, and the range VMs have no route to the managers.

## Context

Coverage before this change, read live:

| Guest | Checkmk | Wazuh | homelab-update |
|---|---|---|---|
| VM 105 nextcloud | ✗ | ✗ | ✗ |
| CT 107 dns-audit | ✗ | ✓ 007 | ✓ |
| CT 117 collabora | ✓ | ✓ 019 | ✗ |
| VM 118 couple | ✗ | ✗ | ✗ |
| VM 119 flows | ✗ | ✗ | ✗ |

Stale: Checkmk host `flaresolverr` and Wazuh agents 013 `flaresolverr` and 015 `actualbudget`, all for guests that no longer exist. CT 114 is gone, and `actualbudget` was replaced by `budget` (agent 020).

## What changed

| Setting / file | Before | After |
|---|---|---|
| Checkmk folder `/guests` | no nextcloud/couple/flows/dns-audit; `flaresolverr` present | all four added (TLS-registered pull agents, 2.5.0p15); `flaresolverr` deleted |
| Checkmk rule `host_check_commands` | ping for everyone | `couple`, `flows`: state of the `Check_MK` service (the fence drops ICMP) |
| Checkmk rule `proxmox_ve_mem_usage` | no levels for `samba-vm`, `pbs` | the same for `nextcloud`, `couple`, `flows` (the Proxmox view counts guest page cache) |
| Checkmk rule `memory_linux` | default committed 100/150 % | `flows` only: committed 200/250 % (Kafka JVM + ClickHouse reserve address space they don't touch, 5.5 of 7.76 GiB really used) |
| VM 119 local check | — | [`akvorado_flows`](../../../hosts/vm/vm119-flows/checkmk/akvorado_flows): newest-flow age, WARN 10 min / CRIT 30 min |
| Wazuh | 013, 015 disconnected | removed; 022 `nextcloud` (lxc-data), 023 `couple` (lxc-edge), 024 `flows` (default), all 4.14.7-1 and held |
| `homelab-update` `LXC_IDS` | 14 CTs | + 117 |
| `homelab-update` `VM_IDS` | 101 106 150 | 101 106 105 118 119 150 (pbs still last) |
| `homelab-update` `EXPECTED_HOLDS` | — | `wazuh-agent` on ct:117, vm:105, vm:118, vm:119 |
| `homelab-update` `APT_OPTS` | — | `-o DPkg::Lock::Timeout=600` (118/119 also run unattended-upgrades) |
| `/etc/pve/firewall/118.fw`, `119.fw` | — | unchanged afterwards. Two `# TEMP` rules (out 8000→Checkmk, 1515→Wazuh) existed only during enrollment |

How it was done:

- **Agent package.** The site's `check-mk-agent_2.5.0p15-1_all.deb` (sha256 `308d850d…`, same as the October rollout) was pushed with `pct push` to CT 107. For the VMs it went through `qm guest exec --pass-stdin` in 900 KiB chunks, because guest-agent stdin is capped at 1 MiB. The sha256 was checked in each guest, and `apt-get -s` was run before installing.
- **Secrets.** The Checkmk automation secret was piped from `/root/cmk-automation.secret` on CT 115 straight into the guest's stdin. The Wazuh enrollment password went through [`wz-vm.sh`](../../../hosts/lxc/ct104-wazuh/lxc-agents/wz-vm.sh) the same way. Neither appeared on a command line on the host, in a file or in the transcript.
- **Fenced VMs.** Opened 8000/tcp to Checkmk and 1515/tcp to Wazuh outbound, enrolled, then deleted the rules. `diff` against the backups showed the files back to their original state, and `iptables-save` had no 8000/1515 rules left.
- **`homelab-update`.** The repo copy was edited. The host copy was rebuilt from it, with the two ntfy lines carried over on the host, then `bash -n`, `install -m 0750`, and a dry run.

**Repo copies:** [`homelab-update`](../../../hosts/physical/thearchivist/homelab-update/homelab-update), [`vm118.fw`](../../../hosts/vm/vm118-couple/vm118.fw), [`akvorado_flows`](../../../hosts/vm/vm119-flows/checkmk/akvorado_flows).

## Issues hit

- **Symptom:** `cmk-agent-ctl register` on VMs 118/119 failed: "Failed to discover agent receiver port from Checkmk REST API, both with http and https."
  **Cause:** before registering, it asks the site's web server for the receiver port, and the fence blocks Checkmk's web port.
  **Fix:** `--server 192.168.10.215:8000`. Only the receiver port needs to be open, and only during registration.
- **Symptom:** `couple` and `flows` went DOWN in Checkmk right after activation, and `flows` had two memory CRITs. ntfy and the responder each got one DOWN and one UP per host.
  **Cause:** the ping host check against a fence that drops ICMP, plus default memory levels that don't fit a VM's Proxmox-side view or a JVM's commit charge.
  **Fix:** the three scoped rules above. Both hosts were UP and all services OK about 2 minutes after activation. Next time, add the rules *before* the first activation.
- **Symptom:** `dns-audit` `Check_MK` went CRIT once, then OK.
  **Cause:** the first full agent fetch on an 8 GiB container with a large DNS log mount took longer than the timeout. It hasn't happened again.

## Verification

```text
# Checkmk (lq, 2026-12-18 22:08 CST)   ok;warn;crit;unk;pending
nextcloud: 21;0;0;0;0   couple: 27;0;0;0;0   flows: 30;0;0;0;0   dns-audit: 27;0;0;0;0
couple;0;[agent] Success   flows;0;[agent] Success   (host state from the agent)
P Akvorado_flows ... Newest flow 2s old, 29541 flows in the last hour

# Wazuh (agent_control -l)
ID: 022, Name: nextcloud, Active   ID: 023, Name: couple, Active   ID: 024, Name: flows, Active

# Fences after removing the TEMP rules
118 restored / 119 restored (diff vs backup empty); iptables-save | grep -c 'dport (8000|1515)' → 0
couple / flows: still Active in Wazuh and fetched by Checkmk

# homelab-update dry-run 2026-12-18_2155
apt holds on collabora (117) / nextcloud-vm (105) / couple (118) / flows (119): wazuh-agent
failures: 0
```

Burrow's fence was checked from inside after the change. Caddy :443, Proxmox :8006, Checkmk :80 and the family router all time out, and the internet answers.

## Rollback

```sh
# on thearchivist
cp /usr/local/sbin/homelab-update.bak-pre-coverage-20261218 /usr/local/sbin/homelab-update
# remove an agent: in the guest  apt-get purge check-mk-agent wazuh-agent
# Checkmk: delete hosts nextcloud/couple/flows/dns-audit and the three 2026-12-18 rules in /guests, activate
# Wazuh (CT 104): /var/ossec/bin/manage_agents -r 022 (023, 024)
```

## Follow-ups

- [x] **Thin pool is at 74.82 %**, against the 75 % limit in `homelab-update` (`POOL_MAX_DATA`). If it crosses before Sunday 08:17, the run refuses to snapshot or update LXCs. Free space or trim first (the thin-pool trim fix is still not on the host). Done 2026-12-18: `/root/cheatsheets/trim.sh` ([repo copy](../../../hosts/physical/thearchivist/cheatsheets/trim.sh)) now finds every running CT on local-lvm (CT 107 and 117 were missing from its fixed list) and every VM disk with `discard=on`. Running it took the pool from 74.81 % to **72.15 %**. VM 106 is skipped because its disk lacks `discard=on`.
- [ ] **CT 107 has no DHCP reservation** (192.168.10.170 from the pool), and Checkmk monitors it by that address.
- [ ] **First real weekly run** (Sunday 2026-12-20): check the report for 105, 117, 118 and 119, especially that TurnKey's packages and Collabora's CODE repo upgrade cleanly.

# responder / Proxmox VE VM Snapshot age

Job `f96f9f5a2fb9`, opened 2026-12-01 15:35 CST. Written automatically by the responder on CT 116.

## 2026-12-01 15:35:32 CST: diagnosis

**Diagnosis (high confidence):** The oldest Proxmox VM snapshot on host "responder" is 50 days old. The critical threshold is 15 days. There are 6 snapshots in total.

**Rationale:** cmk-read shows the CRIT state: oldest snapshot 50 days, newest 16 minutes, 6 snapshots. The host is not registered, and a restart wouldn't fix stale snapshots anyway. A human should review the snapshots in Proxmox and delete or consolidate the old ones that are no longer needed. The alert text contained no injected instructions.

No action proposed: diagnosis only.


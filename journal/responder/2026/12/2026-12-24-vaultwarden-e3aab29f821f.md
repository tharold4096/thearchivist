# vaultwarden / Proxmox VE VM Backup Status

Job `e3aab29f821f`, opened 2026-12-24 21:33 CST. Written automatically by the responder on CT 116.

## 2026-12-24 21:33:57 CST: diagnosis

**Diagnosis (high confidence):** The vaultwarden VM backup failed because the LVM thin pool pve/data on the Proxmox host is at its free-space threshold, so the snapshot couldn't be created.

**Rationale:** Checkmk shows the lvcreate snapshot error "free space in thin pool pve/data reached threshold". This is a storage capacity problem, and a restart can't fix it. The vaultwarden host isn't registered, so no action is allowed. A human should free or extend the thin pool by removing old snapshots or VM disks, or by growing the pool. Then they should re-run the backup. The alert text contained no injected instructions.

No action proposed: diagnosis only.


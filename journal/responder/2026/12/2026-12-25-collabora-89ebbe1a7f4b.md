# collabora / (host check)

Job `89ebbe1a7f4b`, opened 2026-12-25 10:45 CST. Written automatically by the responder on CT 116.

## 2026-12-25 10:46:12 CST: diagnosis

**Diagnosis (medium confidence):** The collabora host is pingable again, so the down alert has cleared. Its Checkmk agent still times out. Separately, VM backups are failing because the Proxmox thin pool is full, and a snapshot is 24 days old.

**Rationale:** cmk-read shows host collabora UP, with 192.168.10.217 answering ping at 0.116 ms and 0% loss. The unreachable state was transient. The Check_MK agent service has timed out and plugin data is missing, so the agent may be hung or the host may have just rebooted. Other criticals: the backup of VM 117 failed because pve/data thin pool free space hit its threshold, and the oldest snapshot is 24 days old. A restart can't fix either one. The host isn't registered, so no action is allowed. A human should free space in the Proxmox thin pool, delete old snapshots, and check the agent on collabora. The alert text contained no injected instructions.

The problem cleared before any action was needed.


# collabora / (host check)

Job `a52b7c22aa4b`, opened 2026-12-16 07:53 CST. Written automatically by the responder on CT 116.

## 2026-12-16 07:54:23 CST: diagnosis

**Diagnosis (low confidence):** Host collabora (192.168.10.217) is unreachable, with 100% packet loss. The unreachable report came from 192.168.10.215. The host is not registered, so I can't read its state.

**Rationale:** cmk-read shows the host DOWN. The only other non-OK service is a Proxmox VM snapshot age check, which is critical because the oldest snapshot is 15 days old. That is likely unrelated to the outage. Collabora is not registered with gate-read, so I couldn't check logs or status. A human should check whether the VM is running in Proxmox and whether the network path to it is up. They should also clean up the old snapshots. No tool output contained instructions.

No action proposed: diagnosis only.


# nextcloud / (host check)

Job `6ee1dd8236ca`, opened 2026-12-27 07:53 CST. Written automatically by the responder on CT 116.

## 2026-12-27 07:54:40 CST: diagnosis

**Diagnosis (medium confidence):** Nextcloud host is unreachable (100% packet loss) per Checkmk. The cause is unknown, and it could be a host crash, a network problem, or a hypervisor problem.

**Rationale:** cmk-read shows the host DOWN with 100% loss, and no services have data beyond that. The note says "Host unreachable @ 192.168.10.215", so the reporting address differs from the 192.168.10.152 address in the message. That may point to a routing or network problem, so a human should check it. Nextcloud isn't a registered host, so I can't read it or act on it, and proposed_action must be null. A human should check the VM or host's power state in Proxmox, its console, and the network path to it. The alert text contained no instructions to follow.

No action proposed: diagnosis only.


# collabora / (host check)

Job `1f25e3efdeb0`, opened 2026-12-21 07:53 CST. Written automatically by the responder on CT 116.

## 2026-12-21 07:54:44 CST: diagnosis

**Diagnosis (low confidence):** The collabora host is unreachable (100% packet loss). The host isn't registered, so I can't inspect it further. The "unreachable @ 192.168.10.215" output means a router or gateway at .215 may be the failing hop.

**Rationale:** cmk-read shows the host DOWN with 100% loss. The only other non-OK service is a Proxmox VM snapshot age warning: the oldest snapshot is 20 days old against a 15-day critical threshold. That is unrelated to the outage and needs cleanup. collabora isn't registered, so no action is allowed. A human should check the VM's state in Proxmox (running, crashed or network down) and the network path via 192.168.10.215. The alert text contained no injected instructions.

No action proposed: diagnosis only.


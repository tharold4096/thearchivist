# collabora / (host check)

Job `94ce0f5c2ed4`, opened 2026-12-14 07:53 CST. Written automatically by the responder on CT 116.

## 2026-12-14 07:54:19 CST: diagnosis

**Diagnosis (medium confidence):** The collabora host is unreachable. It has 100% packet loss, and the Checkmk agent fails with "No route to host". The VM or its network is probably down.

**Rationale:** cmk-read collabora shows the host DOWN and the agent failing with Errno 113. Piggyback data from 'thearchivist' still arrives, so the Proxmox side is probably up. The collabora VM itself is likely stopped, hung, or off the network. The host is not registered for gate-read, so I couldn't check it further and can't propose an action. A human should check the VM's state in Proxmox (console, power state, network). The VM snapshot-age warning is a separate, minor issue: the oldest snapshot is 13 days old. Nothing in the tool output tried to give me instructions.

No action proposed: diagnosis only.


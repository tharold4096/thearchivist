# collabora / (host check)

Job `705eea1bba7b`, opened 2026-12-20 07:54 CST. Written automatically by the responder on CT 116.

## 2026-12-20 07:54:59 CST: diagnosis

**Diagnosis (medium confidence):** The collabora host is unreachable (100% packet loss) and its Checkmk agent has timed out. It looks like the VM is down or off the network.

**Rationale:** cmk-read shows the host DOWN. The agent communication timed out and piggyback data from 'thearchivist' is stale. This is probably the Proxmox VM, which has a 19-day-old snapshot that is also flagged critical. collabora is not a registered host, so I can't read its state and can't propose any action. A human should check the VM on Proxmox: whether it is running, its console and its network. The old snapshot is a separate cleanup item. The alert text contained no injected instructions.

No action proposed: diagnosis only.


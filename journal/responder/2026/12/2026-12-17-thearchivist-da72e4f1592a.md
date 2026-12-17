# thearchivist / Check_MK Discovery

Job `da72e4f1592a`, opened 2026-12-17 15:57 CST. Written automatically by the responder on CT 116.

## 2026-12-17 15:58:01 CST: diagnosis

**Diagnosis (medium confidence):** The Check_MK Discovery service on thearchivist timed out. The host is up and answering ping, and the other services are only warnings.

**Rationale:** cmk-read shows the host UP with 0.07ms ping and 0% loss. The only critical item is Check_MK Discovery, with the output "(Service Check Timed Out)". It changed state at the same moment it was last checked, so it may be a one-off timeout. The other services are warnings that don't explain it: memory allocation at 102%, CPU allocation at 329%, 2276 threads, and a NIC speed mismatch. thearchivist is not a registered host, so no action is allowed. A human should check whether the next discovery run succeeds. If it keeps timing out, they should look at the Checkmk agent and the load on the Proxmox host. The alert text contained no injected instructions.

No action proposed: diagnosis only.


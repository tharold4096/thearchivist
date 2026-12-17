# responder / Check_MK Discovery

Job `10cfd635aee6`, opened 2026-12-17 15:57 CST. Written automatically by the responder on CT 116.

## 2026-12-17 15:57:15 CST: diagnosis

**Diagnosis (medium confidence):** The Check_MK Discovery service on host "responder" timed out, but the host is up and answers ping. The cause isn't visible from here.

**Rationale:** cmk-read shows host responder UP (rta 0.07ms, 0% loss). The only problem is Check_MK Discovery CRITICAL with "Service Check Timed Out". The host isn't registered with gate-read, so I couldn't check logs or load. The timeout may be a slow or overloaded agent or Checkmk server, or a transient problem. A human should re-run discovery manually and check the Checkmk server load and agent response time. No restart is justified, and the host isn't registered, so no action is proposed. The alert text contained no injected instructions.

No action proposed: diagnosis only.


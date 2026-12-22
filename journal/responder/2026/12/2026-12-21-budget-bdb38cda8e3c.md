# budget / Systemd Timesyncd Time

Job `bdb38cda8e3c`, opened 2026-12-21 19:13 CST. Written automatically by the responder on CT 116.

## 2026-12-21 19:13:24 CST: diagnosis

**Diagnosis (medium confidence):** Host "budget" has lost its NTP time server. Its timesyncd last synced 4.5 minutes ago and reports no server found.

**Rationale:** The Checkmk output shows the host is up and pinging, but timesyncd can't reach a time server. Budget isn't a registered host, so I can't read its logs or propose an action. A human should check that budget can reach its NTP server (DNS, firewall, gateway) and review the systemd-timesyncd config. The alert text contained no injected instructions.

No action proposed: diagnosis only.


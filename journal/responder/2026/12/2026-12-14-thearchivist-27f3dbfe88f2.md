# thearchivist / NTP Time

Job `27f3dbfe88f2`, opened 2026-12-14 19:41 CST. Written automatically by the responder on CT 116.

## 2026-12-14 19:42:04 CST: diagnosis

**Diagnosis (medium confidence):** thearchivist hasn't synced its clock for about an hour, which crosses the critical threshold. The offset is tiny (0.28 ms), so the clock is still accurate.

**Rationale:** cmk-read shows the NTP Time service is CRITICAL only because the time since last sync is 1 hour, against a critical threshold of 1 hour. Offset is 0.2755 ms, stratum 3, and the single upstream server is 149.28.200.179. thearchivist isn't a registered host, so I can't read its logs or propose an action. A human should check the time daemon (chrony or ntpd) on thearchivist and whether it can reach 149.28.200.179. Only one NTP server is configured, which makes this fragile. The alert text contained no injected instructions.

No action proposed: diagnosis only.


# VM 119 — flows (Akvorado traffic history)

NetFlow collector for the lab. Sentry Gate exports NetFlow v9 here, and Akvorado stores it in ClickHouse with country and ASN tags, so a past spike can be broken down by guest, destination, network, country and port.

To-do and blockers: [`docs/todo/2026-12-17-network-flow-history.md`](../../../docs/todo/2026-12-17-network-flow-history.md).

## Facts (built 2026-12-17)

| | |
|---|---|
| VM | 119 `flows`, Debian 13 genericcloud, cloud-init user `admin` (key only), `onboot=1` |
| Address | 192.168.10.219/24, gw/DNS 192.168.10.1 |
| Resources | 4 vCPU (`cpu: host`), 8 GB RAM (no balloon) |
| Disks | `scsi0` bulk2t 16G qcow2 (OS, `/opt/akvorado`), **backed up**. `scsi1` bulk2t 100G qcow2 ext4 `LABEL=dockerdata` on `/var/lib/docker`, `backup=0` (flow data is not backed up) |
| Software | Docker CE 29.10.2 + Compose v5.8.1; Akvorado **v2026.12.0** quick-start bundle in `/opt/akvorado` |
| Web | https://flows.home.arpa via Caddy (CT 103), HTTP basic auth (user `tobias`; password in `/root/flows-console-password` on CT 103) |
| Firewall | [`vm119.fw`](vm119.fw): in 2055/udp from Sentry only, 8081/tcp from Caddy only, 22 from Sentry (tailnet) and the Proxmox host, 6556 from Checkmk; out DNS/NTP to Sentry, Wazuh, internet; other private ranges dropped |

## ClickHouse is pinned to 26.3 (CPU)

The Xeon E5645 has no AVX/AVX2 (x86-64-v2 only). ClickHouse ≥ 26.6 targets x86-64-v3. Tested on this VM on 2026-12-17:

```text
clickhouse-server:26.3 → 26.3.78.119   (runs)
clickhouse-server:26.8 → Illegal instruction (core dumped)
akvorado:2026.12.0     → GOAMD64=v1     (runs)
```

`docker-compose-local.yml` pins `clickhouse/clickhouse-server:26.3` (the override Akvorado's bundle documents). **26.3 LTS support ends around spring 2027.** Before then: switch to ClickHouse's `amd64compat` build, or move this VM to AVX2 hardware. Watch Akvorado release notes for a raised minimum ClickHouse version before upgrading Akvorado.

## Config (copies in [`config/`](config/))

Bundle originals are kept next to each edited file as `*.dist` on the VM.

- `akvorado.yaml`: retention. Raw flows 90 days, 1-minute 30 days, 5-minute 1 year, 1-hour forever. Verified in ClickHouse (`toIntervalSecond(7776000 / 2592000 / 31536000)`, `flows_1h0m0s` has no TTL).
- `inlet.yaml`: only NetFlow on 2055/udp (IPFIX/sFlow inputs removed).
- `outlet.yaml`: names per guest IP (from `/etc/pve` on 2026-12-17), static metadata for exporter `sentrygate` (ifindex 4 `igb3` LAN, 6 `bge0` WAN, 11 `tailscale0`, read with `netstat -inW`), `default-sampling-rate: 1` (OPNsense does not sample), WAN and tailnet classified external.
- `docker-compose-local.yml`: ClickHouse pin, only 2055/udp published from the inlet, BMP port 10179 not published, Kafka UI and Traefik dashboard on the private (loopback 8080) entrypoint only.

GeoIP: IPinfo free country + ASN databases, refreshed every 48 h by the bundle's `geoip` service (no account needed).

## Run

```sh
ssh admin@192.168.10.219
cd /opt/akvorado
sudo docker compose ps
sudo docker compose logs -f akvorado-outlet
sudo docker compose up -d --wait      # after config edits
```

Private endpoints (loopback only, use an SSH tunnel: `ssh -L 8080:127.0.0.1:8080 admin@192.168.10.219`): `/kafka-ui/`, `/traefik/`, `/clickhouse/`.

## Reading the numbers

Checked with real flows on 2026-12-17 (Sentry exporting `lan,wan`, WAN egress-only, active timeout 60 s):

- **No double count of guest traffic.** In the first 5 minutes, LAN→WAN from guest addresses was 26.34 MiB, and WAN egress from `sentry-wan-nat` was 1.52 MiB, which is Sentry's own traffic (DNS port 53, Tailscale STUN 3478). Guest uploads appear once, under the guest's name.
- `sentry-wan-nat` = traffic Sentry itself starts (Unbound recursion, Tailscale). `sentrygate` on `igb3` = Sentry talking to the lab, **including tailnet clients**, which Sentry's subnet router rewrites to 192.168.10.1.
- Out-interface `local` = traffic addressed to Sentry itself (DNS, SNMP from Checkmk). An empty in-interface = flows Sentry originates.
- Enrichment works: e.g. `ct113-qbittorrent → 204.8.98.82, AS62744, US, port 1637` (its WireGuard VPN endpoint). Sampling rate stored as 1.
- Since 2026-12-17, `opt1` (tailscale0) is no longer in Sentry's capture list, so it isn't visible *which* tailnet device made a request; it shows as `sentrygate`.

After changing the static metadata in `outlet.yaml`, clear the outlet's cache or old labels stick:

```sh
sudo docker compose stop akvorado-outlet
sudo docker run --rm --entrypoint /bin/sh -v akvorado_akvorado-run:/r clickhouse/clickhouse-server:26.3 -c 'rm -f /r/metadata.cache'
sudo docker compose up -d --wait akvorado-outlet
```

## Monitoring and patching (2026-12-18)

- **Checkmk** host `flows`: agent TLS-registered in pull mode. The host state follows the agent (`Check_MK` service), because the fence drops ICMP from Checkmk. The local check [`checkmk/akvorado_flows`](checkmk/akvorado_flows) (installed to `/usr/lib/check_mk_agent/local/`) asks ClickHouse how old the newest flow is: WARN at 10 min, CRIT at 30 min. Committed-memory levels are 200/250 % on this host only, because Kafka's JVM and ClickHouse reserve far more than they use.
- **Wazuh** agent `024`, group `default`.
- **homelab-update** patches it weekly (VM list). Every container is `restart: unless-stopped`, so a docker-ce upgrade recovers by itself. ClickHouse stays pinned by image tag, which apt doesn't touch.
- Enrolling agents needs 8000/tcp to Checkmk and 1515/tcp to Wazuh outbound. Both were added as temporary rules and removed again. Give the registration `--server 192.168.10.215:8000`, because the automatic port lookup uses Checkmk's web port, which the fence blocks.
- The Archivist powers off 23:00–07:45, so the database has a nightly gap that is expected.

## Open

- Sentry exports here since 2026-12-17 (done by Tobias). Watch Sentry load for a day.
- ~~Checkmk check that flows are still arriving; Wazuh agent.~~ Done 2026-12-18 (above).
- Build writeup: [`2026-12-17-flows-akvorado-netflow`](../../../docs/writeups/builds/2026-12-17-flows-akvorado-netflow.md).

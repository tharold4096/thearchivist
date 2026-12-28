"""Turn `pvesh get /cluster/resources` JSON (stdin) into one short line per guest, busiest first.
Installed /usr/local/lib/pve-read-guests.py on the Proxmox host (root 644). Used by pve-read."""
import json
import sys

for g in sorted(json.load(sys.stdin), key=lambda g: -(g.get("cpu") or 0) * (g.get("maxcpu") or 1)):
    print(g["vmid"], g["status"], f"{(g.get('cpu') or 0) * 100:.0f}% of {g.get('maxcpu')}", g.get("name"))

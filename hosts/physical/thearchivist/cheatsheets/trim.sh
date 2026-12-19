#!/bin/bash
# Trim everything that lives on the local-lvm thin pool, so freed blocks go back to the pool.
# Targets are found at run time (2026-12-18), so new guests are never missed:
#   - every running CT whose rootfs is on local-lvm (pct fstrim, bind mounts skipped:
#     they live on archive/bulk2t, not the thin pool)
#   - every running VM with a local-lvm disk that has discard=on (fstrim via the guest agent)
# A VM disk without discard=on can't hand blocks back however often it is trimmed; it is listed.
set -u
pool() { lvs --noheadings -o data_percent,metadata_percent pve/data | awk '{print "data " $1 "%, meta " $2 "%"}'; }
echo "thin pool before: $(pool)"

for id in $(pct list | awk 'NR>1 && $2=="running" {print $1}'); do
  grep -qE '^rootfs:.*local-lvm' "/etc/pve/lxc/$id.conf" || continue
  printf 'CT %s: ' "$id"
  pct fstrim "$id" --ignore-mountpoints 1 2>&1 | tr '\n' ' '; echo
done

for id in $(qm list | awk 'NR>1 && $3=="running" {print $1}'); do
  # only the live config (stop at the first [snapshot] section)
  disks=$(sed '/^\[/q' "/etc/pve/qemu-server/$id.conf" | grep -E '^(scsi|virtio|sata)[0-9]+:.*local-lvm')
  [ -n "$disks" ] || continue
  if ! grep -q 'discard=on' <<<"$disks"; then
    echo "VM $id: SKIPPED, local-lvm disk without discard=on (needs discard=on + a VM restart to ever free space)"
    continue
  fi
  printf 'VM %s: ' "$id"
  qm guest cmd "$id" fstrim 2>&1 | grep -oE '"(path|trimmed|error)" : [^,]*' | paste -sd' ' -
done

echo "thin pool after:  $(pool)"

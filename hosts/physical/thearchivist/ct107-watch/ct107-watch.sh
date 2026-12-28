#!/bin/bash
# /usr/local/sbin/ct107-watch.sh on thearchivist, run every minute by
# /etc/cron.d/ct107-watch. CT 107 checks Sentry's filter settings and watches
# the laptop's monitor; it must run whenever the Archivist is awake. If it is
# found stopped, start it again and say so in plain words.
set -u
CT=107
TOPIC="<SET-ON-HOST>"   # the alert topic; real value only on the host
STATE=/var/lib/ct107-watch
mkdir -p "$STATE"

# Give boot time: onboot starts it, but Proxmox can take minutes after the
# 07:45 wake. In the first 15 minutes a stopped CT is started without an
# alert; only later is "found switched off" worth telling anyone.
up=$(cut -d. -f1 /proc/uptime)
[ "$up" -lt 120 ] && exit 0
quiet_start=0; [ "$up" -lt 900 ] && quiet_start=1
systemctl is-system-running 2>/dev/null | grep -q stopping && exit 0
[ -e /run/nologin ] && exit 0        # shutdown -h +5 is counting down

push() {  # title, body
  curl -fsS -m 20 -H "Title: Home audit: $1" -H "Priority: 5" \
       -H "Tags: rotating_light" --data-binary "$2" "https://ntfy.sh/$TOPIC" >/dev/null 2>&1 \
  || echo "$(date -Is) $1 | $2" >> "$STATE/undelivered.log"
}
now=$(date '+%b %-d, %-I:%M %p %Z')

if pct status $CT 2>/dev/null | grep -q 'status: running'; then
  rm -f "$STATE/down-since"
  exit 0
fi
[ -e "$STATE/down-since" ] || date -Is > "$STATE/down-since"
logger -t ct107-watch "CT $CT not running; starting it"
if pct start $CT >/dev/null 2>&1 && sleep 5 && pct status $CT | grep -q running; then
  [ "$quiet_start" = 1 ] && { logger -t ct107-watch "started CT $CT during boot grace"; rm -f "$STATE/down-since"; exit 0; }
  push "Sentry checker was off" "CT 107, the home computer that checks Sentry's filter settings, was found switched off at $now while the Archivist was awake. It has been switched back on automatically. While it was off, changes to Sentry's blocklists were not being checked."
  rm -f "$STATE/down-since"
else
  # Push once per outage, not every minute.
  if [ ! -e "$STATE/alerted" ] || [ "$STATE/down-since" -nt "$STATE/alerted" ]; then
    push "Sentry checker is off" "CT 107, the home computer that checks Sentry's filter settings, is switched off ($now) and could not be switched back on. Until it is, nobody is checking whether Sentry's blocklists are changed."
    touch "$STATE/alerted"
  fi
fi

#!/bin/bash
# /usr/local/sbin/nightly-poweroff.sh -- run 22:55 by /etc/cron.d/archivist-nightly-off.
# 2026-12-17: wake time no longer uses a bare `date -d 'tomorrow 07:45'`, which
# set a wake alarm a day late whenever the script ran after midnight.
set -euo pipefail
RTC=/sys/class/rtc/rtc0/wakealarm
if [ "$(date +%H%M)" -lt 0745 ]; then day=today; else day=tomorrow; fi
EPOCH=$(date -d "$day 07:45" +%s)
echo 0 > "$RTC"
echo "$EPOCH" > "$RTC"
logger -t nightly-poweroff "Wake alarm set for $(date -d @"$EPOCH")"
/sbin/shutdown -h +5 "Scheduled shutdown. Wake at $(date -d @"$EPOCH" '+%H:%M'). Abort: shutdown -c"

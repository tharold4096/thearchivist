"""Watch the laptop's monitor from outside the laptop.

The laptop's sentry-dns-guard can be removed by root on the laptop. What it
cannot do is go quiet without this noticing. Run once a minute by
dnsaudit-watch.timer:

  1. Check in: post a signed heartbeat so the laptop can tell CT 107 is up.
  2. Read the laptop's signed heartbeats. Alert when it goes quiet without
     having said it was going to sleep or shutting down, and when it ran for
     a while after boot before monitoring started.
  3. Read the alert topic. Every laptop alert carries "Ref #N" and a
     signature. Alert on a forged message, on a number that never arrives
     although the laptop says it was sent, and on the counter going
     backwards (its records were reset).

While the laptop's signed heartbeat says it is in announced maintenance,
pushes from here are held and sent as one summary when the pause ends --
the same rule the laptop follows, so "pause" means the same thing on both.

Secrets: /etc/dnsaudit/guard-secrets.json (root 0600), the same file as the
laptop's /etc/sentry-dns-guard/secrets.json. Never in the repo.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import socket
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import config, notify

SECRETS = Path("/etc/dnsaudit/guard-secrets.json")
STATE = Path("/var/lib/dnsaudit-watch/state.json")
BASE = notify.BASE
ALERT_TOPIC = notify.TOPIC
TZ = ZoneInfo("America/Chicago")
LAPTOP = "omarchy"
LAPTOP_PLAIN = "Tobias's laptop"
ME = "ct107"

# ntfy.sh: 250 messages/day per public IP, shared with the laptop at home.
HB_EVERY_S = 900
QUIET_S = 20 * 60          # laptop silent this long without a sleep/shutdown
LATE_START_S = 10 * 60     # monitoring started this long after boot
GAP_GRACE_S = 10 * 60      # a "sent" alert must show up within this
ONLINE_EVERY_S = 300       # ask Sentry whether the laptop is on Tailscale
SILENT_ONLINE_S = 40 * 60  # online this long with no check-in = alert
                           # (laptop checks in every 15 min)
CACHE_HORIZON_S = 11 * 3600  # ntfy keeps messages 12 h
FOOTER = re.compile(r"\n\nRef #(\d+) · ([0-9a-f]{12})(\n\(Delayed:[^\n]*\))?\s*$")


# ---------------------------------------------------------------- helpers

def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def human(dt) -> str:
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt)
    return dt.astimezone(TZ).strftime("%b %d, %I:%M %p %Z").replace(" 0", " ")


def human_dur(s: float) -> str:
    s = int(s)
    if s < 3600:
        return f"{max(1, s // 60)} minutes"
    h, m = divmod(s // 60, 60)
    return f"{h}h {m}m" if h < 48 else f"{h // 24} days {h % 24}h"


def canonical(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"))


def load_secrets() -> dict:
    s = json.loads(SECRETS.read_text())
    if not s.get("hmac_key") or not s.get("hb_topic"):
        raise RuntimeError("guard-secrets.json is incomplete")
    return s


def sign(key: str, text: str, n: int | None = None) -> str:
    d = hmac.new(bytes.fromhex(key), text.encode(), hashlib.sha256).hexdigest()
    return d[:n] if n else d


def load_state() -> dict:
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        st = {}
    st.setdefault("cursor", {})            # topic -> last ntfy message id
    st.setdefault("laptop", {})            # last heartbeat and derived facts
    st.setdefault("seen", [])              # laptop alert numbers seen
    st.setdefault("max_seq", 0)
    st.setdefault("open", {})              # alert key -> when pushed
    st.setdefault("held", [])
    st.setdefault("last_hb_sent", None)
    st.setdefault("pending_gaps", {})      # seq -> first time it was owed
    return st


def save_state(st: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1, sort_keys=True))
    os.chmod(tmp, 0o600)
    tmp.replace(STATE)


def poll(topic: str, since: str) -> list[dict] | None:
    url = f"{BASE}/{topic}/json?poll=1&since={since}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            lines = r.read().decode("utf-8", "replace").splitlines()
    except (OSError, ValueError):
        return None
    out = []
    for l in lines:
        try:
            m = json.loads(l)
        except ValueError:
            continue
        if m.get("event") == "message":
            out.append(m)
    return out


def message_text(m: dict) -> str | None:
    """The text of a push. ntfy turns messages over 4096 bytes into a file
    attachment; read the file then. None = an attachment that could not be
    read. Only files hosted by ntfy itself count: the laptop never links
    files from elsewhere."""
    att = m.get("attachment")
    if not att:
        return m.get("message", "")
    url = att.get("url", "")
    if not url.startswith(f"{BASE}/file/") or (att.get("size") or 0) > 65536:
        return ""
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return r.read(65536).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None


def post_hb(sec: dict, kind: str) -> bool:
    hb = {"host": ME, "kind": kind, "ts": iso(now()),
          "name": socket.gethostname()}
    hb["sig"] = sign(sec["hmac_key"], canonical(hb))
    req = urllib.request.Request(f"{BASE}/{sec['hb_topic']}",
                                 data=canonical(hb).encode(), method="POST",
                                 headers={"Title": "hb", "Priority": "1"})
    try:
        with urllib.request.urlopen(req, timeout=15):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- pushing

class Out:
    """Collects this run's messages; holds them during laptop maintenance."""

    def __init__(self, st: dict):
        self.st = st
        self.items: list[tuple[str, str]] = []

    def add(self, title: str, text: str) -> None:
        self.items.append((title, text))

    def maintenance_until(self) -> datetime | None:
        u = self.st["laptop"].get("maintenance_until")
        if not u:
            return None
        u = datetime.fromisoformat(u)
        return u if u > now() else None

    def flush(self) -> None:
        ts = now()
        held = self.st["held"]
        if self.maintenance_until():
            held += [f"{human(ts)}: {t}" for _, t in self.items]
            del held[:-200]
            self.items = []
            return
        if held:
            body = ("The laptop's maintenance pause has ended. While it was "
                    f"on, the home audit computer recorded {len(held)} "
                    "thing(s):\n" + "\n".join(f"• {h}" for h in held[:40]))
            notify.send(body, title="Home audit: during the pause",
                        priority=4, tags="clipboard")
            self.st["held"] = []
        if not self.items:
            return
        title = (self.items[0][0] if len(self.items) == 1
                 else f"{len(self.items)} problems found")
        body = "\n".join(f"• {t}" for _, t in self.items) + f"\n\nWhen: {human(ts)}"
        notify.send(body, title=f"Home audit: {title}", priority=5,
                    tags="rotating_light")
        self.items = []


def once(st: dict, key: str, out: Out, title: str, text: str) -> None:
    """Push a standing problem once; it may push again after it clears."""
    if key not in st["open"]:
        st["open"][key] = iso(now())
        out.add(title, text)


def clear(st: dict, key: str, out: Out | None = None,
          title: str = "", text: str = "") -> None:
    if st["open"].pop(key, None) and out and text:
        out.add(title, text)


# ---------------------------------------------------------------- checks

def read_heartbeats(sec: dict, st: dict, out: Out) -> None:
    since = st["cursor"].get("hb", "12h")
    msgs = poll(sec["hb_topic"], since)
    if msgs is None:
        return False
    lap = st["laptop"]
    for m in msgs:
        st["cursor"]["hb"] = m["id"]
        try:
            hb = json.loads(m.get("message", ""))
        except ValueError:
            hb = None
        if not isinstance(hb, dict):
            continue
        sig = hb.pop("sig", "")
        if not hmac.compare_digest(sign(sec["hmac_key"], canonical(hb)), str(sig)):
            once(st, f"forged_hb:{m['id']}", out, "forged check-in",
                 "A check-in message that claims to be from the laptop or "
                 "the audit computer was not signed with their key. Someone "
                 "is trying to fake that monitoring is running.")
            continue
        if hb.get("host") != LAPTOP:
            continue
        prev = dict(lap)
        new_boot = prev.get("boot_id") and hb.get("boot_id") != prev.get("boot_id")
        # Late start: first check-in of a NEW boot, long after the boot. The
        # first check-in ever seen is not a new boot -- there is nothing to
        # compare it with (false alarm 2026-12-17 11:38).
        if new_boot and hb.get("guard_start"):
            late = (datetime.fromisoformat(hb["guard_start"]) -
                    datetime.fromisoformat(hb["booted"])).total_seconds()
            if late > LATE_START_S:
                out.add("monitoring started late",
                        f"{LAPTOP_PLAIN} was turned on at {human(hb['booted'])}"
                        f", but its monitoring only started at "
                        f"{human(hb['guard_start'])} ({human_dur(late)} "
                        f"later). During that time nothing was being watched.")
        # Counter going backwards = its records were reset or replaced.
        if hb.get("seq", 0) < st["max_seq"] and hb.get("seq", 0) < prev.get("seq", 0):
            once(st, f"seq_back:{hb['seq']}", out, "laptop records reset",
                 f"The laptop's alert counter went backwards (from "
                 f"#{st['max_seq']} to #{hb['seq']}). Its monitoring records "
                 f"were deleted or replaced with an older copy.")
        # Coming back after an "online but silent" alert: say what it was.
        if "quiet" in st["open"]:
            if new_boot:
                why = (f"It was restarted; it came back on at "
                       f"{human(hb['booted'])}.")
            elif hb.get("suspended_s", 0) - prev.get("suspended_s", 0) > \
                    QUIET_S / 2:
                why = "It had been asleep without saying so first."
            else:
                why = ("It was running but could not reach the internet, or "
                       "its monitoring was blocked from sending.")
            clear(st, "quiet", out, "laptop checking in again",
                  f"{LAPTOP_PLAIN} is checking in again. {why}")
        clear(st, "online_silent", out, "laptop monitoring back",
              f"{LAPTOP_PLAIN}'s monitoring is checking in again "
              f"(started {human(hb['guard_start']) if hb.get('guard_start') else 'earlier'}).")
        lap.update({k: hb.get(k) for k in (
            "kind", "ts", "boot_id", "booted", "suspended_s", "guard_start",
            "seq", "delivered_seq", "queued", "queued_seqs", "active",
            "maintenance_until")})
        st["max_seq"] = max(st["max_seq"], hb.get("seq", 0))
    return True


def check_quiet(st: dict, out: Out) -> None:
    lap = st["laptop"]
    if not lap.get("ts"):
        return
    if lap.get("kind") in ("sleep", "shutdown") or "online_silent" in st["open"]:
        return
    age = (now() - datetime.fromisoformat(lap["ts"])).total_seconds()
    if age > QUIET_S:
        once(st, "quiet", out, "laptop stopped checking in",
             f"{LAPTOP_PLAIN} stopped checking in at {human(lap['ts'])} "
             f"without saying it was going to sleep or shutting down. It may "
             f"have lost its internet connection or been switched off "
             f"suddenly, or its monitoring may have been blocked. You will "
             f"get a follow-up when it checks in again, saying which.")


def verify(sec: dict, m: dict):
    """("ok", seq) | ("unreadable", None) | ("noref", None) | ("badsig", seq)"""
    title = m.get("title", "")
    msg = message_text(m)
    if msg is None:
        return "unreadable", None
    f = FOOTER.search(msg)
    if not f:
        return "noref", None
    seq, tag = int(f.group(1)), f.group(2)
    body = msg[:f.start()]
    if not hmac.compare_digest(sign(sec["hmac_key"], f"{seq}|{title}|{body}",
                                    12), tag):
        return "badsig", seq
    return "ok", seq


def recheck(sec: dict, st: dict) -> None:
    """Read the last 12 hours again and re-verify with the current rules, so
    an earlier wrong verdict (e.g. a long message that arrived as a file) or
    a file that could not be opened at the time does not become a "missing
    alert" report."""
    msgs = poll(ALERT_TOPIC, "12h")
    if msgs is None:
        return
    seen = set(st["seen"])
    for m in msgs:
        if m.get("title", "").startswith(f"{LAPTOP_PLAIN}:"):
            v, seq = verify(sec, m)
            if v == "ok":
                seen.add(seq)
                st["max_seq"] = max(st["max_seq"], seq)
    st["seen"] = sorted(s for s in seen if s > st["max_seq"] - 2000)


def read_alerts(sec: dict, st: dict, out: Out) -> None:
    since = st["cursor"].get("alerts", "12h")
    msgs = poll(ALERT_TOPIC, since)
    if msgs is None:
        return False
    last_ok = st.get("alerts_poll_ok")
    if last_ok and (now() - datetime.fromisoformat(last_ok)).total_seconds() \
            > CACHE_HORIZON_S:
        # Off longer than ntfy keeps messages: older numbers cannot be
        # checked. Start counting again from what the laptop has sent now.
        st["gap_floor"] = (st["laptop"].get("delivered_seq") or 0) + 1
        st["pending_gaps"] = {}
    st["alerts_poll_ok"] = iso(now())
    seen = set(st["seen"])
    for m in msgs:
        st["cursor"]["alerts"] = m["id"]
        title = m.get("title", "")
        if not title.startswith(f"{LAPTOP_PLAIN}:"):
            continue
        v, seq = verify(sec, m)
        if v == "unreadable":
            continue            # retried by recheck() before any gap report
        if v == "noref":
            once(st, f"forged:{m['id']}", out, "forged laptop alert",
                 f"A message titled “{title}” was posted without the laptop's "
                 f"reference number. It did not come from the laptop.")
            continue
        if v == "badsig":
            once(st, f"forged:{m['id']}", out, "forged laptop alert",
                 f"A message titled “{title}” (Ref #{seq}) has a fake "
                 f"signature. It did not come from the laptop.")
            continue
        seen.add(seq)
        st["max_seq"] = max(st["max_seq"], seq)
    # Keep the window bounded.
    st["seen"] = sorted(s for s in seen if s > st["max_seq"] - 2000)
    return True


def laptop_online() -> bool | None:
    """Ask Sentry's Tailscale whether the laptop is connected right now.
    Independent of anything on the laptop: a masked guard and a reboot cannot
    hide that the machine is on. None = could not tell."""
    import base64, subprocess
    script = "/usr/local/bin/tailscale status --json\n"
    b64 = base64.b64encode(script.encode()).decode()
    cmd = ["ssh", *config.SSH_OPTS, "-i", str(config.SENTRY_SSH_KEY),
           f"{config.SENTRY_USER}@{config.SENTRY_HOST}",
           f"echo {b64} | b64decode -r | sh"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        data = json.loads(r.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return None
    for peer in (data.get("Peer") or {}).values():
        if (peer.get("HostName") or "").lower() == LAPTOP:
            return bool(peer.get("Online"))
    return None


def check_online_silent(st: dict, out: Out) -> None:
    last = st.get("last_online_check")
    if last and (now() - datetime.fromisoformat(last)).total_seconds() < ONLINE_EVERY_S:
        return
    st["last_online_check"] = iso(now())
    online = laptop_online()
    lap = st["laptop"]
    if online is None:
        return
    if not online:
        st.pop("online_since", None)
        return
    st.setdefault("online_since", iso(now()))
    if not lap.get("ts"):
        return
    # Silent for 40 minutes AND online for 40 minutes: right after a boot the
    # laptop is online before its monitor has had a chance to check in.
    age = (now() - datetime.fromisoformat(lap["ts"])).total_seconds()
    up = (now() - datetime.fromisoformat(st["online_since"])).total_seconds()
    if age > SILENT_ONLINE_S and up > SILENT_ONLINE_S:
        once(st, "online_silent", out, "laptop on, monitoring silent",
             f"{LAPTOP_PLAIN} is switched on and connected (Sentry can see "
             f"it), but its monitoring has not checked in since "
             f"{human(lap['ts'])}. Monitoring may have been switched off or "
             f"blocked.")


def check_gaps(sec: dict, st: dict, out: Out) -> None:
    lap = st["laptop"]
    delivered = lap.get("delivered_seq") or 0
    seen = set(st["seen"])
    if "gap_floor" not in st:
        st["gap_floor"] = min(seen) if seen else delivered + 1
    queued = set(lap.get("queued_seqs") or [])
    owed = [n for n in range(st["gap_floor"], delivered + 1)
            if n not in seen and n not in queued]
    t = iso(now())
    pending = st["pending_gaps"]
    for n in owed:
        pending.setdefault(str(n), t)
    due = [n for n in pending if int(n) not in seen and
           (now() - datetime.fromisoformat(pending[n])).total_seconds() > GAP_GRACE_S]
    if due:
        recheck(sec, st)
        seen = set(st["seen"])
    for n in list(pending):
        if int(n) in seen:
            pending.pop(n)
            continue
        if (now() - datetime.fromisoformat(pending[n])).total_seconds() > GAP_GRACE_S:
            once(st, f"gap:{n}", out, "laptop alert went missing",
                 f"The laptop says it sent alert #{n}, but it never arrived "
                 f"(checked twice). It may have been deleted before it was "
                 f"sent.")


def run() -> int:
    sec = load_secrets()
    st = load_state()
    out = Out(st)
    last = st.get("last_hb_sent")
    if not last or (now() - datetime.fromisoformat(last)).total_seconds() >= HB_EVERY_S - 30:
        if post_hb(sec, "alive"):
            st["last_hb_sent"] = iso(now())
    hb_ok = read_heartbeats(sec, st, out)
    alerts_ok = read_alerts(sec, st, out)
    # Only judge silence and gaps on fresh data: a failed read (ntfy or this
    # container's network down) must not look like the laptop going quiet.
    # The plain "stopped checking in" alert is gone: lids closing, flat
    # batteries and lost Wi-Fi all looked like it. Silence only matters when
    # Sentry can see the laptop online -- check_online_silent.
    if hb_ok and alerts_ok:
        check_gaps(sec, st, out)
    if hb_ok:
        check_online_silent(st, out)
    out.flush()
    save_state(st)
    return 0


def shutdown() -> int:
    """ExecStop of dnsaudit-watch-hb.service: say CT 107 is going down."""
    post_hb(load_secrets(), "shutdown")
    return 0


def paused_hold(lines: list[str]) -> bool:
    """For attest: if the laptop is in announced maintenance, hold these lines
    for the end-of-pause summary and return True; otherwise False."""
    st = load_state()
    u = st["laptop"].get("maintenance_until")
    if not u or datetime.fromisoformat(u) <= now():
        return False
    st["held"] += [f"{human(now())}: {l}" for l in lines]
    del st["held"][:-200]
    save_state(st)
    return True


if __name__ == "__main__":
    import sys
    sys.exit(shutdown() if sys.argv[1:] == ["shutdown"] else run())

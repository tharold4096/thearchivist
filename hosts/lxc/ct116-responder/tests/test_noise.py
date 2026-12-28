"""Settle/repeat/group limits, stale jobs, the pve-read gate's parser, and the journal's extra scrubbing."""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import journal  # noqa: E402
import store  # noqa: E402

T = 1_800_000_000


class Limits(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = store.connect(os.path.join(self.tmp.name, "t.db"))

    def tearDown(self):
        self.c.close()
        self.tmp.cleanup()

    def job(self, host, service, at):
        jid, new = store.intake_alert(self.c, host, service, "PROBLEM", "CRIT", "x", at, 3600)
        return store.get(self.c, jid), new

    def claim(self, host, service, at, per_hour=6):
        j, _ = self.job(host, service, at)
        r = store.claim_diagnosis(self.c, j, at, per_hour)
        store.recover(self.c, host, service, at + 1)
        return r

    def test_third_repeat_in_a_day_is_skipped_then_allowed_again(self):
        self.assertIsNone(self.claim("pbs", "NTP", T))
        self.assertIsNone(self.claim("pbs", "NTP", T + 7200))
        self.assertEqual(self.claim("pbs", "NTP", T + 14400), store.REPEAT)
        self.assertIsNone(self.claim("pbs", "NTP", T + 90000 + 7200))

    def test_same_check_on_other_hosts_is_grouped(self):
        self.assertIsNone(self.claim("a", "Backup", T))
        self.assertEqual(self.claim("b", "Backup", T + 60), store.GROUPED)
        self.assertIsNone(self.claim("b", "Disk", T + 60))
        self.assertIsNone(self.claim("b", "Backup", T + 3600))

    def test_rate_limit(self):
        for i in range(3):
            self.assertIsNone(self.claim("h", f"s{i}", T + i, 3))
        self.assertEqual(self.claim("h", "s9", T + 9, 3), store.RATE)

    def test_stale_job_closes_and_next_alert_is_new(self):
        self.job("h", "s", T)
        self.assertEqual(store.close_stale(self.c, T - 10), [])
        self.assertEqual(len(store.close_stale(self.c, T + 86400)), 1)
        self.assertTrue(self.job("h", "s", T + 86401)[1])

    def test_related(self):
        a, _ = self.job("a", "s", T)
        self.job("b", "s", T)
        self.assertEqual([r["host"] for r in store.related_alerts(self.c, a["id"], T - 900)], ["b"])


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = dict(os.environ)
        loader = importlib.machinery.SourceFileLoader("pve_read", os.path.join(ROOT, "deploy", "pve-read"))
        sys.dont_write_bytecode = True
        cls.g = importlib.util.module_from_spec(importlib.util.spec_from_loader("pve_read", loader))
        loader.exec_module(cls.g)
        os.environ.update(env)

    def test_allowed(self):
        self.assertEqual(self.g.parse("thearchivist storage"), ("thearchivist", "storage"))
        self.assertEqual(self.g.parse("vaultwarden summary"), ("vaultwarden", "summary"))

    def test_refused(self):
        for raw in ("", "wazuh", "wazuh restart", "wazuh storage", "vaultwarden errors", "budget errors",
                    "thearchivist summary; id", "thearchivist summary\n", "wazuh  errors", "wazuh errors x",
                    "../x errors", "$(id) errors", "sentrygate summary"):
            with self.subTest(raw=raw), self.assertRaises(SystemExit):
                self.g.parse(raw)


class Scrub(unittest.TestCase):
    def test_addresses(self):
        s = journal.scrub("mail bob@example.com from 8.8.4.4 to 192.168.10.5 and 100.116.54.77")
        self.assertNotIn("bob@", s)
        self.assertNotIn("8.8.4.4", s)
        self.assertIn("192.168.10.5", s)
        self.assertIn("100.116.54.77", s)

    def test_skip_words(self):
        self.assertTrue(journal._SKIP_WORDS.search("the Sonarr guest"))
        self.assertFalse(journal._SKIP_WORDS.search("the jellyfin guest"))


if __name__ == "__main__":
    unittest.main()

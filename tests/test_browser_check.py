"""覆盖身份切换、出口错配和隐私开关。"""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from subprocess import CompletedProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/claude-mac-route/scripts"))
import browser_check as bc


class BrowserTests(TestCase):
    def setUp(self):
        self.local = dict(location="false", first="en-US", locale="en_US", zone="America/Los_Angeles",
                          cpu=10, os="26.4.0", engine="148.0.0.0")
        self.ip = "192.0.2.1"
        self.page = dict(zone=self.local["zone"], tz=self.local["zone"], language="en-US",
                         country="US", ip=self.ip, cpu=10, mac=True, version=self.local["engine"],
                         os=self.local["os"], permission="denied", source="geo", limited=0)

    def test_current_identity(self):
        self.assertTrue(bc.valid(self.page))
        self.assertTrue(all(bc.evaluate(self.page, self.local, self.ip).values()))
        self.assertFalse(bc.valid(dict(self.page, extra="ignored")))
        self.assertFalse(bc.valid(dict(self.page, cpu=True)))

    def test_wrong_exit_and_location(self):
        page = dict(self.page, ip="192.0.2.2", tz="America/New_York")
        checks = bc.evaluate(page, dict(self.local, location="true"), self.ip)
        self.assertEqual([k for k, ok in checks.items() if not ok], ["出口时区", "本机定位", "实际出口为二号"])
        self.assertFalse(bc.evaluate(self.page, dict(self.local, location="unknown"), self.ip)["本机定位"])

    def test_same_zone_wrong_ip(self):
        page = dict(self.page, ip="192.0.2.2")
        checks = bc.evaluate(page, self.local, self.ip)
        self.assertEqual(sum(checks.values()), 12)
        self.assertFalse(checks["实际出口为二号"])
        self.assertFalse(all(bc.evaluate(dict(self.page, ip="", tz="", country=""), self.local, self.ip).values()))

    def test_rate_limit_only_verifies_ip(self):
        page = dict(self.page, country="", tz="", source="trace", limited=2)
        self.assertTrue(bc.valid(page))
        checks = bc.evaluate(page, self.local, self.ip)
        self.assertTrue(checks["实际出口为二号"])
        self.assertFalse(checks["出口国家"] or checks["出口时区"])
        self.assertIn("检测服务限流 2/2", bc.summary(page, self.local, self.ip))

    def test_missing_proxy(self):
        with patch.object(bc.sp, "run", side_effect=[CompletedProcess([], 0, "123"), CompletedProcess([], 1, "")]):
            with self.assertRaisesRegex(RuntimeError, "当前 B"):
                bc.live(17892)

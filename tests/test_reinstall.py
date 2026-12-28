"""所有文件操作都限制在临时伪造目录，不调用真实卸载器。"""
import contextlib
import os
from pathlib import Path
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/claude-mac-route/scripts"))
import reinstall as ri


class ReinstallTests(TestCase):
    @contextlib.contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = Path(tmp).resolve()
            app = h / "Applications/Claude.app"
            app.mkdir(parents=True)
            (app / "old").touch()
            native = h / ".local/share/claude"
            (native / "versions").mkdir(parents=True)
            old = native / "versions/1.0.0"
            old.touch()
            link = h / ".local/bin/claude"
            link.parent.mkdir(parents=True)
            link.symlink_to(old)
            (h / "Library/Application Support").mkdir(parents=True)
            (h / ".claude").mkdir()
            (h / ".claude/local").touch()
            staged = h / "staged.app", h / "new", "2.0.0"
            staged[0].mkdir()
            staged[1].touch()
            with patch.multiple(ri, HOME=h, LINK=link, APP=app, NATIVE=native,
                                check_identity=lambda *_: None, active=lambda: False), \
                    patch.dict(os.environ, PATH=str(link.parent)):
                yield h, ([], None, [app], []), staged

    def test_clean(self):
        with self.fixture() as (h, plan, files), patch.object(ri.sp, "check_output", return_value="2.0.0"):
            ri.apply(plan, True, files)
            self.assertEqual(ri.LINK.resolve().name, "2.0.0")
            self.assertFalse((ri.APP / "old").exists())
            self.assertFalse((h / ".claude").exists())
            self.assertEqual(len(list(h.glob("Library/Application Support/ClaudeReinstallBackup/*/*/local"))), 1)

    def test_keep_user_data(self):
        with self.fixture() as (h, plan, files), patch.object(ri.sp, "check_output", return_value="2.0.0"):
            ri.apply(plan, False, files)
            self.assertTrue((h / ".claude/local").exists())

    def test_failed_install_restores(self):
        with self.fixture() as (h, plan, files), patch.object(ri.sp, "check_output", return_value="broken"):
            with self.assertRaises(RuntimeError):
                ri.apply(plan, True, files)
            self.assertEqual(ri.LINK.resolve().name, "1.0.0")
            self.assertTrue((ri.APP / "old").exists())
            self.assertTrue((h / ".claude/local").exists())

    def test_no_symlink_cleanup(self):
        with self.fixture() as (h, plan, files):
            (h / ".cache").mkdir()
            (h / ".cache/claude").symlink_to(h / ".claude")
            with self.assertRaises(RuntimeError):
                ri.apply(plan, True, files)
            self.assertTrue((h / ".claude/local").exists())
            self.assertEqual(ri.LINK.resolve().name, "1.0.0")

    def test_active_stops_before_uninstall(self):
        with self.fixture() as (h, plan, files), patch.object(ri, "active", return_value=True):
            with self.assertRaises(RuntimeError):
                ri.apply(plan, True, files)
            self.assertTrue((ri.APP / "old").exists())

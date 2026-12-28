"""使用临时目录和本机假上游，测试过程不需要订阅或账号。"""
import contextlib
import json
import os
from pathlib import Path
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/claude-mac-route/scripts"))
import route as r


class Reject(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        try:
            hello = self.rfile.read(2)
            if hello[:1] != b"\x05":
                return
            self.rfile.read(hello[1])
            self.wfile.write(b"\x05\x00")
            typ = self.rfile.read(4)[3]
            host = self.rfile.read(self.rfile.read(1)[0]).decode() if typ == 3 else "IP"
            self.server.seen.append(host)
            self.wfile.write(b"\x05\x05\x00\x01" + bytes(6))
        except (OSError, IndexError):
            pass


@contextlib.contextmanager
def upstream():
    with socketserver.ThreadingTCPServer((r.LOCAL, 0), Reject) as server:
        server.seen = []
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        try:
            yield server
        finally:
            server.shutdown()


class Checks(unittest.TestCase):
    def test_running_browser_without_proxy_blocks_verification(self):
        with patch.object(r, "desktop_pid", return_value=None), \
                patch.object(r.sp, "run", return_value=subprocess.CompletedProcess([], 0)), \
                patch("browser_check.live", side_effect=RuntimeError("代理缺失")) as live:
            with self.assertRaisesRegex(RuntimeError, "代理缺失"):
                r.check_running_clients({"port": 17892, "ccbaga": True})
            r.check_running_clients({"port": 17892, "ccbaga": False})
            live.assert_called_once_with(17892)

    def test_desktop_runtime(self):
        state = {"port": 17892}
        app = "/Applications/Claude.app/Contents/MacOS/Claude"
        proxy = "--proxy-server=http://127.0.0.1:17892"
        base = f"n{r.HOME}/Library/Application Support/"
        normal, third = base + "Claude/file", base + "Claude-3p/file"
        with patch.object(r, "desktop_pid", return_value="89"), patch.object(r, "ready", return_value=True), \
                patch.object(r.sp, "check_output") as queries:
            queries.side_effect = [f"{app} {proxy}", normal]
            r.desktop_check(state)
            for flag, handles in [("", normal), (proxy+"0", normal), (proxy, third),
                                  (proxy, normal+"\n"+third), (proxy, ""), (proxy+" "+proxy, normal)]:
                queries.side_effect = [f"{app} {flag}", handles]
                with self.assertRaises(RuntimeError):
                    r.desktop_check(state)
            queries.side_effect = [f"{app} {proxy}", normal]
            with patch.object(r, "ready", return_value=False), self.assertRaises(RuntimeError):
                r.desktop_check(state)

    def test_real_mihomo(self):
        with upstream() as us, upstream() as daily:
            for diagnostics in (False, True):
                port = r.free_port()
                cfg = r.config(port, daily.server_address[1],
                               r.loopback(us.server_address[1], "ClaudeOnly"), diagnostics)
                with r.sandbox(r.find_engine(), cfg):
                    for host in (*r.PROTECTED, "claudeusercontent.com", "claude.site",
                                 "ipapi.co", "ipwho.is", "api.ipwho.is", "claude.ai.example.org",
                                 "notclaude.ai", *r.DAILY):
                        special = host in (*r.PROTECTED, "claudeusercontent.com", "claude.site")
                        special |= diagnostics and host in ("ipwho.is", "ipapi.co")
                        target, other = (us, daily) if special else (daily, us)
                        for scheme in ("http", "socks5h"):
                            us.seen.clear()
                            daily.seen.clear()
                            self.assertFalse(r.trace(host, port, scheme))
                            self.assertIn(host, target.seen)
                            self.assertFalse(other.seen)
                self.assertFalse(r.listening(port))

    def test_parse_yaml(self):
        example = b"proxies:\n  - {name: Demo, type: socks5, server: 127.0.0.1, port: 9999}\nrules: [IGNORED]"
        self.assertEqual(r.parse_subscription(example), r.loopback(9999, "ClaudeOnly"))

    def test_subscription_hidden(self):
        node = r.loopback(9876, "ClaudeOnly")
        link = "https://example.invalid/single"
        reply = subprocess.CompletedProcess([], 0, json.dumps({"proxies": [node]}).encode())
        with patch.object(r.sys.stdin, "isatty", return_value=True), \
                patch.object(r.getpass, "getpass", return_value=link), \
                patch.object(r.sp, "run", return_value=reply) as fetch:
            self.assertEqual(r.subscription(), node)
            self.assertNotIn(link, str(fetch.call_args.args))
            self.assertIn(link.encode(), fetch.call_args.kwargs["input"])
        with patch.object(r.sys.stdin, "isatty", return_value=True), \
                patch.object(r.getpass, "getpass", return_value="http://example.invalid/"), \
                self.assertRaises(RuntimeError):
            r.subscription()

    def test_reject_unsafe_nodes(self):
        node = r.loopback(9876, "ClaudeOnly")
        for nodes in ([], [node, node], [dict(node, type="direct")],
                      [{**node, "skip-cert-verify": True}], [{**node, "dialer-proxy": "Daily"}]):
            with self.assertRaises(RuntimeError):
                r.parse_subscription(json.dumps({"proxies": nodes}))

    def test_no_proxy_inheritance_and_readiness(self):
        with patch.dict(os.environ, {"no_proxy": "*", "HTTP_PROXY": "invalid"}):
            result = r.environment(8888)
            self.assertEqual(os.environ["no_proxy"], "*")
            self.assertNotIn("*", result["no_proxy"])
            self.assertEqual(result["HTTP_PROXY"], result["https_proxy"])
        for values in [("a", "a"), ("a", None), ("b", "a")]:
            with patch.object(r, "trace", side_effect=values):
                self.assertEqual(r.ready({"port": 99, "expected": "a"}), values == ("a", "a"))

    def test_conflict(self):
        with self.assertRaises(RuntimeError):
            r.validate_ports(8800, 8800, 8000)

    def test_install_and_remove(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            root = home / "Library/Application Support/ClaudeMacRoute"
            entry = home / ".local/opt/claude-mac-route/claude"
            active = set()

            def mockctl(action, target, *extra):
                if action == "print":
                    return target in active
                if action == "bootstrap":
                    active.add(r.GUI + "/" + Path(extra[0]).stem)
                if action == "bootout":
                    active.remove(target)
                return True

            cli = home / "demo"
            r.write(cli, '#!/bin/sh\nprintf "%s" "$HTTPS_PROXY $1"\n', 0o700)
            state = dict(owner=r.MARK, python=sys.executable, engine="demo",
                         cli=str(cli), port=9876, expected="test")
            with patch.multiple(r, ROOT=root, AGENTS=home / "agents", ENTRY=entry,
                                launchctl=mockctl, await_port=lambda *a: None), patch.dict(os.environ, HOME=d):
                with patch.object(r, "ready", return_value=False), self.assertRaises(RuntimeError):
                    r.deploy(state, {})
                self.assertFalse(root.exists())
                self.assertFalse(active)
                self.assertFalse(entry.exists())
                with patch.object(r, "ready", return_value=True):
                    r.deploy(state, {})
                self.assertEqual(len(active), 2)
                self.assertEqual((root / "route.json").stat().st_mode & 0o777, 0o600)
                self.assertEqual(subprocess.check_output([entry, "--version"]),
                                 b"http://127.0.0.1:9876 --version")
                with self.assertRaises(RuntimeError):
                    r.deploy(state, {})
                untouched = home / "agents/other.plist"
                untouched.touch()
                r.uninstall()
                self.assertTrue(untouched.exists())
                self.assertFalse(root.exists() or entry.exists() or active)


if __name__ == "__main__":
    unittest.main()

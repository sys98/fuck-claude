"""新机向导隔离验收；不调用系统设置、不读用户凭据。"""
import contextlib
import http.client
import http.server
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/claude-mac-route/scripts"))
import diagnostics as d
import route as r
import workstation as w
import vps

try:
    import quickjs
except ImportError:
    quickjs = None


class Migration(unittest.TestCase):
    @unittest.skipUnless(quickjs, "可选 QuickJS 扩展测试")
    def test_only_named_profile(self):
        context = quickjs.Context()
        context.eval(w.extension({"port": 20001, "ccbaga": True}, '测试"订阅'))
        old = {"proxies": [{"name": "first"}], "rules": ["RULE-SET,AI,First", "MATCH,First"],
               "proxy-groups": [{"name": "First"}], "dns": {"enable": True}}
        def apply(cfg, name):
            return json.loads(context.eval(f"JSON.stringify(main({json.dumps(cfg)},{json.dumps(name)}))"))
        self.assertEqual(apply(old, "其他"), old)
        new = apply(old, '测试"订阅')
        self.assertEqual(new["rules"][7:], old["rules"])
        self.assertEqual(new["proxies"][:-1], old["proxies"])
        self.assertEqual(new["proxy-groups"], old["proxy-groups"])
        self.assertEqual(new["dns"], old["dns"])
        self.assertEqual(apply(new, '测试"订阅'), new)
        new["proxies"][-1]["port"] = 1111
        with self.assertRaises(quickjs.JSException):
            apply(new, '测试"订阅')

    def test_shell_and_desktop(self):
        with tempfile.TemporaryDirectory(prefix="Mac Test ") as tmp:
            home = Path(tmp)
            root = home / "App"
            root.mkdir()
            (root / "workstation.py").touch()
            entry = home / ".local/opt/claude-mac-route/claude"
            entry.parent.mkdir(parents=True)
            r.write(entry, '#!/bin/zsh -f\necho "demo $1"\n', 0o700)
            state = dict(python=sys.executable)
            with patch.multiple(r, ROOT=root, HOME=home, ENTRY=entry, ready=lambda s: True), \
                    patch.multiple(w, DESK=home / "Desk", yes=lambda q: True, available=lambda a: True):
                w.terminal(state)
                w.terminal(state)
                self.assertEqual((home / ".zshrc").read_text().count("# ClaudeMacRoute"), 1)
                for pre, expected in [("", "demo --version"), ("function claude { echo old; };", "old")]:
                    result = sp.check_output(["/bin/zsh", "-f", "-c", pre + ' source "$HOME/.zshrc"; claude --version'],
                                             env={"HOME": tmp}, text=True)
                    self.assertEqual(result.strip(), expected)
                w.shortcuts(state)
                self.assertEqual(len(list(w.DESK.glob("*.command"))), 7)
                for path in w.DESK.iterdir():
                    sp.run(["/bin/zsh", "-n", str(path)], check=True)
                user = w.DESK / "启动 Claude Code.command"
                user.write_text("own")
                w.shortcuts(state, remove=True)
                self.assertEqual(list(w.DESK.iterdir()), [user])

    def test_vps_template_import(self):
        a = vps.render("192.0.2.1", 18443, "/usr/bin/certbot")
        b = vps.render("192.0.2.1", 18443, "/usr/bin/certbot")
        self.assertNotEqual(a["private-url"], b["private-url"])
        sub = a["sub.conf"].split("return 200 '")[1].split("';")[0]
        node = r.parse_subscription(sub)
        self.assertTrue(node["password"] == json.loads(a["server.json"])["password"])
        self.assertEqual(node["port"], 18443)
        self.assertTrue(all(node["password"] not in a[k] for k in vps.NAMES))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "config.json"
            r.write(file, json.dumps(r.config(18888, 7980, node)))
            proc = sp.run([r.find_engine(), "-t", "-d", tmp, "-f", str(file)], **r.QUIET)
            self.assertEqual(proc.returncode, 0)

    def test_webrtc_accepts_counts_only(self):
        with http.server.HTTPServer((r.LOCAL, 0), d.Report) as server:
            server.addr = f"{r.LOCAL}:{server.server_port}"
            server.path, server.result = "/test", None
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                data = dict(total=2, mapped=0, literal=0, errors=0, ipv6=0, complete=1)
                for origin, body, status in [("https://example.invalid", data, 403),
                        ("http://" + server.addr, dict(data, address="discard"), 400),
                        ("http://" + server.addr, data, 204)]:
                    with contextlib.closing(http.client.HTTPConnection(server.addr, timeout=3)) as client:
                        client.request("POST", "/test", json.dumps(body), {"Origin": origin})
                        self.assertEqual(client.getresponse().status, status)
                self.assertEqual(server.result, data)
            finally:
                server.shutdown()

    def test_diagnostics(self):
        with patch.object(d.sp, "run", return_value=sp.CompletedProcess([], 0, b'{"dns":{"geo":"demo"}}')):
            self.assertEqual(d.probe((19888, "DNS")), "demo")
        with patch.object(d.sp, "run", return_value=sp.CompletedProcess([], 0, b'2001:db8::1')):
            self.assertEqual(d.probe((19888, "api6.ipify.org")).version, 6)

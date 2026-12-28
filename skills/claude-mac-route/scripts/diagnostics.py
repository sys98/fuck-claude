"""独立网络诊断。不会停止真实上游。"""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import http.server
import ipaddress
import json
import re
import secrets
import socket
import socketserver
import subprocess as sp
import threading
import time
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


def simulate():
    with upstream() as special, upstream() as daily:
        for extra in (False, True):
            port = r.free_port()
            node = r.loopback(special.server_address[1], "ClaudeOnly")
            cfg = r.config(port, daily.server_address[1], node, extra)
            with r.sandbox(r.find_engine(), cfg):
                for host in (*r.PROTECTED, "claude.site", "claudeusercontent.com",
                             "ipapi.co", "ipwho.is", "claude.ai.example.org", *r.DAILY):
                    dedicated = host in (*r.PROTECTED, "claude.site", "claudeusercontent.com")
                    dedicated |= extra and host in ("ipapi.co", "ipwho.is")
                    target, other = (special, daily) if dedicated else (daily, special)
                    for scheme in ("http", "socks5h"):
                        target.seen.clear()
                        other.seen.clear()
                        r.require(not r.trace(host, port, scheme) and host in target.seen and not other.seen,
                                  f"{host} 的隔离测试失败。")
            r.require(not r.listening(port), "临时进程未退出。")
    print("上游拒绝模拟通过 · 域名匹配、相似域名、HTTP 与 SOCKS5 无跨组回退。")


def probe(pair):
    port, service = pair
    url = ("http://" + secrets.token_hex(12) + ".edns.ip-api.com/json"
           if service == "DNS" else "https://" + service)
    p = sp.run(["/usr/bin/curl", "-qfs", "--max-time", "10", "--noproxy", "",
                "-x", f"socks5h://127.0.0.1:{port}", url], capture_output=True)
    if p.returncode:
        return None
    try:
        if service == "DNS":
            geo = json.loads(p.stdout)["dns"]["geo"]
            return re.sub(r"[^a-zA-Z0-9 .,_/-]", "", geo)[:75]
        return ipaddress.ip_address(p.stdout.decode().strip())
    except (ValueError, KeyError, TypeError):
        return None


def compare(up, daily, expected):
    tasks = [(p, s) for p in (up, daily) if p for s in ("DNS", "api64.ipify.org", "api6.ipify.org")]
    with ThreadPoolExecutor(6) as pool:
        for (port, service), answer in zip(tasks, pool.map(probe, tasks)):
            text = "无结果，不能据此判断已禁用"
            if answer:
                if service == "DNS":
                    text = f"DNS 查询方抽样 {answer}（HTTP，仅供参考）"
                else:
                    text = f"IPv{answer.version} " + ("符合二号" if str(answer) == expected else "非预期二号 IPv4")
            print("二号" if port == up else "日常", service, text)


def network():
    state = r.load()
    with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("2606:4700:4700::1111", 443))
            print("Mac 有到 IPv6 测试目标的本机路由，未判断可达性。")
        except OSError:
            print("Mac 当前没有到 IPv6 测试目标的本机路由。")
    if not state.get("upstream"):
        print("快照模式只测日常。二号需重新运行 install --check-only --network 并输入订阅。")
    compare(state.get("upstream"), state["daily"], state["expected"])


PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>本机浏览器网络检测</title>
<style>body{font:17px/1.7 system-ui;max-width:40em;margin:12vh auto;padding:2em;color:#183347}
pre{background:#e9f6f3;padding:1.5em;border-radius:12px}</style>
<h1>WebRTC 连接候选</h1><pre id="result">正在检测…</pre>
<p>本页只测试当前浏览器，使用 Cloudflare STUN。不会申请摄像头、麦克风权限。
只向本机返回计数。零候选不代表所有网络都无泄漏。</p>
<script>
(async()=>{
 const out=document.getElementById('result');
 const counts={total:0,ipv6:0,mapped:0,literal:0,errors:0,complete:0};
 let pc;
 try {
   pc=new RTCPeerConnection({iceServers:[{urls:'stun:stun.cloudflare.com:3478'}]});
   pc.onicecandidateerror=()=>counts.errors++;
   const done=new Promise(resolve=>{
     pc.onicecandidate=event=>{
       const c=event.candidate;
       if (!c) {counts.complete=1;resolve();return}
       counts.total++;
       if (c.type==='srflx') counts.mapped++;
       if (c.type!=='relay' && c.address && /^[a-f0-9:.]+$/i.test(c.address)) {
          counts.literal++;
          if (c.address.includes(':')) counts.ipv6++;
       }
     };
     setTimeout(resolve,12000);
   });
   pc.createDataChannel('test');
   await pc.setLocalDescription(await pc.createOffer());await done;
 } catch(e){counts.errors++}finally{if(pc) pc.close()}
 out.textContent=['完成 '+counts.complete,'候选 '+counts.total,'公网映射 '+counts.mapped,
 '可见地址 '+counts.literal,'IPv6 '+counts.ipv6,'错误 '+counts.errors].join(' / ');
 await fetch(location.pathname,{method:'POST',body:JSON.stringify(counts)});
})();
</script></html>"""


class Report(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def valid(self):
        return self.path == self.server.path and self.headers.get("Host") == self.server.addr

    def do_GET(self):
        if not self.valid():
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(PAGE.encode())

    def do_POST(self):
        if not self.valid() or self.headers.get("Origin") != "http://" + self.server.addr:
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 256:
                raise ValueError()
            obj = json.loads(self.rfile.read(n))
            keys = {"complete", "total", "mapped", "literal", "ipv6", "errors"}
            if not isinstance(obj, dict) or set(obj) != keys or any(
                    type(v) is not int or not 0 <= v < 10000 for v in obj.values()):
                raise ValueError()
        except (ValueError, TypeError):
            return self.send_error(400)
        self.server.result = obj
        self.send_response(204)
        self.end_headers()


def rtc():
    with http.server.HTTPServer((r.LOCAL, 0), Report) as server:
        server.addr = f"{r.LOCAL}:{server.server_port}"
        server.path = "/" + secrets.token_hex(12)
        server.timeout, server.result = 1, None
        print("请在待测浏览器（如已启动的 CCBaga-B）打开，120 秒内有效，仅返回计数")
        print("http://" + server.addr + server.path, flush=True)
        end = time.monotonic() + 120
        while not server.result and time.monotonic() < end:
            server.handle_request()
        r.require(server.result, "未收到回报，请从 A 启动 B 后重试。")
        print("当前浏览器 ICE 采样", server.result)
        r.require(server.result["complete"] == 1, "采集未完成，不能判断。")
        print("存在地址候选，请核对。" if server.result["literal"] or server.result["mapped"]
              else "此次未发现可见地址候选。")

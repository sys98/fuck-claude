"""从正在运行的 CCBaga-B 单独采样。只读，不获取身份、会话或页面令牌。"""
import http.server
import ipaddress
import json
from pathlib import Path
import plistlib
import secrets
import subprocess as sp
import time

import route as r

APP = Path("/Applications/CCBaga-B.app")
FIELDS = {"zone", "language", "permission", "os", "mac", "cpu", "version", "ip", "tz", "country", "source", "limited"}
HTML = r"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>当前浏览器出口复核</title>
<style>body{max-width:40em;margin:11vh auto;padding:2em;font:17px/1.65 system-ui;color:#173646}
h1{font-size:26px} #result{padding:1.2em;background:#edf4f7;border-radius:12px}</style>
<h1>当前浏览器出口复核</h1>
<p id="result">正在核对浏览器出口与时区…</p>
<p>本次使用 ipwho.is 或 ipapi.co，观测值仅回传本机。未请求精确位置。可关闭本页，回到 CCBaga 点「重新实测」。</p>
<script>
(async()=>{
 const el=document.querySelector('#result');
 const n=navigator;
 const info=await n.userAgentData?.getHighEntropyValues(['platformVersion','uaFullVersion']).catch(()=>null);
 const data={zone:Intl.DateTimeFormat().resolvedOptions().timeZone, language:n.language,
  permission:await n.permissions.query({name:"geolocation"}).then(v=>v.state).catch(()=>"unknown"),
  mac:n.platform.toLowerCase().includes('mac'),os:info?.platformVersion||"",cpu:n.hardwareConcurrency,
  version:info?.uaFullVersion||"",ip:"",tz:"",country:"",source:"",limited:0};
 for(const url of ['https://ipwho.is/','https://ipapi.co/json/']){
   try{
     const res=await fetch(url,{credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(8000)});
     if(res.status===429)data.limited++;
     if(!res.ok) continue;
     const v=await res.json();
     if(v.error||v.success===false||!v.ip||!v.country_code)continue;
     data.source="geo";data.ip=v.ip;data.country=v.country_code;data.tz=v.timezone?.id||v.timezone||"";break;
   }catch{}
 }
 if(!data.ip){
   try{
     const res=await fetch("https://api.anthropic.com/cdn-cgi/trace",{credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(8000)});
     if(res.ok){
       const lines=(await res.text()).split("\n");
       data.ip=lines.find(x=>x.startsWith("ip="))?.slice(3).trim()||"";
       data.source="trace";
     }
   }catch{}
 }
 const ack=await fetch(location.pathname,{method:"POST",body:JSON.stringify(data)});
 el.textContent=ack.ok?await ack.text():"未能回传，请重新检查。";
})().catch(()=>document.querySelector('#result').textContent="无法完成采样，请重新检查。");
</script></html>"""


def command(*args):
    return sp.check_output(args, text=True, timeout=20, stderr=sp.DEVNULL).strip()


def live(port):
    result = sp.run(["/usr/bin/pgrep", "-f", "^/Applications/CCBaga-B[.]app/Contents/MacOS/Chromium( |$)"],
                    capture_output=True, text=True)
    pids = result.stdout.split()
    r.require(len(pids) == 1, "请先从 CCBaga-A 启动唯一一个 B，再核验当前身份。")
    pattern = "^/Applications/CCBaga-B[.]app/Contents/MacOS/Chromium .*--proxy-server=http://127[.]0[.]0[.]1:" + str(port) + "( |$)"
    via = sp.run(["/usr/bin/pgrep", "-f", pattern], capture_output=True, text=True)
    r.require(via.stdout.split() == pids, f"当前 B 未使用专用 HTTP 代理 127.0.0.1:{port}。请在当前身份设置、正常重启后再测。")
    return pids[0]


def system():
    with (APP / "Contents/Info.plist").open("rb") as f:
        engine = plistlib.load(f)["CFBundleShortVersionString"]
    args = ["/usr/bin/defaults", "read", "-g"]
    languages = command(*args, "AppleLanguages").strip("() \n").split(",")
    zone = str(Path("/etc/localtime").resolve()).split("/zoneinfo/")[-1]
    ver = command("/usr/bin/sw_vers", "-productVersion").split(".")
    try:
        loc = command("/usr/bin/swift", "-e",
                      "import CoreLocation;print(CLLocationManager.locationServicesEnabled())")
    except (OSError, sp.SubprocessError):
        loc = "unknown"
    return dict(zone=zone, first=languages[0].strip(' "\n'), locale=command(*args, "AppleLocale"),
                os=".".join((ver + ["0", "0"])[:3]), cpu=int(command("/usr/sbin/sysctl", "-n", "hw.logicalcpu")),
                engine=engine, location=loc)


def evaluate(data, machine, expected):
    return {
        "出口国家": data["country"] == "US",
        "网页时区": data["zone"] == machine["zone"],
        "出口时区": bool(data["tz"]) and data["tz"] == data["zone"],
        "本机时区": machine["zone"] == data["zone"] == "America/Los_Angeles",
        "网页语言": data["language"] == "en-US",
        "本机首选语言": machine["first"] == data["language"] == "en-US",
        "本机区域": machine["locale"].split("@")[0] == "en_US",
        "设备平台与版本": data["mac"] and data["os"] == machine["os"],
        "逻辑 CPU": 0 < data["cpu"] == machine["cpu"],
        "浏览器实际版本": bool(data["version"]) and data["version"] == machine["engine"],
        "网页定位权限": data["permission"] == "denied",
        "本机定位": machine["location"] == "false",
        "实际出口为二号": bool(expected) and data["ip"] == expected,
    }


def valid(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        return False
    if type(data["mac"]) is not bool or type(data["cpu"]) is not int or type(data["limited"]) is not int or data["limited"] not in (0, 1, 2):
        return False
    if not all(isinstance(data[k], str) and len(data[k]) < 96 and data[k].isascii()
               and all(c.isprintable() for c in data[k]) for k in FIELDS - {"cpu", "mac", "limited"}):
        return False
    try:
        if data["ip"]:
            ipaddress.ip_address(data["ip"])
    except ValueError:
        return False
    return True


class Sample(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def matches(self):
        return self.headers.get("Host") == self.server.addr and self.path == self.server.path

    def reply(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self' https://ipwho.is https://ipapi.co https://api.anthropic.com; "
                         "script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if not self.matches():
            return self.send_error(404)
        self.reply(HTML, "text/html")

    def do_POST(self):
        if not self.matches() or self.headers.get("Origin") != "http://" + self.server.addr:
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size < 2048:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not valid(data):
                raise ValueError()
        except (ValueError, RecursionError):
            return self.send_error(400)
        self.server.result = data
        self.reply(" · ".join(summary(data, self.server.machine, self.server.expected)), "text/plain")


def summary(data, machine, expected):
    checks = evaluate(data, machine, expected)
    problems = "、".join(k for k, v in checks.items() if not v)
    extra = []
    if data["limited"]:
        extra.append(f"检测服务限流 {data['limited']}/2")
    if data["source"] == "trace":
        extra.append("Claude 域名实测仅核对 IP，不替代 Baga 的国家与时区")
    return extra + [f"独立复核 {sum(list(checks.values())[:12])}/12",
            "出口符合二号" if checks["实际出口为二号"] else ("实际 IP 不符" if data["ip"] else "未取得 IP"),
            "未通过或未知：" + problems if problems else "全部符合",
            "出口时区 " + (data["tz"] or "未知"), "网页时区 " + data["zone"]]


def run():
    state = r.load()
    pid = live(state["port"])
    machine = system()
    with http.server.HTTPServer((r.LOCAL, 0), Sample) as server:
        server.addr = f"{r.LOCAL}:{server.server_port}"
        server.path = "/" + secrets.token_hex(16)
        server.expected, server.machine = state["expected"], machine
        server.result, server.timeout = None, 1
        sp.run(["/usr/bin/open", "-a", str(APP), "http://" + server.addr + server.path], check=True)
        deadline = time.monotonic() + 35
        while server.result is None and time.monotonic() < deadline:
            server.handle_request()
        r.require(server.result is not None, "未收到 B 的回报，不能确认验收。")
        r.require(live(state["port"]) == pid, "检测期间 B 已重启，请重新检测。")
        print(" · ".join(summary(server.result, machine, state["expected"])))
        r.require(all(evaluate(server.result, machine, state["expected"]).values()),
                  "当前身份未通过。请核对定位服务、独立代理和时区，回到 CCBaga 重新实测。")
        print("请在 CCBaga 的原生实测页复核身份联动与结果回传。")

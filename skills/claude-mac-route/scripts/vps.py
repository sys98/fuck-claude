"""仅供新建独占 Debian VPS。默认只做离线计划，不连接任何主机。"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import socket
import subprocess as sp
import sys

BASE = Path("/etc/claude-exit")
UNITS = Path("/etc/systemd/system")
NAMES = ("claude-exit.service", "claude-sub.service", "claude-renew.service", "claude-renew.timer")


def render(ip, port, certbot):
    password, path = secrets.token_urlsafe(32), secrets.token_hex(32)
    client = {"name": "Dedicated", "type": "ss", "server": ip, "port": port,
              "cipher": "aes-256-gcm", "password": password, "udp": False}
    server = dict(server="0.0.0.0", server_port=port, method=client["cipher"],
                  password=password, timeout=300, mode="tcp_only")
    cert = f"/etc/letsencrypt/live/{ip}"
    nginx = f"""pid /run/claude-sub/nginx.pid;
error_log /dev/null crit;
events {{}}
http {{
  access_log off;
  server {{
    listen 443 ssl;
    ssl_certificate {cert}/fullchain.pem;
    ssl_certificate_key {cert}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    add_header Cache-Control "private, no-store" always;
    location = /{path} {{
      default_type application/json;
      return 200 '{json.dumps({"proxies": [client]})}';
    }}
    location / {{return 404;}}
  }}
}}
"""
    return {"server.json": json.dumps(server), "sub.conf": nginx,
            "private-url": f"https://{ip}/{path}\n",
            NAMES[0]: """[Unit]
Description=Dedicated TCP exit
After=network-online.target
[Service]
DynamicUser=yes
LoadCredential=server.json:/etc/claude-exit/server.json
ExecStart=/usr/bin/ss-server -c %d/server.json
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
Restart=on-failure
[Install]
WantedBy=multi-user.target
""",
            NAMES[1]: """[Unit]
Description=Private subscription HTTPS
After=network-online.target
[Service]
RuntimeDirectory=claude-sub
ExecStartPre=/usr/sbin/nginx -t -c /etc/claude-exit/sub.conf
ExecStart=/usr/sbin/nginx -c /etc/claude-exit/sub.conf -g 'daemon off;'
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure
PrivateTmp=true
NoNewPrivileges=true
[Install]
WantedBy=multi-user.target
""",
            NAMES[2]: f"""[Unit]
Description=Renew dedicated IP certificate
After=network-online.target
[Service]
Type=oneshot
ExecStart={certbot} renew --cert-name {ip} --quiet
ExecStartPost=/usr/bin/systemctl reload claude-sub.service
""",
            NAMES[3]: """[Unit]
Description=Check short-lived certificate twice daily
[Timer]
OnCalendar=*-*-* 03,15:00:00
RandomizedDelaySec=900
Persistent=true
[Install]
WantedBy=timers.target
"""}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def deploy(ip, port):
    check(platform.system() == "Linux" and os.getuid() == 0 and Path("/etc/debian_version").exists()
          and Path("/run/systemd/system").is_dir(), "仅支持使用 systemd 的空白 Debian 服务器。")
    check(not os.path.lexists(BASE) and not any(os.path.lexists(UNITS / n) for n in NAMES)
          and not Path("/etc/letsencrypt/live", ip).exists(), "已有配置或证书，停止。")
    for name in ("/usr/bin/ss-server", "/usr/sbin/nginx", "/usr/bin/systemctl"):
        check(os.access(name, os.X_OK), "缺少 " + name)
    for p in (80, 443, port):
        with socket.socket() as s:
            s.bind(("0.0.0.0", p))
    cb = shutil.which("certbot")
    check(cb in ("/usr/bin/certbot", "/snap/bin/certbot", "/usr/local/bin/certbot",
                 "/opt/certbot/bin/certbot"), "找不到受支持路径中的 Certbot。")
    version = re.search(r"(\d+)\.(\d+)", sp.check_output([cb, "--version"], text=True))
    check(version and tuple(map(int, version.groups())) >= (5, 4), "需要 Certbot 5.4+。")
    check(sys.stdin.isatty() and input("已确认是新机、授权部署并了解 IP 将公开到证书日志？输入 DEPLOY > ") == "DEPLOY",
          "已取消。")
    sp.run([cb, "certonly", "--standalone", "--preferred-profile", "shortlived",
            "--ip-address", ip, "--cert-name", ip], check=True)
    check(Path("/etc/letsencrypt/live", ip, "fullchain.pem").exists(), "证书路径不符，停止。")
    os.umask(0o077)
    BASE.mkdir()
    start = [NAMES[0], NAMES[1], NAMES[3]]
    try:
        for name, data in render(ip, port, cb).items():
            target = (UNITS if name in NAMES else BASE) / name
            with target.open("x") as f:
                f.write(data)
            if name in NAMES:
                target.chmod(0o644)
        sp.run(["systemctl", "daemon-reload"], check=True)
        sp.run(["systemctl", "enable", "--now", *start], check=True)
        for name in start:
            sp.run(["systemctl", "is-active", "--quiet", name], check=True)
    except BaseException:
        sp.run(["systemctl", "disable", "--now", *start], check=False)
        print("已尝试停用新增服务。配置和证书保留，请按文档核对。")
        raise
    print("请由管理员在服务器私密终端自行取用 /etc/claude-exit/private-url。勿发给助手。")
    print("仍需验证域外下载、二号出口及续签。")


def main():
    parser = argparse.ArgumentParser(description="新建独占 VPS。默认打印计划，绝不连接远端。")
    parser.add_argument("--port", type=int, default=18443)
    parser.add_argument("--deploy-on-server", action="store_true")
    args = parser.parse_args()
    check(1024 <= args.port <= 65535, "端口范围 1024–65535。")
    print("仅限空白 Debian 12/13。需要 ss-server、nginx、Certbot 5.4+ 及 systemd。")
    print(f"TCP {args.port} 为加密节点，443 为 HTTPS 订阅，80 仅签发和续期监听。")
    print("请先阅读 references/migration.md。已有二号直接复用，无须执行此脚本。")
    if args.deploy_on_server:
        ip = ipaddress.IPv4Address(input("本机独占公网 IPv4 > ").strip())
        check(ip.is_global and not ip.is_multicast, "需要公网 IPv4。")
        deploy(str(ip), args.port)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))
    except (OSError, ValueError, sp.SubprocessError, EOFError, KeyboardInterrupt):
        sys.exit("停止。请核对当前主机、端口、证书和服务状态，不要盲目重试。")

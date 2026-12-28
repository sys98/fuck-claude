"""为本机 Claude 单独启动一个仅监听回环地址的 mihomo。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import getpass
import ipaddress
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
import warnings
from urllib.parse import urlsplit

HOME = Path.home()
ROOT = HOME / "Library/Application Support/ClaudeMacRoute"
LABEL = "local.claude-mac-route"
ENTRY = HOME / ".local/opt/claude-mac-route/claude"
AGENTS = HOME / "Library/LaunchAgents"
GUI = f"gui/{os.getuid()}"
LOCAL = "127.0.0.1"
DOMAINS = ("claude.ai", "anthropic.com", "claude.com", "claudeusercontent.com", "claude.site")
PROTECTED = ("api.anthropic.com", "claude.ai", "claude.com")
DAILY = ("chatgpt.com", "www.cloudflare.com", "gitlab.com")
MARK = "claude-mac-route-v1"
QUIET = dict(stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def require(value, message):
    if not value:
        raise RuntimeError(message)


def write(path, data, mode=0o600):
    with path.open("xb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())
    path.chmod(mode)


def loopback(port, name):
    return dict(name=name, type="socks5", server=LOCAL, port=port, udp=False)


def config(port, daily, node, diagnostics=False):
    rules = ["NETWORK,UDP,REJECT"]
    if diagnostics:
        rules += ["DOMAIN,ipwho.is,ClaudeOnly", "DOMAIN,ipapi.co,ClaudeOnly"]
    rules += [f"DOMAIN-SUFFIX,{domain},ClaudeOnly" for domain in DOMAINS]
    return {"mixed-port": port, "allow-lan": False, "bind-address": LOCAL,
            "ipv6": False, "mode": "rule", "log-level": "silent",
            "find-process-mode": "off", "dns": {"enable": False},
            "tun": {"enable": False}, "proxies": [node, loopback(daily, "Daily")],
            "rules": rules + ["MATCH,Daily"]}


def parse_subscription(raw):
    # 仅导入一个节点，不接受订阅的规则、脚本、控制端口或分组。
    try:
        doc = json.loads(raw)
    except ValueError:
        ruby = shutil.which("ruby")
        require(ruby, "解析 YAML 需要 Ruby 和 Psych，也可选择本机 SOCKS5 方式。")
        result = sp.run([ruby, "-ryaml", "-rjson", "-e",
                         "print JSON.generate(YAML.safe_load(STDIN.read))"],
                        input=raw, capture_output=True, timeout=10)
        require(not result.returncode, "无法解析 YAML，请提供单节点 Clash 订阅。")
        doc = json.loads(result.stdout)
    nodes = doc.get("proxies") if isinstance(doc, dict) else None
    require(isinstance(nodes, list) and len(nodes) == 1 and isinstance(nodes[0], dict),
            "需要仅含一个 proxies 节点的 Clash 订阅，不自动选择多节点。")
    node = nodes[0]
    require(node.get("type") in ("ss", "trojan", "vmess", "vless", "hysteria2", "tuic", "socks5", "http")
            and isinstance(node.get("server"), str) and node["server"]
            and type(node.get("port")) is int and 0 < node["port"] < 65536,
            "该节点类型或地址不支持，可改用本机 SOCKS5。")
    require(not any(k in node for k in ("dialer-proxy", "plugin", "interface-name",
                                         "routing-mark", "private-key", "certificate"))
            and not node.get("skip-cert-verify"), "不接受链式、插件、外部证书或跳过证书验证的节点。")
    return dict(node, name="ClaudeOnly", udp=False)


def subscription():
    require(sys.stdin.isatty(), "请在本机交互终端隐藏输入订阅。")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            url = getpass.getpass("二号单节点 HTTPS 订阅（输入不可见）> ").strip()
        except getpass.GetPassWarning:
            raise RuntimeError("该终端无法隐藏输入，请在 Mac 终端中重试。") from None
    require(url.isascii() and all(32 < ord(c) < 127 and c not in '"\\' for c in url)
            and url.startswith("https://") and urlsplit(url).hostname
            and not urlsplit(url).username, "请使用有效的 HTTPS 订阅地址。")
    # URL 经标准输入传给 curl，不进命令行、历史或安装记录。
    res = sp.run(["/usr/bin/curl", "-qfs", "--proto", "=https", "--max-time", "25",
                  "--max-filesize", "1048576", "--config", "-"],
                 input=f'url = "{url}"\n'.encode(), capture_output=True)
    require(not res.returncode and 0 < len(res.stdout) <= 1048576,
            "无法安全下载订阅，请检查网络和证书，或使用本机 SOCKS5。")
    return parse_subscription(res.stdout)


def find_engine():
    for p in [shutil.which("mihomo"), "/Applications/Clash Verge.app/Contents/MacOS/verge-mihomo",
              "/opt/homebrew/bin/mihomo", "/usr/local/bin/mihomo"]:
        if p and os.access(p, os.X_OK):
            return str(Path(p).absolute())
    raise RuntimeError("请安装 Clash Verge Rev 或 mihomo。")


def find_cli():
    for p in [HOME / ".local/bin/claude", shutil.which("claude")]:
        if p and os.access(p, os.X_OK) and Path(p).resolve() != ENTRY.resolve():
            return str(Path(p).absolute())
    raise RuntimeError("请先安装官方 Claude Code CLI。")


def listening(port):
    try:
        with socket.create_connection((LOCAL, port), .4):
            return True
    except OSError:
        return False


def free_port():
    with socket.socket() as sock:
        sock.bind((LOCAL, 0))
        return sock.getsockname()[1]


def trace(host, port, proto="http"):
    p = sp.run(["/usr/bin/curl", "-qfs", "--max-time", "8", "--noproxy", "",
                "-x", f"{proto}://{LOCAL}:{port}", f"https://{host}/cdn-cgi/trace"],
               capture_output=True)
    if not p.returncode:
        for line in p.stdout.splitlines():
            if line.startswith(b"ip="):
                try:
                    return str(ipaddress.ip_address(line[3:].decode()))
                except ValueError:
                    return None
    return None


def ready(state):
    with ThreadPoolExecutor(2) as pool:
        return all(ip == state["expected"] for ip in pool.map(
            lambda h: trace(h, state["port"]), PROTECTED[:2]))


def verify(state):
    probes = [(h, state["port"], scheme) for h in PROTECTED + DAILY for scheme in ("http", "socks5h")]
    probes += [(h, state["daily"], "http") for h in DAILY]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda t: trace(*t), probes))
    passed = 0
    for (host, port, scheme), ip in zip(probes, results):
        ok = bool(ip) and ((host in PROTECTED) == (ip == state["expected"]))
        passed += int(ok)
        route = "无结果" if not ip else ("二号" if ip == state["expected"] else "非二号")
        print("✓" if ok else "×", host, scheme if port == state["port"] else "日常对照", route)
    print(f"出口检查 {passed}/{len(probes)}")
    return passed == len(probes)


def engine_args(binary, folder):
    return [binary, "-d", str(folder), "-f", str(folder / "route.json")]


def await_port(port, running):
    for _ in range(80):
        require(running(), "独立内核未能启动，请检查节点格式、内核和端口。")
        if listening(port):
            return
        time.sleep(.1)
    raise RuntimeError("等待本机端口超时。")


@contextmanager
def sandbox(binary, cfg):
    with tempfile.TemporaryDirectory(prefix="claude-route-") as folder:
        d = Path(folder)
        write(d / "route.json", json.dumps(cfg))
        p = sp.Popen(engine_args(binary, d), **QUIET)
        try:
            await_port(cfg["mixed-port"], lambda: p.poll() is None)
            yield
        finally:
            p.terminate()
            p.wait(timeout=5)


def validate_ports(port, daily, upstream):
    ports = [port, daily] + ([upstream] if upstream is not None else [])
    require(all(1 <= p <= 65535 for p in ports) and port >= 1024
            and len(set(ports)) == len(ports), "请使用不同的有效端口，守护端口须 ≥ 1024。")
    for p in ports[1:]:
        require(listening(p), f"本机上游 {p} 没有开启，请确认 SOCKS5 或混合端口。")
    with socket.socket() as s:
        s.bind((LOCAL, port))


def load():
    require(not ROOT.is_symlink() and (ROOT / "state.json").is_file(), "未安装。")
    state = json.loads((ROOT / "state.json").read_text())
    require(state.get("owner") == MARK, "目录归属不明，已停止。")
    return state


def launchctl(*args):
    return sp.run(["/bin/launchctl", *args], **QUIET).returncode == 0


def plist(label):
    return AGENTS / (label + ".plist")


def jobs(state):
    return {LABEL: dict(ProgramArguments=engine_args(state["engine"], ROOT),
                        KeepAlive=True, ThrottleInterval=5),
            LABEL + ".watch": dict(ProgramArguments=[state["python"], str(ROOT / "route.py"), "watch"],
                                   ProcessType="Background", StartInterval=60)}


def stop(label):
    target = GUI + "/" + label
    if launchctl("print", target):
        require(launchctl("bootout", target), f"无法停止 {label}，保留安装目录。")
        for _ in range(50):
            if not launchctl("print", target):
                return
            time.sleep(.1)
        raise RuntimeError("服务尚未退出，保留安装目录。")


def deploy(state, cfg):
    specs = jobs(state)
    for path in [ROOT, ENTRY.parent, *map(plist, specs)]:
        require(not os.path.lexists(path), f"已存在 {path}，未覆盖。")
    for label in specs:
        require(not launchctl("print", GUI + "/" + label), "已有同名服务，未覆盖。")
    AGENTS.mkdir(parents=True, exist_ok=True)
    ROOT.mkdir(parents=True, mode=0o700)
    created, active = [], []
    try:
        write(ROOT / "state.json", json.dumps(state))
        write(ROOT / "route.json", json.dumps(cfg))
        write(ROOT / "route.py", Path(__file__).read_bytes())
        for module in ("workstation.py", "browser_check.py", "reinstall.py", "location.swift", "diagnostics.py"):
            write(ROOT / module, Path(__file__).with_name(module).read_bytes())
        ENTRY.parent.mkdir(parents=True)
        import shlex
        write(ENTRY, "#!/bin/zsh -f\nexec " + shlex.join(
            [state["python"], str(ROOT / "route.py"), "cli"]) + ' "$@"\n', 0o700)
        created.append(ENTRY)
        for label, spec in specs.items():
            file = plist(label)
            write(file, plistlib.dumps(dict(Label=label, RunAtLoad=True, **spec)))
            created.append(file)
            require(launchctl("bootstrap", GUI, str(file)), f"无法加载 {label}。")
            active.append(label)
            if label == LABEL:
                await_port(state["port"], lambda: launchctl("print", GUI + "/" + LABEL))
                require(ready(state), "实际端口二号出口不符，撤销安装。")
        require(not state["cli"] or not sp.run([str(ENTRY), "--version"], **QUIET, timeout=20).returncode,
                "Claude Code 启动检查失败。")
    except BaseException:
        for label in reversed(active):
            stop(label)
        for path in reversed(created):
            path.unlink()
        if ENTRY in created:
            ENTRY.parent.rmdir()
        shutil.rmtree(ROOT)
        raise


def uninstall():
    state = load()
    labels = list(jobs(state))
    for label in labels:
        path = plist(label)
        if path.exists():
            require(not path.is_symlink() and plistlib.loads(path.read_bytes()).get("ProgramArguments")
                    == jobs(state)[label]["ProgramArguments"], "服务定义已改变，停止自动卸载。")
    for label in reversed(labels):
        stop(label)
        plist(label).unlink(missing_ok=True)
    ENTRY.unlink(missing_ok=True)
    if ENTRY.parent.exists() and not any(ENTRY.parent.iterdir()):
        ENTRY.parent.rmdir()
    if (ROOT / "workstation.py").exists():
        sys.dont_write_bytecode = True
        import workstation
        workstation.shortcuts(state, remove=True)
    if (ROOT / "clash-local.js").exists():
        saved = ROOT.with_name("ClaudeMacRoute-saved-" + str(time.time_ns()))
        saved.mkdir(mode=0o700)
        (ROOT / "clash-local.js").rename(saved / "clash-local.js")
        print("扩展保留在", saved)
    for name in ("workstation.py", "browser_check.py", "reinstall.py", "location.swift", "diagnostics.py", "shell-added", "route.json", "route.py", "cache.db", "watch.json", "watch.tmp", "state.json"):
        (ROOT / name).unlink(missing_ok=True)
    if not any(ROOT.iterdir()):
        ROOT.rmdir()
    else:
        print("保留目录内其他文件。")
    print("已卸载专属入口和两个服务。请确认订阅扩展、浏览器代理和自定义命令已恢复。")


def install(args):
    require(platform.system() == "Darwin" and os.getuid() != 0, "请使用 Mac 当前用户安装，不要 sudo。")
    if ROOT.exists() and not args.check_only:
        current = load()
        print("已经安装，保留现有配置。Orca 命令为", ENTRY)
        require(ENTRY.is_file() and all(launchctl("print", GUI + "/" + key) for key in jobs(current)),
                "原安装不完整或后台服务未运行，请检查登录项。")
        require(verify(current), "现有线路校验未通过。")
        return
    binary = find_engine()
    try:
        cli = find_cli()
    except RuntimeError:
        print("未找到 Claude Code，其他入口仍可使用。后续安装 CLI 后再验证命令。")
        cli = None
    daily = args.daily if args.daily is not None else int(input("日常 Clash 混合端口 [7980] > ") or "7980")
    upstream = args.upstream
    if not args.subscription and upstream is None:
        choice = input("有二号专用 SOCKS5 就输入端口，直接回车使用 HTTPS 订阅 > ").strip()
        upstream = int(choice) if choice else None
    if args.check_only:
        args.port = free_port()
    validate_ports(args.port, daily, upstream)
    expected = ipaddress.ip_address(args.expected or input("预期二号的公网出口 IPv4 > ").strip())
    require(expected.version == 4 and expected.is_global and not expected.is_multicast, "请输入公网 IPv4。")
    node = loopback(upstream, "ClaudeOnly") if upstream else subscription()
    state = dict(owner=MARK, engine=binary, cli=cli, python=sys.executable, expected=str(expected),
                 port=args.port, daily=daily, upstream=upstream, ccbaga=args.ccbaga)
    cfg = config(args.port, daily, node, args.ccbaga)
    test_port = free_port()
    print("正在使用隔离端口验证，尚未安装服务。")
    with sandbox(binary, {**cfg, "mixed-port": test_port}):
        require(verify(dict(state, port=test_port)), "出口验证失败，未安装。")
    if args.network:
        import diagnostics
        audit = {**cfg, "mixed-port": free_port(), "rules": ["NETWORK,UDP,REJECT", "MATCH,ClaudeOnly"]}
        with sandbox(binary, audit):
            diagnostics.compare(audit["mixed-port"], daily, str(expected))
    if args.check_only:
        print("临时验证结束，未安装服务。")
        return
    deploy(state, cfg)
    print("独立出口安装完成。终端与可选 Orca 智能体使用以下入口")
    print(ENTRY)
    print("其他智能体和系统代理未改动。")


def environment(port):
    proxy = f"http://{LOCAL}:{port}"
    env = os.environ.copy()
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"):
        env[key] = env[key.lower()] = "localhost,127.0.0.1,::1" if key == "NO_PROXY" else proxy
    return env


def desktop_pid():
    result = sp.run(["/usr/bin/pgrep", "-u", str(os.getuid()), "-x", "Claude"],
                    capture_output=True, text=True, timeout=5)
    if result.returncode == 1:
        return None
    pid = result.stdout.strip()
    require(result.returncode == 0 and pid.isdecimal(), "无法确定唯一的 Claude Desktop 主进程。")
    return pid


def desktop_check(state, wait=False):
    """只核对主进程启动选项与已打开的资料路径，不读网关配置和会话。"""
    deadline = time.monotonic() + (20 if wait else 0)
    base = HOME / "Library/Application Support"
    while True:
        pid = desktop_pid()
        if pid:
            args = sp.check_output(["/bin/ps", "-ww", "-p", pid, "-o", "command="],
                                   text=True, timeout=5)
            proxies = [x for x in args.split() if x.startswith("--proxy-server=")]
            require(args.startswith("/Applications/Claude.app/Contents/MacOS/Claude ")
                    and proxies == [f"--proxy-server=http://{LOCAL}:{state['port']}"],
                    "当前主进程未使用专用代理。保存工作后用 ⌘Q 退出，再从专用入口启动。")
            files = sp.check_output(["/usr/sbin/lsof", "-nP", "-Fn", "-p", pid],
                                    text=True, timeout=8).splitlines()
            require(not any(x.startswith(f"n{base}/Claude-3p/") for x in files),
                    "当前仍在使用第三方网关资料。请核对本地配置或组织策略。")
            if any(x.startswith(f"n{base}/Claude/") for x in files):
                require(ready(state), "专用端口的二号出口复测未通过。")
                require(desktop_pid() == pid, "检测期间主进程已变化，请重测。")
                print("标准 Claude 目录、主进程代理参数和二号出口已核对。登录界面与账号状态需另验。")
                return
        require(time.monotonic() < deadline, "未确认标准桌面进程及资料目录，请检查启动状态。")
        time.sleep(.5)


def check_running_clients(state):
    """线路探测不能替代实际客户端的启动检查。"""
    issues = []
    if state.get("ccbaga"):
        import browser_check
        running = sp.run(["/usr/bin/pgrep", "-f",
                          "^/Applications/CCBaga-B[.]app/Contents/MacOS/Chromium( |$)"], **QUIET)
        if running.returncode == 1:
            print("CCBaga-B 未运行，未验收。")
        else:
            try:
                pid = browser_check.live(state["port"])
                print("当前 CCBaga-B 进程", pid, "使用专用代理。实际 IP 和十二项请另做 browser-check。")
            except RuntimeError as exc:
                issues.append(str(exc))
    if desktop_pid():
        try:
            desktop_check(state)
        except RuntimeError as exc:
            issues.append(str(exc))
    else:
        print("Claude Desktop 未运行，未验收。")
    require(not issues, " ".join(issues))


def watch(state):
    # 每分钟本地检查。唤醒、换网、异常或每隔一小时才重新联网。
    import hashlib
    path = ROOT / "watch.json"
    try:
        old = json.loads(path.read_text())
    except (OSError, ValueError):
        old = {}
    data = b""
    for cmd in [["/sbin/route", "-n", "get", "default"], ["/usr/sbin/sysctl", "-n", "kern.waketime"]]:
        data += sp.run(cmd, capture_output=True, timeout=5).stdout
    now = int(time.time())
    network = hashlib.sha256(data).hexdigest()
    if (network != old.get("network") or not old.get("ok") or not listening(state["port"])
            or now - old.get("last", 0) > 100 or now - old.get("checked", 0) >= 3600):
        old.update(network=network, ok=ready(state), checked=now)
    old.update(last=now)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(old))
    tmp.replace(path)


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "install"
    if command == "cli":
        state = load()
        if sys.argv[2:] not in (["--version"], ["-v"], ["--help"], ["-h"]):
            require(ready(state), "二号出口未通过检查，已阻止启动。")
        cli = state["cli"] if state["cli"] and os.access(state["cli"], os.X_OK) else find_cli()
        os.execve(cli, [cli, *sys.argv[2:]], environment(state["port"]))
    os.umask(0o077)
    if command == "watch":
        return watch(load())
    parser = argparse.ArgumentParser(description="仅为本机 Claude 配置独立分流")
    actions = parser.add_subparsers(dest="action", required=True)
    p = actions.add_parser("install", help="安装或复检现有安装")
    p.add_argument("--network", action="store_true", help="额外对比二号与日常 DNS、IPv6")
    p.add_argument("--check-only", action="store_true", help="仅在临时端口验证，不安装")
    p.add_argument("--daily", type=int, help="日常 Clash 混合端口")
    p.add_argument("--port", type=int, default=17892, help="独立入口，默认 17892")
    p.add_argument("--expected", help="预期出口 IPv4")
    p.add_argument("--ccbaga", action="store_true", help="额外分流两个检测域名")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--subscription", action="store_true", help="本机隐藏输入单节点 HTTPS 订阅")
    source.add_argument("--upstream", type=int, help="已有的二号 SOCKS5 端口")
    for key, desc in [("doctor", "检查依赖"), ("verify", "复测分流"), ("desktop", "启动桌面版"),
                      ("desktop-check", "核对运行中的标准桌面版和二号出口"),
                      ("uninstall", "删除本工具安装的服务和本地节点")]:
        actions.add_parser(key, help=desc)
    args = parser.parse_args(sys.argv[1:] or ["install"])
    if args.action == "install":
        install(args)
    elif args.action == "doctor":
        print("系统", platform.system(), platform.machine(), "Python", platform.python_version())
        print("内核", find_engine())
        try:
            print("Claude Code", find_cli())
        except RuntimeError:
            print("未找到 Claude Code，桌面和浏览器模式可以独立运行。")
        print("Ruby", shutil.which("ruby") or "未找到，YAML 模式需要")
        print("Orca", "已安装" if Path("/Applications/Orca.app").exists() else "未检测到")
        print("本工具", "已安装" if ROOT.exists() else "未安装")
    elif args.action == "verify":
        state = load()
        print("Orca 命令", ENTRY)
        print("专用 HTTP 代理", environment(state["port"])["HTTPS_PROXY"])
        for label in jobs(state):
            require(launchctl("print", GUI + "/" + label), f"{label} 未加载。")
        passed = verify(state)
        check_running_clients(state)
        require(passed, "部分出口不符或无响应，请检查端口、订阅和网络。")
    elif args.action == "uninstall":
        uninstall()
    elif args.action == "desktop-check":
        desktop_check(load())
    elif args.action == "desktop":
        state = load()
        require(sp.run(["/usr/bin/pgrep", "-x", "Claude"], **QUIET).returncode == 1,
                "请保存工作并用 ⌘Q 完全退出 Claude。")
        require(ready(state), "二号出口未通过检查，已阻止启动。")
        env = environment(state["port"])
        argv = ["/usr/bin/open", "-a", "/Applications/Claude.app"]
        for key in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
            for name in (key, key.upper()):
                argv += ["--env", f"{name}={env[name]}"]
        sp.run(argv + ["--args", "--proxy-server=" + env["HTTPS_PROXY"],
                       "--proxy-bypass-list=localhost;127.0.0.1;[::1]", "--disable-quic",
                       "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"], check=True)
        desktop_check(state, wait=True)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, sp.SubprocessError, ValueError, EOFError, KeyboardInterrupt) as exc:
        # 解析错误、外部程序参数中可能含有敏感值。
        print(str(exc) if isinstance(exc, RuntimeError) else
              "已停止，请检查输入、依赖、目录权限或端口占用。", file=sys.stderr)
        sys.exit(1)

"""整机迁移向导。所有持久变更都由目标 Mac 的用户选择。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess as sp
import sys
import tempfile
sys.dont_write_bytecode = True
import route as r

DESK = r.HOME / "Desktop/Claude 本机保护 · Mac"
APPS = {
    "Clash Verge": ("clash-verge-rev", "https://github.com/clash-verge-rev/clash-verge-rev/releases/latest"),
    "Claude": ("claude", "https://claude.com/download"),
    "Claude Code": ("claude-code", "https://code.claude.com/docs/en/quickstart"),
    "CCBaga-A": (None, "https://github.com/liseami/CCBaga/releases/latest"),
    "CCBaga-B": (None, "https://github.com/liseami/CCBaga/releases/latest"),
    "Orca": (None, "https://orca.dev/"),
}
SCRIPTS = Path(__file__).resolve().parent


def yes(question):
    return input(question + " [y/N] ").strip().lower() in ("y", "yes", "是")


def available(name):
    if name == "Claude Code":
        try:
            r.find_cli()
            return True
        except RuntimeError:
            return False
    return (Path("/Applications") / (name + ".app")).is_dir()


def check_mac():
    print("Mac 环境核对 ·", platform.machine(), platform.mac_ver()[0])
    for app in APPS:
        print("✓" if available(app) else "· 未找到", app)
    for app in ("CCBaga-A", "CCBaga-B"):
        if available(app):
            bundle = Path("/Applications") / (app + ".app")
            with (bundle / "Contents/Info.plist").open("rb") as f:
                print(app, r.plistlib.load(f).get("CFBundleShortVersionString", "版本未知"))
    if (r.HOME / "Library/Application Support/Claude/Cache").is_symlink():
        print("发现桌面版缓存软链接。若 CCBaga 提示路径含链接，请核对保留策略，勿强删。")
    print("时区", str(Path("/etc/localtime").resolve()).split("/zoneinfo/")[-1])
    for label, key in [("地区", "AppleLocale"), ("语言顺序", "AppleLanguages")]:
        cmd = sp.run(["/usr/bin/defaults", "read", "-g", key], capture_output=True, text=True)
        print(label, " ".join(cmd.stdout.split()) if cmd.returncode == 0 else "请在系统设置核对")
    print("定位服务请在系统设置 → 隐私与安全性核对。浏览器定位权限与系统服务分开。")
    for name, port in [("日常候选", 7980), ("二号候选", 17891), ("保护入口候选", 17892)]:
        print(name, port, "端口已占用，不能据此判断出口" if r.listening(port) else "未监听")
    if (r.HOME / "Library/Application Support/ClaudeRouteGuard").exists():
        print("发现旧版 ClaudeRouteGuard。保留旧版，请勿在同一台 Mac 重复安装。")
    if r.ROOT.exists():
        print("本工具已经安装，可直接执行 verify。")


def ccbaga_download():
    r.require(platform.machine() == "arm64", "请先确认 CCBaga 提供适合本机的原生安装包。")
    api = "https://api.github.com/repos/liseami/CCBaga/releases/latest"
    result = sp.check_output(["/usr/bin/curl", "-qfsS", "--max-time", "20", api])
    assets = [a for a in json.loads(result)["assets"]
              if re.fullmatch(r"CCBaga-[0-9.]+-macos-arm64\.dmg", a["name"])]
    r.require(len(assets) == 1, "未找到唯一 macOS arm64 安装包，请打开官方发布页核对。")
    item = assets[0]
    url, digest = item["browser_download_url"], item.get("digest") or ""
    r.require(url.startswith("https://github.com/liseami/CCBaga/releases/download/") and
              re.fullmatch("sha256:[a-f0-9]{64}", digest), "发布信息缺少校验值，停止下载。")
    dest = r.HOME / "Downloads" / item["name"]
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        file = Path(tmp) / "release.dmg"
        sp.run(["/usr/bin/curl", "-qfL", "--proto", "=https", "--proto-redir", "=https",
                "--max-time", "900", "-o", str(file), url], check=True)
        h = hashlib.sha256()
        with file.open("rb") as f:
            for buf in iter(lambda: f.read(1024 * 1024), b""):
                h.update(buf)
        r.require("sha256:" + h.hexdigest() == digest, "校验不符，已丢弃下载。")
        os.link(file, dest)
    print("校验通过。请用 Finder 打开", dest, "将缺少的 A 和 B 拖入应用程序。保留系统安全检查。")


def apps():
    brew = shutil.which("brew")
    for app, (cask, url) in APPS.items():
        if available(app) or app.startswith("CCBaga"):
            continue
        if cask and brew:
            if yes(f"通过 Homebrew 安装缺少的 {app}？"):
                sp.run([brew, "install", "--cask", cask], check=True,
                       env=dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_INSTALL_CLEANUP="1"))
        elif yes(f"打开 {app} 官方下载页面？"):
            sp.run(["/usr/bin/open", url], check=True)
    if not all(available(a) for a in ("CCBaga-A", "CCBaga-B")):
        print("CCBaga 官方发布页", APPS["CCBaga-A"][1])
        if platform.machine() == "arm64" and yes("下载并校验官方 CCBaga 双应用安装包？"):
            ccbaga_download()


def preferences():
    for area, ref, note in [
        ("语言与地区", "com.apple.Localization-Settings.extension", "旧机为 English (US) 和 United States，可能需注销"),
        ("日期与时间", "com.apple.Date-Time-Settings.extension", "旧机为洛杉矶时区，按日历需求决定，留意自动时区"),
        ("定位服务", "com.apple.preference.security?Privacy_LocationServices", "旧机关，修改会影响地图和查找")]:
        if yes(f"{area} · {note}。打开系统设置供你核对？"):
            sp.run(["/usr/bin/open", "x-apple.systempreferences:" + ref], check=True)
            input("核对完毕按回车。")
    check_mac()


def extension(state, profile):
    r.require(profile.strip() and "\n" not in profile, "请提供明确的订阅名称。")
    name = "ClaudeMacRoute-Local"
    node = r.loopback(state["port"], name)
    rules = [f"DOMAIN-SUFFIX,{d},{name}" for d in r.DOMAINS]
    if state.get("ccbaga"):
        rules += [f"DOMAIN,{d},{name}" for d in ("ipwho.is", "ipapi.co")]
    return """// 仅用于指定订阅。已有 main 时只合并 claudeRoute 函数，避免覆盖已有逻辑。
function claudeRoute(config, profileName) {
  if (profileName !== %s) return config;
  const node = %s;
  const rules = %s;
  const proxies = config.proxies || [];
  const existing = proxies.find(p => p.name === node.name);
  if ((config["proxy-groups"] || []).some(p => p.name === node.name) ||
      (existing && ["server", "port", "type", "udp"].some(k => existing[k] !== node[k])))
    throw new Error("ClaudeMacRoute 名称冲突，停止合并");
  if (!existing) config.proxies = proxies.concat([node]);
  config.rules = rules.concat((config.rules || []).filter(x => !rules.includes(x)));
  return config;
}
function main(config, profileName) { return claudeRoute(config, profileName); }
""" % (json.dumps(profile), json.dumps(node), json.dumps(rules))


def extension_trial(port):
    """仅执行本仓库生成的测试代码，不读取用户订阅。"""
    engine = "/usr/bin/swift"
    r.require(os.path.isfile(engine) and sp.run(
        ["/usr/bin/xcrun", "--find", "swift"], **r.QUIET).returncode == 0,
        "扩展验收需要 Apple Command Line Tools。")
    swift = """
import Foundation
import JavaScriptCore
let ctx = JSContext()!
let code = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8)!
let value = ctx.evaluateScript(code)
guard ctx.exception == nil, let result = value?.toString() else {exit(1)}
print(result)
"""
    code = extension({"port": port, "ccbaga": True}, '测试"订阅') + """
(() => {
  const profile = '测试"订阅';
  const orig = {proxies:[{name:"First",type:"socks5",server:"127.0.0.1",port:1}],
    rules:["MATCH,First"],"proxy-groups":[],dns:{enable:false}};
  const before = JSON.stringify(orig);
  if (JSON.stringify(main(orig, "其他")) !== before) throw Error("other");
  const result = main(orig,profile);
  const current = JSON.stringify(result);
  if (JSON.stringify(main(result,profile)) !== current) throw Error("repeat");
  const conflict = JSON.parse(current);
  conflict.proxies[1].port=1;
  let rejected=false;
  try { main(conflict,profile); } catch(e) { rejected=true; }
  if (!rejected) throw Error("conflict");
  return current;
})()
"""
    proc = sp.run([engine, "-e", swift], input=code, text=True, capture_output=True, timeout=90)
    r.require(not proc.returncode, "Clash 扩展隔离验收失败，请检查 Swift 和 JavaScriptCore。")
    result = json.loads(proc.stdout)
    r.require(result["rules"][7:] == ["MATCH,First"] and len(result["proxies"]) == 2
              and result["proxies"][0] == dict(name="First", type="socks5", server=r.LOCAL, port=1),
              "原配置变更。")
    r.require(result["dns"] == {"enable": False} and result["proxy-groups"] == []
              and result["proxies"][1] == r.loopback(port, "ClaudeMacRoute-Local"), "扩展目标异常。")
    return result


def acceptance():
    import diagnostics as d
    check_mac()
    binary = r.find_engine()
    d.simulate()
    with d.upstream() as protected, d.upstream() as daily:
        port = r.free_port()
        cfg = r.config(port, daily.server_address[1], r.loopback(protected.server_address[1], "ClaudeOnly"), True)
        with r.sandbox(binary, cfg):
            edited = extension_trial(port)
            outer = r.free_port()
            edited["proxies"][0]["port"] = daily.server_address[1]
            outer_cfg = {**cfg, **edited, "mixed-port": outer}
            with r.sandbox(binary, outer_cfg):
                for host in (*r.PROTECTED, "ipwho.is", "ipapi.co", "api.ipwho.is",
                             "claude.ai.example.org", *r.DAILY):
                    protected.seen.clear()
                    daily.seen.clear()
                    a, b = (protected, daily) if host in (*r.PROTECTED, "ipwho.is", "ipapi.co") else (daily, protected)
                    r.require(not r.trace(host, outer) and host in a.seen and not b.seen,
                              f"{host} 的双内核分流不符。")
    print("隔离验收通过 · 指定订阅、原规则、重复应用、名称冲突、双内核与断线。")
    print("真实二号、应用代理设置与账号未验证。没有修改当前订阅或安装登录服务。")


def clash():
    state = r.load()
    r.require(r.ready(state), "保护入口未就绪。")
    profile = input("只作用于哪个 Clash Verge 订阅？输入完整且唯一的名称 > ")
    path = r.ROOT / "clash-local.js"
    data = extension(state, profile)
    if os.path.lexists(path):
        r.require(not path.is_symlink() and path.is_file() and path.read_bytes() == data.encode(),
                  "已存在不同扩展，请保存并移走原 clash-local.js 后再生成。")
    else:
        r.write(path, data)
    print("本机生成", path)
    print("在目标订阅的扩展脚本中应用。若已有 main，保留其逻辑，在返回前调用 claudeRoute。")
    print("使用规则模式。只重新激活目标订阅，核对其余规则原样保留，再执行 matrix。")


def matrix():
    state = r.load()
    probes = [(h, p, scheme) for h in r.PROTECTED + r.DAILY
              for p, scheme in ((state["port"], "http"), (state["port"], "socks5h"), (state["daily"], "http"))]
    with r.ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda t: r.trace(*t), probes))
    count = 0
    for (host, port, scheme), ip in zip(probes, results):
        ok = bool(ip) and ((host in r.PROTECTED) == (ip == state["expected"]))
        print("✓" if ok else "×", host, "原 Clash" if port == state["daily"] else scheme,
              "未获取" if not ip else "二号" if ip == state["expected"] else "非二号")
        count += int(ok)
    print("整机分流", count, "/ 18")
    r.require(count == 18, "请检查目标订阅名称、脚本生效状态和规则顺序。")


def shortcut_data(state):
    prefix = [state["python"], str(r.ROOT / "workstation.py")]
    tasks = {"启动 Claude Code": [str(r.ENTRY)],
             "启动 Claude Desktop": [state["python"], str(r.ROOT / "route.py"), "desktop"],
             "启动 CCBaga-A": prefix + ["browser"],
             "复测分流与断网保护": prefix + ["test"],
             "卸载并重装 Claude 两个客户端": [state["python"], str(r.ROOT / "reinstall.py"), "--apply", "--reset-data"],
             "关闭本机定位服务": ["/usr/bin/swift", str(r.ROOT / "location.swift"), "--off"],
             "核验当前 Baga 身份": prefix + ["browser-check"],
             "检测 DNS 和 IPv6": prefix + ["network"],
             "检测 WebRTC": prefix + ["rtc"],
             "整机分流检查": prefix + ["matrix"]}
    return {DESK / (k + ".command"): '#!/bin/zsh -f\n' + shlex.join(v) +
            '\nresult=$?\nread -r "?按回车关闭。"\nexit "$result"\n' for k, v in tasks.items()}


def shortcuts(state, remove=False):
    files = shortcut_data(state)
    if remove:
        if DESK.is_symlink() or not DESK.is_dir():
            return
        for path, data in files.items():
            if not path.is_symlink() and path.is_file() and path.read_bytes() == data.encode():
                path.unlink()
        if DESK.is_dir() and not DESK.is_symlink() and not any(DESK.iterdir()):
            DESK.rmdir()
        return
    r.require((r.ROOT / "workstation.py").is_file(), "原安装缺少向导，按指南升级。")
    r.require(not DESK.is_symlink(), "桌面目录是链接，未写入。")
    DESK.mkdir(exist_ok=True)
    for path, data in files.items():
        if not os.path.lexists(path):
            r.write(path, data, 0o700)
        elif path.is_symlink() or not path.is_file() or path.read_bytes() != data.encode():
            print("保留同名文件", path.name)
    print("可从桌面打开", DESK)


def browser():
    state = r.load()
    r.require(r.ready(state), "保护入口未就绪。")
    r.require(available("CCBaga-A") and available("CCBaga-B"), "需要同时安装 A、B。")
    print("由 A 启动 B。记录原代理，在 B 的代理设置选 HTTP，然后填写", r.LOCAL, state["port"])
    print("每个身份（包括空身份）独立保存代理。切换后须核对当前身份，保存工作后通过 A 正常重启 B，再重新实测。")
    if not state.get("ccbaga"):
        print("当前没有启用两个检测域名例外，出口检测网站会走日常线路。")
    sp.run(["/usr/bin/open", "-a", "/Applications/CCBaga-A.app"], check=True)


def terminal(state):
    r.require(available("Claude Code"), "请先安装 Claude Code。")
    r.require(r.ready(state), "保护入口未就绪。")
    line = 'if [[ -x "$HOME/.local/opt/claude-mac-route/claude" ]] && (( ! $+functions[claude] && ! $+aliases[claude] )); then function claude { "$HOME/.local/opt/claude-mac-route/claude" "$@"; }; fi # ClaudeMacRoute'
    print("仅当没有同名函数或别名时生效。卸载后该行不执行，可手动移除。")
    rc = r.HOME / ".zshrc"
    flag = r.ROOT / "shell-added"
    r.require(not rc.is_symlink() and (not rc.exists() or rc.is_file()), "请在自定义 Shell 配置中手动设置入口。")
    if flag.exists():
        print("已追加过，请新开终端检查。")
        return
    if yes("在 ~/.zshrc 末尾追加一条带 ClaudeMacRoute 标记的命令？"):
        with rc.open("a") as f:
            f.write("\n" + line + "\n")
        r.write(flag, "1")
        print("请新开终端用 whence -w claude 核对。若已有同名函数请单独检查。")


def wizard():
    check_mac()
    if (r.HOME / "Library/Application Support/ClaudeRouteGuard").exists() and not r.ROOT.exists():
        print("旧版正在使用独立目录。本向导只在新 Mac 部署，可运行 simulate 或 install --check-only。")
        return
    if available("Claude") or available("Claude Code") or (r.HOME / ".local/share/claude").exists():
        reinstall = [sys.executable, str(SCRIPTS / "reinstall.py")]
        sp.run(reinstall, check=True)
        if yes("卸载已有 Claude 桌面版和 CLI，再重新安装两者？"):
            reset = yes("还要移走旧登录、历史、配置及缓存？将需要重新登录。")
            sp.run(reinstall + ["--apply"] + (["--reset-data"] if reset else []), check=True)
    if yes("检查并按需安装缺少的应用？"):
        apps()
    if yes("逐项核对时区、语言、地区和定位？"):
        preferences()
    if yes("关闭整台 Mac 的定位服务？会影响地图和「查找」"):
        sp.run(["/usr/bin/swift", str(SCRIPTS / "location.swift"), "--off"], check=True)
    if not r.ROOT.exists():
        if not yes("确保日常订阅已运行。现在配置独立出口和两个登录服务？"):
            print("可以稍后重新运行向导。")
            return
        cmd = [sys.executable, str(SCRIPTS / "route.py"), "install"]
        if yes("CCBaga 的 ipwho.is 和 ipapi.co 检测请求也走二号？"):
            cmd.append("--ccbaga")
        if yes("使用临时端口对比二号与日常 DNS、IPv6（访问 ip-api.com 和 ipify.org）？"):
            cmd.append("--network")
        sp.run(cmd, check=True)
    state = r.load()
    r.require(r.ready(state), "请先排查二号出口。")
    r.require((r.ROOT / "workstation.py").exists(), "发现旧版安装。请先按迁移手册的升级步骤操作。")
    if yes("创建桌面启动和检测工具？"):
        shortcuts(state)
    if yes("为一个指定的 Clash 订阅生成独立扩展？"):
        clash()
    print("终端入口", r.ENTRY)
    if available("Claude Code") and yes("需要给新开 zsh 终端配置 claude 命令？"):
        terminal(state)
    verify_browser = yes("接入 CCBaga-A/B 并验收当前身份？")
    if verify_browser:
        browser()
        input("在当前身份保存代理并正常重启 B，待核验页打开后按回车。")
        check_browser()
    print("桌面版请用专用启动器。Orca 可选，设置 → 智能体 → Claude → 命令填", r.ENTRY)
    print("保留模型、权限和其他智能体。重开设置确认路径，新建会话后自行登录。")
    if yes("现在运行分流和本机断线模拟？"):
        tests()


def check_browser():
    import browser_check
    browser_check.run()


def tests():
    import diagnostics
    diagnostics.simulate()
    r.require(r.verify(r.load()), "分流未通过。")
    print("上述只验证代理入口。使用 CCBaga 时请另跑 browser-check，并检查原生实测页。")


def main():
    import diagnostics
    actions = dict(accept=acceptance, wizard=wizard, inventory=check_mac, apps=apps, preferences=preferences,
                   clash=clash, matrix=matrix, shortcuts=lambda: shortcuts(r.load()),
                   terminal=lambda: terminal(r.load()), browser=browser, network=diagnostics.network, rtc=diagnostics.rtc,
                   simulate=diagnostics.simulate, test=tests)
    actions["browser-check"] = check_browser
    parser = argparse.ArgumentParser(description="Mac 整机向导与独立诊断")
    parser.add_argument("action", choices=actions)
    args = parser.parse_args()
    actions[args.action]()


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (ValueError, OSError, sp.SubprocessError, EOFError, KeyboardInterrupt):
        sys.exit("步骤已停止，请检查应用、网络和目录权限。已完成的步骤保留，可重新运行。")

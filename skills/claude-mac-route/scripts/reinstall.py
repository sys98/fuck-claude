"""只在用户本机显式请求时，先卸载再重装 Claude Desktop 和 Claude Code。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import sys
import tempfile
from datetime import datetime
from urllib.parse import urlsplit

import route as r

HOME = Path.home()
APP = Path("/Applications/Claude.app")
LINK = HOME / ".local/bin/claude"
NATIVE = HOME / ".local/share/claude"
BASE = "https://downloads.claude.ai/"
PKG = "@anthropic-ai/claude-code"
TAGS = ("claude", "claude-code", "claude-code@latest")
GATEWAY = tuple(f"Library/{folder}/Claude-3p" for folder in
                ("Application Support", "Logs", "Caches", "HTTPStorages", "WebKit"))
DATA = (".claude", ".claude.json", ".claude.json.backup", ".config/claude",
        ".cache/claude", ".local/state/claude", "Library/Application Support/Claude",
        "Library/Caches/claude-cli-nodejs", "Library/Logs/Claude",
        "Library/Caches/com.anthropic.claudefordesktop",
        "Library/Caches/com.anthropic.claudefordesktop.ShipIt",
        "Library/HTTPStorages/com.anthropic.claudefordesktop",
        "Library/Preferences/com.anthropic.claudefordesktop.plist",
        "Library/Saved Application State/com.anthropic.claudefordesktop.savedState",
        "Library/WebKit/com.anthropic.claudefordesktop",
        "Library/Application Support/com.anthropic.claudefordesktop") + GATEWAY


def data_paths():
    return [HOME / x for x in DATA] + list(HOME.glob(".claude.json.backup.*"))


def cli_bins():
    candidates = [Path(d) / "claude" for d in os.get_exec_path() if d]
    return list(dict.fromkeys(p for p in candidates + [LINK] if p.is_file()
                              and p.resolve() != r.ENTRY.resolve()))


def check_identity(path, desktop):
    bundle = "com.anthropic.claudefordesktop" if desktop else "com.anthropic.claude-code"
    req = f'anchor apple generic and identifier "{bundle}" and certificate leaf[subject.OU] = "Q6L2SF6YDW"'
    result = sp.run(["/usr/bin/codesign", "--verify", "--strict", "-R=" + req, str(path)],
                    capture_output=True)
    r.require(not result.returncode, "Claude 签名或发布方不符合预期，已停止。")


def inspect():
    brew, npm = shutil.which("brew"), shutil.which("npm")
    installed, package = [], None
    if brew:
        names = sp.check_output([brew, "list", "--cask", "-1"], text=True).splitlines()
        installed = [name for name in TAGS if name in names]
    if npm:
        prefix = Path(sp.check_output([npm, "root", "-g"], text=True).strip()) / PKG
        if prefix.is_dir():
            package = prefix.resolve()
    bins = cli_bins()
    native = LINK.is_symlink() and LINK.resolve().parent == (NATIVE / "versions").resolve()
    desktop = [p for p in (APP, HOME / "Applications/Claude.app") if p.exists()]
    print("桌面版", len(desktop), "处；CLI 入口", len(bins), "处；原生版本目录", NATIVE.is_dir())
    print("Homebrew", ", ".join(installed) or "未检出", "· npm 全局安装", bool(package))
    print("可选重置的本地数据项", sum(os.path.lexists(p) for p in data_paths()))
    if any(os.path.lexists(HOME / name) for name in GATEWAY):
        print("存在 Claude-3p 本地资料。仅恢复官方登录可用 --apply --reset-gateway。")
    unknown = []
    for p in bins:
        resolved = p.resolve()
        if p == LINK and native:
            continue
        if package and package in resolved.parents:
            continue
        if any("/Caskroom/" + k + "/" in str(resolved) for k in installed if k != "claude"):
            continue
        unknown.append(p)
    if unknown:
        print("未知来源的 CLI 入口，需单独确认数量", len(unknown))
    return installed, package, desktop, unknown


def download(url, dest=None):
    u = urlsplit(url)
    r.require(url.startswith(BASE) and u.netloc == "downloads.claude.ai", "下载来源不符。")
    cmd = ["/usr/bin/curl", "-qfsSL", "--proto", "=https", "--proto-redir", "=https",
           "--max-time", "1200" if dest else "30", "--retry", "2"]
    if r.ROOT.exists():
        state = r.load()
        cmd.extend(["--noproxy", "", "-x", "http://127.0.0.1:" + str(state["port"])])
    if dest:
        cmd.extend(["-o", str(dest)])
    return sp.check_output([*cmd, url])


def stage(folder):
    index = json.loads(download(BASE + "releases/darwin/universal/RELEASES.json"))
    version = index["currentRelease"]
    urls = [v["updateTo"]["url"] for v in index["releases"] if v["version"] == version]
    r.require(len(urls) == 1 and urls[0].endswith(".zip"), "无法确定桌面版发行包。")
    code = BASE + "claude-code-releases/"
    version = download(code + "latest").decode().strip()
    r.require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version), "无法确定 CLI 版本。")
    arch = {"arm64": "darwin-arm64", "x86_64": "darwin-x64"}[platform.machine()]
    meta = json.loads(download(code + version + "/manifest.json"))["platforms"][arch]
    binary = folder / "claude"
    download(code + version + "/" + arch + "/claude", binary)
    h = hashlib.sha256()
    with binary.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    r.require(h.hexdigest() == meta["checksum"], "CLI 完整性校验失败，原安装未改。")
    binary.chmod(0o755)
    check_identity(binary, False)
    archive = folder / "Desktop.zip"
    download(urls[0], archive)
    sp.run(["/usr/bin/ditto", "-x", "-k", str(archive), str(folder / "Desktop")], check=True)
    desktop = folder / "Desktop/Claude.app"
    r.require(not desktop.is_symlink() and desktop.is_dir(), "桌面版安装包结构异常。")
    check_identity(desktop, True)
    return desktop, binary, version


def active():
    names = sp.check_output(["/bin/ps", "-axo", "comm="], text=True).splitlines()
    return any("/Claude.app/Contents/" in n or "/.local/share/claude/versions/" in n
               or Path(n.strip()).name in {"claude", "Claude", "requirement-french"}
               or "/CCBaga-B.app/Contents/" in n for n in names)


def move_out(paths, backup):
    """同卷改名，不读文件内容，不跟随软链接。"""
    moved = []
    try:
        for i, p in enumerate(paths):
            if not os.path.lexists(p):
                continue
            dest = backup / f"{i:02d}-{p.name}"
            r.require(not os.path.lexists(dest), "备份路径冲突。")
            p.rename(dest)
            moved.append((p, dest))
    except BaseException:
        restore(moved)
        raise
    return moved


def restore(moved):
    for original, saved in reversed(moved):
        if not os.path.lexists(original):
            saved.rename(original)


def private_backup(paths, suffix=""):
    base = HOME / "Library/Application Support/ClaudeReinstallBackup"
    r.require(base.resolve() == base and not base.is_symlink(), "恢复目录不安全。")
    base.mkdir(exist_ok=True, mode=0o700)
    r.require(base.stat().st_uid == os.getuid() and not base.stat().st_mode & 0o022,
              "恢复目录所有者或权限异常。")
    r.require(all(p.lstat().st_dev == base.stat().st_dev for p in paths if os.path.lexists(p)),
              "恢复路径跨卷，不复制身份或凭据。")
    backup = base / (datetime.now().strftime("%Y%m%d-%H%M%S") + suffix)
    backup.mkdir(mode=0o700)
    print("本机恢复目录", backup)
    # 编号保持原路径顺序，区分多个同名 Claude-3p 目录。
    for i, p in enumerate(paths):
        if os.path.lexists(p):
            print(f"{i:02d}-{p.name}", "←", p)
    return backup


def reset_gateway():
    paths = [HOME / name for name in GATEWAY]
    present = [p for p in paths if os.path.lexists(p)]
    if not present:
        print("没有 Claude-3p 本地资料。如仍显示网关，请检查组织策略。")
        return
    for p in present:
        r.require(p.resolve() == p and not p.is_symlink() and p.is_dir()
                  and p.stat().st_uid == os.getuid() and os.access(p.parent, os.W_OK),
                  "第三方目录重定向、类型或权限异常，未移动。")
    backup = private_backup(paths, "-gateway")
    r.require(not desktop_active(), "请先保存工作并完全退出 Claude Desktop。")
    moved = move_out(paths, backup)
    r.require(len(moved) == len(present) and not any(os.path.lexists(p) for p in paths),
              "资料发生变化，请核对恢复目录和运行进程。")
    print("已移走本地第三方资料。请通过专用入口启动，再执行 desktop-check 并查看登录页。")


def desktop_active():
    names = sp.check_output(["/bin/ps", "-axo", "comm="], text=True).splitlines()
    return any("/Claude.app/Contents/" in n or Path(n.strip()).name == "Claude" for n in names)


def apply(plan, clean, staged):
    installed, package, desktop, unknown = plan
    app, binary, version = staged
    r.require(not unknown and not active(), "存在未知入口或 Claude、CCBaga 仍在运行，未开始卸载。")
    paths = [*desktop, LINK, NATIVE] + (data_paths() if clean else [])
    paths = list(dict.fromkeys(paths))
    for path in paths:
        if not os.path.lexists(path):
            continue
        r.require(not path.is_symlink() or path == LINK, "存在软链接，已停止，未跟随链接。")
        r.require(path.parent.resolve() == path.parent and os.access(path.parent, os.W_OK),
                  "路径重定向或不可写，停止。")
    for path in desktop:
        check_identity(path, True)
    if LINK.is_symlink():
        r.require(LINK.resolve().parent == (NATIVE / "versions").resolve()
                  or (package and package in LINK.resolve().parents),
                  "CLI 入口指向其他安装，未覆盖。")
    if LINK.is_file() and not LINK.is_symlink():
        raise RuntimeError("原生 CLI 路径是独立文件，未覆盖。")
    r.require(not os.path.lexists(LINK) or LINK.exists(), "发现失效链接，请单独检查。")
    r.require(not LINK.parent.is_symlink() and not NATIVE.parent.is_symlink()
              and LINK.parent.resolve() == LINK.parent and NATIVE.parent.resolve() == NATIVE.parent,
              "原生 CLI 安装位置经过重定向，请单独确认。")
    r.require(os.access(APP.parent, os.W_OK), "应用程序目录不可写。")
    backup = private_backup(paths)
    r.require(app.stat().st_dev == APP.parent.stat().st_dev, "安装目录跨卷，请手动安装。")
    if installed:
        sp.run([shutil.which("brew"), "uninstall", "--cask", *installed], check=True,
               env=dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_INSTALL_CLEANUP="1"))
    if package:
        sp.run([shutil.which("npm"), "uninstall", "-g", "--ignore-scripts", PKG], check=True)
    r.require(not active(), "检测到新进程，请退出后重新盘点。")
    moved = move_out(paths, backup)
    created = []
    try:
        r.require(not cli_bins() and not os.path.lexists(APP), "旧版尚有残留，停止安装。")
        print("已卸载已识别的旧桌面程序与 CLI，正在安装已校验的新版本。")
        app.rename(APP)
        created.append(APP)
        LINK.parent.mkdir(parents=True, exist_ok=True)
        (NATIVE / "versions").mkdir(parents=True)
        created.append(NATIVE)
        target = NATIVE / "versions" / version
        binary.rename(target)
        LINK.symlink_to(target)
        created.append(LINK)
        check_identity(APP, True)
        check_identity(target, False)
        result = sp.check_output([str(LINK), "--version"], text=True, timeout=18)
        r.require(version in result, "CLI 版本未通过。")
    except BaseException:
        for idx, item in enumerate(reversed(created)):
            item.rename(backup / f"failed-{idx}-{item.name}")
        restore(moved)
        raise
    print("桌面版签名与 CLI 版本核对通过", version)
    if clean:
        print("钥匙串、项目内文件、云端记录与原数据的私有恢复副本保留。")
    if r.ROOT.exists():
        print("请运行 verify 并检查专用入口。原安装来自包管理器时，需核对其启动路径。")


def main():
    parser = argparse.ArgumentParser(description="Claude Desktop 与 Code 重装，默认仅盘点")
    parser.add_argument("--apply", action="store_true", help="执行所选操作，须交互确认")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reset-data", action="store_true", help="重装并移走本机数据，含 Claude-3p")
    mode.add_argument("--reset-gateway", action="store_true", help="只移走 Claude-3p，不卸载客户端")
    args = parser.parse_args()
    os.umask(0o077)
    if args.reset_gateway:
        print("第三方资料目录数量", sum(os.path.lexists(HOME / n) for n in GATEWAY))
        if not args.apply:
            print("仅预览。")
            return
        r.require(platform.system() == "Darwin" and os.getuid() != 0 and sys.stdin.isatty(),
                  "请本人在 Mac 终端运行，不用 sudo。")
        r.require(not desktop_active(), "请先完全退出 Claude Desktop。")
        print("将移走 Claude-3p 本地配置、对话、工作区及日志，保留私有恢复副本。")
        r.require(input("确认请输入 RESET GATEWAY > ") == "RESET GATEWAY", "未执行。")
        reset_gateway()
        return
    plan = inspect()
    if not args.apply:
        print("仅预览。未卸载、安装或触碰数据。")
        return
    r.require(platform.system() == "Darwin" and os.getuid() != 0 and sys.stdin.isatty(),
              "请本人在 Mac 终端运行，不用 sudo。")
    r.require(not plan[3] and not active(), "请先退出 Claude、所有 CLI 会话、CCBaga-A/B，并核对未知入口。")
    r.require(not os.environ.get("CLAUDE_CONFIG_DIR"), "检测到自定义配置目录，请单独核对。")
    print("将移除上述程序并改为官方独立版本。包管理器卸载的程序需通过原包管理器恢复。")
    r.require(input("确认先卸载再重装，请输入 REINSTALL > ") == "REINSTALL", "未执行。")
    if args.reset_data:
        print("会移走本地登录状态、历史、工作区、插件、设置和缓存，含 Claude-3p 第三方资料。钥匙串和云端保留。")
        r.require(input("另确认移走本地资料，请输入 RESET DATA > ") == "RESET DATA", "未执行。")
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        staged = stage(Path(tmp))
        r.require(inspect() == plan, "等待期间安装状态变化，未开始卸载。")
        apply(plan, args.reset_data, staged)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, KeyError, sp.SubprocessError, EOFError, KeyboardInterrupt):
        sys.exit("操作中止。请重新盘点并检查本机恢复目录，不要重复卸载。")

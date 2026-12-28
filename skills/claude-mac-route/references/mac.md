# Mac 操作指南

## 运行入口

在技能目录执行 `python3 scripts/route.py`，仓库根目录可改用 `./setup.command`。向导与其他操作请看[完整流程](migration.md)。两者均支持 `doctor`、`install`、`verify`、`desktop`、`uninstall`。本机安装后也可运行：

```bash
python3 "$HOME/Library/Application Support/ClaudeMacRoute/route.py" verify
```

使用 macOS 当前登录用户，不要 sudo。需要 Python 3.9+ 和 mihomo。终端与 Orca 模式另需官方 Claude Code 命令。内核按 PATH、Clash Verge Rev 应用内置位置、Homebrew 常用目录查找。支持 Intel 与 Apple Silicon 的路径，具体可用性以本机 doctor 和启动测试为准。若双击找不到工具，改用终端。若使用 Python 虚拟环境，请选择长期保留的解释器，登录服务会记录其路径。

## 两种接入方式

- **已有二号 SOCKS5**。上游要在这台 Mac 的 127.0.0.1 上长期运行，只走二号且不自行回落。示例 `install --daily 7980 --upstream 17891`。一个普通 Clash 混合端口不能同时充当这两个上游。
- **只有订阅**。执行 `install --subscription`，在隐藏提示里粘贴直接返回单个节点的 HTTPS Clash YAML 或 JSON。要求顶层有 `proxies`，不接受跳转、整段 Base64、单节点分享 URI、跳过证书校验、外部插件和多节点。下载只在安装时进行。YAML 通过 Ruby Psych 安全解析。不支持的格式可在可信客户端单独建立二号本地 SOCKS5，再用上一种方式。
- **端口冲突**。默认入口 17892，也可用 `install --port 18892`。不要关闭旧服务腾端口。若已有本工具，重复 install 只验证旧配置。换节点前先执行 `install --check-only` 验证新输入，它不会替换现有配置。确认仍持有原订阅后再卸载、重装。
- **预期出口**。使用可信来源确认的固定公网 IPv4，不能根据本次探测结果自动填充。VPS 入口和实际 NAT 出口可能不同。若出口会轮换，本工具会因不匹配阻止启动。

## 范围与隐私

默认仅分流 claude.ai、anthropic.com、claude.com、claudeusercontent.com、claude.site 本身和各自子域。其他请求转给现有日常端口，继续遵守该端口已有规则。不会强制整个 Orca 或整台 Mac 走代理。客户端遵循 [Claude Code 的 HTTP 代理变量](https://code.claude.com/docs/en/network-config)，回环地址排除在外。不要给整个 Orca 设置代理变量。

独立 mihomo 的混合端口仅监听本机，不开 LAN、控制接口、TUN 或 DNS 服务。二号节点连接参数只保留在用户目录 `~/Library/Application Support/ClaudeMacRoute/route.json`，不要查看、提交或同步。订阅模式的临时检查也会短暂生成私有配置。系统备份可能包含这些文件。任何本机可连接回环端口的进程都可能使用该端口，公用 Mac 请评估这一点。

登录服务为 `local.claude-mac-route` 和 `local.claude-mac-route.watch`，启动文件在 `~/Library/LaunchAgents/`。每分钟比较默认路由和唤醒时间摘要，发生变化、较长暂停、上次失败或间隔一小时会重新检测。只记录检查时间、摘要和成功标记。查看最近复查结果可运行：

```bash
python3 -c 'import json,pathlib,datetime; s=json.loads((pathlib.Path.home()/"Library/Application Support/ClaudeMacRoute/watch.json").read_text()); print(datetime.datetime.fromtimestamp(s["checked"]),s["ok"])'
```

启动检查会请求 api.anthropic.com 和 claude.ai 的公开 trace 端点。验证还会访问 claude.com、chatgpt.com、www.cloudflare.com 和 gitlab.com。无需聊天或发送账号凭据。站点变更、TLS 失败或临时限流均可能造成无结果。不要通过关闭 TLS 校验解决。普通站点出现二号时，先核对日常订阅原有规则和上游端口。

## 可选客户端与本机偏好

- **Orca**。使用本机 Claude 智能体的命令栏，完整路径应以 `/.local/opt/claude-mac-route/claude` 结尾。保留原打开方式。若显示未登录，完成官方登录后在新会话中验证。不要把模型列表不可用直接归因于代理。
- **Claude Desktop**。安装官方桌面版，⌘Q 退出再运行 `desktop`。该入口为本次启动传入代理设置。应用升级后需复验，直接从 Dock 启动不在保证范围内。
- **CCBaga**。如果需要浏览器检测网站也走二号，安装时加 `--ccbaga`，仅额外匹配 ipwho.is、ipapi.co 两个精确主机名。记录 CCBaga-B 的原代理，按该版本的配置界面设置 HTTP 代理为 verify 输出的专用地址，通过 CCBaga-A 正常重启 B。运行环境核验，分别检查浏览器与系统语言、时区、出口、定位授权。若没有代理设置入口，不直接改内部资料库。
- **DNS、IPv6、WebRTC**。独立内核禁用自身 IPv6 并拒绝 UDP，未关闭系统 IPv6。隔离测试能确认本地 SOCKS5 上游收到域名，无法证明整台机器的 DNS 路径。浏览器需另测 DNS 解析出口和 WebRTC 的公网候选地址。外部检测网站通常走日常线路，日常出口不能代表 Claude 专属请求。记录未验证项，勿将地区推断当成网络证据。
- **Mac 偏好**。需要复现旧机的系统偏好时，在「系统设置 → 通用 → 语言与地区」核对美式英语和美国地区，在「日期与时间」核对洛杉矶时区。定位服务位于「隐私与安全性」。这些是可选的全机偏好，会影响其他应用、日历和查找，须由设备主人决定。时区应按实际需要选择，工具不会伪造检测结果。

## 回滚

先退出使用专属入口的会话，恢复 Orca 和浏览器之前的设置，再运行 `uninstall`。只移除本工具的登录服务、独立入口和已知数据文件。自定义附加文件会保留。卸载不会恢复或改变 Mac 全局偏好，也不会删除另行安装的 Codex 技能。若启动时应用被移动或 Python 路径改变，可从仓库使用可用 Python 执行卸载后重装。

# 把 Claude 工作环境迁到另一台 Mac

从一台新 Mac 开始，依次核对系统偏好、准备应用、接入二号专属出口、保留日常 Clash 订阅、配置浏览器和各个客户端，最后做断线与出口验收。**可以只用 Claude Desktop、终端或 CCBaga，不需要安装 Orca。**

## 已经装了 Baga，先验收

在仓库目录执行 `./setup.command accept`。它会列出本机软件、时区和候选端口，用本机假上游、两个临时 mihomo 和 JavaScriptCore 实测分流与断线，不切换身份或改现有订阅。需要 Apple Command Line Tools 和 mihomo。缺少客户端将单列，不算作客户端已经就绪。**隔离测试通过不代表二号实际在线**，接入后另跑 verify 和 matrix。

## 桌面版提示 custom gateway

想恢复官方登录时可[单独移走 Claude-3p 资料](skills/claude-mac-route/references/migration.md#单独恢复官方登录)。先执行 `./setup.command reinstall --reset-gateway` 盘点。确认要同时移走第三方本地对话和设置后，用 ⌘Q 退出 Claude Desktop，再执行 `./setup.command reinstall --apply --reset-gateway`。保留 CLI 和标准资料。二号已配置时用 `./setup.command desktop` 启动，重启后用 `./setup.command desktop-check` 核对实际进程。登录状态另行确认。

## 旧机先卸载再重装

向导盘点后、配置网络前提供此步骤。先保存工作，退出 Claude Desktop、所有 Claude Code 会话与 CCBaga-A/B。可单独运行：

```bash
./setup.command reinstall                           # 仅盘点
./setup.command reinstall --apply                   # 重装两个程序，保留用户数据
./setup.command reinstall --apply --reset-data      # 重装并移走本地历史、设置和缓存
```

后两条二选一。完整重置需本人分别输入 `REINSTALL` 和 `RESET DATA`。先从官方源准备并验证安装包，再卸载旧程序，最后重新安装与验签。清理范围、恢复限制和登录残留见[迁移手册](skills/claude-mac-route/references/migration.md#旧客户端重装)。桌面重装入口默认请求完整重置，未确认不会执行。

## 复用已有二号

准备新 Mac 上正在运行的日常 Clash 混合端口、二号预期公网 IPv4，以及二号单节点 HTTPS 订阅。也可以用新机本地已有的专属 SOCKS5 端口代替订阅。旧 Mac 的 127.0.0.1 不能直接填到另一台机器。

需要 Git 和 Python 3.9+。全新 Mac 缺少开发工具时，先执行 `xcode-select --install` 并等它安装完成。然后在终端运行以下命令，或下载仓库后在 Finder 双击 `setup.command`。

```bash
git clone https://github.com/sys98/fuck-claude.git
cd fuck-claude
./setup.command wizard
```

每步都可以选择跳过。已有二号不需要 VPS 管理密码。订阅只在新机终端的隐藏提示输入，别发给 AI。日常订阅也只在自己的 Clash 客户端里导入。

| 环节 | 向导会做什么 | 需要你决定或核对 |
| --- | --- | --- |
| 旧机与新机 | 只读检查应用、系统偏好、候选端口、旧版保护服务 | 已有旧版的电脑不要重复安装 |
| 应用 | 可按项安装 Homebrew 应用、下载并校验 CCBaga 双应用包、打开缺失应用官网 | 完成图形安装、系统授权及登录 |
| Mac 偏好 | 显示旧机基线并逐项打开设置 | 是否沿用美式英语、美国地区、洛杉矶时区和关闭定位 |
| 二号上游 | 仅提取可信单节点或使用本机 SOCKS5，先在临时端口验收 | 确认预期出口、端口和两个检测域名例外 |
| 日常 Clash | 生成按订阅名限定的扩展脚本，其他规则保留 | 仅在目标订阅合并、保存并重新激活 |
| 本地保护 | 回环代理、登录自启、唤醒与换网复检、启动前核对二号 | 复核日常线路不走二号 |
| CCBaga-A / B | 从 A 启动，显示 B 的本机代理参数 | 在 B 中设置代理、正常重启并重新实测 |
| Claude Desktop | 生成独立桌面启动器 | 先 ⌘Q 完全退出旧进程，再通过入口打开 |
| Claude Code | 生成终端入口，可选择给 zsh 追加一行 | 新终端验证，保留现有函数和别名 |
| Orca（可选） | 打印本机 Claude 专属命令 | 只更改 Claude 命令，保留其他智能体 |
| 验收与恢复 | 生成十个桌面入口，分流、故障模拟、DNS、IPv6、WebRTC、卸载 | 分开验证客户端登录、真实使用与浏览器核验 |

**只有一台空白 VPS？** 先看[独立服务器分支](skills/claude-mac-route/references/migration.md#新建独占-vps)。它不会随 Mac 安装自动执行。已有 GoldCage、Docker、旧 VPS 与住宅链式代理均保持原状，不迁移账号、浏览器身份、Cookie、历史或密钥。

## 让助手执行整套流程

在仓库目录执行 `./setup.command skill`，新开 Codex 会话后发送以下内容。也可以直接让助手按仓库中的 [SKILL.md](skills/claude-mac-route/SKILL.md) 操作。

> 用 $claude-mac-route 迁移整台 Mac 的 Claude 环境。复用我已有的二号，先盘点系统、客户端和日常网络，逐项完成本机分流、CCBaga、桌面版、终端和可选 Orca，保留其他订阅。敏感信息我在本机输入。最后按验收清单列出通过、跳过和待实测项。

## 切换身份后必做

每个 CCBaga 身份独立保存浏览器代理，空身份也一样。用 `./setup.command browser-check` 从当前 B 内部再次核对网页、系统和真实出口。运行时会在 B 打开一次性本机测试页，通过 ipwho.is 或 ipapi.co 检测当前出口。若两站不可用，仅用 Claude 域名的公开 trace 辅助核实浏览器 IP，不能据此判定出口时区通过。结果只在内存中处理。以旧机的美国英语、洛杉矶时区为目标，独立核对十二项，并额外验证真实 IP 为二号。仍须看原生实测页的身份联动与回传。15/15 只代表代理入口可用。

定位总开关可用 `./setup.command location-status` 查询，确认要关闭整机定位时用 `./setup.command location-off`。已有辅助功能权限且能唯一识别开启状态的总开关时，尝试按一次。否则打开[系统定位设置](https://support.apple.com/guide/mac-help/mh35873/mac)等待手动操作。系统验证必须本人完成。会影响地图和「查找」，不会自动授予权限。

## 日常入口

```text
桌面 / Claude 本机保护 · Mac
├── 启动 Claude Desktop
├── 启动 Claude Code
├── 启动 CCBaga-A
├── 核验当前 Baga 身份
├── 关闭本机定位服务
├── 卸载并重装 Claude 两个客户端
├── 复测分流与断网保护
├── 整机分流检查
├── 检测 DNS 和 IPv6
└── 检测 WebRTC
```

在仓库内运行 `./setup.command --help` 查看命令。专用入口按域名匹配，普通站点交回日常规则。只有也应用订阅扩展时，已被原 Clash 接管的其他本机请求才会跟随该扩展。不会自动接管全机或改 TUN、系统代理。

- [完整迁移、验收、升级、回滚和服务器说明](skills/claude-mac-route/references/migration.md)
- [代理模式、后台复检、客户端和故障排查](skills/claude-mac-route/references/mac.md)
- [自动化测试](tests)可用 `python3 -m unittest discover -s tests -v` 运行。需本机 mihomo 和 Ruby。Clash 脚本测试使用 macOS 的 JavaScriptCore 和开发工具中的 Swift，无需 QuickJS。

仓库只提供工具。订阅模式在本机私有目录保存明文节点快照，不保存订阅 URL，不会自动拉取换密后的节点。安全边界是遵守代理的程序。直接从 Dock、独立子进程、远程工作区或其他代理启动要单独核验。

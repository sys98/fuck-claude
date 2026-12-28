# 在另一台 Mac 上使用 Claude 独立出口

让 Orca 的本机 **Claude Code** 走指定的二号出口。Codex、Gemini、其他应用和 Clash 订阅保留原设置。新 Mac 不需要 Docker、GoldCage 或 VPS 管理密码。

```text
Orca → Claude 命令 ──┐
专用终端入口 ────────┼→ 本机独立 mihomo ┬→ Claude / Anthropic 域名 → 二号
可选桌面版启动器 ────┘                 └→ 其他域名 → 原 Clash 规则
```

## 新 Mac 快速开始

准备好 **日常 Clash 的混合端口**、**二号公网出口 IPv4** 和 **仅含二号的 HTTPS Clash 订阅**。如果二号已经在本机提供独立 SOCKS5 端口，只需端口，无需订阅。端口和出口地址分别从本机客户端及服务商处确认。不要把旧 Mac 的 127.0.0.1 当成新 Mac 能访问的上游。

1. 在新 Mac 安装 [Orca](https://orca.dev/)、[Claude Code](https://code.claude.com/docs/en/quickstart) 和 [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev/releases)。启动日常订阅。需要 Git 和 Python 3.9+，缺少开发工具可先执行 `xcode-select --install`。YAML 订阅还需要 Ruby 和 Psych。
2. 在「终端」运行下方命令。已经下载过仓库时，进入原目录执行最后两行即可。

```bash
git clone https://github.com/sys98/fuck-claude.git
cd fuck-claude
./setup.command doctor
./setup.command install
```

3. 依次填写日常端口、二号本机端口（使用订阅就按回车）、二号预期出口。需要订阅时再在隐藏提示中粘贴。安装器会先用临时端口检查 15 项，再创建登录自启服务。**不要把订阅发给 AI、写到命令行或提交到 GitHub。**
4. 打开 **Orca → 设置 → 智能体 → Claude → 展开详情 → 命令**。记下原始命令，把命令栏替换成安装器最后打印的完整绝对路径。不要改参数、模型、权限、环境或其他智能体。关闭设置再打开确认。新建本机 Claude 聊天，按官方流程登录。已启动的旧进程不会自动切换。[Orca 命令说明](https://orca.dev/docs/agents/claude-code)
5. 在仓库目录运行 `./setup.command verify`。看到 **15/15** 表示测试时三组 Claude 域名经 HTTP 和 SOCKS5 出口符合预期，三个普通域名经两种协议和原 Clash 对照均不走二号。登录和真实对话要另行验收。

## 日常使用

| 需求 | 在仓库目录运行 |
| --- | --- |
| 打开 Orca 的 Claude | 直接在 Orca 新建 Claude 会话 |
| 终端使用 | `~/.local/opt/claude-mac-route/claude` |
| 桌面版 | 完全退出 Claude 后执行 `./setup.command desktop` |
| 复检 | `./setup.command verify` |
| 暂不安装，只测新线路 | `./setup.command install --check-only` |
| 指定现成的两个本地端口 | `./setup.command install --daily 7980 --upstream 17891`，端口仅为例 |
| 同时使用 CCBaga | 首次安装加 `--ccbaga`，再按[配置指南](skills/claude-mac-route/references/mac.md)设置浏览器 |
| 安装 Codex 技能 | `./setup.command skill`，开启新会话 |
| 运行隔离测试 | `python3 -m unittest discover -s tests -v` |

也可在 Finder 双击 `setup.command` 进入交互安装。服务与脚本安装在用户目录，关闭终端或移走仓库不影响已安装入口。裸命令 `claude`、Dock 图标和 Orca 远程工作区不受本工具管理。

## 交给另一台机器上的助手

安装技能后发送下面这句话。未安装技能时，也可以让助手阅读仓库里的 [SKILL.md](skills/claude-mac-route/SKILL.md)。

> 使用 $claude-mac-route 帮我配置这台 Mac。只让 Orca 的 Claude 走二号，保留其他订阅和智能体。先检查依赖，需要私密信息时让我在本地终端输入，最后验证分流并告诉我怎么恢复。

## 边界与恢复

- 二号不可用时，保护入口会阻止启动。独立内核的 Claude 规则没有日常或直连后备。保护覆盖遵守代理的请求，无法约束忽略代理的子进程、其他启动方式或第三方登录网页。已运行会话的复检不会强制结束进程。
- 订阅模式只取一次单节点快照。订阅 URL 不保存，节点连接参数以明文存入本机私有目录。该目录权限为 700，配置为 600。不要上传、同步或把该目录发给助手。仅使用自己信任的订阅。
- 卸载前退出受保护的 Claude 会话，把 Orca 命令恢复为之前的值（通常为 `claude`），恢复自己改过的浏览器代理，再执行 `./setup.command uninstall`。重新安装或换订阅也按此流程，先用 `--check-only` 检查新线路。重复安装默认只复检。
- [完整操作与排障](skills/claude-mac-route/references/mac.md)涵盖后台服务、端口冲突、DNS、IPv6、WebRTC、系统偏好及权限边界。

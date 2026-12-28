---
name: claude-mac-route
description: 在新 Mac 上部署、验证、排查或卸载 Claude Code 的独立代理出口，配置 Orca 的 Claude 命令，按需接入 Claude Desktop、CCBaga，保留其他智能体和日常 Clash 订阅。适用于迁移本机 Claude 分流、二号出口或测试断网保护。
---

# 迁移 Claude 专属出口

以本文件目录为工作目录，运行 `python3 scripts/route.py <操作>`。安装后的技能自带运行文件，不依赖仓库路径。缺少依赖、使用 CCBaga、系统偏好或回滚时查阅 [Mac 操作指南](references/mac.md)。

1. 辨别请求是只读诊断、全新部署还是替换。运行 `python3 scripts/route.py doctor`。已有安装先执行 `verify`。老版 ClaudeRouteGuard 和本工具目录不同，遇到旧端口被占用时保留原服务。不要自动卸载或重载 Clash。
2. 确认用户要的日常混合端口、二号固定公网 IPv4 和接入方式。凭据由用户在本机交互终端的隐藏提示输入。不要读凭据文件、聊天历史、订阅缓存、私钥或已有节点配置，不索取 SSH 密码，不在参数、日志或 Git 中保存链接。无人值守只能使用已知的本机二号 SOCKS5 端口。
3. 按用户范围执行 `install`。已有上游可传 `--daily <日常端口> --upstream <二号端口> --expected <出口IPv4>`。只测试时加 `--check-only`。仅明确要求检测域名也走二号时加 `--ccbaga`。不修改系统代理、TUN、Shell、默认智能体、定位设置、地区、订阅或 GoldCage。
4. 安装通过后，只编辑 Orca 设置中「智能体 → Claude → 命令」，使用安装器打印的绝对路径。保留原值用于恢复，不改参数和权限。若原值是用户自定义启动器，先确认替换影响。重新打开设置回读路径，验证该路径的 `--version`。无法操作 UI 时给出精确位置和路径，明确标记待完成。
5. 运行 `verify`，检查两个 LaunchAgent 与全部探测。仓库内可额外运行 `python3 -m unittest discover -s tests -v` 模拟上游拒绝。不要中断用户真实网络测试断线。若登录失效，区分账号与线路问题，交由用户登录。未经授权不代发消息或使用付费模型。
6. 分别报告安装、Orca 配置回读、出口实测、登录和对话状态。说明新会话生效，未实测项保持未验证。卸载时先恢复 Orca 原命令及可选浏览器代理，再执行 `uninstall`。不删除任何旧环境。

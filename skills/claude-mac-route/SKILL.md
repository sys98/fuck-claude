---
name: claude-mac-route
description: 迁移或维护 Mac 上的 Claude 工作环境，处理 Claude Desktop 自定义网关残留、恢复官方登录、重启后代理失效、二号 VPS、指定 Clash 订阅分流、Mac 系统偏好、CCBaga-A/B、Claude Code、Orca 和网络验收。
---

# Mac 工作环境迁移

以本技能目录为工作目录。先看[迁移步骤与验收](references/migration.md)，单项网络问题再看[本机保护说明](references/mac.md)。本技能自带脚本，安装后不依赖仓库。按用户范围执行，咨询或只读诊断时只核对现状。

遇到 custom gateway 或要求恢复官方登录时，先走[单独恢复官方登录](references/migration.md#单独恢复官方登录)。用 `python3 scripts/reinstall.py --reset-gateway` 盘点，明确授权后才移走第三方本地资料。不要读配置库、清空钥匙串或覆盖组织策略。重启、更新或从 Dock 打开后，执行 `python3 scripts/route.py desktop-check`。区分运行目录、进程代理、二号出口、登录页面和用户实际登录，单独报告未核实的项目。

1. 执行 `python3 scripts/workstation.py inventory`。仅验收技能或目标机尚未接入二号时，执行 `python3 scripts/workstation.py accept`，区分隔离通过、软件缺失和真实线路未接入。记录应用、语言、地区、时区、后台服务及候选端口。旧版 ClaudeRouteGuard 仍在运行时保留，不占它的端口。优先复用已有二号。空白 VPS 是单独的生产部署分支，用户明确授权目标、端口、证书披露和服务变更后才能进行。
2. 如果发现旧 Claude，先用 `python3 scripts/reinstall.py` 盘点。完整重装是独立步骤，先让用户保存工作并正常退出 Claude、CLI 和 Baga，明确授权才执行 `python3 scripts/reinstall.py --apply`。完整本地重置再加 `--reset-data`，必须由本人确认，不能在正在被卸载的 CLI 里运行。下载验签完成后先卸载两个旧客户端，再装桌面版和 CLI，复测签名、版本、代理入口与登录。不要主动清除钥匙串、项目或其他客户端。
3. 用户在场可运行 `python3 scripts/workstation.py wizard`。无人值守时分步调用脚本，不通过管道替用户回答确认。缺少应用时用 apps，系统项用 preferences。只处理用户选定的应用和全机偏好。不要擅自注销、关定位、改系统代理、动 GoldCage、切换身份或复制浏览器资料。
4. 确认日常混合端口、二号固定 IPv4 和接入方式。使用 `python3 scripts/route.py install`，已有本地上游可传 `--daily <日常端口> --upstream <二号端口> --expected <公网IPv4>`。仅预检加 `--check-only`。检测域名得到授权才加 `--ccbaga`，联网诊断可加 `--network`。由用户在本地交互终端的隐藏提示输入订阅。不要读取凭据文件、订阅缓存、既有节点配置、会话记录或私钥，不记录或转述链接。
5. 需要日常订阅分流时运行 `python3 scripts/workstation.py clash`，只在用户指定订阅合并。原脚本非空时保留其 main，复核名称、规则顺序和恢复方式，按适用权限重新加载。不要改其他订阅、默认策略组或全局模式。
6. 分别配置所选客户端。用 shortcuts 创建入口，terminal 接入新终端，browser 展示 CCBaga-B 代理并从 A 打开，`python3 scripts/route.py desktop` 启动桌面版。保存工作后再重启单个应用。Orca 是可选客户端，只修改本机 Claude 命令为安装器输出的绝对路径，重开设置回读。保留其他参数、权限、模型与智能体。原启动器有自定义逻辑时先确认。
7. 进入每个目标 CCBaga 身份（包括空身份）后分别执行 `python3 scripts/workstation.py browser-check`。只按授权配置当前身份。切换后必须重新验收，不能凭上次身份的参数、15/15 或 WebRTC 结果宣告完成。需独立核对十二项、二号 IP 和原生页重新实测的联动回传。无原生页证据时标记未核实。定位服务先用 `/usr/bin/swift scripts/location.swift --status`，获此设备明确授权后才可用 `--off`，保留系统验证。
8. 执行 workstation.py 的 test，目标订阅生效后执行 matrix。按需运行 network、rtc，在实际 B 中核验。记录特殊域名、普通域名、DNS、IPv6、WebRTC、本机与网页偏好、应用入口、登录和业务状态。不要以模型列表、地区、端口监听或代理通过推断账号可用。不得代发未经授权的聊天或付费请求。
9. 分开报告每项的通过、待操作、未实测、失败或用户跳过，并给出桌面位置、启动方式和恢复步骤。卸载时先恢复目标订阅、Shell、浏览器及可选 Orca 入口，再运行 `python3 scripts/route.py uninstall`。不删除其他环境。

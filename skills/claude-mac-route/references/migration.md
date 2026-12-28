# Mac 迁移手册

## 先选路径

- **同一出口，新 Mac**。不重装 VPS。原二号如果是单节点 Clash HTTPS 链接，在新电脑本机隐藏输入。也可以复用新机上已可用的专属 SOCKS5。后者必须和日常端口不同，且本身没有其他出口回退。
- **接手一台已配置的 Mac**。先执行 inventory。遇到旧版 ClaudeRouteGuard、同名入口或端口占用先核实，不关闭原服务。历史版本的 `~/Desktop/Claude 本机保护` 和新目录分开。
- **仅有空白服务器**。查看下方服务器分支。这是另一种可独立部署的实现，不假定与旧服务器相同协议，也不会替换原服务器。
- **只做诊断**。inventory 仅查看本机状态。accept 包含 inventory、simulate 和指定订阅的双内核隔离验证。它使用本机 Swift 调用 JavaScriptCore 来运行工具生成的测试脚本，不读用户脚本。simulate 使用临时内核和假上游。install --check-only 使用临时目录和真实联网探测，不写入登录服务。
- **保持隔离**。GoldCage 的 Docker 桌面、容器数据卷和原来的 VPS 隧道不参与本机迁移。历史住宅链式代理无需复制。不要把服务器口令、支付资料、Claude 身份或订阅文件放进项目。

仓库内用 `./setup.command 操作`。只安装技能时，用 `python3 scripts/workstation.py 操作`。其中 doctor、install、verify、desktop 和 uninstall 属于 `scripts/route.py`。vps 属于 `scripts/vps.py`。

## 单独恢复官方登录

Claude Desktop 提示 custom gateway 时，先核对是否有意使用第三方服务。[第三方推理配置](https://claude.com/docs/third-party/claude-desktop/in-app-configuration)和二号网络代理是独立设置。前者决定使用哪个模型服务，后者决定请求从哪里发出。

1. 执行 `python3 scripts/reinstall.py --reset-gateway` 仅统计第三方目录。存在目录不代表当前启用。运行中用 `python3 scripts/route.py desktop-check` 检查主进程。只有明确要清理第三方数据时才继续。
2. 保存工作并用 ⌘Q 退出 Claude Desktop。执行 `python3 scripts/reinstall.py --apply --reset-gateway`，确认 `RESET GATEWAY`。仅将当前用户 ~/Library 下 Application Support、Logs、Caches、HTTPStorages 和 WebKit 中名为 Claude-3p 的目录按此顺序编号，同卷移到 ClaudeReinstallBackup 的私有子目录。包括第三方历史与网关配置，不读取 configLibrary 内容。无需重装或清理标准 Claude、CLI、Baga。
3. 二号已配置时，从专用入口或 `python3 scripts/route.py desktop` 启动。它会检查标准资料目录、主进程代理参数和二号出口。重启后重新运行 desktop-check。专用启动参数仅适用于该进程，直接从 Dock 打开可能缺失。若进程未带代理，先正常退出再用专用入口启动。不要用机器全局代理替代。
4. 单独核实标准登录界面或已有官方会话。如果仍提示网关，检查是否有组织下发策略，保留策略并交由管理员确认。没有界面证据时只报告运行状态。恢复旧资料前先退出应用，按编号和原路径移回，遇到新文件不要覆盖。

## 旧客户端重装

存在旧版时，向导先提供重装。仅升级脚本或诊断时不要执行卸载。使用独立的 Mac 终端，先保存并退出 Claude、CLI、Baga。不要由 Claude Code 会话卸载自身。仓库入口为 `./setup.command reinstall`，技能内是 `python3 scripts/reinstall.py`。默认只盘点。使用 --apply 确认重装，同时加 --reset-data 才重置规定的本地资料。取消确认不会执行卸载。

1. 检查 /Applications 和当前用户 Applications 下的 Claude.app、原生 CLI、当前 Homebrew 与 npm 全局安装。仅支持默认用户目录，未知 CLI、活动进程、无法验证的安装包或异常软链接会停止。自定义路径、多个 npm 版本管理器和其他系统用户需另行核实。
2. 先下载官方安装包，验证桌面程序与 CLI 的 Apple 代码签名、发行团队、标识符和 CLI 校验和。检测到独立分流时通过该入口下载。已知包管理器安装由原工具卸载，其余已识别的原生程序和版本目录移到本机恢复目录。确认无旧入口后，统一安装官方独立版到 /Applications/Claude.app 及 ~/.local/bin/claude。以后用独立版更新。参见 [Claude Code 安装和卸载说明](https://code.claude.com/docs/en/setup#uninstall-claude-code)。
3. 重置资料会同卷移走 ~/.claude、用户级 ~/.claude.json 与常见备份、标准桌面和 Claude-3p 的本地工作区与登录状态、缓存、日志、HTTP 存储与偏好。恢复目录位于 ~/Library/Application Support/ClaudeReinstallBackup/ 下带时间的私有子目录。目录含隐私资料，不要上传。此操作没有抹除钥匙串、云端账号、项目里的 .claude、当前身份备份、独立代理、其他订阅或其他用户数据。若系统钥匙串仍可登录，需本人通过客户端的退出流程核对。该模式清理的是活动路径，保留恢复副本。
4. 新程序安装验证失败会尝试把已移走的原生文件移回空缺原位。包管理器卸载的应用不在此回滚范围，需要原工具重新安装。恢复时先退出应用，按恢复目录内的编号与文件名核对，保留冲突文件。重装后重新检查 CLI 版本与启动器，核对订阅分流和当前 Baga 身份，再由本人登录。不要仅凭重装命令返回成功认定全部环境就绪。

## 1 · 新机准备

1. 运行 inventory 对照六项应用。准备好 Git、Python 3.9+ 和日常订阅。YAML 解析使用 Ruby Psych。缺少 Ruby 时可以用 JSON 单节点订阅。使用长期保留的解释器。
2. 运行 apps。若有 Homebrew 可逐项安装 [Clash Verge Rev](https://formulae.brew.sh/cask/clash-verge-rev)、[Claude Desktop](https://formulae.brew.sh/cask/claude)、[Claude Code](https://formulae.brew.sh/cask/claude-code)。不自动安装 Homebrew。没有 Homebrew 时向导会提供官方下载页面。Orca 按需安装。
3. Apple Silicon 上可下载 [CCBaga 官方发布包](https://github.com/liseami/CCBaga/releases/latest)并与发布资产的 SHA-256 对照。下载后自行打开 DMG，把 A、B 放到「应用程序」。遇到已有版本不要直接替换。保持系统安全校验，无法验证开发者时先停止。Intel 机型可跳过，不下载 ARM 安装包。
4. 执行 preferences。旧机为 America/Los_Angeles、en-US 优先、en_US，系统定位关闭。系统偏好按当前设备和实际需求选择，影响日历、地图和查找。语言切换可能要注销，务必先保存工作，重新登录后再执行 inventory。浏览器实际时区、网页语言、浏览器定位权限、Mac 定位服务是不同项目。
5. 打开 Clash Verge，选择现有日常订阅，确认规则模式及混合端口。不要在项目中保存订阅。先核对普通网站能用。若新机希望由 Clash 接管系统流量，需要单独核实系统代理或 TUN，向导不会开启两者。

## 2 · 分流与断网保护

向导调用 install。独立入口默认 127.0.0.1 的 17892，日常混合端口默认 7980，示例二号 SOCKS5 为 17891，以该设备实际值为准。已确定参数时可直接运行以下命令。

```bash
./setup.command install --daily 7980 --upstream 17891 --ccbaga --network
# 或使用单节点 HTTPS 订阅，在提示中输入
./setup.command install --daily 7980 --subscription --ccbaga --network
```

两行二选一。省略 --ccbaga 则两个检测站点按日常规则走。--network 会用另一个临时端口专门测试二号，并对比日常出口，访问 ipify.org 与 ip-api.com。DNS 样本通过 HTTP 发起，只能作为参考。省略 --network 就不会执行额外探测。

**Clash 订阅扩展**。运行 clash，输入唯一的目标订阅完整名称。私有目录生成 `~/Library/Application Support/ClaudeMacRoute/clash-local.js`，只含名称、规则和回环地址。务必只打开这个 JS，不要上传同目录的节点文件。记录原脚本以便恢复，在目标订阅的扩展脚本里使用。原脚本为空时粘贴完整代码。已有脚本时只复制 claudeRoute 函数，在原 main 内处理完配置后调用并返回其结果，例如把最后的 `return config` 改成 `return claudeRoute(config, profileName)`，并确保 main 的第二个参数为 profileName。若有多个返回分支逐一处理。不要覆盖其他逻辑，不要添加到全局脚本。参考 [Clash Verge 脚本接口](https://www.clashverge.dev/guide/script.html)。

仅重新激活当前目标订阅。确认最前面新增五条后缀规则，选了检测例外时另有两条精确匹配。专用出口名 ClaudeMacRoute-Local，指向本机独立内核。普通域名仍交给原 Clash。如果客户端没有传入准确的 profileName，脚本保持原样，此时检查内核规则和 matrix，不要移除名称保护。如果本地节点导致策略组的 include-all 自动纳入，请先撤回扩展，使用应用级入口。使用扩展后停止本机保护服务会令匹配域名不可用，因此撤销顺序很重要。

## 3 · 分别接入客户端

- **桌面入口**。运行 shortcuts 创建十个 .command。原版桌面目录保留。启动桌面版前先保存工作并 ⌘Q，菜单栏常驻也要退出。直接点 Dock 图标不保证带专用参数。
- **终端**。先执行 `~/.local/opt/claude-mac-route/claude --version`。需要使用裸命令时执行 terminal。确认后只追加一条带 ClaudeMacRoute 标记的 zsh 设置。打开全新终端运行 `whence -w claude` 和 `claude --version`。若已有同名函数或别名，工具会保留它，使用完整路径。启动前会核实两个出口，版本与帮助查询例外。
- **CCBaga**。先运行 browser，由 A 打开 B。按当前版本的浏览器代理入口选择 HTTP，本机地址 127.0.0.1，端口使用向导输出，不填写账号密码。原代理先记录在自己的设备上。保存工作，从 A 正常退出并重新打开 B，不清空数据。若当前版本无代理入口，保留现有配置，单独记录未完成。打开「浏览器 → 环境核验 → 重新实测」。逐项读取出口、网页与本机时区、网页语言、本机首选语言、地区、平台、CPU、浏览器版本和两项定位结果。不同版本检测项目可能变化。不要只看总分，不把出口数据库的城市作为实际位置证明。普通检测站点与二号结果可能不同。
- **Orca**。按[官方说明](https://orca.dev/docs/agents/claude-code)进入设置 → 智能体 → Claude → 命令，填入向导打印的绝对路径，不填参数栏。记录旧值，保留原打开方式、权限、模型、默认智能体和其他提供商。重新进入回读并新开本机会话。未登录时由本人完成官方登录。
- **登录与账号**。在每个使用的客户端独立登录。不要同步旧机身份库、代理口令或浏览器资料目录。不要将网络检测和真实账号使用结果混为一谈。

## 4 · 验收单

切换到新身份或空身份后，旧身份的代理不会自动继承。检查 B 当前身份的 HTTP 代理设置，再正常重启，并运行 browser-check。此命令在 B 内用实际浏览器访问两个出口服务，单独核对十二项和指定 IP。仅适用于本技能的美国英语、洛杉矶目标。它不会读取身份库、会话令牌或 CCBaga 私有页面。仍须回到原生页面「重新实测」确认回传。

定位服务用 location-status 检查。仅在明确授权后运行 location-off。技能目录下的等效调用为 `/usr/bin/swift scripts/location.swift --status` 或 `--off`。后者最多等 120 秒，不能明确识别时手动切换，不要为此扩大权限。


| 项目 | 可复查的结果 |
| --- | --- |
| install / verify | 两项登录服务加载，专用 HTTP 和 SOCKS5 与普通域名对照 15/15。verify 另查正在运行的桌面版，并在启用检测例外时核对当前 B 的代理，客户端未启动会单独注明。 |
| matrix | 目标订阅启用扩展后 18/18，核对原 Clash 的真实处理结果；仅应用级安装不要求原 Clash 中的 Claude 走二号 |
| simulate / test | 两个假上游拒绝时无跨组回退，测试带和不带两个例外。test 另跑真实 15 项 |
| network | 系统 IPv6 路由与上游实际返回分开记录。快照模式需另用 install --check-only --network 对照二号 |
| rtc | 在 B 内打开终端给出的本机一次性页面。测试使用 Cloudflare STUN，等待 120 秒，只收计数。记录完成标记、映射、可见 IP、IPv6 和错误。未完成不能认定无泄漏 |
| 自动恢复 | 保存工作后在合适时机真实唤醒或换网，按[后台说明](mac.md)核对检查时间并重跑 verify，不强制中断当前网络 |
| 业务 | 各客户端开新会话，用户本人核实登录和正常对话。未测写未测，检查时不代发消息 |

## 5 · 回滚与升级

先保存工作并退出相关客户端，撤销目标订阅扩展并重新加载，还原 B 的代理和 Orca 的命令。若使用了 terminal，可在自己的编辑器删除 .zshrc 末尾带 ClaudeMacRoute 标记的对应行。卸载后这条语句会因入口不存在而跳过。运行 uninstall，删除本工具已知的服务、入口、未改动桌面快捷方式及私有节点配置。生成的 JS 会移至同层 ClaudeMacRoute-saved- 开头的目录。用户自行改过的系统设置、安装的应用、Codex 技能保持现状。

升级旧仓库版本先确保手里还有原订阅，小心不要删除唯一的接入方式。新版本运行 install --check-only 核验后再按上面的顺序卸载并安装。若只升级技能，先将旧技能目录移出 skills 留作备份，再运行 skill，不要覆盖手工改动。

## 新建独占 VPS

**只迁移 Mac 的用户跳过本节。** `./setup.command vps` 默认只展示计划。此分支是供管理员审阅的可选模板，已测试配置生成和客户端解析，未在公网服务器完成部署验收。

1. 限全新、独占、获授权的 Debian 12 或 13、systemd、固定公网 IPv4。需要管理员通过可信 SSH 客户端核实主机身份。**不要对现有 VPS 或有其他站点的主机运行**。先做快照，确认服务商和主机防火墙允许 TCP 18443（可改）、443、80。保留 SSH 原端口。IP 证书透明度日志会公开 IP。脚本不会修改防火墙、SSH、系统账号或 DNS。
2. 在新服务器使用受信的软件源准备 Python 3、[shadowsocks-libev](https://manpages.debian.org/bookworm/shadowsocks-libev/ss-server.1.en.html) 的 ss-server、nginx 和 [Certbot 5.4+](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)。确保软件包附带的示例服务和默认站点未对外启动，尤其是 80、443。不要停止未知服务。脚本遇到占用会退出。Certbot 如通过专用虚拟环境安装，需把 /opt/certbot/bin 放到管理员 PATH 前面。
3. 只将 `skills/claude-mac-route/scripts/vps.py` 传到这台服务器。管理员在服务器本地交互终端执行 `python3 vps.py --deploy-on-server`，按提示确认 IP、端口和证书协议。不要把 SSH 密码、证书或私密 URL 发给助手。安装生成加密 TCP 节点、随机 HTTPS 路径和四个单元，证书通过 Certbot standalone 在签发和续期时临时监听 80。不要关闭续期所需入站权限。
4. 检查 `systemctl is-active claude-exit.service claude-sub.service claude-renew.timer`。订阅地址仅由本人在私密终端从 `/etc/claude-exit/private-url` 取用。它具有访问凭据的效力，不要在聊天、命令参数、屏幕录像或公共仓库中出现。在 Mac 使用 install --subscription --check-only 验收 HTTPS 下载和公网出口。该订阅为单节点 Clash JSON，可在兼容客户端使用；本安装器只导入快照。移动端需按客户端单独验证。
5. 定时器每天两次检查短期证书并重载独立 nginx。用 `certbot renew --cert-name <公网IPv4> --dry-run` 验证续期条件，再核对下一次计时器和 HTTPS 的实际到期日。新建节点不会修改已有服务器。部署未完成时先检查现状，不盲目重跑。
6. 仅在新机撤销此模板时，先让客户端恢复其他出口。管理员核实归属后运行 `systemctl disable --now claude-renew.timer claude-sub.service claude-exit.service`，确认续期任务已结束。四个单元为 /etc/systemd/system 下 claude-exit.service、claude-sub.service、claude-renew.service 与 claude-renew.timer。私有目录为 /etc/claude-exit。凭据、证书和防火墙由管理员单独处理，删除前先确认没有其他引用。更简单的整机回退是恢复部署前的空白快照。

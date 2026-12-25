# FakeLoc iPhone 3.0.0 Beta 8 · 构建与测试

源码位于 Native、UI、Link 和 Setup。安装指南见 Guide.md。IPA 使用本地开发签名流程，不含 Apple 提供的证书或设备描述文件。所有个人资料、开发环境、运行时缓存和 DDI 均排除在源码包之外。

## 构建 30008

Beta 6 在测试用 iOS 18.7 真机上已通过 Wi-Fi 连接运行。30008 保留配对与隧道，复用 FakeLoc5.conf，增加以下能力。

- 30008 将后台定位从手动检测开关分离。真实会话中由 CLLocationManager 在前台申请使用期间授权，使用 [允许后台更新](https://developer.apple.com/documentation/corelocation/cllocationmanager/allowsbackgroundlocationupdates) 与 [CLBackgroundActivitySession](https://developer.apple.com/documentation/corelocation/clbackgroundactivitysession-4nl4y)。退出模拟时释放会话。浏览器及本地演练保持前台模式。
- 播放由原生计时器驱动，定位回调在计时器延迟时补充触发。两条路径共用主线程节流检查及串行设备队列。在后台跳过网页刷新。回前台时报告上次后台时长、发送成功次数、推进距离、最大间隔、系统回调和模拟标记计数。超时不追发旧点，不保存系统位置。持续运行仍取决于 iOS 的执行机会及设备隧道状态。
- 窗口填满 UIViewController，关闭滚动视图的额外安全区收缩。安全边距仅约束控件，地图跟随窗口、可视区域、前后台和横竖屏变化更新尺寸。
- tests/background.c 使用合成时钟验证 30 分钟播放、权限、暂停及中断。tests/layout.cjs 在移动视口检查地图最下沿有图块、横竖屏按钮无重叠、状态与告警。浏览器测试使用模拟桥，不连接定位设备。
- 沿用 2.1.1 高德图块地址和区域转换数据。GeoJSON 区域数据来自 Natural Earth。地点搜索使用 Photon，首次在线查询由用户确认。底图和搜索是不同服务。正式分发前需要自行确认[高德平台许可](https://lbs.amap.com/pages/authorization/)、地图标识与审图要求、[Photon](https://github.com/komoot/photon) 服务容量和 [OpenStreetMap 使用条款](https://operations.osmfoundation.org/policies/tiles/)。当前测试包没有配置商业开发者密钥。
- Native/Motion.h 统一运动计算，手机端由串行设备通道发送，浏览器演练编译同一份头文件到 WebAssembly。iOS 本地演练不会进入设备写入函数。不生成运动传感器数据或系统计步记录。
- iOS 路线及历史版本在 Library 中进行受数据保护的原子写入。网页预览使用 IndexedDB。设备与路线存储分别串行执行。保留网页草稿、最多 25 个历史版本。备份只包含个人路线。
- 浏览、画线、定点、编辑、收藏、撤销重做，运行时调参、目标圈数、记录导出与对比。手机针对本机连接。Windows 托盘、驱动、安装和多设备管理保留在电脑端。
- 测试使用模拟桥、真实高德地图图块、C 单元测试和 2.1.1 解析器。Beta 8 已在 iPhone 上实际运行。后台行为、沙盒持久化与恢复流程需按设备分别复测。

完成 IPA 和 USB 工具构建后，可使用以下命令生成预览、测试并更新交付包。地图画面截图依赖联网。前端测试需要 Playwright 和 Edge。交叉工具路径按实际工作目录调整。

```powershell
zig cc tests/motion.c -o build/motion.exe
build/motion.exe
zig cc tests/background.c -o build/background.exe
build/background.exe
zig cc -target wasm32-wasi -Os -mexec-model=reactor tools/preview.c -o build/motion.wasm
python tools/preview.py
node tests/ui.cjs
node tests/views.cjs
node tests/layout.cjs
# 已安装 Playwright WebKit 时加测另一套渲染引擎
node tests/layout.cjs --webkit
node tests/web.cjs
build/USB/python/python.exe -B -X utf8 tests/desktop.py runtime/app
python tools/release.py
node tests/guide.cjs
```

## 30006 的端口与网络诊断

Beta 5 真机在蜂窝下显示 16.0 / S1 E0 T5 V5，短暂关闭蜂窝后收到 16.0 / S1 E60 T0 V5。配对校验尚未发生。当前无法将错误归因于账户、配对记录或运营商。

Native/LocalService.c 使用 Apple [DNS-SD 的本机范围](https://github.com/apple-oss-distributions/mDNSResponder/blob/main/mDNSShared/dns_sd.h) 查询 _remotepairing._tcp。浏览和解析均设 kDNSServiceInterfaceIndexLocalOnly。只获取服务端口，不连接解析所得主机、没有端口扫描，也不存储服务名、TXT 或网络地址。浏览与解析各设 650 毫秒的等待上限，放在串行工作队列。无结果或查询失败时保留默认值 49152，同时在界面注明。用户手填端口具有优先权。接口提示仅依据 en0 和 pdp_ip 的地址存在情况，不代表网络可达或真实出口。

实机已确认 30006 覆盖安装成功。拔线且仅使用蜂窝数据时，应用报告仅见蜂窝接口、未发现本机服务公告，默认 49152，返回 16.0 / S1 E0 T5 V5。T5 只代表在本轮中观察到 SYN 和 RST，E0 表示没有解析出系统错误号。错误发生在配对验证之前，不能据此判定配对已经失效。本轮没有 Wi-Fi 对照，无法将失败唯一归因于蜂窝网络。未验证手机独立设点或恢复。

Windows 测试可执行以下命令。

```powershell
zig cc tests/service.c -o build/service.exe
build/service.exe
zig cc tests/engine.c -o build/engine.exe
build/engine.exe
```

## 30005 的系统选路与错误诊断

30004 已在 iOS 18.7 上验证配对读回、AmneziaWG 握手成功，点击连接本机后不到两秒报告 SDK 错误 16。该码可以来自多个阶段，无法由旧版反馈推断实际失败原因。

参考 [LocalDevVPN 的路由问题](https://github.com/jkcoxson/LocalDevVPN/issues/31) 和 [SideStore 的路由讨论](https://github.com/SideStore/SideStore/issues/1780)，新配置改用 10.7.0.2/30，AllowedIPs 仍限定 10.7.0.1/32。继续支持旧版 10.7.1.1/32。建立内置连接前用未发包的 UDP 套接字检查系统选定源地址，发现不符就停止。此检查无法完全预测 TCP 的选路。外部回环模式依赖用户选择兼容的隧道。

错误格式依次为库代码、子码、步骤 S、系统错误 E、TCP 标志 T、接口 V。步骤按 Native/Engine.h 的 LinkStep 编号。E 为系统错误或从已知错误描述归类的等价码，-1 代表出口不匹配。T 按位表示当前尝试在对端观察到的 SYN（1）、SYN-ACK（2）、RST（4），多条连接会合并。V 取 4 或 5，未知或外部模式为 0。仅在内存中记录这些标记，不保存数据包、网络标识或原始错误字符串。

## 30004 的配对与本机握手

使用 [Apple 的 kSecReturnData](https://developer.apple.com/documentation/security/ksecreturndata) 和 kCFBooleanTrue 请求数据，分别报告系统状态、无返回数据和记录格式异常。写入后立即读回比对，验证前保留传输文件。交叉构建会检查所需符号。

新版配置使用 [PersistentKeepalive](https://www.wireguard.com/quickstart/) 启动握手。先在 FakeLoc 点「准备连接」，启动仅限回环的 UDP 对端，再用系统[后台任务](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time)短暂等待切换客户端。25 秒为应用等待上限，系统可能提前结束。分别检查已收到握手、预期接口是否启用。状态不代表设备开发服务已就绪。回到应用后，点击「连接本机」才请求开发会话。

## 30003 的启动修复

iOS 18.7 设备上的旧版报告显示主线程在场景初始化时调用 objc_release 触发 EXC_BAD_ACCESS。定位到旧版 Scene 的窗口属性被编译为偏移 0，写入时损坏对象头。修复 Windows 跨平台声明后，首个实例变量的编译偏移应至少为 8 字节。tools/cross.py 现在解析最终 Mach-O 的 Objective-C 元数据，并在对象头或窗口偏移不符时停止打包。此检查仅用于当前 arm64 手工声明，macOS 编译使用 Apple SDK。

iOS 18.7 实机已通过个人签名覆盖安装 30003。手机可正常打开并显示确认码。已在该设备看到应用配置请求文件，USB 配置后配对临时文件消失并生成 FakeLoc.conf。该检查只看文件是否存在，没有读取或归档客户的配对记录与密钥。

## Windows x64

准备 Python 3.12、Pillow 和可访问上游项目及 Go 模块服务的网络。在源码根目录运行以下命令。

```powershell
python tools/windows.py
```

构建脚本准备 Zig 0.14.1、LLVM MinGW、idevice 0.1.68 与 Go 1.26.12。在此工作区也可以复用上一级目录已校验的工具链，依次执行以下命令。

```powershell
python tools/crossgo.py
python tools/cross.py
python tools/ipa.py
```

交叉构建借助 Native/IOSDecl.h、tools/shim 和 tools/imports.json 中的 ABI 声明，链接公开系统框架的符号。iOS 用户态 WireGuard 对端使用 Go 官方模块校验，源版本锁定在 Link/go.mod 和 go.sum。Static archive 在构建过程中生成，不随源码分发。Windows 产物属于验证用的交叉构建。面向正式发布请在 Apple SDK 下重编译并完成设备验收。

## macOS

准备 Xcode 和对应 iOS SDK、Go 1.26.12、Python 3 与 Pillow，执行下列脚本。macOS 路径使用 Xcode 系统头文件及框架，尚未在本 Windows 环境运行。

```sh
bash tools/build-mac.sh
```

## 配置工具、回归和交付

通过原版 2.1.1 目录恢复 Windows Python 及离线开发映像。Windows 配置包已带运行环境，终端用户无须安装 Go、Zig 或 Python。测试需在 Node.js 中安装 Playwright 和 Edge 浏览器。测试截图仅用于标注为模拟测试的界面预览。

```powershell
python tools/kit.py runtime --zip
python tools/checkkit.py
build/USB/python/python.exe -B -X utf8 tests/device_readonly.py
```

`tests/device_readonly.py` 只在一台已信任的 iPhone 上读取设备状态，检查远程配对服务能否开启和关闭，并检查目标应用的配置文件是否存在。不获取配对文件内容，不下发定位指令。

`tests/engine.c` 可以用 Zig CC 在 Windows 上单独编译执行。该测试运行真实路线计算，使用模拟服务覆盖设备连接、挂载、写入和清除失败时的资源释放。Go 互通测试在 Link 中运行 `go test -count=2 .`，使用真实 wireguard-go 的两端和独立的内存网络接口。Windows 此项测试覆盖发送业务数据前的主动握手、UDP 回环和单路由约束，无法验证 iOS 系统 WireGuard 接口。

## 连接与生命周期

配对记录和 WireGuard 本机密钥分别保存在设备钥匙串。导出的 FakeLoc5.conf 仅供用户导入自己的 AmneziaWG 或 WireGuard。该文件不含远程配对记录，导入后应删除。本机对端仅在 127.0.0.1 监听，仅处理预设接口与目标地址之间的 IPv4 TCP 数据。没有 LAN 监听或远程 VPN 服务器。外部兼容回环模式由用户选择。

清除模拟时停止路线和开发者连接。保持本机对端直到关闭 VPN、切换回环模式或删除配置，以支持立即重连。iOS 挂起应用时无法保证计时或后台工作始终持续。请在前台恢复并用系统地图确认。

## 许可和发布

第三方许可随 UI 一起打入 App。WireGuard 协议由官方 wireguard-go 处理。iOS 设备通路使用 idevice，设计参考见 Guide.md。Windows 便携环境和 DDI 取自同一产品的旧版本。对外发布前应重新核查第三方依赖及映像分发授权。


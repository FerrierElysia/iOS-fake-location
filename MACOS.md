# macOS 使用说明

> ⚠️ **状态：代码已按 macOS 适配，但尚未在真机上验证。**
> Windows 版已完整实测（iOS 18.7 / iPhone 14 Pro）；macOS 版的所有平台相关调用
> 都做了分支处理，逻辑与 Windows 版同源。如果你在 Mac 上跑通了（或跑不通），
> 欢迎提 Issue 告知结果。

## 前提条件

| 项目 | 要求 |
|---|---|
| macOS | 12 Monterey 及以上（更老的版本未测试） |
| Python | 3.10 及以上（`python3 --version` 查看） |
| iPhone | **iOS 17.4 及以上**，已开启开发者模式 |
| 连接 | USB 数据线（不是只能充电的线） |

macOS 自带 `python3`（随 Xcode Command Line Tools），一般无需另行安装。

## 运行

```bash
cd fakeloc
chmod +x start.command fakeloc.command     # 只需一次
./start.command
```

首次运行会自动 `pip install` 依赖，随后控制台打印地址并把地址复制到剪贴板，
在浏览器里 `⌘V` 打开即可（或执行 `open http://127.0.0.1:8765/`）。

命令行用法（与 Windows 版一致）：

```bash
./fakeloc.command doctor
./fakeloc.command devices
./fakeloc.command set 31.2304 121.4737
./fakeloc.command route routes/外滩到陆家嘴.json --speed 20
./fakeloc.command clear
```

## 首次运行的两个系统弹窗

1. **"无法打开，因为无法验证开发者"**
   在 Finder 里右键 `start.command` → 打开；或执行
   `xattr -d com.apple.quarantine start.command`

2. **手机上的"要信任此电脑吗？"**
   解锁手机 → 点「信任」→ 输入锁屏密码。不点这个，`doctor` 会显示未检测到设备。

## 与 Windows 版的差异

| 项目 | Windows | macOS |
|---|---|---|
| 启动 | `Start.cmd` | `start.command` |
| 依赖来源 | 内置便携 Python + `libs/` | 系统 `python3` + `pip install` |
| 剪贴板 | `clip` | `pbcopy` |
| 打开浏览器 | `os.startfile` | `open` |
| 用户路线目录 | `%LOCALAPPDATA%\fakeloc\routes` | `~/Library/Application Support/fakeloc/routes` |
| 管理员权限 | 可能触发浏览器权限冲突 | 不需要，也不建议 sudo |

## 还未在真机上验证的环节（给后续测试的清单）

按顺序验证，任何一步失败都会在控制台打印具体错误：

1. **设备识别**：`./fakeloc.command devices` 是否列出 iPhone；
2. **隧建立**：`./fakeloc.command doctor` 通过后，点一次「设为此位置」；
   成功标志是手机地图上的定位跳转；
3. **DDI 挂载**：若首次连接时提示下载 Developer Disk Image，
   需要有网络（会自动走 gh-proxy 镜像）；挂载成功后缓存在 `home/.pymobiledevice3`；
4. **浏览器唤起**：控制台是否自动 `open` 出页面（v1.4 起默认只复制地址，不自动开）；
5. **长时运行**：连续跑 10 分钟以上，观察是否出现 `dial plane is closed`。

## 故障排查

| 现象 | 处理 |
|---|---|
| `没有检测到 iPhone` | 换数据线；解锁手机重新插拔；确认点了"信任" |
| `No module named pymobiledevice3` | `python3 -m pip install --user -r requirements.txt` |
| 提示 iOS 版本过低 | 本工具要求 iOS 17.4+，低版本没有 CoreDeviceProxy |
| `Address already in use` | 已有一个实例在跑，先关掉，或改 `--port 8766` |
| DDI 下载失败 | 需要能访问 GitHub（或镜像）；可先在有网环境跑一次 `./fakeloc.command ddi` |

## 备注

macOS 上还有一条**苹果官方**的替代路径：Xcode → Devices and Simulators →
Simulate Location。它只能设固定点或回放 GPX 轨迹，没有本项目的
地图手绘、三种运动模型、路线库与循环播放；但如果你只需要"改个点"，它更省事。

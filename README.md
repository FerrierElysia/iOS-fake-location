# fakeloc

**在地图上点一下，iPhone 的定位就在那儿。**
不需要越狱，不需要装手机 App，不修改系统——插上数据线，打开网页即用。

> 基于苹果官方「开发者模式」通道（DVT `LocationSimulation`）注入模拟位置，
> 底层依赖 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3)。

---

## 功能

| | |
|---|---|
| 🗺 **点哪去哪** | 地图任意位置点一下，手机定位立刻跟过去；支持地名搜索（Photon / OSM） |
| ✏️ **手绘轨迹** | 按住鼠标拖一条线即成路径；单击追加拐点，可撤销、清空、保存 |
| 🏃 **三种运动状态** | 跑步带步频、起步加速、疲劳衰减与 GPS 噪声；骑行有节奏起伏；驾车会等红灯 |
| 🔁 **循环播放** | 走完自动接回起点，速度实时可调，可暂停/继续/一键回起点 |
| 📚 **路线库** | 保存、重命名、删除；用户路线存在 `%LOCALAPPDATA%\fakeloc\routes`，升级不丢 |
| 🛡 **用完即走** | 关窗口自动恢复真实定位；空闲 90 秒自动断开会话，不会把手机"钉"在假位置 |

## 使用

### 方式一：整合包（推荐给普通用户）

1. 下载 [Releases](../../releases) 里的 `fakeloc-portable-vX.Y.zip`，解压到任意目录；
2. 手机打开 **开发者模式**（设置 → 隐私与安全性 → 最底部）；
3. 插数据线，手机上点「信任此电脑」；
4. 双击 `Start.cmd`，地址自动复制到剪贴板，粘进浏览器即可。

整合包内置 Python 运行时与全部依赖，**无需安装任何环境**。

### 方式二：macOS

```bash
git clone https://github.com/FerrierElysia/iOS-fake-location
cd iOS-fake-location
chmod +x start.command fakeloc.command
./start.command
```

首次运行会自动安装依赖。详见 **[MACOS.md](MACOS.md)**（含未验证项清单）。

> macOS 版代码已适配（平台分支、`pbcopy`/`open`、`~/Library/Application Support`），
> 但尚未在真机上验证；Windows 版为完整实测版本。

### 方式三：从源码运行（Windows，开发者）

```bat
git clone https://github.com/FerrierElysia/iOS-fake-location
cd fakeloc
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python fakelocd.py --port 8765
```

然后浏览器打开 <http://127.0.0.1:8765/>。

## 环境要求

- Windows 10 / 11（64 位）或 macOS 12+
- iPhone，**iOS 17.4 及以上**（见下方兼容性），已开启**开发者模式**
- Windows：装有苹果 USB 驱动（iTunes 或 Microsoft Store 的 Apple Devices）
  （macOS 自带驱动，无需安装）
- 数据线一根（必须是数据线，只能充电的线不行）

### 兼容性

| 系统 | 状态 |
|---|---|
| iOS 17.4 – 18.x | ✅ 已在 **18.7**（iPhone 14 Pro）完整验证 |
| iOS 26.x | ⚠️ 未单独验证（有用户反馈可识别设备，未完成注入验证） |
| iOS 27.x | ✅ 已在 **27.2.1** 真机两次验证通过（2026-12-12） |
| macOS 客户端 | ⚠️ 代码已适配，尚无真机验证报告 |

## 命令行

```bat
fakeloc.cmd doctor                       自检：设备 / 系统版本 / 开发者模式
fakeloc.cmd devices                      列出已连接设备
fakeloc.cmd reveal                       让「开发者模式」开关出现在设置里
fakeloc.cmd set 31.2304 121.4737         设为固定坐标
fakeloc.cmd route routes\上海人民广场环线.json --speed 20
fakeloc.cmd clear                        恢复真实定位
fakeloc.cmd ddi                          预下载并缓存开发者镜像（离线用）
```

## 目录结构

```
fakelocd.py       控制台服务：HTTP 接口 + 会话管理 + 空闲清理
fakeloc_engine.py 隧道、DVT 注入、运动模型、路线插值
fakeloc.py        命令行工具
static/           前端页面（Leaflet 本地化，离线可用）
routes/           内置示例路线
fetch_deps.py     离线拉取依赖（开发用）
```

## 已知限制

- **必须连着一台电脑**：iOS 不开放修改系统定位的接口，手机端无法独立运行，
  所有同类工具皆如此。
- 拔线、关闭程序、重启手机都会立刻恢复真实定位。
- 带反作弊的游戏、银行与保险类 App 可能检测到模拟位置并拒绝服务。

## 免责声明

仅供**自己的设备**用于开发测试、演示与隐私保护。不得用于伪造考勤、
制造不在场证明、骗取保险等用途。使用本工具产生的一切后果由使用者自负。

## 许可

本项目源码采用 MIT 许可；运行时依赖 pymobiledevice3（GPL-3.0），
发行整合包时已随附其完整源码与许可说明，详见发行包内 `第三方组件许可.txt`。

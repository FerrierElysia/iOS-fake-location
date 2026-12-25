# FakeLoc

在自己或获授权的 iPhone 上测试定位、路线和运动参数。**选一个适合你的版本下载即可。**

| 如何使用 | 版本 | 下载与说明 |
| --- | --- | --- |
| 在 Windows 上控制手机 | [v2.1.1 稳定版](https://github.com/FerrierElysia/iOS-fake-location/releases/tag/v2.1.1) | [安装程序](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/FakeLoc-Setup-2.1.1-x64.exe) 或 [便携包](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/fakeloc-portable-v2.1.1.zip) · [使用说明](https://github.com/FerrierElysia/iOS-fake-location/blob/v2/guide.txt) |
| 在 iPhone 上画路线、播放并切到地图核验 | [v3.0.0 Beta 8 预发布版](https://github.com/FerrierElysia/iOS-fake-location/releases/tag/v3.0.0-beta8) | [首次安装完整包](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-3.0.0-Beta8-30008-iPhone-Win64.zip) · [图文手册](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-Guide.pdf) · [已有配对，仅升级 IPA](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-3.0.0-beta8-iPhone.ipa) |
| 继续使用原始桌面版 | [v1.6.7 历史版](https://github.com/FerrierElysia/iOS-fake-location/releases/tag/v1.6.7) | [下载便携包](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v1.6.7/fakeloc-portable-v1.6.7.zip) · [旧版说明](https://github.com/FerrierElysia/iOS-fake-location/tree/v1#readme) |

### 选哪个版本

- **v2** 适合 Windows 10 / 11 x64。支持桌面托盘、设备管理、路线导入导出和手机网页控制。首次打开默认演练。安装程序可选择目录，便携版完整解压后运行 FakeLoc.exe。
- **v3** 适合在手机上操作。首次需要 Windows x64、USB 数据线、自己的 Apple 账户和签名工具。iOS 17.4 起，已在 iOS 18.7 与 Wi-Fi 环境使用。配置成功后可拔线。普通个人团队需定期续签。仅蜂窝网络可能无法连接。
- **v1** 保留原使用方式和 1.x 历史。旧版 macOS 说明见 [MACOS.md](https://github.com/FerrierElysia/iOS-fake-location/blob/v1/MACOS.md)。

手机开启位置模拟会影响其他读取系统位置的应用。用完请点「恢复原位」或「恢复真实定位」，在地图中核实后再断开。请勿上传账号、设备标识、配对文件、隧道密钥或个人路线。

### 下载与开发

[全部版本和校验文件](https://github.com/FerrierElysia/iOS-fake-location/releases) · [v1 源码](https://github.com/FerrierElysia/iOS-fake-location/tree/v1) · [v2 源码](https://github.com/FerrierElysia/iOS-fake-location/tree/v2) · [v3 源码](https://github.com/FerrierElysia/iOS-fake-location/tree/v3)

安装包放在每个版本的 Releases 附件里。GitHub 的 Code → Download ZIP 和自动生成的 Source code 只提供源文件。开发者可只克隆一个分支，例如

```sh
git clone --single-branch --depth 1 --branch v3 https://github.com/FerrierElysia/iOS-fake-location.git FakeLoc-v3
```

main 提供下载导航，原有 1.x 文件保留以兼容旧链接。维护及构建请切换到相应版本分支。各组件许可见对应分支的 LICENSE 和第三方声明。

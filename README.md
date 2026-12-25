# FakeLoc 3.0.0 Beta 8 · iPhone

**[下载完整包 · 58.3 MB](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-3.0.0-Beta8-30008-iPhone-Win64.zip)**　[7 页 PDF 手册](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-Guide.pdf)　[升级用 IPA](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/FakeLoc-3.0.0-beta8-iPhone.ipa)　[SHA-256](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v3.0.0-beta8/SHA256SUMS.txt)

构建 30008，预发布版。完整包已有 IPA、Windows x64 配置工具、PDF 和 HTML 手册。已有有效配对和 FakeLoc5 的用户可以只下载 IPA，先恢复原位并备份路线，用同一 Apple 账户和应用标识覆盖签名安装。

支持地图选点、地点搜索、手绘和保存路线、循环、速度及步频参数、后台播放记录与可选的 90 秒断连。浏览器本地演练仅作预览。

## 第一次使用

1. 需要 iOS 17.4 或更高版本、Windows x64 电脑、USB 数据线、自己的 Apple 账户和 Wi-Fi。已在 iOS 18.7 配合 Wi-Fi 使用，纯蜂窝网络可能无法连接。普通个人团队的[描述文件通常 7 天到期](https://developer.apple.com/help/account/basics/about-your-developer-account/)，到期前需重新签名。
2. 整包解压，用 [iloader](https://github.com/nab138/iloader/releases/latest) 签名安装 01-iPhone 中的 IPA。启用开发者模式，在 FakeLoc 中生成确认码。打开 02-USB-Win64/Start.cmd，输入 FakeLoc 的六位确认码。导入成功且配对已读回后可拔线。
3. 将手机生成的 FakeLoc5.conf 导入 AmneziaWG 或 WireGuard，保持关闭。先在 FakeLoc 点「准备连接」，再开启 FakeLoc5，返回点「连接本机」。定位授权完成且显示「后台已启用」后可切到地图验证。
4. 结束前点「恢复原位」，在地图核实后再关隧道。不要分享账号凭据、确认码、配对文件或隧道密钥。

[操作详解](Guide.md) · [桌面版 v2](https://github.com/FerrierElysia/iOS-fake-location/tree/v2) · [所有版本](https://github.com/FerrierElysia/iOS-fake-location#readme)

## 开发

- Native 为原生应用与播放器，UI 为地图面板，Link 为本机连接，Setup 为 USB 配置。tests 和 tools 提供测试及构建，publish 包含手册、整包与静态下载页的生成脚本。
- 编译方法见 [BUILD.md](BUILD.md)。制作 USB 配置工具时，将 [v2.1.1 便携包](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/fakeloc-portable-v2.1.1.zip) 解压到源码根目录下的 runtime，使 runtime/app 和 runtime/python 直接存在。运行时和开发映像未写入 Git。
- 生成独立 IPA、USB 压缩包、预览并完成截图测试与 tools/release.py 后，依次运行 `node publish/screen.cjs`、`python publish/manual.py`、`node publish/print.cjs`、`python publish/pack.py` 和 `python publish/site.py`。手册还需 ReportLab、Playwright 和 Edge。输出在上级目录的「发行包/3.0.0-Beta8」。正式发布前在自己的设备上复核安装和恢复流程。
- 本项目仅供授权测试。第三方组件许可见 UI 目录。构建中不会包含个人 Apple 证书或描述文件。请勿将本机密钥、真实路线或个人设备数据提交到仓库。

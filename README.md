# FakeLoc 2.1.1 · Windows x64

[下载安装程序](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/FakeLoc-Setup-2.1.1-x64.exe) · [便携 ZIP](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/fakeloc-portable-v2.1.1.zip) · [校验值](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v2.1.1/SHA256SUMS.txt) · [版本选择](https://github.com/FerrierElysia/iOS-fake-location#readme)

Windows 10 / 11 x64 桌面版。支持选择安装位置和桌面快捷方式、托盘唤回、多设备选择、定点、路线编辑与循环、运动参数和可选的 90 秒断连。手机网页控制需要电脑配合。在 iPhone 上独立操作请看 [v3](https://github.com/FerrierElysia/iOS-fake-location/tree/v3)。

## 快速开始

1. 选择安装版或便携版之一。安装版运行 EXE，便携包完整解压后双击 FakeLoc.exe。安装器未使用发布者证书签名。
2. 先在默认演练模式下检查路线和参数。连接真实设备时需 Apple USB 服务，解锁并信任电脑，在设备面板选择目标。旧版 iOS 通道属于兼容性预览，具体条件见 [使用说明](guide.txt)。
3. 最小化会保留会话，可从托盘或快捷方式唤回。结束时先恢复真实位置并核对，再退出。关闭窗口会尝试恢复并退出。

[升级与托盘说明](release/升级与验收说明.md) · [桌面宿主](product/app/desktop/README.md) · [构建和复测](BUILD.md)

## 从源码运行

应用逻辑在 product/app，桌面宿主在 product/app/desktop，安装器在 installer，测试在 tests。Git 不保存运行时、DLL、映像或安装包。将本版原始便携 ZIP 放到源码根目录，用 Python 3.12 还原依赖。脚本核对发行包的 SHA-256，仅提取所需依赖，不覆盖已修改的文件。

```bat
python -X utf8 runtime.py
cmd /c product\app\desktop\build.cmd
product\python\python.exe -B -X utf8 tests\test_engine.py
```

编译需 Windows .NET Framework 64 位编译器，内嵌窗口需 WebView2 Runtime。再打包请下载 [原版 1.6.7 ZIP](https://github.com/FerrierElysia/iOS-fake-location/releases/download/v1.6.7/fakeloc-portable-v1.6.7.zip) 并按 BUILD.md 操作。打包前用干净副本，避免把用户数据带入包内。

仅用于本人或经授权的测试。项目原创部分沿用根目录许可，第三方依赖保留各自许可，见 [组件说明](product/第三方组件许可.txt)。

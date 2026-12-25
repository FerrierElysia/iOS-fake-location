# FakeLoc 2.1.1 构建和复测

源码位于 product/app。还原运行时的方法见仓库 README。普通用户只需安装版或便携 ZIP。

## 干净解压验收

在 Windows 11 x64 上，准备 Python 3.12、Node.js、Edge、WebView2、.NET Framework 64 位编译器。把原封未改的 2.1.1 便携 ZIP 和校验文件放入 release 目录。复测需要暂时启动桌面窗口，请先退出其他 FakeLoc 实例。

    npm install --no-save --no-package-lock playwright@1.62.1
    python -X utf8 verify_release.py ..\fakeloc-portable-v2.1.0.zip

可省略上一个版本的路径。脚本会在临时目录解压新包，运行测试并更新 verification。tests/test_tray.py 在临时目录加载真实桌面程序集，使用本地替身服务和 WinForms 事件测试托盘，未操作手机。tests/test_desktop.py 专门检查在旧服务延迟退出时的立即重开。

## 构建副本

用 runtime.py 恢复依赖，执行 product\app\desktop\build.cmd 编译桌面宿主。改动说明请编辑 guide.txt。重建便携包时使用原始 1.6.7 ZIP 核对第三方组件和内置文件。

    python -X utf8 package.py ..\fakeloc-portable-v1.6.7.zip
    python -X utf8 installer\build.py --launch-test

安装器构建会在临时目录测试自选路径、快捷方式和安装内容。若同级有 FakeLoc-2.1\product\FakeLoc.exe，会额外测试旧版快捷方式升级。--launch-test 会用 Windows Shell 打开临时桌面快捷方式。运行这一步时请先结束其他副本，勿同时运行 verify_release.py。重建会产生新的摘要，请从新包复测并重新生成校验清单。

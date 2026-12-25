# FakeLoc 2.1 桌面宿主

Windows x64 便携客户端使用 WinForms、.NET Framework 4.6.2 或更高版本及 WebView2 Runtime。根目录的 FakeLoc.exe.config 指向本目录，请随可执行文件一起保留。程序通过当前用户的本地目录保存 WebView2 配置。

双击 FakeLoc.exe 或 Start.cmd 进入桌面版。桌面组件无法初始化时，程序会打开默认浏览器并保留服务管理窗口。双击“打开面板.cmd”可以在默认浏览器复用服务。如果尚未启动，会进入浏览器模式。浏览器模式下，请保留服务管理窗口，结束时点击“结束并退出”。工作目录可含中文和空格。

## 窗口操作

最小化时收至托盘，单击、双击、点击通知、右键“打开 FakeLoc”或再次运行快捷方式均可唤回。窗口恢复时保留正常或最大化状态，原屏幕不可见时移回可用区域。右上角 × 和托盘“恢复定位并退出”会尝试清理会话后退出。在关闭过程中再次启动会等待旧进程释放会话。

## 重新编译

使用本目录的 build.cmd 在 Windows x64 本机编译。构建脚本调用系统 .NET Framework 的 64 位 C# 编译器，使用 IconSource.cs 生成应用图标，再将 FakeLoc.cs 和 FakeLoc.manifest 编译到根目录的 FakeLoc.exe。编译前关闭正在使用的该副本，或先复制整个包到临时目录。构建过程无需联网。图标代码和客户端源代码均在本目录中。

## 组件来源

随包的 Microsoft.Web.WebView2.Core.dll 和 Microsoft.Web.WebView2.WinForms.dll 来自 Microsoft.Web.WebView2 1.0.3537.50 的 lib/net462 目录，WebView2Loader.dll 来自 runtimes/win-x64/native 目录。SDK 的原始许可和通知随附于 LICENSE.txt 及 NOTICE.txt。WebView2 Runtime 由本机提供。

[Microsoft.Web.WebView2 1.0.3537.50](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3537.50)

## 服务生命周期

桌面端调用包内 python.exe 启动本机服务，传入动态端口和临时就绪文件。正常退出时，客户端请求服务停止播放、清除会话并等待响应。若收到异常或超时提示，建议在测试机核对定位。系统强制终止可能中断清理。使用 Windows 作业对象限制后台服务生命周期，避免客户端异常关闭后遗留服务。

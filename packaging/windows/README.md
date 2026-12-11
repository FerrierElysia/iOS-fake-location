# Windows 整合包构建说明

这个目录存放 **Windows 便携版**的启动器与打包脚本。程序本体在仓库根目录，
这里是"外壳"——把源码、便携 Python、依赖和缓存组装成一个双击即用的 zip。

## 目录内容

| 文件 | 作用 |
|---|---|
| `Start.cmd` | 用户唯一入口：检查运行时 → 调 `setup.py` |
| `setup.py` | 首次运行向导：检查数据线 / 开发者模式 → 启动控制台 |
| `打开面板.cmd` | 只打开 `http://127.0.0.1:8765/`（浏览器没自动打开时用） |
| `build.ps1` | 组装 zip（见下） |

## 构建

前置条件（都在仓库根目录，且不入 git）：

- `python\` —— Python 3.12 embeddable（python.org 的 `python-3.12.x-embed-amd64.zip`），
  并在 `python312._pth` 末尾追加：

  ```
  ..\app
  ..\app\libs
  ..\app\libs\win32
  ..\app\libs\win32\lib
  import site
  ```

  `import site` 必须加——它让 `libs\sitecustomize.py` 生效，注册 pywin32 的 DLL 目录；
  少了它，`win32security` 会在 `python -m pymobiledevice3` 子进程里加载失败，
  表现成"检测不到手机"。

- `libs\` —— `python fetch_deps.py pymobiledevice3 pywin32` 生成
- `home\.pymobiledevice3\` —— 开发者镜像缓存（可选，带上可离线首次使用）

然后：

```powershell
.\packaging\windows\build.ps1 -Out D:\build\fakeloc-portable-vX.Y.zip
```

## 已知坑（都踩过）

1. **`os.execv` 不转义参数**：启动器里若用 `os.execv` 传带空格的路径，Windows 会在空格处截断。
   现在改用 `subprocess.call`，路径含空格/括号/中文都能跑。
2. **`libs` 裁剪过头**：`pygments`、`prompt_toolkit` 是 `pymobiledevice3` CLI 的**启动依赖**，
   删了会让设备枚举直接崩，而报错又被当成"没插手机"。别裁这几个。
3. **zip 必须从目录内容打包**（`Compress-Archive <dist>\*`），
   不要打包外层文件夹，否则用户解压后会多一层嵌套。
4. **`pycryptodome` 必须锁在 3.x**：4.7.0 的 Windows 轮子（cp315t 与 cp39-abi3 都一样）
   带有无法在 CPython 3.12 初始化的 `_cpuid_c.pyd`，直接 import 报
   `SystemError: initialization of _cpuid_c failed`，更糟的是会弹出系统的
   "python.exe - 损坏的映像" 对话框（错误状态 0xc0e90002）。
   `fetch_deps.py` 里已加 `PINS = {"pycryptodome": "<4"}`，3.23.0 实测 AES 往返正常。

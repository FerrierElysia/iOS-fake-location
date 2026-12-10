# 把仓库源码 + 便携运行时组装成 Windows 整合包
# 用法： .\build.ps1 -Out D:\build\fakeloc-portable-v1.6.1.zip
param(
    [string]$Source = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$Out = "$env:TEMP\fakeloc-portable.zip"
)

$ErrorActionPreference = "Stop"
$stage = Join-Path $env:TEMP ("fakeloc-build-" + [guid]::NewGuid().ToString("n"))
$app = Join-Path $stage "app"

function Need($path, $what) {
    if (-not (Test-Path $path)) { throw "缺少 $what：$path" }
}

Need (Join-Path $Source "fakelocd.py") "程序源码"
Need (Join-Path $Source "python") "便携 Python（python\ 目录）"
Need (Join-Path $Source "libs") "依赖（libs\ 目录，先跑 fetch_deps.py）"

Write-Host "暂存目录: $stage"
New-Item -ItemType Directory -Force -Path $app | Out-Null

# 1) 程序本体
foreach ($f in "fakeloc.py", "fakelocd.py", "fakeloc_engine.py", "plat.py", "requirements.txt", "LICENSE", "README.md") {
    Copy-Item (Join-Path $Source $f) $app
}
foreach ($d in "static", "routes") {
    Copy-Item (Join-Path $Source $d) (Join-Path $app $d) -Recurse
}

# 2) 启动器
Copy-Item (Join-Path $PSScriptRoot "setup.py") $app
Copy-Item (Join-Path $PSScriptRoot "Start.cmd") $stage
Copy-Item (Join-Path $PSScriptRoot "打开面板.cmd") $stage
Copy-Item (Join-Path $PSScriptRoot "使用说明.txt") $stage -ErrorAction SilentlyContinue
Copy-Item (Join-Path $PSScriptRoot "第三方组件许可.txt") $stage -ErrorAction SilentlyContinue

# 3) 运行时与依赖
Copy-Item (Join-Path $Source "python") (Join-Path $stage "python") -Recurse
Copy-Item (Join-Path $Source "libs") (Join-Path $app "libs") -Recurse
if (Test-Path (Join-Path $Source "home\.pymobiledevice3")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $app "home") | Out-Null
    Copy-Item (Join-Path $Source "home\.pymobiledevice3") (Join-Path $app "home") -Recurse
}

# 4) 去掉缓存
Get-ChildItem $stage -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

# 5) 打包（注意是目录内容，不是目录本身）
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Out) | Out-Null
if (Test-Path $Out) { Remove-Item $Out -Force }
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $Out -Force

$size = [math]::Round((Get-Item $Out).Length / 1MB, 1)
Write-Host "已生成: $Out  ($size MB)"
Remove-Item $stage -Recurse -Force

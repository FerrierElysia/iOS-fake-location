from pathlib import Path, PurePosixPath
from hashlib import sha256
from email.parser import BytesParser
from email.policy import default
from manual import APP,OUT,NAME,TEMP
import io,os,re,zipfile,plistlib,shutil
S=Path('release')
DEST=Path('../发行包/3.0.0-Beta8').resolve()
ROOT='FakeLoc-3.0-B8'
USB='02-USB-Win64'
PACK=DEST/(NAME+'.zip')
PDF=DEST/'FakeLoc-Guide.pdf'
def sha(b):return sha256(b).hexdigest()
def txt(s):return s.strip().replace('\r\n','\n').replace('\n','\r\n')+'\r\n'
def win(s):return txt(s).encode('utf-8-sig')
def cmd(check):
    action='check.py' if check else 'first.py'
    explain='文件与运行环境自检' if check else 'iPhone 首次配置'
    return txt(fr"""@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
title FakeLoc 3 - {explain}
if not exist "%~dp0python\python.exe" goto missing
if not exist "%~dp0app\{action}" goto missing
pushd "%~dp0" || goto missing
echo FakeLoc 3.0.0 Beta 8 - {explain}
"python\python.exe" -B -X utf8 "app\{action}"
set "rc=%errorlevel%"
popd
if not "%rc%"=="0" echo 请根据上方提示操作，或查阅下载与配置手册第 7 页。
goto end
:missing
set "rc=1"
echo 未找到完整文件。请先右键点击整个 ZIP 并选择「全部解压」，再从解压目录打开。
:end
if /i not "%~1"=="--no-pause" pause
exit /b %rc%
""").encode('utf-8')
def pack():
    DEST.mkdir(exist_ok=True,parents=True)
    manifest={n:h for h,n in (s.split('  ',1) for s in (S/'SHA256SUMS.txt').read_text('ascii').splitlines())}
    kit=next(S.glob('*USB-Win64.zip'))
    for f in [kit,S/APP,S/'FakeLoc-Map-Preview.html']:
        assert sha(f.read_bytes())==manifest[f.name],f
    if '--verify-original' in __import__('sys').argv:assert sha((S/APP).read_bytes())=='27012d5637f36349897a30e8630a2e8507a56b6848ac276f82befcb4defcce0c'
    with zipfile.ZipFile(S/APP) as ipa:
        meta=plistlib.loads(ipa.read('Payload/FakeLoc.app/Info.plist'))
        assert meta['CFBundleVersion']=='30008' and meta['CFBundleIdentifier']=='dev.fakeloc.mobile'
        licenses={n.split('/')[-1]:ipa.read(n) for n in ipa.namelist() if n.endswith('LICENSE.txt')}
    shutil.copyfile(OUT/'FakeLoc-Guide.pdf',PDF)
    entries={}
    def add(name,data):
        assert name not in entries and not name.startswith('/') and '..' not in PurePosixPath(name).parts and '\\' not in name and ':' not in name
        assert not name.lower().endswith(('.pyc','.request','.mobileprovision','.mobiledevicepairing','.p12','.key','.pair','.pfx','.log','.conf','.lnk','.reg','.ovpn','.cer','.mobileconfig'))
        entries[name]=data
    add('00-下载与配置手册.pdf',PDF.read_bytes())
    add('00-下载与配置手册.html',(OUT/'FakeLoc-Guide.html').read_bytes())
    add('README.txt',win(f"""
FakeLoc 3.0.0 Beta 8  |  iPhone  |  构建 30008
=============================================
先将整个压缩包解压到本地短路径，再打开「00-下载与配置手册.pdf」。
HTML 版可直接用浏览器查看。两种手册都有工具下载链接与商店二维码。

首次使用
1. 需要 Windows 10/11 x64、iOS 17.4 或更高版本、USB 数据线和 Wi-Fi。
2. 在电脑上通过 iloader 导入 01-iPhone/{APP} 并签名安装。
   iloader 官方下载  https://github.com/nab138/iloader/releases/latest
   Apple 驱动与 iTunes  https://support.apple.com/zh-cn/118290
   iPhone 隧道客户端（二选一）
   AmneziaWG  https://apps.apple.com/cn/app/amneziawg/id6478942365
   WireGuard  https://apps.apple.com/app/id1441195209
3. 启用开发者模式，在 FakeLoc 生成确认码。打开 02-USB-Win64/Start.cmd，
   只输入 FakeLoc 的六位确认码。完成导入并读回配对后再拔线。
4. 在手机上生成并导入 FakeLoc5.conf。先保持隧道关闭。详见手册第 4 页。

日常使用
先在 FakeLoc 准备连接，再到客户端开启 FakeLoc5，返回后连接本机。
结束时先点「恢复原位」，在系统地图确认后再关隧道。
普通个人团队的描述文件 7 天到期。建议第 6 天用同一账号和应用标识覆盖续签。
旧版用户先备份路线，保留原应用，配对可读并已导入隧道时跳过首次配置。

其余文件
02-USB-Win64/Check.cmd  在本机核对内容和运行环境，无需连接手机。
03-Map-Preview.html    电脑浏览器中的地图演练，不会更改手机位置。
Notices                组件信息与许可。SHA256SUMS.txt 是包内文件完整性清单。

请只在有权测试的设备上使用。分享时只分发原始 ZIP。
不要发送已配置的文件夹、Apple 验证码、配对资料、隧道文件、密钥或个人路线。
"""))
    add('01-iPhone/'+APP,(S/APP).read_bytes())
    add(USB+'/Start.cmd',cmd(False))
    add(USB+'/Check.cmd',cmd(True))
    add(USB+'/app/check.py',Path('publish/check.py').read_bytes())
    inventory=[]
    with zipfile.ZipFile(kit) as z:
        assert z.testzip() is None
        for n in sorted(z.namelist()):
            assert n.startswith('FakeLoc-USB/')
            rel=n[len('FakeLoc-USB/'):]
            if rel in ('Start.cmd','Guide.md','Guide.html') or rel.startswith('app/libs/Crypto/SelfTest/'):continue
            assert rel.startswith(('app/','python/'))
            data=z.read(n)
            if rel.endswith('.dist-info/METADATA'):
                pkg=BytesParser(policy=default).parsebytes(data,headersonly=True)
                inventory.append(f"{pkg.get('Name')} {pkg.get('Version')}    {pkg.get('License-Expression','')}")
            add(USB+'/'+rel,data)
    add('03-Map-Preview.html',(S/'FakeLoc-Map-Preview.html').read_bytes())
    for k,b in sorted(licenses.items()):add('Notices/iPhone/'+k,b)
    add('Notices/Windows-components.txt',win('来自 Windows 配置工具内的包元数据。具体许可见各自的 dist-info 目录。\n\n'+'\n'.join(sorted(inventory,key=str.lower))))
    add('Notices/THIRD-PARTY.txt',win("""
FakeLoc 3.0.0 Beta 8  |  第三方组件说明

手机应用与预览
Leaflet 底图库、Locus、idevice、Go、wireguard-go 等的许可文本在 iPhone 子目录及 IPA 内。
地图区域数据来自 Natural Earth。高德和 OpenStreetMap 在线图块由各服务提供。
手册中的截图使用示例路线和模拟状态。地图标注归相应服务提供方所有。
地点搜索按用户操作向 Photon 发出请求。各网络服务适用其自身的条款。
https://leafletjs.com/
https://www.naturalearthdata.com/
https://lbs.amap.com/
https://www.openstreetmap.org/copyright
https://github.com/komoot/photon
https://github.com/jkcoxson/idevice
https://git.zx2c4.com/wireguard-go/

电脑配置工具
嵌入式 Python 3.12 x64 的许可文本见 02-USB-Win64/python/LICENSE.txt。
pymobiledevice3 11.67.2 的 Python 源文件和 GPL-3.0-or-later 许可随工具保留，见
02-USB-Win64/app/libs/pymobiledevice3 和同目录版本对应的 dist-info 文件夹。
https://github.com/doronz88/pymobiledevice3
Windows-components.txt 列出按元数据识别的组件。USB 连接脚本见 app/first.py。
Apple 开发映像缓存在 app/DDI，仅用于有权进行的设备开发测试。
第三方组件、商标和开发资料的权利归各自权利人所有。
iloader、AmneziaWG、WireGuard 客户端需从相应官方渠道获取。
"""))
    assert len(entries)==len(set(n.casefold() for n in entries))
    add('SHA256SUMS.txt',''.join(sha(b)+'  '+n+'\n' for n,b in sorted(entries.items())).encode('utf-8'))
    tmp=TEMP/'distribution.zip'
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in entries.items():
            z.writestr(ROOT+'/'+name,data,compress_type=zipfile.ZIP_STORED if name.endswith('.ipa') else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None
        assert all(z.read(ROOT+'/'+n)==d for n,d in entries.items())
    os.replace(tmp,PACK)
    digest=sha(PACK.read_bytes())
    (DEST/'SHA256SUMS.txt').write_text(''.join(sha(p.read_bytes())+'  '+p.name+'\n' for p in [PACK,PDF]),'ascii')
    print(PACK,len(entries),PACK.stat().st_size,digest)
if __name__=='__main__':pack()

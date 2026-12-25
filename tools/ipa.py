"""Package arm64 for local development signing. No Apple account data is used."""
from pathlib import Path
import zipfile,plistlib,struct,io
from PIL import Image
root='Payload/FakeLoc.app/'
out=Path('release/FakeLoc-3.0.0-beta8-iPhone.ipa')
out.parent.mkdir(exist_ok=True)
info=dict(CFBundleDevelopmentRegion='zh_CN',CFBundleIdentifier='dev.fakeloc.mobile',
    CFBundleDisplayName='FakeLoc',CFBundleExecutable='FakeLoc',CFBundleName='FakeLoc',
    CFBundlePackageType='APPL',CFBundleInfoDictionaryVersion='6.0',
    CFBundleShortVersionString='3.0.0',CFBundleVersion='30008',
    CFBundleSupportedPlatforms=['iPhoneOS'],MinimumOSVersion='17.4',
    LSRequiresIPhoneOS=True,UIDeviceFamily=[1],UIRequiredDeviceCapabilities=['arm64'],
    UISupportedInterfaceOrientations=['UIInterfaceOrientationPortrait','UIInterfaceOrientationLandscapeLeft','UIInterfaceOrientationLandscapeRight'],
    UIUserInterfaceStyle='Light',UIStatusBarStyle='UIStatusBarStyleDarkContent',
    UILaunchScreen={},UIFileSharingEnabled=True,LSSupportsOpeningDocumentsInPlace=True,
    UIApplicationSceneManifest={'UIApplicationSupportsMultipleScenes':False,
        'UISceneConfigurations':{'UIWindowSceneSessionRoleApplication':[{'UISceneConfigurationName':'Main','UISceneDelegateClassName':'Scene'}]}},
    NSBonjourServices=['_remotepairing._tcp'],
    NSLocalNetworkUsageDescription='查询本机配对服务公布的端口，并通过本机隧道连接已授权的开发者服务。',
    NSLocationWhenInUseUsageDescription='用来核对模拟位置来源，并在你切到地图等应用时持续更新已启动的定位会话。不会保存真实轨迹。可在侧栏关闭后台运行。',
    UIBackgroundModes=['location'],
    CFBundleIcons={'CFBundlePrimaryIcon':{'CFBundleIconFiles':['AppIcon60x60']}})
def check_binary(data):
    magic,cpu,sub,filetype,ncmds,sizeofcmds,flags,_=struct.unpack_from('<8I',data)
    assert (magic,cpu,filetype)==(0xfeedfacf,0x100000c,2)
    assert flags&1 and flags&128 and flags&0x200000
    off=32;libs=set();platform=False;main=False
    for _ in range(ncmds):
        cmd,size=struct.unpack_from('<II',data,off)
        if cmd==0x32:
            plat,target=struct.unpack_from('<II',data,off+8)
            assert plat==2 and target==0x110400
            platform=True
        if cmd==0x80000028:main=True
        if cmd==12:
            pos=off+struct.unpack_from('<I',data,off+8)[0]
            lib=data[pos:off+size].split(b'\0')[0].decode()
            assert lib.startswith(('/System/Library/Frameworks/','/usr/lib/'))
            libs.add(lib.rsplit('/',1)[1])
        off+=size
    assert platform and main and {'UIKit','Foundation','CoreLocation','WebKit','Security'}.issubset(libs)
    print('PASS iOS 17.4 arm64 Mach-O executable, PIE, two-level imports, LC_MAIN and system dependencies')
def package():
    data=Path('build/FakeLoc').read_bytes()
    check_binary(data)
    with zipfile.ZipFile(out,'w') as archive:
        def add(name,payload,mode=0o644):
            item=zipfile.ZipInfo(root+name,(2026,12,23,0,0,0))
            item.create_system=3;item.external_attr=(0o100000|mode)<<16
            archive.writestr(item,payload,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
        add('Info.plist',plistlib.dumps(info));add('FakeLoc',data,0o755)
        for f in sorted(Path('UI').iterdir()):
            if f.is_file():add('UI/'+f.name,f.read_bytes())
        icon=Image.open('UI/icon.png').convert('RGBA')
        opaque=Image.new('RGB',icon.size,'#102333')
        opaque.paste(icon,mask=icon.getchannel('A'))
        for scale in (2,3):
            buf=io.BytesIO()
            opaque.resize((60*scale,)*2,Image.Resampling.LANCZOS).save(buf,'PNG')
            add('AppIcon60x60@%dx.png'%scale,buf.getvalue())
    with zipfile.ZipFile(out) as archive:
        assert archive.testzip() is None
        packaged=plistlib.loads(archive.read(root+'Info.plist'))
        assert packaged['UIBackgroundModes']==['location'] and packaged['NSLocationWhenInUseUsageDescription']
        assert len(packaged['UISupportedInterfaceOrientations'])==3 and packaged['CFBundleVersion']=='30008'
        assert all(n.startswith(root) and '\\' not in n and '..' not in n for n in archive.namelist())
        assert archive.getinfo(root+'FakeLoc').external_attr>>16==0o100755
        for f in ['index.html','app.js','style.css','icon.png','leaflet.css','leaflet.js','geo.js','regions.js','examples.js','session.js','library.js','journal.js','screen.js']:
            assert archive.read(root+'UI/'+f)==Path('UI',f).read_bytes()
        assert not any(n.lower().endswith(('.p12','.pair','.mobileprovision','.pem','.key','.ddi')) for n in archive.namelist())
    print('PASS IPA resources, Info.plist, permissions and CRC',out.stat().st_size)
if __name__=='__main__':package()

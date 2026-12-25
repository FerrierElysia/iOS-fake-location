"""Build the portable artifact using the current product folder and a clean base ZIP."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from hashlib import sha256
import sys, json, os, datetime
if not __debug__:raise RuntimeError("Run with assertions enabled")
src=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'fakeloc-portable-v1.6.7.zip'
assert sha256(src.read_bytes()).hexdigest()=='95bb7d786352a5d3a715b7f4ee4184c8dd787fedc94f919c9738fab8f1465a62'
work=Path(__file__).resolve().parent
base=work/'product'
dest=work/'release'
dest.mkdir(exist_ok=True)
zipname=dest/'fakeloc-portable-v2.1.1.zip'

def as_txt(path, text):
    path.write_bytes(('\ufeff' + '\r\n'.join(text.splitlines()) + '\r\n').encode('utf-8'))

with ZipFile(src) as orig:
    as_txt(base/'使用说明.txt',(work/'guide.txt').read_text(encoding='utf8'))
    old=orig.read('第三方组件许可.txt').decode('utf-8-sig').lstrip('\ufeff').replace('\r\r\n','\n')
    as_txt(base/'第三方组件许可.txt',"""FakeLoc 2.1.1 额外组件说明

坐标转换区域近似数据来自 Natural Earth，1:50m Admin 0 Countries，公有领域。
https://www.naturalearthdata.com/about/terms-of-use/
仅用于计算是否转换，非精确边界。来源文件链接保留在 app/static/regions.js。
手机端使用 Leaflet 1.9.4，许可见 app/mobile/LICENSE.txt。
二维码由 Segno 1.6.6 本地生成，许可见 app/segno/LICENSE。
https://pypi.org/project/segno/1.6.6/
发行包未收录 PyWin32.chm、部分 Windows 示例、开发头文件及测试用例。

桌面客户端使用 Microsoft.Web.WebView2 SDK 1.0.3537.50。
随附的 Core、WinForms 与 x64 Loader 组件及其许可、声明见
app\\desktop\\LICENSE.txt 和 app\\desktop\\NOTICE.txt。
WinForms 宿主源码、图标源码、构建脚本和组件来源见 app\\desktop。
本机提供 .NET Framework 和 WebView2 Runtime。桌面宿主未做发布者代码签名。
本版本保留基础包的 Python、第三方依赖、内置路线、Leaflet 和镜像缓存。
在对外发行前，请单独核对包含的镜像、SDK、地图服务及各项依赖的分发条件。

以下保留原版 1.6.7 自带的第三方说明
--------------------------------------------------------
"""+old)
    original_files={i.filename for i in orig.infolist() if not i.is_dir()}
    def trim(name):
        return name=='app/libs/PyWin32.chm' or name.startswith(('app/libs/win32/Demos/','app/libs/win32/test/','app/libs/win32/include/','app/libs/win32/libs/','app/libs/adodbapi/examples/','app/libs/adodbapi/test/'))
    names=set()
    for file in base.rglob('*'):
        if not file.is_file() or '__pycache__' in file.parts or file.suffix in ('.pyc','.pyo'):continue
        name=file.relative_to(base).as_posix()
        if trim(name):continue
        if name.startswith(('app/home/','app/libs/','app/routes/','python/','app/static/leaflet/')):
            if name not in original_files:raise ValueError(f"Unexpected data: {name}")
            if orig.read(name)!=file.read_bytes():raise ValueError(f"Unexpected dependency change: {name}")
        names.add(name)
    missing=original_files-names
    assert all(trim(n) for n in missing),missing
    print("Omitted",len(missing),"non-runtime files")
    print('New files:',len(names-original_files))
    assert {'app/desktop/WebView2Loader.dll','FakeLoc.exe','app/static/workspace.js','app/versions.py'}<=names
    assert len(names)==len(set(s.casefold() for s in names))
    package=zipname.with_suffix('.part')
    with ZipFile(package,'w',ZIP_DEFLATED,compresslevel=6) as output:
        for folder in ('app/home/','app/home/routes/','app/home/.pymobiledevice3/'):
            output.writestr(folder,b'')
        for name in sorted(names,key=lambda x:('/' in x,x)):
            output.write(base/name, name)
    with ZipFile(package) as z:
        assert z.testzip() is None
        print('ZIP',len(z.infolist()), 'entries, expanded',sum(i.file_size for i in z.infolist()))
    package.replace(zipname)
    mobile=dest/'FakeLoc-Mobile-2.1.1.zip'
    with ZipFile(mobile,'w',ZIP_DEFLATED,compresslevel=8) as z:
        for item in sorted((base/'app/mobile').iterdir()):z.write(item,item.name)
    with ZipFile(mobile) as z:assert z.testzip()==None
    Path(str(mobile)+'.sha256').write_text(sha256(mobile.read_bytes()).hexdigest()+'  '+mobile.name+'\n',encoding='ascii')
hash_val=sha256(zipname.read_bytes()).hexdigest()
print('size',zipname.stat().st_size,'sha256',hash_val)
(dest/(zipname.name+'.sha256')).write_text(hash_val+'  '+zipname.name+'\n',encoding='ascii')

"""Run with Python 3.12 x64 and PIL. Downloads only pinned build dependencies."""
from pathlib import Path
import hashlib,subprocess as sp,sys,zipfile,urllib.request,shutil
b=Path("build")
b.mkdir(exist_ok=True)
def unpack(url,sha,accept):
    dest=b/url.rsplit('/',1)[-1]
    if not dest.exists():
        with urllib.request.urlopen(url,timeout=120) as src, dest.open('wb') as out:
            shutil.copyfileobj(src,out)
    if hashlib.sha256(dest.read_bytes()).hexdigest()!=sha:
        raise RuntimeError('Checksum mismatch. Remove the bad archive and retry: '+str(dest))
    with zipfile.ZipFile(dest) as pkg:
        for f in pkg.namelist():
            if accept(f): pkg.extract(f,b)
if not Path('tools/py/ziglang/zig.exe').exists():
    sp.run([sys.executable,'-m','pip','install','--target','tools/py','ziglang==0.14.1'],check=True)
unpack('https://github.com/jkcoxson/idevice/releases/download/v0.1.68/idevice-xcframework-v0.1.68.zip',
 'c9eccdd1942de756d746a2569d93302774ab0eff1cff314ec8118f768b3d8dc7',
 lambda f:f.startswith('swift/IDevice.xcframework/ios-arm64/'))
unpack('https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-x86_64.zip',
 '3a8a99a53ba23f48e8f9c41214e3170a97aeb1b0b7d9dd2eb4e2c514669a2797',
 lambda f:'/bin/' in f and f.endswith(('.dll','/ld.lld.exe','/llvm-objdump.exe','/llvm-nm.exe','/llvm-ar.exe')))
unpack('https://dl.google.com/go/go1.26.12.windows-amd64.zip',
 '9c7ccefaccc9865cc5493fb02f6eddc053d45acbc6e86f30ab6c400613d7fcf4',
 lambda f:f.startswith('go/'))
for t in ['crossgo','cross','ipa']:sp.run([sys.executable,'tools/'+t+'.py'],check=True)


"""Windows cross-link. Only reviewed iOS runtime imports. No runtime symbol lookup."""
from pathlib import Path
import subprocess as sp,json
b=Path('build')
root=Path('..') if Path('../tools/py/ziglang/zig.exe').is_file() else Path('.')
llvm=next((root/b).glob('llvm-mingw-*-ucrt-x86_64/bin'))
zig=root/'tools/py/ziglang'
ffi=root/b/'swift/IDevice.xcframework/ios-arm64'
objects=[]
for f in ('Engine.c','LocalService.c','Store.m','App.m'):
    o=b/(f+'.o')
    sp.run([zig/'zig.exe','cc','-target','aarch64-ios.17.4','-fblocks','-fobjc-arc','-Os','-Wall','-Werror','-I',ffi/'Headers','-isystem',zig/'lib/libc/include/any-macos-any','-c',Path('Native')/f,'-o',o],check=True)
    objects.append(o)
app=(b/'App.m.o').read_bytes()
for needle in (b'_NSRunLoopCommonModes',b'backgroundActivitySession',b'setAllowsBackgroundLocationUpdates:',
               b'startUpdatingLocation',b'stopUpdatingLocation',b'setContentInsetAdjustmentBehavior:',b'viewSafeAreaInsetsDidChange'):
    assert needle in app, 'missing playback or layout interface: '+repr(needle)
assert b'_kCFBooleanTrue' in (b/'Store.m.o').read_bytes(), 'Keychain query must request data with CFBoolean'
for symbol in (b'_FLReady',b'beginBackgroundTaskWithName:expirationHandler:',b'endBackgroundTask:'):
    assert symbol in (b/'App.m.o').read_bytes(), symbol
stubs=[]
for lib,syms in json.loads(Path('tools/imports.json').read_text()).items():
    path='/usr/lib/'+lib+'.dylib' if lib.startswith('lib') else f'/System/Library/Frameworks/{lib}.framework/{lib}'
    f=b/(lib+'.tbd')
    f.write_text("""--- !tapi-tbd
tbd-version: 4
targets: [ arm64-ios ]
install-name: '%s'
exports:
  - targets: [ arm64-ios ]
    symbols: [ %s ]
...
"""%(path,', '.join(map(repr,syms))))
    stubs.append(f)
sp.run([llvm/'ld.lld.exe','-flavor','darwin','-arch','arm64','-platform_version','ios','17.4','18.0','-dead_strip','-no_fixup_chains','-adhoc_codesign','-S','-x','-o',b/'FakeLoc',*objects,ffi/'libidevice_ffi.a',b/'local.a',*stubs],check=True)
# A missing root isa word turns the first field into a write to object metadata.
import re
meta=sp.check_output([llvm/'llvm-objdump.exe','--macho','--objc-meta-data',b/'FakeLoc']).decode('utf8',errors='replace')
(b/'objc.log').write_text(meta,encoding='utf-8')
starts=[int(n) for n in re.findall(r'instanceStart\s+(\d+)',meta)]
assert len(starts)>=6 and min(starts)>=8, 'Missing Objective-C instance header'
for field in ('web','_window'):
    found=re.search(r'offset 0x[0-9a-f]+ (\d+)\s+name 0x[0-9a-f]+ '+field+r'\b',meta)
    # llvm-objdump prints an 8-byte value for a 4-byte arm64 offset slot.
    assert found and (int(found.group(1)) & 0xffffffff)==8, field
print('PASS object header, Scene.window and Panel.web layout')
print(sp.check_output([llvm/'llvm-objdump.exe','--macho','--dylibs-used',b/'FakeLoc']).decode())


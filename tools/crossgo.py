"""Build the iOS transport with a pinned Go toolchain on Windows."""
from pathlib import Path
import os,subprocess as sp
root=Path('..') if Path('../tools/py/ziglang/zig.exe').is_file() else Path('.')
b=(root/'build').resolve()
zig=(root/'tools/py/ziglang').resolve()
llvm=next(b.glob('llvm-mingw-*-ucrt-x86_64/bin'))
go=b/'go/bin/go.exe'
def quoted(path):
    s=str(path)
    return '"'+s+'"' if ' ' in s else s
env=dict(os.environ,PATH=os.pathsep.join([str(go.parent),str(llvm),os.environ['PATH']]),
         GOCACHE=str(b/'gocache'),GOPATH=str(b/'gp'),GOTOOLCHAIN='local',CGO_ENABLED='0')
def run(*args):
    sp.run([go,*args],env=env,cwd='Link',check=True)
run('mod','download')
run('mod','verify')
run('test','-count=2','-timeout','40s','.')
cc=quoted(zig/'zig.exe')+' cc -target aarch64-ios.17.4 -isystem '+quoted(zig/'lib/libc/include/any-macos-any')+' -I'+quoted(Path('tools/shim').resolve())+' -Wno-unused-command-line-argument'
env.update(GOOS='ios',GOARCH='arm64',CGO_ENABLED='1',CC=cc)
run('build','-trimpath','-buildvcs=false','-buildmode=c-archive','-ldflags=-extar=llvm-ar.exe','-o','../build/local.a','.')


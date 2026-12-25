"""Inspect user-selected local releases. Extract side by side without running them."""
import ctypes
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import plat

VERSION="2.1.1"
ROOT=Path(__file__).resolve().parents[1]
CHANGES=[
 ["2.1.1","修复托盘唤回、关窗后重新启动和多显示器恢复。安装器支持自选目录。"],
 ["2.1.0","90 秒断连开关、无线与旧机兼容、KML、手机演练、托盘与诊断"],
 ["2.0.0","独立桌面窗口、演练与会话导出、诊断与版本管理"],
 ["1.8 功能","路线编辑、圈数和累计里程、断线提醒和恢复操作"],
 ["1.7 功能","设备选择、版本备份、导入导出 GPX 与 JSON"],
 ["1.6.8 修复","修复覆盖、改名丢点、单次折返、异步退出及参数同步"]
]
# These labels describe changes consolidated into this build, not published intermediate releases.
def releases_dir():
    return Path(plat.user_data_dir())/"releases"

def registered():
    folder=releases_dir()
    return [p.name for p in sorted(folder.glob("v*")) if p.is_dir() and (p/"Start.cmd").is_file() and not p.is_symlink()] if folder.is_dir() else []

def choose_zip():
    # The file dialog is intentionally local, never accept a path supplied by a website.
    from ctypes import wintypes as w
    class Dialog(ctypes.Structure):
        _fields_=[("size",w.DWORD),("owner",w.HWND),("inst",w.HINSTANCE),("filter",w.LPCWSTR),
         ("custom",w.LPWSTR),("ncustom",w.DWORD),("index",w.DWORD),("file",w.LPWSTR),
         ("nfile",w.DWORD),("titlepath",w.LPWSTR),("ntitle",w.DWORD),("initial",w.LPCWSTR),
         ("title",w.LPCWSTR),("flags",w.DWORD),("offset",w.WORD),("ext",w.WORD),
         ("default",w.LPCWSTR),("data",ctypes.c_void_p),("hook",ctypes.c_void_p),("template",w.LPCWSTR),
         ("reserved",ctypes.c_void_p),("reserved2",w.DWORD),("flags2",w.DWORD)]
    buf=ctypes.create_unicode_buffer(32768)
    dial=Dialog()
    dial.size=ctypes.sizeof(Dialog)
    dial.file=ctypes.cast(buf,w.LPWSTR)
    dial.nfile=len(buf)
    dial.filter="FakeLoc ZIP\0*.zip\0\0"
    dial.title="选择受信任的 FakeLoc 便携包，只检查本地文件"
    dial.flags=0x80000|0x1000|0x800|8
    if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(dial)):
        return Path(buf.value)

def inspect_zip(path):
    if path.stat().st_size>300*1024**2:
        raise ValueError("安装包超过 300 MiB")
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
    with ZipFile(path) as z:
        if len(z.infolist())>30000 or sum(i.file_size for i in z.infolist())>800*1024**2:
            raise ValueError("文件数或体积超限")
        names=set()
        for info in z.infolist():
            name=info.filename.rstrip("/")
            parts=name.split("/")
            if not name or any(p in ('','.','..') or p.rstrip(" .")!=p or
                re.match(r'^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)',p,re.I) for p in parts) or any(c in name for c in '\\:*?"<>|') or name.casefold() in names:
                raise ValueError("安装包路径异常或重复")
            names.add(name.casefold())
        if not {"start.cmd","python/python.exe","app/fakelocd.py","app/static/index.html"}.issubset(names):
            raise ValueError("缺少启动文件，请选择标准便携包")
        if "app/release.json" in names:
            data=json.loads(z.read("app/release.json"))
            if data.get("product")!="fakeloc":
                raise ValueError("产品不匹配")
            version=data.get("version","")
        else:
            match=re.fullmatch(r"fakeloc-portable-v(\d+\.\d+\.\d+)\.zip",path.name,re.I)
            version=match[1] if match else ""
        if not re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,4}",version):
            raise ValueError("未识别版本号")
        if z.testzip():
            raise ValueError("安装包 CRC 校验失败")
    return dict(version=version,sha256=digest,filename=path.name)

def install(path,digest):
    dest=releases_dir()
    dest.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=dest) as folder:
        cached=Path(folder)/path.name
        shutil.copyfile(path,cached)
        info=inspect_zip(cached)
        if info['sha256']!=digest:
            raise ValueError("安装包已变动，请再次检查")
        name="v"+info['version']+"-"+digest[:8]
        target=dest/name
        if target.exists():
            raise ValueError("该版本已在列表中")
        with ZipFile(cached) as z:
            z.extractall(Path(folder)/'portable')
        (Path(folder)/'portable').rename(target)
    return name

def open_folder(name):
    if name not in registered():
        raise ValueError("未找到该版本")
    os.startfile(str(releases_dir()/name))


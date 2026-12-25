"""Per-user preferences, device cache verification and Windows diagnostics."""
import hashlib,json,os,tempfile,shutil,subprocess,time,threading
from pathlib import Path
import plat
ROOT=Path(__file__).resolve().parent
BUNDLE=ROOT/'home/.pymobiledevice3/Xcode_iOS_DDI_Personalized'
PINS=json.loads((ROOT/'images.json').read_text('utf8'))
guard=threading.RLock()
def base():
    return Path(plat.user_data_dir())
def configure():
    # Keep all pairing material out of the portable folder.
    import pymobiledevice3.common as common
    common._HOMEFOLDER=base()/'device-cache'
def save_atomic(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)
def prefs():
    try:
        data=json.loads((base()/'preferences-21.json').read_text('utf8'))
        if isinstance(data,dict):return data
    except (OSError,ValueError):pass
    return {}
def update(**values):
    with guard:
        data=prefs()
        data.update(values)
        save_atomic(base()/'preferences-21.json',json.dumps(data,allow_nan=False).encode())
        return data
def matches(path,key):
    try:
        with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==PINS[key]
    except OSError:return False
def verified(folder=BUNDLE):
    return all(matches(folder/key,key) for key in PINS)
def prepare_ddi():
    from pymobiledevice3.common import get_home_folder
    dest=get_home_folder()/BUNDLE.name
    # Always use this release's vetted legacy personalized assets.
    for key in PINS:
        if matches(dest/key,key):continue
        content=(BUNDLE/key).read_bytes()
        if hashlib.sha256(content).hexdigest()!=PINS[key]:
            raise RuntimeError("镜像文件校验失败，请重新解压可信发行包")
        save_atomic(dest/key,content)
    return dest
def windows_probe():
    if os.name!='nt':return '此系统未提供检查'
    try:
        out=subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/pnputil.exe'),'/enum-devices','/connected'],capture_output=True,timeout=6,creationflags=subprocess.CREATE_NO_WINDOW)
        if out.returncode!=0:return '无法读取系统枚举'
        return '已枚举 Apple 硬件' if b'VID_05AC' in out.stdout.upper().replace(b'\0',b'') else '未识别到 Apple USB 硬件，请核对线缆与驱动'
    except (OSError,subprocess.TimeoutExpired):return '系统枚举未完成'
def profile_proxy(url):
    from urllib.parse import urlsplit
    if not isinstance(url,str) or len(url)>256:raise ValueError("代理地址无效")
    if url:
        u=urlsplit(url)
        if u.scheme not in ('http','https') or not u.hostname or not u.port or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:
            raise ValueError("请填写不带账号的 HTTP(S) 代理和端口")
    return update(proxy=url)


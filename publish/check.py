"""Offline download integrity check. No device operations or network activity."""
from pathlib import Path
from hashlib import sha256
import subprocess,sys
def main():
    base=Path(__file__).resolve().parents[2]
    manifest=base/'SHA256SUMS.txt'
    lines=manifest.read_text('utf-8').splitlines()
    print('正在核对安装包与配置工具，共',len(lines),'个文件。',flush=True)
    errors=[]
    seen=set()
    for line in lines:
        digest, rel=line.split('  ',1)
        f=(base/rel).resolve()
        if not f.is_relative_to(base) or rel in seen or len(digest)!=64:raise ValueError()
        seen.add(rel)
        try: ok=sha256(f.read_bytes()).hexdigest()==digest
        except OSError:ok=False
        if not ok:errors.append(rel)
    if not seen or not any(n.endswith('.ipa') for n in seen) or '02-USB-Win64/app/first.py' not in seen:raise ValueError()
    if errors:
        print('缺失或内容不一致的文件数',len(errors))
        for name in errors[:5]:print('  ',name)
        return 1
    rc=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).with_name('first.py')),'--self-test']).returncode
    if not rc:print('校验通过。文件、运行环境和开发映像均已检查。没有连接手机。')
    return rc
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,UnicodeError):print('无法读取校验信息。请完整解压原始 ZIP 文件后重试。');sys.exit(1)

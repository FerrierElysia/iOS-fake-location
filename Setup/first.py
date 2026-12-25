"""FakeLoc Mobile | one-time, USB-only onboarding. No network server or mobile secret log."""
from pathlib import Path
import asyncio,sys,logging,hashlib,uuid,plistlib,secrets
from pymobiledevice3 import usbmux
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.remote.tunnel_service import RemotePairingLockdownService
from pymobiledevice3.exceptions import RemotePairingCompletedError
from pymobiledevice3.services.house_arrest import HouseArrestService
from pymobiledevice3.services.installation_proxy import InstallationProxyService

class SetupError(Exception): pass
class AppPair(RemotePairingLockdownService):
    """Create a separate, device-authorized record. Never reuse the computer's pairing."""
    _new=None
    @property
    def pair_record(self): return self._new
    def save_pair_record(self):
        key=self.ed25519_private_key
        self._new=dict(public_key=key.public_key().public_bytes_raw(), private_key=key.private_bytes_raw(),
                       identifier=self.identifier)
        if self.peer_alt_irk is not None: self._new['alt_irk']=self.peer_alt_irk

async def issue(dev):
    channel=await AppPair.create(dev)
    channel.identifier=str(uuid.uuid4()).upper()
    try:
        try: await channel.connect(autopair=True)
        except RemotePairingCompletedError: pass
        if not channel.pair_record: raise SetupError('iPhone 未返回配对确认，请检查开发者模式。')
        return plistlib.dumps(channel.pair_record)
    finally:
        await channel.close()

HASHES={
    'image':('Image.dmg','0de55b0ccde9d5790c9c9f4e1a413225443fce7ea75acb503aca11e7d8156646'),
    'trust':('Image.trustcache','f0fb56da2829f69b8aae113584349635738e68d77c82a726ed72040890f16bf4'),
    'manifest':('BuildManifest.plist','3c4eee2be4a0a853044dc32dbbd62699302b1dfd317aaf4f1cf36368b7639bb0')}
def developer_image(chip,folder=None):
    if not isinstance(chip,int) or chip<=0: raise SetupError('无法读取本机映像标识。')
    folder=folder or Path(__file__).resolve().parent/'DDI'
    result=dict(chip=chip)
    for field,(name,digest) in HASHES.items():
        data=(folder/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise SetupError('开发映像校验失败，请重新解压。')
        result[field]=data
    return plistlib.dumps(result,fmt=plistlib.FMT_BINARY)

async def transfer(dev,house,code,ddi):
    root='/Documents/FakeLoc.'
    try: proof=await house.get_file_contents(root+'request')
    except Exception as ex: raise SetupError('请先在手机 App 点「生成确认码」，保持应用在前台。') from ex
    if len(code)!=6 or not code.isascii() or not code.isdigit() or not secrets.compare_digest(proof,code.encode()):
        raise SetupError('确认码不匹配，未创建配对。')
    names=await house.listdir('/Documents')
    if 'FakeLoc.pair' in names: raise SetupError('已有待导入资料，请先在手机端导入，或移除后再试。')
    await house.set_file_contents(root+'ddi',ddi)
    # Only issue credentials if the request still belongs to the same foreground session.
    if not secrets.compare_digest(proof,await house.get_file_contents(root+'request')):
        raise SetupError('手机上的请求已变化，请重新打开首次配置并核对确认码。')
    record=await issue(dev)
    blob=plistlib.dumps(dict(code=code,record=record),fmt=plistlib.FMT_BINARY)
    try:
        await house.set_file_contents(root+'pair.part',blob)
        await house.rename(root+'pair.part',root+'pair')
    except (Exception,asyncio.CancelledError):
        try: await house.rm_single(root+'pair.part',force=True)
        except Exception: pass
        raise

async def main(check=False):
    phones=[d for d in await usbmux.list_devices() if d.is_usb]
    print('USB 设备数量',len(phones))
    if len(phones)!=1:
        if check:return
        raise SetupError('请用数据线连接一台已解锁的 iPhone，关闭其他连接工具，并检查 Apple 驱动。')
    async with await create_using_usbmux(phones[0].serial,connection_type='USB',autopair=not check) as dev:
        print('已信任此电脑' if dev.paired else '尚未信任此电脑')
        if not dev.paired:
            if check:return
            raise SetupError('手机尚未信任这台电脑，解锁并确认「信任」后重试。')
        version=dev.short_info.get('ProductVersion','0.0')
        print('系统版本',version)
        if tuple(map(int,version.split('.')[:2]))<(17,4): raise SetupError('手机版需要 iOS 17.4 或更新版本。')
        enabled=await dev.get_developer_mode_status()
        print('开发者模式',bool(enabled))
        async with InstallationProxyService(dev) as ip:
            apps=await ip.get_apps(application_type='User')
        choices=[b for b,obj in apps.items() if (obj.get('CFBundleName')=='FakeLoc' or obj.get('CFBundleDisplayName')=='FakeLoc') and obj.get('CFBundleExecutable')=='FakeLoc' and str(obj.get('CFBundleShortVersionString','')).startswith('3.')]
        print('找到 FakeLoc 3 应用数量',len(choices))
        if check:return
        if not enabled: raise SetupError('请先在设置 → 隐私与安全性中启用开发者模式。')
        if len(choices)!=1: raise SetupError('请先签名安装且只保留一个 FakeLoc 3，打开它生成确认码。')
        print('即将经 USB 创建一份仅供本机 App 使用的新配对，并传入开发者映像。')
        print('目标应用',choices[0])
        print('只输入 FakeLoc 自己显示的确认码，不要输入 Apple 登录验证码。')
        code=input('请核对目标后输入 App 显示的六位确认码，回车取消 > ').strip()
        if not code:return
        ddi=developer_image(await dev.get_value(key='UniqueChipID'))
        async with await HouseArrestService.create(dev,choices[0],documents_only=True) as house:
            async with asyncio.timeout(120): await transfer(dev,house,code,ddi)
        print('资料已传入。请立即点手机上的「完成导入」，确认成功再拔线。')
if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:
        if '--self-test' in sys.argv:
            assert len(developer_image(1))>1024
            print('Runtime imports and image checks OK')
        else: asyncio.run(main('--check' in sys.argv))
    except SetupError as e:print(e);sys.exit(2)
    except KeyboardInterrupt:sys.exit(130)
    except Exception as e:
        print('未完成。请解锁手机，检查 USB 信任、Apple 驱动和 App 文件共享。错误类型',type(e).__name__)
        sys.exit(1)


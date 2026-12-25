"""Probe only this product and its prerequisites. No pairing, signing or location changes."""
import asyncio,logging
from pymobiledevice3 import usbmux
from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.services.installation_proxy import InstallationProxyService
from pymobiledevice3.services.house_arrest import HouseArrestService
from pymobiledevice3.remote.tunnel_service import RemotePairingLockdownService
async def probe():
    ds=[d for d in await usbmux.list_devices() if d.is_usb]
    print("USB phones",len(ds))
    if len(ds)!=1:return
    async with await create_using_usbmux(ds[0].serial,connection_type='USB',autopair=False) as dev:
        if not dev.paired: print("Trust required");return
        print("OS",dev.short_info.get("ProductVersion"),"developer mode",await dev.get_developer_mode_status())
        print("Image identifier is available",isinstance(await dev.get_value(key='UniqueChipID'),int))
        try:
            service=await RemotePairingLockdownService.create(dev)
            await service.close()
            print("RemotePairing USB service opens and closes OK")
        except Exception as e:print("Service unavailable",type(e).__name__)
        async with InstallationProxyService(dev) as service:
            apps=await service.get_apps(application_type='User')
        print('WireGuard present',any(b=='com.wireguard.ios' or obj.get('CFBundleExecutable')=='WireGuard' for b,obj in apps.items()))
        print('AmneziaWG present','org.amnezia.awg' in apps)
        matches=[(b,v) for b,v in apps.items() if v.get('CFBundleExecutable')=='FakeLoc' or v.get('CFBundleName')=='FakeLoc' or v.get('CFBundleDisplayName')=='FakeLoc']
        print("FakeLoc count",len(matches))
        if len(matches)!=1:return
        app,info=matches[0]
        print('Build',info.get('CFBundleVersion'),'version',info.get('CFBundleShortVersionString'))
        async with await HouseArrestService.create(dev,app,documents_only=True) as house:
            names=await house.listdir('/Documents')
            print("Document sharing available")
            print("Beta 5 temporary profile present",'FakeLoc5.conf' in names)
            print("Beta 4 temporary profile present",'FakeLoc4.conf' in names)
            for name in ('request','pair','ddi','conf'):
                print(name,'present' if 'FakeLoc.'+name in names else 'absent')
if __name__=='__main__':
    logging.disable(logging.CRITICAL)
    try:asyncio.run(asyncio.wait_for(probe(),15))
    except Exception as exc:print('Read-only check paused',type(exc).__name__)


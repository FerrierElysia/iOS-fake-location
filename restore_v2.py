"""Replay the restore sequence that worked, in a standalone process.

Order is the one used last time:
    connect (fresh session) -> stopLocationSimulation -> stopLocationSimulation
    -> close session -> linger a few seconds -> exit

It also tries the legacy lockdown service (com.apple.dt.simulatelocation) as a
second, independent stop path; on iOS 17+ that service is usually gone, so a
failure there is expected and ignored.
"""
import asyncio
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
for sub in ("win32", "win32/lib", "win32comext"):
    p = os.path.join(ROOT, "libs", sub)
    if os.path.isdir(p):
        sys.path.insert(0, p)
dll = os.path.join(ROOT, "libs", "pywin32_system32")
if os.path.isdir(dll):
    os.add_dll_directory(dll)
    os.environ["PATH"] = dll + os.pathsep + os.environ.get("PATH", "")
home = os.path.join(ROOT, "home")
os.makedirs(home, exist_ok=True)
os.environ["USERPROFILE"] = home
os.environ["HOME"] = home

import fakeloc_engine as eng


async def main():
    loc = eng.Locator()
    print("1) connect (fresh session)", flush=True)
    await loc.connect()
    print("   connected:", loc.connected, flush=True)

    for i in (1, 2):
        try:
            await loc.clear()
            print("2.%d) DVT stopLocationSimulation -> ok" % i, flush=True)
        except Exception as e:
            print("2.%d) DVT stop -> %s: %s" % (i, type(e).__name__, e), flush=True)
        await asyncio.sleep(0.4)

    # independent second path: legacy service, if this iOS still exposes it
    try:
        from pymobiledevice3.lockdown import create_using_usbmux
        from pymobiledevice3.services.simulate_location import DtSimulateLocation

        lockdown = await create_using_usbmux()
        async with DtSimulateLocation(lockdown) as legacy:
            await legacy.clear()
        print("3) legacy simulatelocation stop -> ok", flush=True)
    except Exception as e:
        print("3) legacy simulatelocation stop -> 不可用（%s）" % type(e).__name__, flush=True)

    await loc.close()
    print("4) session closed", flush=True)
    await asyncio.sleep(5)
    print("5) exiting; no session is left open", flush=True)


if __name__ == "__main__":
    asyncio.run(main())

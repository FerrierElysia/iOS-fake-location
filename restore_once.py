"""One-shot hard restore, in a fresh process.

Sequence (matches what fixed a stuck simulated position):
  fresh tunnel -> new DVT session -> stopLocationSimulation x2 -> close session.
The process then exits, so nothing keeps a LocationSimulation session open.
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
    print("1) 建立全新会话…", flush=True)
    await loc.connect()
    print("   connected:", loc.connected, flush=True)

    for i in (1, 2):
        try:
            await loc.clear()
            print("2.%d) stopLocationSimulation -> ok" % i, flush=True)
        except Exception as e:
            print("2.%d) stopLocationSimulation -> %s: %s" % (i, type(e).__name__, e), flush=True)
        await asyncio.sleep(0.4)

    await loc.close()
    print("3) 会话已关闭，进程退出（设备不再处于模拟状态）", flush=True)


if __name__ == "__main__":
    asyncio.run(main())

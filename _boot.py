"""Bootstrap for the bundled Python: puts the extracted wheels and pywin32
stub directories on sys.path and registers the pywin32 DLL directory."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LIBS = os.path.join(ROOT, "libs")


def bootstrap():
    for p in (LIBS,
              os.path.join(LIBS, "win32"),
              os.path.join(LIBS, "win32", "lib"),
              os.path.join(LIBS, "win32comext"),
              os.path.join(LIBS, "Pythonwin")):
        if os.path.isdir(p) and p not in sys.path:
            sys.path.append(p)
    dll = os.path.join(LIBS, "pywin32_system32")
    if os.path.isdir(dll):
        os.add_dll_directory(dll)
        os.environ["PATH"] = dll + os.pathsep + os.environ.get("PATH", "")
    return ROOT

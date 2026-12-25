"""Small platform shims so the same code runs on Windows and macOS.

Everything OS-specific is funnelled through here: data locations, the
clipboard, and handing a URL to the browser.
"""
import os
import subprocess
import sys

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def user_data_dir():
    """Per-user data root (routes, logs) that survives upgrades."""
    if IS_WIN:
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
    elif IS_MAC:
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(
            os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "fakeloc")


def copy_to_clipboard(text):
    """Returns True when the address made it to the clipboard."""
    try:
        if IS_WIN:
            subprocess.run(["clip"], input=text.encode("ascii", "ignore"),
                           check=False, timeout=5)
        elif IS_MAC:
            subprocess.run(["pbcopy"], input=text.encode("utf-8"),
                           check=False, timeout=5)
        else:
            return False
        return True
    except Exception:
        return False


def open_url(url):
    """Hand a URL to the default browser. Never raises."""
    try:
        if IS_WIN:
            os.startfile(url)              # ShellExecute
        elif IS_MAC:
            subprocess.Popen(["open", url])
        else:
            subprocess.Popen(["xdg-open", url])
        return True
    except Exception:
        return False


def is_elevated():
    """Windows-only notion; macOS has no equivalent we need to care about."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

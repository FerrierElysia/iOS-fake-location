r"""Launch a fresh copy of the shipped Windows desktop, without a USB connection.

Usage: product\python\python.exe -B tests\test_release_desktop.py product
Requires x64 Windows with WebView2 installed. Only the temporary copy is run.
"""
import argparse
import ctypes as ct
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.parse


def require(ok, text):
    if not ok:
        raise RuntimeError(text)


def existing_instance():
    """Check the same per-user mutex as FakeLoc.exe. Do not signal any event."""
    sid = subprocess.check_output(
        [str(Path(os.environ["SystemRoot"]) / "System32/whoami.exe"),
         "/user", "/fo", "csv", "/nh"], creationflags=subprocess.CREATE_NO_WINDOW)
    match = re.search(rb"\bS-\d+(?:-\d+)+\b", sid)
    require(match, "Could not determine current Windows user")
    name = "Local\\FakeLoc.Desktop.2." + match[0].decode("ascii")
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.OpenMutexW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
    kernel.OpenMutexW.restype = w.HANDLE
    handle = kernel.OpenMutexW(0x00100000, False, name)  # SYNCHRONIZE
    if handle:
        kernel.CloseHandle(w.HANDLE(handle))
        return True
    err = ct.get_last_error()
    if err != 2:  # ERROR_FILE_NOT_FOUND
        raise ct.WinError(err)
    return False


def runtime_version(root):
    loader = ct.WinDLL(str(root / "app/desktop/WebView2Loader.dll"))
    version = w.LPWSTR()
    result = loader.GetAvailableCoreWebView2BrowserVersionString(None, ct.byref(version))
    require(result == 0 and version.value, "WebView2 unavailable, skipping browser fallback")
    text = version.value
    ct.windll.ole32.CoTaskMemFree(version)
    return text


def window_for(pid):
    user = ct.windll.user32
    callback = ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    matches = []

    @callback
    def visit(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(w.HWND(hwnd), ct.byref(owner))
        if owner.value == pid:
            title = ct.create_unicode_buffer(256)
            user.GetWindowTextW(w.HWND(hwnd), title, 256)
            if title.value == "FakeLoc 2.1":
                matches.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    return matches[0] if matches else None


def embedded_window(process):
    limit = time.monotonic() + 35
    while time.monotonic() < limit:
        require(process.poll() is None, "Desktop quit before embedding WebView2")
        hwnd = window_for(process.pid)
        if hwnd:
            rect = w.RECT()
            if ct.windll.user32.GetWindowRect(w.HWND(hwnd), ct.byref(rect)):
                if rect.right - rect.left > 610 and rect.bottom - rect.top > 420:
                    return hwnd
        time.sleep(.08)
    raise TimeoutError("WebView2 did not replace the startup window")


def verify_requests(log):
    """Check only local UI requests from the isolated WebView2 profile."""
    deadline = time.monotonic() + 7
    while True:
        try:
            data = json.loads(log.read_bytes())
            break
        except (OSError, ValueError):
            if time.monotonic() > deadline:
                raise RuntimeError("WebView2 request log not completed")
            time.sleep(.2)
    kinds = data["constants"]["logEventTypes"]
    sent, good = {}, set()
    for event in data["events"]:
        params = event.get("params", {})
        if event["type"] == kinds["URL_REQUEST_START_JOB"]:
            url = urllib.parse.urlsplit(params.get("url", ""))
            if url.hostname == "127.0.0.1" and url.scheme == "http":
                sent[event["source"]["id"]] = (url.port, url.path, params.get("method"))
        elif event["type"] == kinds["HTTP_TRANSACTION_READ_RESPONSE_HEADERS"]:
            if any(x.startswith("HTTP/1.1 200") for x in params.get("headers", ())):
                good.add(event["source"]["id"])
    passed = [x for key, x in sent.items() if key in good]
    ports = {port for port, route, method in passed if route == "/api/state"}
    require(len(ports) == 1, "WebView2 did not receive HTTP 200 for local state")
    port, = ports
    for path in ["/", "/static/leaflet/leaflet.js", "/static/map.js", "/static/panel.js",
                 "/static/workspace.js", "/static/panel.css", "/static/icons.js"]:
        require((port,path,"GET") in passed, "Missing HTTP 200 for " + path)
    polls = passed.count((port, "/api/state", "GET"))
    actions = passed.count((port, "/api/action", "POST"))
    require(polls >= 2 and actions >= 2, "Startup route or JavaScript polling failed")
    print(f"PASS WebView2 resources, route list and sample ({actions} POST), {polls} state polls")


def run(source):
    require(os.name == "nt" and ct.sizeof(ct.c_void_p) == 8, "Run on x64 Windows")
    require((source / "FakeLoc.exe").is_file(), "Please pass a freshly unpacked release directory")
    require(not existing_instance(), "FakeLoc is running. Existing instance was not touched.")
    print("WebView2", runtime_version(source))
    with tempfile.TemporaryDirectory(prefix="FakeLoc 中文 验证 ") as folder, socket.socket() as no_usb:
        temp = Path(folder).resolve()
        root = temp / "便携版 2.1"
        require(not temp.is_relative_to(source), "Test folder cannot be inside the product")
        shutil.copytree(source, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        no_usb.bind(("127.0.0.1", 0))  # Never listen or reach a real Apple service.
        unavailable = "127.0.0.1:%d" % no_usb.getsockname()[1]
        start = subprocess.STARTUPINFO()
        start.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        start.wShowWindow = subprocess.SW_HIDE
        log = temp / "webview2.json"
        env = dict(os.environ, TEMP=folder, TMP=folder, LOCALAPPDATA=folder,
                   PYMOBILEDEVICE3_USBMUX=unavailable, USBMUXD_SOCKET_ADDRESS=unavailable,
                   WEBVIEW2_USER_DATA_FOLDER=str(temp / "wv-profile"),
                   WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=(
                       '--disable-background-networking --disable-sync --no-proxy-server '
                       f'--log-net-log="{log}"'))
        require(not existing_instance(), "FakeLoc already running, test aborted")
        process = subprocess.Popen([str(root / "FakeLoc.exe")], cwd=root, env=env, startupinfo=start)
        try:
            hwnd = embedded_window(process)
            time.sleep(4)
            require(process.poll() is None and window_for(process.pid) == hwnd,
                    "Desktop window was lost")
            require(ct.windll.user32.PostMessageW(w.HWND(hwnd), 0x0010, 0, 0),
                    "Could not close this test window")
            require(process.wait(timeout=28) == 0, "Desktop shutdown failed")
            require(not list(temp.glob("FakeLoc-*.url.*")), "Temporary endpoint file was not removed")
            require((temp/"wv-profile").is_dir(), "WebView2 did not use isolated data")
            verify_requests(log)
            require(not existing_instance(), "Desktop mutex still active")
            print("PASS desktop startup in Unicode path, WM_CLOSE, backend exit and cleanup")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=8)
            time.sleep(.85)  # Allow WebView2 to release its temporary profile.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).resolve().parents[1]/"product")
    run(parser.parse_args().source.resolve())

"""Exercise the route lifecycle against a running panel (offline mode)."""
import json
import sys
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:%s" % (sys.argv[1] if len(sys.argv) > 1 else "8770")


def api(path, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(BASE + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def show(tag, st):
    print("%-28s -> %s" % (tag, st))


def main():
    _, s = api("/api/state")
    print("initial routes:", s["routes"])

    pts = [[31.23, 121.47], [31.235, 121.475], [31.24, 121.48]]
    code, s = api("/api/action", {"action": "save", "name": "测试保存路线", "points": pts})
    show("save", (code, s.get("saved"), s.get("error")))
    print("routes now:", s["routes"])

    code, s = api("/api/action", {"action": "save", "name": "测试保存路线B", "points": pts})
    show("save second", (code, s.get("saved")))
    print("routes now:", s["routes"])

    code, s = api("/api/action", {"action": "rename", "name": "测试保存路线B.json",
                                  "new_name": "改名后的路线"})
    show("rename user route", (code, s.get("renamed"), s.get("error")))

    code, s = api("/api/action", {"action": "delete", "name": "上海人民广场环线.json"})
    show("delete bundled", (code, s.get("error")))

    code, s = api("/api/action", {"action": "delete", "name": "改名后的路线.json"})
    show("delete user route", (code, s.get("deleted"), s.get("error")))
    print("routes now:", s["routes"])

    # reading back a saved route
    try:
        r = urllib.request.urlopen(BASE + "/api/route?name=" + urllib.parse.quote("测试保存路线.json"),
                                   timeout=15)
        data = json.loads(r.read().decode("utf-8"))
        show("load saved route", (r.status, data.get("name"), len(data.get("points", []))))
    except Exception as e:
        show("load saved route", ("ERR", str(e)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

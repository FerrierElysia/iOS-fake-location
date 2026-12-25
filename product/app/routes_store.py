"""Local route library. Only the per-user library is writable.

The browser exchanges opaque revisions, never filesystem paths. The original
bytes are archived before a destructive edit, including metadata in GPX files.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import functools
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import unicodedata
import uuid
import zipfile
from xml.etree import ElementTree as ET

from defusedxml import ElementTree as SafeET
import plat

MAX_POINTS = 20_000
MAX_BYTES = 8 * 1024 * 1024
NAME_LIMIT = 80
_NS = "urn:fakeloc:route:2"
_LOCK = threading.RLock()
_CONFLICT = "已有同名路线，请修改名称或明确选择覆盖。"
_UNSAFE = re.compile(r'[\x00-\x1f<>:"/\\|?*\ud800-\udfff]')
_RESERVED = re.compile(r'^(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³])(?:\s*\.|$)', re.I)
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


def _name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("请输入路线名。")
    value = unicodedata.normalize("NFC", value.strip())
    if len(value) > NAME_LIMIT:
        raise ValueError(f"路线名不能超过 {NAME_LIMIT} 个字符。")
    if _UNSAFE.search(value) or value.endswith(".") or _RESERVED.match(value):
        raise ValueError("请换一个有效的 Windows 文件名。不能使用斜线、冒号、保留名或结尾的点。")
    return value


def _key(value):
    return unicodedata.normalize("NFC", value).casefold()


def _number(value):
    if isinstance(value, str):
        value = value.strip()
        if len(value) > 64 or not _NUMBER.fullmatch(value):
            raise ValueError()
    elif type(value) not in (int, float):
        raise ValueError()
    return float(value)


def validate_points(points):
    """Accept either [[lat, lng], ...] or [{lat, lng}, ...]."""
    if not isinstance(points, (list, tuple)) or not 2 <= len(points) <= MAX_POINTS:
        raise ValueError(f"路线需要 2 到 {MAX_POINTS} 个点。")
    out = []
    distance = 0.0
    for i, p in enumerate(points, 1):
        try:
            if isinstance(p, dict):
                a, b = p["lat"], p["lng"]
            elif isinstance(p, (list, tuple)):
                a, b = p
            else:
                raise ValueError()
            a, b = _number(a), _number(b)
            if not (-90 <= a <= 90 and -180 <= b <= 180):
                raise ValueError()
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ValueError(f"第 {i} 点无效，请检查纬度和经度范围。") from None
        if out and distance < .001:
            c, d = out[-1]
            h = math.sin(math.radians(a-c)/2)**2 + math.cos(math.radians(a))*math.cos(math.radians(c))*math.sin(math.radians(b-d)/2)**2
            distance += 2*6371000*math.asin(min(1, math.sqrt(h)))
        out.append((a, b))
    if distance < .001:
        raise ValueError("路线长度为零，请至少选择两个不同的位置。")
    return out


def _pairs(rows):
    return [{"lat": a, "lng": b} for a, b in rows]


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("JSON 存在重复字段，请修复后再导入。")
    return obj


def _json(data):
    try:
        return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (UnicodeError, RecursionError, ValueError):
        raise ValueError("JSON 含有无效字符、非有限数字或层级过深。") from None


def _size(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("单个路线文件不能超过 8 MiB。")
    return raw


def _gpx(name, points, loop):
    g = ET.Element("gpx", version="1.1", creator="fakeloc",
                   xmlns="http://www.topografix.com/GPX/1/1", **{"xmlns:fl": _NS})
    trk = ET.SubElement(g, "trk")
    ET.SubElement(trk, "name").text = name
    ext = ET.SubElement(trk, "extensions")
    ET.SubElement(ext, "fl:loop").text = "true" if loop else "false"
    seg = ET.SubElement(trk, "trkseg")
    for a, b in points:
        # GPX uses xsd:decimal coordinates, which exclude exponent notation.
        ET.SubElement(seg, "trkpt", lat=f"{a:.12f}", lon=f"{b:.12f}")
    return ET.tostring(g, encoding="utf-8", xml_declaration=True)


def decode_route(raw, fmt, stem):
    """Return canonical data plus the complete JSON object for lossless edits."""
    try:
        text = _size(raw).decode("utf-8-sig")
    except UnicodeError:
        raise ValueError("请使用 UTF-8 编码保存路线。") from None
    if fmt=="kml":
        try:
            root=SafeET.fromstring(text,forbid_dtd=True)
            if root.tag.split("}")[-1]!="kml":raise ValueError()
            rows=[]
            for shape in root.iter():
                tag=shape.tag.split("}")[-1]
                if tag not in ("LineString","Track","Point"):continue
                for node in shape:
                    kind=node.tag.split("}")[-1]
                    if kind not in ("coordinates","coord"):continue
                    s=node.text or ""
                    pairs=[s.split()] if kind=="coord" else [x.split(",") for x in s.split()]
                    for col in pairs:
                        if len(col) not in (2,3) or len(rows)>=MAX_POINTS:raise ValueError()
                        rows.append([col[1],col[0]])
            return stem,False,validate_points(rows),None
        except (ET.ParseError,ValueError,LookupError):
            raise ValueError("KML 无效，请使用带坐标的 LineString、Point 或 gx:Track。") from None
    if fmt == "gpx":
        try:
            root = SafeET.fromstring(text, forbid_dtd=True)
            if root.tag.rsplit("}", 1)[-1] != "gpx":
                raise ValueError()
            nodes = root.findall("./{*}trk/{*}trkseg/{*}trkpt") or root.findall("./{*}rte/{*}rtept")
            if len(nodes) > MAX_POINTS:
                raise ValueError()
            pts = [(e.get("lat"), e.get("lon")) for e in nodes]
            flag = root.find(f"./{{*}}trk/{{*}}extensions/{{{_NS}}}loop")
            loop = flag is not None and flag.text == "true"
        except (ET.ParseError, ValueError, RecursionError, LookupError):
            raise ValueError(f"GPX 格式无效或超过 {MAX_POINTS} 点，请检查原文件。") from None
        return stem, loop, validate_points(pts), None
    if fmt != "json":
        raise ValueError("仅支持 JSON、KML 和 GPX 文件。")
    try:
        obj = json.loads(text, object_pairs_hook=_object)
    except (json.JSONDecodeError, RecursionError):
        raise ValueError("JSON 格式无效，请检查原文件。") from None
    if not isinstance(obj, dict):
        raise ValueError("JSON 路线应包含 points 字段。")
    name = obj.get("name") or stem
    loop = obj.get("loop", True)
    if not isinstance(name, str) or not name.strip() or type(loop) is not bool:
        raise ValueError("路线名称或循环设置格式错误。")
    rows = validate_points(obj.get("points"))
    _json(obj)  # reject invalid Unicode or non-finite values, including in metadata
    return name, loop, rows, obj


def _plain(path):
    return not path.is_symlink() and not path.is_junction()


def _read(path):
    if not _plain(path) or not path.is_file():
        raise ValueError("找不到原始文件，请重新载入。")
    with path.open("rb") as stream:
        return _size(stream.read(MAX_BYTES + 1))


def _publish(path, raw, replace=False):
    """Fully write and verify a sibling file before publishing its directory entry."""
    _size(raw)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".fakeloc-", suffix=".tmp", delete=False) as f:
            temp = Path(f.name)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if temp.read_bytes() != raw:
            raise ValueError("写入内容校验失败。")
        if replace:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)  # no replacement on Windows
        else:
            os.link(temp, path)  # POSIX rename would overwrite without consent
    finally:
        if temp is not None:
            with contextlib.suppress(OSError):
                temp.unlink(missing_ok=True)


@contextlib.contextmanager
def _write_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    if not _plain(root):
        raise ValueError("路线目录不能是链接。")
    lock = root / ".write.lock"
    if not _plain(lock):
        raise ValueError("路线锁文件异常。")
    with lock.open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise ValueError("另一实例正在编辑路线，请稍后重试。") from None
        yield  # closing the handle releases the file lock


def _guard(write=False):
    def wrap(fn):
        @functools.wraps(fn)
        def run(self, *args, **kwargs):
            with _LOCK:
                try:
                    with (_write_lock(self.user) if write else contextlib.nullcontext()):
                        return fn(self, *args, **kwargs)
                except FileExistsError:
                    raise ValueError(_CONFLICT) from None
                except OSError as e:
                    raise ValueError(f"路线文件操作失败，请检查目录权限、可用空间和文件占用情况（{e.errno}）。") from None
        return run
    return wrap


def _iso(timestamp):
    return dt.datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="milliseconds")


class RouteStore:
    def __init__(self, data_dir=None, app_dir=None):
        base = Path(data_dir or plat.user_data_dir())
        app = Path(app_dir or Path(__file__).resolve().parent)
        self.user = self.user_dir = base / "routes"
        self.backups = base / "route-history"
        self.sources = (("user", self.user), ("legacy", app/"home"/"routes"), ("builtin", app/"routes"))
        self.cache = {}

    def _entry(self, kind, path):
        st = path.stat()
        sig = f"{kind}|{path.name}|{st.st_mtime_ns}|{st.st_size}|{st.st_ino}"
        revision = hashlib.sha256(sig.encode("utf-8")).hexdigest()[:32]
        if revision not in self.cache:
            fmt = path.suffix[1:].lower()
            data = dict(id=revision, filename=path.name, format=fmt, name=path.stem,
                        builtin=kind == "builtin", legacy=kind == "legacy", readonly=kind != "user",
                        count=0, loop=False, updated=_iso(st.st_mtime), error=None)
            try:
                name, loop, pts, _ = decode_route(_read(path), fmt, path.stem)
                data.update(name=name, count=len(pts), loop=loop)
            except (ValueError, OSError) as e:
                data.update(readonly=True, error=str(e) if isinstance(e, ValueError) else "文件暂时不可读。")
            self.cache[revision] = data
        return self.cache[revision].copy()

    def _entries(self):
        active = {}
        entries = []
        for kind, folder in self.sources:
            if not folder.is_dir() or not _plain(folder):
                continue
            for path in folder.iterdir():
                if path.suffix.lower() not in (".json", ".gpx") or not _plain(path) or not path.is_file():
                    continue
                try:
                    entry = self._entry(kind, path)
                except FileNotFoundError:
                    continue
                active[entry["id"]] = entry.copy()
                entries.append((entry, path))
        self.cache = active
        return entries

    @_guard()
    def list(self):
        return sorted((e for e, _ in self._entries()), key=lambda e: (e["readonly"], _key(e["name"])))

    @_guard()
    def backup(self, output):
        """Write a portable snapshot of current user/legacy routes, preserving raw files."""
        count=0
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for entry, path in self._entries():
                if entry["builtin"]:
                    continue
                folder="legacy" if entry["legacy"] else "routes"
                archive.writestr(folder+"/"+path.name, _read(path))
                count+=1
        if not count:
            raise ValueError("没有可备份的个人路线，请先保存一条路线。")
        output.seek(0)
        with zipfile.ZipFile(output) as archive:
            if archive.testzip() or len(archive.infolist())!=count:
                raise ValueError("备份未通过完整性检查。")
        output.seek(0)
        return count

    def _find(self, revision, writable=False):
        for entry, path in self._entries():
            if entry["id"] != revision:
                continue
            if entry["error"]:
                raise ValueError(entry["error"])
            if writable and entry["readonly"]:
                raise ValueError("内置或旧目录中的路线为只读，请另存为新路线。")
            return entry, path
        raise ValueError("该路线已变更或不存在，请刷新后重新载入。")

    def _detail(self, entry, path):
        name, loop, points, _ = decode_route(_read(path), entry["format"], path.stem)
        return dict(entry, name=name, loop=loop, points=_pairs(points))

    @_guard()
    def get(self, id):
        return self._detail(*self._find(id))

    def _available(self, name, ignore=None):
        for e, path in self._entries():
            if e["id"] != ignore and _key(name) in (_key(e["name"]), _key(path.stem)):
                return False
        return True

    def _archive(self, entry, raw, reason):
        token = uuid.uuid4().hex
        self.backups.mkdir(parents=True, exist_ok=True)
        if not _plain(self.backups):
            raise ValueError("备份目录不能是链接。")
        folder = self.backups / token
        folder.mkdir()
        meta = dict(id=token, name=entry["name"], filename=entry["filename"],
                    count=entry["count"], format=entry["format"], reason=reason,
                    time=dt.datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    sha256=hashlib.sha256(raw).hexdigest())
        _publish(folder / ("route." + entry["format"]), raw)
        _publish(folder / "meta.json", _json(meta))

    def _write(self, path, raw, replace=False):
        decode_route(raw, path.suffix[1:].lower(), path.stem)
        _publish(path, raw, replace)
        return self._detail(self._entry("user", path), path)

    @_guard(True)
    def save(self, name, points, loop=True, overwrite_id=None):
        rows = validate_points(points)
        if type(loop) is not bool:
            raise ValueError("循环设置应为布尔值。")
        if overwrite_id is not None:
            entry, path = self._find(overwrite_id, True)
            if name != entry["name"]:
                raise ValueError("覆盖时路线名称必须保持一致，请先另存或改名。")
            raw = _read(path)
            _, _, _, data = decode_route(raw, entry["format"], path.stem)
            if data is None:
                result = _gpx(name, rows, loop)
            else:
                data.update(name=name, loop=loop, points=_pairs(rows))
                result = _json(data)
            self._archive(entry, raw, "覆盖前")
            return self._write(path, result, replace=True)
        name = _name(name)
        if not self._available(name):
            raise ValueError(_CONFLICT)
        return self._write(self.user / (name+".json"), _json(dict(name=name, loop=loop, points=_pairs(rows))))

    @_guard(True)
    def import_file(self, filename, text):
        if not isinstance(filename, str) or not isinstance(text, str):
            raise ValueError("请提供有效文件名和 UTF-8 文本。")
        stem, _, fmt = filename.rpartition(".")
        fmt = fmt.lower()
        if fmt not in ("json", "gpx","kml"):
            raise ValueError("仅支持 JSON、KML 和 GPX 文件。")
        stem = _name(stem)
        try:
            raw = text.encode("utf-8")
        except UnicodeError:
            raise ValueError("路线文件含无效字符。") from None
        name, loop, points, _ = decode_route(raw, fmt, stem)
        if fmt=="kml":
            fmt='json'
            raw=_json(dict(name=name,points=_pairs(points),loop=False))
        if not self._available(name) or not self._available(stem):
            raise ValueError(_CONFLICT)
        return self._write(self.user / (stem+"."+fmt), raw)

    @_guard()
    def export(self, id, fmt):
        if fmt not in ("gpx", "json"):
            raise ValueError("仅支持 JSON 和 GPX 文件。")
        entry, path = self._find(id)
        original = _read(path)
        name, loop, points, _ = decode_route(original, entry["format"], path.stem)
        if fmt == entry["format"]:
            return original.decode("utf-8-sig")
        if fmt == "json":
            return _json(dict(name=name, loop=loop, points=_pairs(points))).decode("utf-8")
        return _gpx(name, points, loop).decode("utf-8")

    @_guard(True)
    def rename(self, id, new_name):
        entry, path = self._find(id, True)
        name = _name(new_name)
        if name == entry["name"]:
            return self._detail(entry, path)
        if not self._available(name, id):
            raise ValueError(_CONFLICT)
        raw = _read(path)
        _, _, _, data = decode_route(raw, entry["format"], path.stem)
        self._archive(entry, raw, "改名前")
        dest = self.user / (name + path.suffix)
        if data is None:
            # File name is the GPX presentation name. Preserve all XML/extensions.
            if os.name == "nt":
                os.rename(path, dest)
            else:
                _publish(dest, raw)
                path.unlink()
            return self._detail(self._entry("user", dest), dest)
        data["name"] = name
        shared = dest == path
        result = self._write(dest, _json(data), replace=shared)
        if not shared:
            path.unlink()
        return result

    @_guard(True)
    def delete(self, id):
        entry, path = self._find(id, True)
        self._archive(entry, _read(path), "删除前")
        path.unlink()

    def _meta(self, folder):
        if not re.fullmatch("[0-9a-f]{32}", folder.name) or not _plain(folder) or not folder.is_dir():
            raise ValueError("备份不存在。")
        try:
            data = json.loads(_read(folder/"meta.json"))
            if data["id"] != folder.name or data["format"] not in ("gpx", "json"):
                raise ValueError()
            if not all(isinstance(data[key], str) for key in ("name", "time", "reason", "sha256", "filename")):
                raise ValueError()
            return data
        except (TypeError, KeyError, ValueError, RecursionError):
            raise ValueError("备份信息不完整。") from None

    @_guard()
    def history(self):
        out = []
        if self.backups.is_dir() and _plain(self.backups):
            for folder in self.backups.iterdir():
                with contextlib.suppress(ValueError, OSError):
                    out.append(self._meta(folder))
        return sorted(out, key=lambda e: e["time"], reverse=True)

    @_guard(True)
    def restore(self, id):
        if not isinstance(id, str) or not re.fullmatch("[0-9a-f]{32}", id) or not _plain(self.backups):
            raise ValueError("请选择有效的备份。")
        folder = self.backups/id
        meta = self._meta(folder)
        fmt = meta["format"]
        raw = _read(folder/("route."+fmt))
        if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError("备份内容校验失败，未写入任何路线。")
        name, _, _, data = decode_route(raw, fmt, meta["name"])
        try:
            base = _name(name)
        except ValueError:
            base = "已恢复路线"
        used = {_key(k) for e,p in self._entries() for k in (e["name"],p.stem)}
        candidate = base
        counter = 0
        while _key(candidate) in used:
            counter += 1
            suffix = f"（恢复 {counter}）"
            candidate = base[:NAME_LIMIT-len(suffix)] + suffix
        if data is not None and candidate != name:
            data["name"] = candidate
            raw = _json(data)
        return self._write(self.user / (candidate+"."+fmt), raw)


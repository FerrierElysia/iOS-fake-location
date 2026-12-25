"""Run with the bundled Python. Test data and backups never leave a temporary directory."""
import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import routes_store as rs

A = [[31,121],[31.001,121]]
B = [[31,121],[31,121.005]]
GPX = '''<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
<trk><name>轨迹</name><trkseg><trkpt lat="31" lon="121"><ele>15</ele></trkpt>
<trkpt lat="31.001" lon="121"><time>2021-10-15T00:00:00Z</time></trkpt>
</trkseg></trk></gpx>'''


class RouteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fakeloc route ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.root / 'app'
        self.data = self.root / '临时目录'
        self.store = rs.RouteStore(self.data, self.app)
        self.user = self.store.user
        self.user.mkdir(parents=True)

    def test_default_dir(self):
        with patch.object(rs.plat, "user_data_dir", return_value=str(self.data)):
            lib = rs.RouteStore(app_dir=self.app)
            self.assertEqual(lib.user_dir, self.data/"routes")
            rec = lib.save("测试 中文", A, False)
            self.assertFalse(self.store.get(rec["id"])["loop"])

    def test_pristine_dir(self):
        self.user.rmdir()
        self.assertEqual(self.store.list(), [])
        self.assertEqual(self.store.history(), [])
        self.assertEqual(self.store.save("初次保存", A)["count"], 2)
        self.assertTrue((self.user/"初次保存.json").exists())

    def test_user_protection(self):
        for folder in (self.app/"routes", self.app/"home"/"routes"):
            folder.mkdir(parents=True)
            (folder/"示例.json").write_text(json.dumps(dict(points=A)), encoding="utf8")
        entries = self.store.list()
        self.assertEqual(len(entries), 2)
        self.assertEqual(len({x['id'] for x in entries}), 2)
        for e in entries:
            self.assertTrue(e['readonly'])
            self.assertEqual(len(self.store.get(e["id"])["points"]),2)
            self.assertRaises(ValueError,self.store.rename,e["id"],"other")
            self.assertRaises(ValueError,self.store.delete,e["id"])
            self.assertRaises(ValueError,self.store.save,"示例",B,True,e['id'])
        self.assertRaises(ValueError,self.store.save,"示例",B)

    def test_bulk_backup_preserves_raw_files(self):
        from io import BytesIO
        import zipfile
        with self.assertRaises(ValueError):
            self.store.backup(BytesIO())
        self.store.import_file("测试.gpx", GPX)
        raw=b'\xef\xbb\xbf'+json.dumps(dict(points=A)).encode()
        (self.user/"测试2.json").write_bytes(raw)
        for folder in [self.app/'routes',self.app/'home/routes']:
            folder.mkdir(parents=True)
            (folder/"旧版.json").write_bytes(raw)
        stream=BytesIO()
        self.assertEqual(self.store.backup(stream),3)
        with zipfile.ZipFile(stream) as archive:
            self.assertEqual(archive.read("routes/测试.gpx"), GPX.encode())
            self.assertEqual(archive.read("routes/测试2.json"),raw)
            self.assertEqual(archive.read("legacy/旧版.json"),raw)
            self.assertEqual(len(archive.namelist()),3)

    def test_json_bom(self):
        old=dict(name='旧名',points=[dict(lat=a,lng=b,ele=3) for a,b in A],note="备注",loop=False)
        raw='\ufeff'+json.dumps(old)
        rec=self.store.import_file('文件.json', raw)
        renamed=self.store.rename(rec["id"],"重命名")
        self.assertEqual(renamed['name'],"重命名")
        self.assertEqual(json.loads(self.store.export(renamed['id'],'json')),dict(old,name="重命名"))
        restored=self.store.restore(self.store.history()[0]['id'])
        self.assertEqual((self.user/restored['filename']).read_bytes(),raw.encode('utf8'))

    def test_gpx(self):
        rec=self.store.import_file("测试.gpx", GPX)
        self.assertEqual(rec["count"],2)
        self.assertFalse(rec["loop"])
        renamed=self.store.rename(rec["id"],"改名")
        self.assertEqual(renamed["filename"],"改名.gpx")
        self.assertEqual(self.store.export(renamed['id'],'gpx'),GPX)
        self.assertEqual(json.loads(self.store.export(renamed['id'],'json'))["points"][1]["lat"],31.001)
        changed=self.store.save("改名",B,True,renamed['id'])
        self.assertTrue(changed["loop"])
        self.assertEqual(changed["format"],"gpx")
        self.assertEqual(changed["points"][1]["lng"],121.005)

    def test_import_rte(self):
        rec=self.store.import_file("路线.GPX",'<gpx><rte><rtept lat="31" lon="120"/><rtept lat="32" lon="120"/></rte></gpx>')
        self.assertEqual(rec["count"],2)

    def test_export_and_reimport(self):
        for loop in [False,True]:
            rec=self.store.save(str(loop),A,loop)
            gpx=self.store.export(rec["id"],"gpx")
            imported=self.store.import_file(str(loop)+"副本.gpx",gpx)
            self.assertEqual(imported["loop"],loop)
            self.assertEqual(imported["points"],rec["points"])

    def test_invalid_files(self):
        for filename,txt in [("bad.json",'{"points":['),("bad.gpx","<gpx>"),("dup.json",'{"points": [], "points": [[0,1],[1,2]]}'),("a.json",'{"name":"X","points":[[1,1],[2,2]],"loop":"false"}'),("a.gpx","<!DOCTYPE gpx><gpx/>")]:
            self.assertRaises(ValueError,self.store.import_file,filename,txt)
        path=self.user/"异常.json"
        path.write_bytes(b'{"points":[')
        entry=self.store.list()[0]
        self.assertTrue(entry["error"])
        self.assertRaises(ValueError,self.store.rename,entry["id"],"新名")
        self.assertRaises(ValueError,self.store.delete,entry["id"])
        self.assertEqual(path.read_bytes(),b'{"points":[')
        self.assertFalse(self.store.history())

    def test_overwrite_and_restore(self):
        rec=self.store.save("公园",A,False)
        self.assertRaisesRegex(ValueError,"同名",self.store.save,"公园",B)
        self.assertEqual(self.store.get(rec['id']),rec)
        self.assertRaises(ValueError,self.store.save,"别名",A,False,rec['id'])
        rec2=self.store.save("公园",B,True,rec["id"])
        self.assertRaises(ValueError,self.store.save,"公园",A,True,rec['id'])
        hist=self.store.history()
        self.assertEqual(len(hist),1)
        copy=self.store.restore(hist[0]["id"])
        self.assertFalse(copy["loop"])
        self.assertNotEqual(copy["filename"],rec2["filename"])
        self.assertEqual(copy["points"],rec["points"])
        self.assertEqual(self.store.get(rec2["id"]),rec2)
        self.store.delete(rec2["id"])
        deleted=next(e for e in self.store.history() if '删除' in e['reason'])
        restored=self.store.restore(deleted['id'])
        self.assertEqual(restored['points'],rec2['points'])
        self.assertEqual(restored['name'],'公园')

    def test_validation(self):
        for points in ([], A[:1], [A[0],A[0]], [[90,0],[90,20]], [[32,180],[32,-180]], [[0,0],[0,.000000001]],
                       [[0,0],[91,20]], [[0,0],[32,181]], [[False,0],[1,1]], [[1,2],["31abc",4]],
                       [[1,2],["NaN",0]], [[1,2],[float('inf'),0]], A*10001):
            self.assertRaises(ValueError,self.store.save,"错误",points)
        self.assertRaises(ValueError,self.store.save,"ok",A,"true")
        self.assertRaises(ValueError,self.store.import_file,"a.json"," "*((8*1024*1024)+1))
        self.assertEqual(self.store.list(),[])

    def test_names(self):
        for name in ["","../abc", "xy:d", "..", "NUL", "prn.json", "x"*81,"a|b", "foo.", "COM1.x"]:
            self.assertRaises(ValueError,self.store.save,name,A)
        for name in ["A B", "A_B", "a"*60+"1", "a"*60+"2"]:
            self.store.save(name,A)
        self.assertEqual(len(self.store.list()),4)
        self.assertRaisesRegex(ValueError,"同名",self.store.save,"a b",B)

    def test_rename_collision(self):
        x=self.store.save("foo",A)
        y=self.store.save("bar",B)
        self.assertRaises(ValueError,self.store.rename,x["id"],"BAR")
        self.assertEqual(self.store.get(x["id"]),x)
        self.assertEqual(self.store.get(y["id"]),y)

    def test_backup_integrity(self):
        rec=self.store.save("x",A)
        self.store.delete(rec["id"])
        entry=self.store.history()[0]
        (self.store.backups/entry["id"]/"route.json").write_bytes(b"not original")
        self.assertRaisesRegex(ValueError,"校验",self.store.restore,entry["id"])
        self.assertEqual(self.store.list(),[])

    def test_failed_overwrite(self):
        rec=self.store.save("x",A)
        with patch.object(rs.os,'replace',side_effect=PermissionError()):
            self.assertRaises(ValueError,self.store.save,"x",B,True,rec['id'])
        self.assertEqual(self.store.get(rec['id']),rec)
        self.assertEqual(list(self.user.glob("*.tmp")),[])

    def test_unavailable_history(self):
        rec=self.store.save("x",A)
        self.store.backups.write_bytes(b'not a dir')
        self.assertRaises(ValueError,self.store.delete,rec['id'])
        self.assertRaises(ValueError,self.store.rename,rec['id'],"y")
        self.assertRaises(ValueError,self.store.save,"x",B,True,rec['id'])
        self.assertEqual(self.store.get(rec['id']),rec)

    def test_concurrency(self):
        def writer(i):
            try:
                return rs.RouteStore(self.data,self.app).save("同名",A if i%2 else B)
            except ValueError:
                return None
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            winners=[r for r in pool.map(writer,range(16)) if r]
        self.assertEqual(len(winners),1)
        self.assertEqual(self.store.get(winners[0]["id"]),winners[0])


if __name__=="__main__":
    unittest.main(verbosity=2)


import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from contextlib import closing
from app.services.traffic import TZ, prepare, connect, event, report, INSERT

class TrafficTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'test.db'
        prepare(self.path)
        self.now = datetime(2026,12,20,14,tzinfo=TZ)

    def add(self, rid, age=0, **kwargs):
        row = dict(ts=(self.now-timedelta(seconds=age)).isoformat(), rid=str(rid),
                   uid='a'*16, path='/', method='GET', status=200, ua='Firefox', ip='192.0.2.1')
        row.update(kwargs)
        record = event(row, 'test')
        if record:
            with closing(connect(self.path)) as db, db:
                db.execute(INSERT,record)

    def test_session_source_exclusions_and_dedup(self):
        self.add(1,2400,path='/?utm_source=TikTok&secret=x')
        self.add(2,1800,path='/indir',referer='https://cagrivakti.com.tr/')
        self.add(3,referer='https://google.com/search?q=private')
        self.add(3)
        for i,path in enumerate(['/admin','/api/x','/embed/abc','/static/x','/sw.js']):
            self.add(100+i,path=path)
        self.add(4,ua='Googlebot')
        self.add(5,status=404)
        self.add(6,age=86400)
        r=report(self.path,1,now=self.now)
        self.assertEqual((r['users'],r['views'],r['visits'],r['bots'],r['active']),(1,3,2,1,1))
        self.assertEqual([v['source'] for v in r['latest']],['google.com','UTM · tiktok'])
        self.assertNotIn('secret',str(r))
        self.assertNotIn('192.0.2.1',str(r))
        self.assertEqual(report(self.path,7,now=self.now)['views'],4)

    def test_unusual(self):
        for i in range(30):
            self.add(i,uid=f'{i:016x}')
        self.add(31,ip='192.0.2.2')
        r=report(self.path,1,now=self.now)
        self.assertEqual((r['unusual'],r['views']),(30,1))

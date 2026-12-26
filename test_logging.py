import gzip
import json
import logging
import multiprocessing
import secrets
from pathlib import Path
import tempfile
import time
import unittest

from flask import Flask, g

from app.logging_config import daily, setup_logging
from app.services.log_viewer import snapshot


def writer(path, number, sync):
    handler = daily(path, 7)
    handler.setFormatter(logging.Formatter('%(message)s'))
    sync.wait(timeout=10)
    for n in range(100):
        handler.handle(logging.makeLogRecord(dict(msg=f'{number}:{n}')))
    handler.close()


class LoggingTests(unittest.TestCase):
    def test_workers_share_rollover(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'events.jsonl'
            log = daily(path, 7)
            log.handle(logging.makeLogRecord(dict(msg='before')))
            log.clh._do_lock()
            log.rolloverAt = int(time.time())-1
            log.write_rollover_time()
            log.clh._do_unlock()
            log.close()
            sync = multiprocessing.Barrier(3)
            workers = [multiprocessing.Process(target=writer,args=(path,n,sync)) for n in range(3)]
            for w in workers:
                w.start()
            for w in workers:
                w.join(15)
                self.assertEqual(w.exitcode, 0)
            archives = list(path.parent.glob('*.gz'))
            self.assertEqual(len(archives), 1)
            with gzip.open(archives[0], 'rt') as f:
                self.assertEqual(f.read(), 'before\n')
            self.assertCountEqual(path.read_text().splitlines(),
                                  [f'{n}:{j}' for n in range(3) for j in range(100)])

    def test_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            def create():
                app = Flask('log_test')
                app.secret_key = secrets.token_hex(32)
                for key in ['APP','API','SECURITY','ALL_REQUESTS','TELEGRAM','ERROR']:
                    path = Path(tmp)/(key+'.log')
                    path.touch()
                    app.config[key+'_LOG_FILE'] = str(path)
                setup_logging(app)
                return app
            create()
            app = create()

            @app.before_request
            def limit():
                g.user_uid = '0123456789abcdef'
                return 'rate limited', 429

            c = app.test_client()
            for _ in range(2):
                c.get('/api/test?secret=hidden', headers={'Referer':'https://ref.example/path?token=hidden',
                      'X-Forwarded-For':'2001:db8::1'})
            for key in ['ALL_REQUESTS','API']:
                text = (Path(tmp)/(key+'.jsonl')).read_text()
                self.assertNotIn('hidden',text)
                self.assertNotIn('0123456789abcdef',text)
                rows = [json.loads(s) for s in text.splitlines()]
                self.assertEqual(len(rows),2)
                self.assertEqual(len({r['rid'] for r in rows}),2)
                self.assertEqual(rows[0]['referer'],'ref.example')
            data = snapshot(app.config)
            self.assertEqual(data['issues'],[])
            self.assertEqual(data['rows'][0]['ip'],'2001:db8::1')
            self.assertEqual(data['rows'][0]['status'],429)
            app.config['API_LOG_JSON'] = False
            self.assertEqual(snapshot(app.config)['rows'],data['rows'])

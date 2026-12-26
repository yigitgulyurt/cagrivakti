import sqlite3
import tempfile
import unittest
from contextlib import closing
from flask import Flask, Blueprint

from app.services.traffic import install, report


class TrafficTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app = Flask(__name__)
        app.config['LOG_DIR'] = tmp.name
        views = Blueprint('views', __name__)
        views.add_url_rule('/<path:name>', 'page', lambda name: 'ok')
        app.register_blueprint(views)
        install(app)
        self.client = app.test_client()
        self.path = app.extensions['traffic_path']

    def test_visit(self):
        self.client.get('/sehir/Ankara', headers={'User-Agent':'Firefox', 'Referer':'https://example.org'})
        self.client.get('/indir')
        self.assertEqual(self.client.get_cookie('cv_visit').value, '1')
        self.assertEqual(report(self.path, 1)['visits'], 1)
        self.client.delete_cookie('cv_visit')
        self.client.get('/indir')
        self.assertEqual(report(self.path, 7)['visits'], 2)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual([r[1] for r in db.execute('pragma table_info(totals)')], ['day','visits'])
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), [('totals',)])

    def test_exclusions(self):
        for path in ['/api/x', '/static/a', '/admin', '/embed/kart', '/x.js']:
            self.client.get(path)
        self.client.get('/indir', headers={'User-Agent':'Googlebot'})
        self.client.get('/indir', headers={'Sec-Purpose':'prefetch'})
        self.assertEqual(report(self.path, 1)['visits'], 0)
        self.assertIsNone(self.client.get_cookie('cv_visit'))

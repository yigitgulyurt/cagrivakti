from pathlib import Path
import unittest
from unittest.mock import patch

from flask import Flask
from app.routes.api import server_time

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class ClockApiTests(unittest.TestCase):
    def test_time_uses_epoch_milliseconds_without_caching(self):
        with Flask(__name__).app_context(), patch('app.routes.api.time.time_ns', return_value=1798368207443999999):
            response = server_time()
            self.assertEqual(response.get_json(), {'utc_ms': 1798368207443})
            self.assertTrue(response.cache_control.no_store)


@unittest.skipUnless(sync_playwright, 'Playwright required for browser clock tests')
class BrowserClockTests(unittest.TestCase):
    def test_sync_jump_offline_recovery_and_dst(self):
        source = (Path(__file__).parent / 'app/templates/_clock.js').read_text()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(timezone_id='Pacific/Honolulu')
            page.route('https://clock.test/', lambda r: r.fulfill(content_type='text/html', body='<body data-page="index"></body>'))
            page.goto('https://clock.test/')
            page.evaluate("""() => {
                window.server = 1798368207443;
                window.elapsed = 1000;
                window.wall = server + 86400000;
                Date.now = () => wall;
                performance.now = () => elapsed;
                window.fetch = async () => {
                    if (window.offline) throw Error();
                    elapsed += 100;
                    return Response.json({utc_ms:server});
                };
            }""")
            page.evaluate('window.offline=true')
            page.add_script_tag(content=source)
            page.evaluate('cvClock.ready')
            self.assertTrue(page.evaluate('cvClock.usingDevice && cvClock.now()===wall'))
            self.assertIn('Cihaz saati', page.inner_text('body'))
            page.evaluate('window.offline=false;cvClock.sync()')
            self.assertEqual(page.evaluate('cvClock.now()-server'), 50)
            self.assertIn('ileride', page.inner_text('body'))
            page.evaluate('wall-=172800000;elapsed+=1000')
            self.assertEqual(page.evaluate('cvClock.now()-server'), 1050)
            page.evaluate('window.offline=true;cvClock.sync()')
            self.assertTrue(page.evaluate('cvClock.usingDevice && cvClock.now()===wall'))
            self.assertTrue(page.evaluate('wall+=500;cvClock.now()===wall'))
            page.evaluate('window.offline=false;server+=60000;cvClock.sync()')
            self.assertFalse(page.evaluate('cvClock.usingDevice'))
            self.assertEqual(page.evaluate('cvClock.now()-server'), 50)
            self.assertIn('geride', page.inner_text('body'))
            for date, hours in [('2026-03-07', 23), ('2026-10-31', 25)]:
                gap = page.evaluate("""day=>{
                    const z=cvClock.zone('America/New_York');
                    return z.target(day,86400+18000)-z.target(day,18000);
                }""", date)
                self.assertEqual(gap, hours*3600000)
            browser.close()

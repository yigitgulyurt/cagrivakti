"""Daily visit totals. No per-visitor or per-request rows."""
from contextlib import closing
from datetime import datetime, timedelta
import hashlib
import hmac
from pathlib import Path
import re
import sqlite3
from zoneinfo import ZoneInfo

from flask import request

TZ = ZoneInfo("Europe/Istanbul")
BOT = re.compile(r'bot|spider|crawler|slurp|facebookexternalhit|preview|headless|python|curl|wget|httpclient|httpx|monitor|lighthouse|go-http|scanner|scrapy|uptime|axios|node-fetch|postman|probe', re.I)
SKIP = re.compile(r'^/(admin|api|static|embed|masaustu|kaynak|ramazan-onizleme|offline|status|durum|download-widget|canli-kaynak|stream|\.well-known)(/|$)|\.[a-z0-9]{2,8}$', re.I)

# Used by the Telegram bot only.
def visitor_code(secret, uid):
    return hmac.new(secret.encode(), ('traffic:'+uid).encode(), hashlib.sha256).hexdigest()[:16]


def prepare(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS totals(day TEXT PRIMARY KEY, visits INTEGER NOT NULL)')
    path.chmod(0o600)


def install(app):
    path = Path(app.config['LOG_DIR']) / 'visit-totals.db'
    app.extensions['traffic_path'] = path
    prepare(path)

    @app.after_request
    def measure(response):
        if request.path.startswith('/admin'):
            response.headers['Cache-Control'] = 'private, no-store'
            response.headers['X-Robots-Tag'] = 'noindex, nofollow'
            response.headers['Referrer-Policy'] = 'no-referrer'
            return response
        ua = request.headers.get('User-Agent', '')
        if (response.mimetype != 'text/html' or response.status_code != 200 or
                request.method != 'GET' or request.blueprint != 'views' or
                not ua or BOT.search(ua) or SKIP.search(request.path) or
                request.headers.get('Sec-Fetch-Dest', 'document') != 'document' or
                'prefetch' in (request.headers.get('Sec-Purpose', '') +
                               request.headers.get('Purpose', '')).lower()):
            return response
        if request.cookies.get('cv_visit') != '1':
            try:
                with closing(sqlite3.connect(path, timeout=.5)) as db, db:
                    db.execute('INSERT INTO totals VALUES(?,1) ON CONFLICT(day) '
                               'DO UPDATE SET visits=visits+1', (datetime.now(TZ).date().isoformat(),))
            except sqlite3.Error:
                app.logger.error('Ziyaret sayacı güncellenemedi')
                return response
        response.set_cookie('cv_visit', '1', max_age=1800, httponly=True,
                            secure=not app.debug, samesite='Lax')
        response.cache_control.private = True
        return response


def report(path, days, now=None):
    now = now or datetime.now(TZ)
    start = now.date() - timedelta(days=days-1)
    with closing(sqlite3.connect(path)) as db:
        totals = dict(db.execute('SELECT day, visits FROM totals WHERE day BETWEEN ? AND ?',
                                 (start.isoformat(), now.date().isoformat())))
    dates = [start + timedelta(days=i) for i in range(days)]
    return dict(days=days, visits=sum(totals.values()), peak=max(totals.values(), default=1) or 1,
                trend=[(day.strftime('%d.%m'), totals.get(day.isoformat(), 0)) for day in dates],
                updated=now.strftime('%d.%m.%Y %H:%M:%S'))

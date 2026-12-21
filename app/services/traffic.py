"""First-party server page measurements. No IP, raw cookie or query in this store."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta
import gzip
import hashlib
import hmac
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit, unquote, parse_qs
from zoneinfo import ZoneInfo

from flask import g, request

TZ = ZoneInfo("Europe/Istanbul")
HOST = "cagrivakti.com.tr"
BOT = re.compile(r'bot|spider|crawler|slurp|facebookexternalhit|preview|headless|python|curl|wget|httpclient|httpx|monitor|lighthouse|go-http|scanner|scrapy|uptime|axios|node-fetch|postman|probe', re.I)
SKIP = re.compile(r'^/(admin|api|static|embed|masaustu|kaynak|ramazan-onizleme|offline|status|durum|download-widget|canli-kaynak|stream|\.well-known)(/|$)|\.[a-z0-9]{2,8}$', re.I)
UNKNOWN = 'Doğrudan / bilinmiyor'
LIMIT = 50000


def source(ref, query):
    try:
        tag = parse_qs(query, max_num_fields=40).get('utm_source', [''])[0].lower()
        if re.fullmatch('[a-z0-9_.-]{1,48}', tag):
            return 'UTM · ' + tag
        host = (urlsplit(ref).hostname or '').lower().removeprefix('www.')
        if host == HOST or host.endswith('.' + HOST):
            return 'Site içi'
        if re.fullmatch('[a-z0-9.-]{1,100}', host):
            return host
    except ValueError:
        pass
    return UNKNOWN


def visitor_code(secret, uid):
    return hmac.new(secret.encode(), ('traffic:'+uid).encode(), hashlib.sha256).hexdigest()[:16]


def event(row, secret, legacy=False):
    if (legacy and row.get('schema') == 2) or row['method'] != 'GET' or row['status'] != 200:
        return
    path, _, query = row['path'].partition('?')
    path = unquote(path)[:150]
    if not path.startswith('/') or SKIP.search(path):
        return
    if legacy and not re.fullmatch(r'/(?:[\w-]+(?:/[\w-]+)?)?', path):
        return
    ua = row.get('ua','')
    uid = row.get('uid','')
    if not re.fullmatch('[a-fA-F0-9]{16}',uid):
        return
    code = visitor_code(secret, uid)
    ts = int(datetime.fromisoformat(row['ts'].replace('Z','+00:00')).timestamp())
    bot = not ua or bool(BOT.search(ua))
    device = ('Android APK' if 'CagriVaktiAndroid/' in ua else
              'Android' if 'Android' in ua else 'iPhone / iPad' if re.search('iPhone|iPad',ua)
              else 'Bilgisayar' if re.search('Windows|Macintosh|X11',ua) else 'Diğer')
    country = row.get('country','')
    if not re.fullmatch('[A-Z]{2}',country) or country=='XX':
        country = 'Bilinmiyor'
    # Daily grouping only for unusual volumes of different IDs from the same client.
    group = ''
    if row.get('ip') and not bot:
        key = f"burst:{datetime.fromtimestamp(ts,TZ).date()}:{row['ip'].strip()}:{ua[:200]}"
        group = hmac.new(secret.encode(),key.encode(),hashlib.sha256).hexdigest()[:20]
    return (row['rid'], ts, code, path, source(row.get('referer',''),query), device, country, bot, legacy, group)


def connect(path):
    return sqlite3.connect(path, timeout=.25)


def prepare(path):
    with closing(connect(path)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('''CREATE TABLE IF NOT EXISTS page(
            rid TEXT PRIMARY KEY, ts INTEGER, visitor TEXT, path TEXT, source TEXT,
            device TEXT, country TEXT, bot INTEGER, legacy INTEGER, cohort TEXT)''')
        db.execute('CREATE INDEX IF NOT EXISTS page_time ON page(ts)')
        db.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value INTEGER)')
        db.execute("INSERT OR IGNORE INTO meta VALUES('start',unixepoch())")


INSERT = 'INSERT OR IGNORE INTO page VALUES(?,?,?,?,?,?,?,?,?,?)'


def install(app):
    path = Path(app.config['LOG_DIR'])/'visits.db'
    app.extensions['traffic_path'] = path
    try:
        prepare(path)
        path.chmod(0o600)
    except (sqlite3.Error,OSError):
        app.logger.exception('Trafik veritabanı başlatılamadı')
        return
    last_cleanup = 0

    @app.after_request
    def measure(response):
        nonlocal last_cleanup
        if request.path.startswith('/admin'):
            response.headers['Cache-Control']='private, no-store'
            response.headers['X-Robots-Tag']='noindex, nofollow'
            response.headers['Referrer-Policy']='no-referrer'
            return response
        if (response.mimetype!='text/html' or response.status_code!=200 or
                request.method!='GET' or request.blueprint!='views' or
                request.headers.get('Sec-Fetch-Dest','document')!='document' or
                'prefetch' in (request.headers.get('Sec-Purpose','')+request.headers.get('Purpose','')).lower()):
            return response
        try:
            item = event(dict(ts=datetime.now(TZ).isoformat(),rid=g.request_id,uid=g.user_uid,
                              method='GET',status=200,path=request.full_path,ua=request.headers.get('User-Agent',''),
                              ip=request.headers.get('X-Forwarded-For',request.remote_addr or '').split(',')[0],
                              referer=request.referrer or '',country=request.headers.get('CF-IPCountry','')),app.secret_key)
            if item:
                with closing(connect(path)) as db, db:
                    db.execute(INSERT,item)
                    if item[1]-last_cleanup>3600:
                        db.execute('DELETE FROM page WHERE ts<?',(item[1]-30*86400,))
                        last_cleanup=item[1]
        except Exception:
            app.logger.exception('Trafik kaydı yazılamadı')
        return response

    @app.cli.command('traffic-import')
    def backfill():
        """Import only records predating native tracking. Repeating is safe."""
        log=Path(app.config['ALL_REQUESTS_LOG_FILE']).with_suffix('.jsonl')
        with closing(connect(path)) as db:
            start=db.execute("SELECT value FROM meta WHERE key='start'").fetchone()[0]
            cutoff=int(datetime.now(TZ).timestamp())-30*86400
            for file in sorted(log.parent.glob(log.name+'*')):
                if file.stat().st_mtime<cutoff:
                    continue
                batch=[]
                try:
                    with (gzip.open if file.suffix=='.gz' else open)(file,'rt',errors='replace') as lines:
                        for line in lines:
                            try:
                                item=event(json.loads(line),app.secret_key,True)
                                if item and cutoff<=item[1]<start and item[0]!='-':
                                    batch.append(item)
                            except (KeyError,TypeError,ValueError,AttributeError):
                                continue
                except (OSError,EOFError):
                    print('Okunamadı',file.name)
                    continue
                with db:
                    db.executemany(INSERT,batch)
            print('Aktarılan sayfa kaydı',db.total_changes)


def report(path, days, visitor='', now=None, page=1):
    now=now or datetime.now(TZ)
    start=now.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=days-1)
    with closing(connect(path)) as db:
        since=db.execute("SELECT value FROM meta WHERE key='start'").fetchone()[0]
        rows=db.execute('SELECT ts,visitor,path,source,device,country,bot,legacy,cohort FROM page WHERE ts BETWEEN ? AND ? ORDER BY ts DESC,rowid DESC LIMIT ?',
                        (int(start.timestamp()),int(now.timestamp()),LIMIT+1)).fetchall()
    pages, sources, devices, countries, daily = (Counter() for _ in range(5))
    recent={}
    visits=[]
    counts=Counter()
    buckets={}
    for row in rows[:LIMIT]:
        if row[-1]:
            buckets.setdefault(row[-1],set()).add(row[1])
    suspect = {key for key,codes in buckets.items() if len(codes)>=30}
    bots=legacy=unusual=0
    for ts,code,url,src,device,country,bot,old,cohort in reversed(rows[:LIMIT]):
        if bot:
            bots+=1
            continue
        if cohort in suspect:
            unusual+=1
            continue
        stamp=datetime.fromtimestamp(ts,TZ)
        counts[code]+=1
        pages[url]+=1
        daily[stamp.date()]+=1
        legacy+=old
        if code not in recent or ts-recent[code]['ts']>=1800:
            sources[src]+=1
            devices[device]+=1
            countries[country]+=1
            visit=dict(code=code,source=src,device=device,country=country,steps=[])
            visits.append(visit)
            recent[code]=visit
        visit=recent[code]
        visit['ts']=ts
        visit['steps'].append((stamp.strftime('%d.%m %H:%M:%S'),url))
    selected=sorted((v for v in visits if not visitor or visitor==v['code']),key=lambda v:-v['ts'])
    dates=[start.date()+timedelta(days=n) for n in range(days)]
    return dict(partial=start.timestamp()<since,days=days,visitor=visitor,visits=len(visits),users=len(recent),unusual=unusual,repeat=sum(c>1 for c in counts.values()),views=sum(pages.values()),
                active=sum(now.timestamp()-v['ts']<=300 for v in recent.values()),bots=bots,legacy=legacy,
                limited=len(rows)>LIMIT,page=page,latest=selected[(page-1)*60:page*60],matches=len(selected),
                since=datetime.fromtimestamp(since,TZ).strftime('%d.%m.%Y %H:%M'),
                updated=now.strftime('%d.%m.%Y %H:%M:%S'),peak=max(daily.values(),default=1),
                trend=[(d.strftime('%d.%m'),daily[d]) for d in dates],
                groups=[('Sayfalar','görüntüleme',pages.most_common()),('Giriş kaynakları','oturum',sources.most_common()),
                        ('Cihazlar','oturum',devices.most_common()),('Ülkeler · yaklaşık','oturum',countries.most_common())])

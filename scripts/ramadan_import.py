"""Stage international monthly schedules, then insert only validated missing dates."""
import argparse
import datetime as dt
import json
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

ROOT = Path(__file__).resolve().parents[1]
# City centres from GeoNames via geonamescache (CC BY 4.0, https://www.geonames.org/).
WORLD = json.loads((ROOT/'app/services/world_cities.json').read_text())
COORDS = {city: row[3:] for city, row in WORLD.items()}
KEYS = ('Fajr', 'Sunrise', 'Dhuhr', 'Asr', 'Maghrib', 'Isha')


def fetch(item):
    city, country, name, zone, year, month = item
    path = args.stage / f'{country}_{city}_{year}_{month}.json'
    if path.exists():
        return
    for attempt in range(3):
        try:
            response = requests.get(f'https://api.aladhan.com/v1/calendar/{year}/{month}',
                                    params=dict(latitude=COORDS[city][0], longitude=COORDS[city][1], method=13, timezonestring=zone),
                                    timeout=15)
            response.raise_for_status()
            days = response.json()['data']
            assert days and days[0]['meta']['method']['id'] == 13
            path.write_text(json.dumps(days))
            time.sleep(.25)
            return
        except Exception as exc:
            time.sleep(2**attempt)
    print('Failed', city, month, flush=True)


def stage_rows(item):
    city, country, name, zone, year, month = item
    days = json.loads((args.stage / f'{country}_{city}_{year}_{month}.json').read_text())
    rows = []
    for day in days:
        date = dt.datetime.strptime(day['date']['gregorian']['date'], '%d-%m-%Y').date()
        if not start <= date <= end:
            continue
        meta = day['meta']
        if any(abs(a-b)>0.01 for a,b in zip(COORDS[city], (meta['latitude'],meta['longitude']))):
            raise ValueError('coordinates')
        if meta['method']['id'] != 13 or (date.year,date.month) != (year,month):
            raise ValueError('source')
        if ZoneInfo(zone).utcoffset(dt.datetime.combine(date,dt.time(12))) != ZoneInfo(meta['timezone'].replace('Europe/Kiev','Europe/Kyiv')).utcoffset(dt.datetime.combine(date,dt.time(12))):
            raise ValueError('timezone '+meta['timezone']+' vs '+zone)
        times = [day['timings'][key].split()[0] for key in KEYS]
        if not all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', t) for t in times) or times != sorted(set(times)):
            raise ValueError('hours')
        rows.append((city,country,zone,date.isoformat(),*times))
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage',type=Path)
    parser.add_argument('--year',type=int,default=2027)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    args.stage.mkdir(exist_ok=True)
    import runpy
    calendar=runpy.run_path(str(ROOT/'app/services/hijri_calendar.py'))
    starts = [d for d in calendar['_STARTS'][:-1]
              if d.year == args.year and calendar['lookup_hijri'](d)[1] == 9]
    if len(starts) != 1:
        parser.error('Year requires exactly one supported Ramadan start')
    start = starts[0] - dt.timedelta(days=1)
    end = calendar['lookup_gregorian'](calendar['lookup_hijri'](starts[0])[0],10,1) + dt.timedelta(days=1)
    dates={start+dt.timedelta(days=n) for n in range((end-start).days+1)}
    cities=[(key, *row[:3]) for key, row in WORLD.items()]
    tasks=[(*city,y,m) for city in cities if city[1]!='TR' for y,m in sorted({(d.year,d.month) for d in dates})]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,tasks))
    rows=[]
    for item in tasks:
        try:
            rows.extend(stage_rows(item))
        except Exception as exc:
            print(item[0],item[-1],exc)
    print('Validated',len(rows))
    expected={(a,b,d.isoformat()) for a,b,_,_ in cities if b!='TR' for d in dates}
    if {(r[0],r[1],r[3]) for r in rows} != expected or len(rows)!=len(expected):
        raise SystemExit('Incomplete schedule; database unchanged')
    if args.apply:
        db=sqlite3.connect('file:'+str(ROOT/'instance/cagrivakti.db')+'?mode=rw',uri=True,timeout=15)
        with db:
            db.executemany("""INSERT INTO ezan_vakti
              (sehir,country_code,timezone,tarih,imsak,gunes,ogle,ikindi,aksam,yatsi,kaynak,guncelleme_tarihi)
              SELECT ?,?,?,?,?,?,?,?,?,?,'aladhan',CURRENT_TIMESTAMP WHERE NOT EXISTS
              (SELECT 1 FROM ezan_vakti WHERE sehir=? AND country_code=? AND tarih=?)""",
              [(*r,r[0],r[1],r[3]) for r in rows])
        print('Inserted',db.total_changes)

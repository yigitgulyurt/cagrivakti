"""Bounded reads for the authenticated diagnostics screen."""
import json
from datetime import datetime
from pathlib import Path
import re
from zoneinfo import ZoneInfo


TZ = ZoneInfo('Europe/Istanbul')
LINE = re.compile(r'^\[(?P<time>[^]]+)\]\s+(?P<ip>\S+)\s+-\s+(?P<method>\S+)\s+(?P<path>.*?)\s+(?P<status>\d{3})\s+(?P<duration_ms>\d+)ms rid=(?P<rid>\S+) uid=(?P<uid>\S+)$')


def tail(path, limit):
    with path.open('rb') as f:
        size = f.seek(0, 2)
        offset = max(0, size - 512*1024)
        f.seek(offset)
        buf = f.read(size-offset)
    lines = buf.split(b'\n')
    # Avoid interpreting a partial record at either end.
    return [line.decode('utf-8', 'replace') for line in lines[bool(offset):-1][-limit:]]


def parse_row(line, structured):
    if structured:
        row = json.loads(line)
        stamp = datetime.fromisoformat(row['ts'].replace('Z','+00:00')).astimezone(TZ)
        row['time'] = stamp.strftime('%Y-%m-%d %H:%M:%S')
    else:
        match = LINE.fullmatch(line)
        if not match:
            raise ValueError('Invalid record')
        row = match.groupdict()
        if '?' in row['path']:
            row['uid'] = '-'
    row['path'] = row['path'].partition('?')[0]
    row['duration_ms'] = int(row['duration_ms'])
    row['status'] = int(row['status'])
    if structured and row.get('schema') != 2:
        row['uid'] = '-'
    return {k: row[k] for k in ('time','method','path','ip','duration_ms','status','rid','uid')}


def snapshot(config):
    issues = []
    def read(key, limit=200, structured=False):
        path = Path(config[key+'_LOG_FILE'])
        if structured:
            path = path.with_suffix('.jsonl')
        try:
            return tail(path, limit)
        except OSError:
            issues.append(path.name+' okunamadı')
            return []

    structured = config.get('API_LOG_JSON',True)
    rows = []
    skipped = 0
    for line in read('ALL_REQUESTS', 500, structured):
        try:
            rows.append(parse_row(line, structured))
        except (TypeError, KeyError, ValueError, AttributeError):
            skipped += 1
    if skipped:
        issues.append(f'{skipped} satır ayrıştırılamadı')
    return dict(rows=rows[::-1], app=read('APP'), security=read('SECURITY'), bot=read('TELEGRAM'),
                issues=issues, updated=datetime.now(TZ).strftime('%H:%M:%S'))

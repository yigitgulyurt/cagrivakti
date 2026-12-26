"""Bounded reads for the authenticated diagnostics screen."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


TZ = ZoneInfo('Europe/Istanbul')
def tail(path, limit):
    with path.open('rb') as f:
        size = f.seek(0, 2)
        offset = max(0, size - 512*1024)
        f.seek(offset)
        buf = f.read(size-offset)
    lines = buf.split(b'\n')
    # Avoid interpreting a partial record at either end.
    return [line.decode('utf-8', 'replace') for line in lines[bool(offset):-1][-limit:]]


def snapshot(config):
    issues = []
    def read(key, limit=200):
        path = Path(config[key+'_LOG_FILE'])
        try:
            return tail(path, limit)
        except OSError:
            issues.append(path.name+' okunamadı')
            return []

    return dict(app=read('APP'), security=read('SECURITY'), bot=read('TELEGRAM'),
                issues=issues, updated=datetime.now(TZ).strftime('%H:%M:%S'))

import logging
from concurrent_log_handler import ConcurrentRotatingFileHandler, ConcurrentTimedRotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit
from ipaddress import ip_address
from datetime import timezone
import re
import pytz
from datetime import datetime
import json
import time
import uuid
from flask import request, g, has_request_context


class IstanbulFormatter(logging.Formatter):
    def converter(self, timestamp):
        dt = datetime.fromtimestamp(timestamp, pytz.utc)
        return dt.astimezone(pytz.timezone('Europe/Istanbul'))

    def formatTime(self, record, datefmt=None):
        dt = self.converter(record.created)
        if datefmt:
            s = dt.strftime(datefmt)
        else:
            try:
                s = dt.isoformat(timespec='milliseconds')
            except TypeError:
                s = dt.isoformat()
        return s


def clean(value, limit=256):
    return re.sub(r'[\x00-\x1f\x7f]', ' ', str(value)[:limit])


def client_ip():
    try:
        value = request.headers.get('X-Forwarded-For', '').split(',')[0].strip()
        return str(ip_address(value or request.remote_addr or ''))
    except ValueError:
        return '-'


def referrer_host():
    try:
        return clean(urlsplit(request.referrer or '').hostname or '', 128)
    except ValueError:
        return ''


class Context(logging.Filter):
    def filter(self, record):
        record.request_id = getattr(g, 'request_id', '-') if has_request_context() else '-'
        if record.name == 'security_logger':
            record.remote_addr = client_ip() if has_request_context() else '-'
            record.method = clean(request.method, 16) if has_request_context() else '-'
            record.path = clean(request.path) if has_request_context() else '-'
        return True


class JSONFormatter(IstanbulFormatter):
    def format(self, record):
        item = dict(timestamp=self.formatTime(record), level=record.levelname,
                    module=record.module, message=record.getMessage(), request_id=record.request_id)
        if record.exc_info:
            item['exception'] = self.formatException(record.exc_info)
        return json.dumps(item, ensure_ascii=False)


def daily(path, days):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return ConcurrentTimedRotatingFileHandler(
        str(path), when='midnight', utc=True, backupCount=days,
        encoding='utf-8', use_gzip=True, chmod=0o600)


def configure(logger, level, handlers):
    # Repeated factory calls must not append a second set of file handlers.
    for previous in logger.handlers[:]:
        if getattr(previous, '_cv_owned', False):
            logger.removeHandler(previous)
            previous.close()
    logger.setLevel(level)
    logger.propagate = False
    for handler, formatter, threshold in handlers:
        handler._cv_owned = True
        handler.addFilter(Context())
        handler.setFormatter(formatter)
        handler.setLevel(threshold)
        logger.addHandler(handler)


def setup_logging(app):
    from flask.logging import default_handler
    from app.services.traffic import visitor_code

    config = app.config
    days = config.get('LOG_RETENTION_DAYS', 7)
    level = config.get('LOG_LEVEL', 'INFO').upper()
    app.logger.removeHandler(default_handler)
    fmt = IstanbulFormatter('[%(asctime)s] %(levelname)s %(module)s rid=%(request_id)s %(message)s',
                            datefmt='%Y-%m-%d %H:%M:%S')
    errors = ConcurrentRotatingFileHandler(config['ERROR_LOG_FILE'], maxBytes=10*1024*1024,
                                           backupCount=10, encoding='utf-8', chmod=0o600)
    common = [(errors, fmt, logging.ERROR), (logging.StreamHandler(), fmt, level)]
    handlers = [(daily(config['APP_LOG_FILE'], days), fmt, logging.ERROR)]
    if config.get('APP_LOG_JSON'):
        handlers.append((daily(Path(config['APP_LOG_FILE']).with_suffix('.jsonl'), days),
                         JSONFormatter(), logging.ERROR))
    configure(app.logger, level, handlers + common)
    configure(logging.getLogger('werkzeug'), logging.ERROR, common)
    security = IstanbulFormatter(
        '[%(asctime)s] %(levelname)s rid=%(request_id)s ip=%(remote_addr)s '
        'method=%(method)s path=%(path)s %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    configure(logging.getLogger('security_logger'), level,
              [(daily(config['SECURITY_LOG_FILE'], days), security, level)])

    access = IstanbulFormatter(
        '[%(asctime)s] %(ip)-15s - %(method)s %(path)-48s %(status)d %(duration_ms)dms '
        'rid=%(request_id)s uid=%(uid)s', datefmt='%Y-%m-%d %H:%M:%S')
    structured = config.get('API_LOG_JSON', True)
    for name, filename in [('api_logger', config['API_LOG_FILE']),
                           ('all_requests_logger', config['ALL_REQUESTS_LOG_FILE'])]:
        configure(logging.getLogger(name), logging.INFO, [(daily(filename, days), access, logging.INFO)])
        if structured:
            target = Path(filename).with_suffix('.jsonl')
            configure(logging.getLogger(name+'.json'), logging.INFO,
                      [(daily(target, days), logging.Formatter('%(message)s'), logging.INFO)])

    @app.before_request
    def start_request():
        g.request_id = uuid.uuid4().hex[:16]
        g.started_ns = time.perf_counter_ns()

    @app.after_request
    def log_response(response):
        if request.path == '/admin/logs' and response.status_code == 200:
            return response
        try:
            elapsed = max(0, (time.perf_counter_ns()-g.started_ns)//1_000_000)
            uid = getattr(g, 'user_uid', '-')
            item = dict(schema=2, ts=datetime.now(timezone.utc).isoformat(), rid=g.request_id,
                        uid=visitor_code(app.secret_key, uid) if uid != '-' else '-',
                        ip=client_ip(), method=clean(request.method, 16), path=clean(request.path),
                        status=response.status_code, duration_ms=elapsed,
                        ua=clean(request.headers.get('User-Agent', ''), 200),
                        referer=referrer_host(), endpoint=request.endpoint)
            names = ['all_requests_logger']
            if request.path.startswith('/api/') or request.host.startswith('api.'):
                names.append('api_logger')
            message = json.dumps(item, ensure_ascii=False) if structured else None
            for name in names:
                logging.getLogger(name).info('', extra=item)
                if structured:
                    logging.getLogger(name+'.json').info(message)
        except Exception:
            app.logger.exception('İstek kaydı oluşturulamadı')
        return response

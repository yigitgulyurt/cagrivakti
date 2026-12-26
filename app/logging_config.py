import logging
from concurrent_log_handler import ConcurrentRotatingFileHandler, ConcurrentTimedRotatingFileHandler
from pathlib import Path
import pytz
from datetime import datetime
import json
import uuid
from flask import g, has_request_context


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


class Context(logging.Filter):
    def filter(self, record):
        record.request_id = getattr(g, 'request_id', '-') if has_request_context() else '-'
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
    configure(logging.getLogger('security_logger'), level,
              [(daily(config['SECURITY_LOG_FILE'], days), fmt, level)])
    # Flask-Limiter's informational messages may include the rate-limit key.
    logging.getLogger('flask-limiter').setLevel(logging.ERROR)

    @app.before_request
    def start_request():
        g.request_id = uuid.uuid4().hex[:16]

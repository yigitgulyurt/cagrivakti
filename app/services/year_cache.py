"""Yıllık API yanıtlarını işçiler arasında kısa süre paylaş."""
from time import monotonic

from flask import current_app
from redis import Redis
from redis.exceptions import RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry


class YearCache:
    def __init__(self, url):
        self.client = Redis.from_url(
            url, socket_connect_timeout=0.1, socket_timeout=0.1,
            retry=Retry(NoBackoff(), 0), max_connections=4,
        )
        self.resume_at = 0

    def _run(self, operation, *args):
        if monotonic() < self.resume_at:
            return None
        try:
            return operation(*args)
        except RedisError:
            self.resume_at = monotonic() + 30
            current_app.logger.warning("Yıllık vakit önbelleği 30 saniye devre dışı")
            return None

    def get(self, key):
        return self._run(self.client.get, key)

    def put(self, key, body):
        self._run(self.client.setex, key, 300, body)

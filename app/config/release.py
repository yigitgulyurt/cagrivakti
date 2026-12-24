from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.80"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.18", "code": 19, "kb": 127,
        "notes": "Ana sayfa, Şehirler, İmsakiye ve Kıble tek çubukta. Widget, Bildirim ve Yenile için Diğer menüsüne dokunun."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

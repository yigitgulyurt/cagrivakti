from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.114"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.37", "code": 38, "kb": 917,
        "notes": "Ayça 2.0 ile menü ve widget yazıları yenilendi. Türkçe harfler ve saat göstergeleri iyileştirildi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

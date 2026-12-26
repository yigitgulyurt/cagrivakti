from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.84"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.31", "code": 32, "kb": 756,
        "notes": "131 yeni yurt dışı şehri eklendi. Astana ve Bişkek şehir adları güncellendi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

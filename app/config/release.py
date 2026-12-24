from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.78"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.17", "code": 18, "kb": 122,
        "notes": "Ana ekran simgesinin kenar boşlukları artırıldı. Selçuklu yıldızının çevresindeki ince çizgi geri geldi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

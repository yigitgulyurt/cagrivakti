from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.51"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.11", "code": 12, "kb": 90,
        "notes": "Namaz vakitleri widget’ında Ankara ve Çorum için merkez veya ilçe seçebilir, ilçe adıyla arama yapabilirsiniz."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.82"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.19", "code": 20, "kb": 371,
        "notes": "81 ilin silüetleri ana ekran widget’ına eklendi. İlçeler bağlı oldukları ilin manzarasını gösterir."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

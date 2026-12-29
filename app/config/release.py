from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.111"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.35", "code": 36, "kb": 769,
        "notes": "Hızlı ayarlara Çağrı Vakti kutucuğunu ekleyerek sıradaki vakti ve kalan süreyi görebilirsiniz."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

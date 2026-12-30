from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.113"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.36", "code": 37, "kb": 937,
        "notes": "Ayça yazı ailesi menülere, widget’lara ve widget önizlemelerine eklendi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.101"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.33", "code": 34, "kb": 764,
        "notes": "Diğer menüsüne tam ekran koruyucu eklendi. Yerel saat, loş görünüm ve yatay kullanım iyileştirildi. Ekran koruyucu açıkken ekran kapanmaz. Zikirmatik için titreşim izni eklendi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.107"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.34", "code": 35, "kb": 765,
        "notes": "Vakitler, widget ve bildirimler sunucu saatiyle eşitlenir. Sunucuya ulaşılamadığında cihaz saati kullanılır. Saat dilimi ve yaz saati geçişleri iyileştirildi."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

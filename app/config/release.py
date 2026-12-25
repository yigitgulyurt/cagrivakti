from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.82"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.21", "code": 22, "kb": 375,
        "notes": "Diğer → Bildirim bölümünden şehir veya ilçe seçebilir, kilit ekranında sıradaki vakti ve geri sayımı gösterebilirsiniz. Seçtiğiniz konum widget için de geçerlidir."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

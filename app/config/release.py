from rainmeter.release import CODE, FILENAME, VERSION
from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.83"
    RAINMETER_RELEASE = {"filename": FILENAME, "version": VERSION, "code": CODE}
    ANDROID_RELEASE = {
        "version": "1.30", "code": 31, "kb": 756,
        "notes": "Beş widget için önizleme eklendi. Diğer menüsünde konum, bildirim, kilit ekranı ve simge ayarları ayrıldı. Renkli veya temalı simge seçebilir, kilit ekranında LiveBridge için ilerleme çubuğunu açabilirsiniz."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

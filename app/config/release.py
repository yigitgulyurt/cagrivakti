from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.30"
    ANDROID_RELEASE = {
        "version": "1.8", "code": 9, "kb": 86,
        "notes": "Yeni sürüm bilgisi alt çubukta görünür. Daha sonra ile hatırlatmayı 24 saat erteleyebilirsiniz."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

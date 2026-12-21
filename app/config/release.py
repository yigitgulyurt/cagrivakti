from . import Config


class ReleaseConfig(Config):
    APP_VERSION = "8.48"
    ANDROID_RELEASE = {
        "version": "1.10", "code": 11, "kb": 86,
        "notes": "Geniş widgetlarda vakte göre değişen mahya, iftar sonrası afiyet mesajı ve gece yarısından itibaren sahur sayacı."
    }
    CACHE_KEY_PREFIX = f"cv:{APP_VERSION}:"

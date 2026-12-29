from app.services.imsakiye import complete_schedule
from app.services.locations import CITY_ALIAS_MAPPING, ALL_CANONICAL_CITIES
from flask import Blueprint, jsonify, request, current_app, abort, render_template
import logging
import time
import hashlib
from pathlib import Path

from app.services import RamadanService, UserService, PrayerService, get_daily_content, get_country_for_city, get_timezone_for_city, CITY_DISPLAY_NAME_MAPPING, COUNTRY_NAME_MAPPING
from app.extensions import cache, db
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from functools import wraps
import re

api_bp = Blueprint('api', __name__)

@api_bp.route('/time')
def server_time():
    response = jsonify(utc_ms=time.time_ns() // 1_000_000)
    response.headers['Cache-Control'] = 'no-store, max-age=0'
    return response


@api_bp.route('/')
def api_anasayfa():
    return jsonify({
        'uygulama': 'Çağrı Vakti API',
        'surum': '1.0',
        'uygun_uc_noktalar': [
            {
                'yol': '/',
                'aciklama': 'API ana sayfası',
                'durum': 'Erişime Açık'
            },
            {
                'yol': '/sehirler',
                'aciklama': 'Belirli bir ülkenin şehirlerini listeler (varsayılan: TR)',
                'durum': 'Erişime Açık'
            },
            {
                'yol': '/sehirler/uluslararasi',
                'aciklama': 'Tüm ulusuz uluslararası şehirleri listeler',
                'durum': 'Erişime Açık'
            },
            {
                'yol': '/sehirler/tumu',
                'aciklama': 'Tüm şehirleri (Türkiye ve 160+ + uluslararası) listeler',
                'durum': 'Erişime Açık'
            },
            {
                'yol': '/sehirler/ara',
                'aciklama': 'Şehir adı ile arama yapar (parametre: q)',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/sehir/detay',
                'aciklama': 'Belirli bir şehrin detaylarını verir (parametre: sehir)',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/sehir/suanki_zaman',
                'aciklama': 'Belirli bir şehrin o anki zamanını verir (parametre: sehir)',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/sehir_kaydet',
                'aciklama': 'Şehir tercihini kaydeder (POST, parametreler: sehir, country_code)',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/ulkeler',
                'aciklama': 'Tüm ülkeleri listeler',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/ulke/detay',
                'aciklama': 'Belirli bir ülkenin detaylarını verir (parametre: kod)',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/cagri_vakitleri',
                'aciklama': 'Genel API v1 uç noktası',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/sonraki_vakit',
                'aciklama': 'Bir sonraki ezan vaktini verir',
                'durum': 'Erişime Kapalı'
            },
            {
                'yol': '/daily_content',
                'aciklama': 'Günlük içeriği verir',
                'durum': 'Erişime Kapalı'
            },

            {
                'yol': '/status',
                'aciklama': 'Sağlık kontrolü',
                'durum': 'Erişime Açık'
            }
        ]
    })

def is_latin_only(text):
    """Metnin yalnızca Latin karakterler, sayılar ve izin verilen sembollerden oluştuğunu kontrol eder."""
    if not text:
        return True
    return bool(re.match(r'^[A-Za-z0-9\-\_\s\.]+$', text))

def restrict_to_main_domain(f):
    """
    API isteklerini sadece cagrivakti.com.tr üzerinden gelenlerle kısıtlar.
    Geliştirme ortamında (localhost) ve VIP API anahtarı ile gelen isteklere izin verir.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 1. VIP API Anahtarı Kontrolü
        api_key = request.headers.get('X-API-Key') or request.args.get('key')
        vip_keys = current_app.config.get('VIP_API_KEYS', [])
        if api_key and api_key in vip_keys:
            return f(*args, **kwargs)

        # 2. Geliştirme Ortamı Kontrolü
        if current_app.debug or request.host.startswith('localhost') or request.host.startswith('127.0.0.1'):
            return f(*args, **kwargs)

        # 3. Referer / Origin Kontrolü
        referer = request.headers.get('Referer', '')
        origin = request.headers.get('Origin', '')
        
        allowed_domains = ['cagrivakti.com.tr', 'www.cagrivakti.com.tr']
        
        def is_allowed(url):
            if not url: return False
            return any(domain in url for domain in allowed_domains)

        if is_allowed(referer) or is_allowed(origin):
            return f(*args, **kwargs)
            
        # Eğer hiçbir şart sağlanmazsa erişimi engelle
        sec = logging.getLogger('security_logger')
        sec.warning("Unauthorized API access blocked")
        return jsonify({"error": "Unauthorized access. This API is restricted to cagrivakti.com.tr"}), 403
        
    return decorated_function

@api_bp.route('/sehirler')
#@restrict_to_main_domain
@cache.cached(timeout=86400, query_string=True)
def sehirleri_getir():
    country_code = request.args.get('country', 'TR').upper()
    if not is_latin_only(country_code):
        abort(400, description="Gecersiz karakter iceren ulke kodu.")
    return jsonify(UserService.get_sehirler(country_code))

@api_bp.route('/sehirler/uluslararasi')
#@restrict_to_main_domain
@cache.cached(timeout=86400)
def uluslararasi_sehirleri_getir():
    return jsonify(UserService.get_sehirler('INT'))

@api_bp.route('/sehirler/tumu')
#@restrict_to_main_domain
@cache.cached(timeout=86400)
def tum_sehirleri_getir():
    return jsonify(UserService.get_sehirler('ALL'))

@api_bp.route('/sehirler/ara')
@restrict_to_main_domain
@cache.cached(timeout=3600, query_string=True)
def sehirleri_ara():
    arama = request.args.get('q', '').strip().lower()
    if not arama or len(arama) > 80:
        return jsonify([])
    tum_sehirler = UserService.get_sehirler('ALL')
    sonuclar = []
    for sehir in tum_sehirler:
        sehir_lower = sehir.lower()
        gorunen_adi = CITY_DISPLAY_NAME_MAPPING.get(sehir, sehir.replace('-', ' ').title()).lower()
        if (arama in sehir_lower or arama in gorunen_adi or
                CITY_ALIAS_MAPPING.get(arama) == sehir):
            sonuclar.append(sehir)
    return jsonify(sonuclar)

@api_bp.route('/sehir/suanki_zaman')
@restrict_to_main_domain
def sehir_suanki_zaman():
    raw = request.args.get('sehir', '').strip()
    if not raw:
        return jsonify({'error': 'Şehir bilgisi gerekli'}), 400
    sehir = CITY_ALIAS_MAPPING.get(raw) or CITY_ALIAS_MAPPING.get(raw.lower())
    if not sehir:
        return jsonify({'error': 'Geçersiz şehir adı'}), 400
    country_code = get_country_for_city(sehir)
    timezone = get_timezone_for_city(sehir, country_code)
    from pytz import timezone as pytz_timezone
    tz = pytz_timezone(timezone)
    suanki = datetime.now(tz)
    response = jsonify({
        'sehir': sehir,
        'ulke_kodu': country_code,
        'timezone': timezone,
        'suanki_zaman': suanki.isoformat(),
        'tarih': suanki.strftime('%Y-%m-%d'),
        'saat': suanki.strftime('%H:%M:%S')
    })
    response.cache_control.no_store = True
    return response

@api_bp.route('/ulkeler')
@restrict_to_main_domain
@cache.cached(timeout=86400)
def ulkeleri_getir():
    tum_sehirler = UserService.get_sehirler('ALL')
    ulke_kodlari = set()
    for sehir in tum_sehirler:
        ulke_kodlari.add(get_country_for_city(sehir))
    ulkeler = []
    for kod in sorted(ulke_kodlari):
        ulkeler.append({
            'kod': kod,
            'adi': COUNTRY_NAME_MAPPING.get(kod, kod)
        })
    return jsonify(ulkeler)

@api_bp.route('/ulke/detay')
@restrict_to_main_domain
@cache.cached(timeout=86400, query_string=True)
def ulke_detay():
    ulke_kodu = request.args.get('kod', '').upper()
    if not ulke_kodu or not is_latin_only(ulke_kodu):
        return jsonify({'error': 'Gecerli ulke kodu gerekli'}), 400
    ulke_adi = COUNTRY_NAME_MAPPING.get(ulke_kodu, ulke_kodu)
    sehirler = UserService.get_sehirler(ulke_kodu)
    return jsonify({
        'kod': ulke_kodu,
        'adi': ulke_adi,
        'sehirler': sehirler
    })

@api_bp.route('/sehir/detay')
@restrict_to_main_domain
@cache.cached(timeout=86400, query_string=True)
def sehir_detay():
    sehir = request.args.get('sehir')
    if not sehir:
        return jsonify({'error': 'Sehir bilgisi gerekli'}), 400
    if not is_latin_only(sehir):
        return jsonify({'error': 'Gecersiz karakter iceren sehir ismi'}), 400
    sehir = CITY_ALIAS_MAPPING.get(sehir.lower(), sehir)
    country_code = get_country_for_city(sehir)
    timezone = get_timezone_for_city(sehir, country_code)
    display_name = CITY_DISPLAY_NAME_MAPPING.get(sehir, sehir.replace('-', ' ').title())
    return jsonify({
        'sehir': sehir,
        'ulke_kodu': country_code,
        'timezone': timezone,
        'gorunen_adi': display_name
    })

@api_bp.route('/sehir_kaydet', methods=['POST'])
@restrict_to_main_domain
def sehir_kaydet():
    data = request.get_json()
    sehir = data.get('sehir')
    country_code = data.get('country_code')
    
    if not sehir:
        return jsonify({'error': 'Sehir bilgisi gerekli'}), 400
        
    if not is_latin_only(sehir) or (country_code and not is_latin_only(country_code)):
        return jsonify({'error': 'Gecersiz karakter iceren sehir veya ulke kodu'}), 400
    
    if not country_code:
        country_code = get_country_for_city(sehir)
        
    UserService.save_user_preferences(sehir, country_code)
    return jsonify({'redirect': f'/sehir/{sehir}?country={country_code}'})



@api_bp.route('/sonraki_vakit')
@restrict_to_main_domain
def sonraki_vakti_getir():
    sehir = request.args.get('sehir')
    country_code = request.args.get('country', 'TR').upper()
    if not sehir:
        return jsonify({"error": "Sehir gerekli"}), 400
    if not is_latin_only(sehir) or not is_latin_only(country_code):
        return jsonify({"error": "Gecersiz karakter iceren sehir veya ulke kodu"}), 400
    result = PrayerService.get_next_vakit(sehir, country_code)
    return jsonify(result)

@api_bp.route('/rainmeter-vakitler')
def rainmeter_schedule():
    city = request.args.get('sehir', '')
    country = request.args.get('ulke', '')
    if city not in ALL_CANONICAL_CITIES or country != get_country_for_city(city):
        abort(404)
    zone = ZoneInfo(get_timezone_for_city(city, country))
    today = datetime.now(zone).date()
    events = []
    for day in (today, today + timedelta(days=1)):
        times = PrayerService.get_vakitler(city, country, day.isoformat()) or {}
        for index, key in enumerate(('imsak', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi'), 1):
            value = times.get(key) or ''
            if re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value):
                instant = datetime.combine(day, datetime.strptime(value, '%H:%M').time(), zone)
                events.append(f'{int(instant.timestamp())},{index},{value};')
    return current_app.response_class(
        f'{int(time.time())};' + ''.join(events), mimetype='text/plain',
        headers={'Cache-Control': 'no-store'}, status=200 if events else 503)


@api_bp.route('/rainmeter-release.json')
def rainmeter_package():
    release = current_app.config['RAINMETER_RELEASE']
    package = Path(current_app.static_folder) / 'data' / release['filename']
    if not package.is_file():
        abort(503)
    response = jsonify(**release, sha256=hashlib.sha256(package.read_bytes()).hexdigest())
    response.cache_control.no_store = True
    return response


@api_bp.route('/rainmeter-release')
def rainmeter_release():
    return current_app.response_class(str(current_app.config["RAINMETER_RELEASE"]["code"]), mimetype='text/plain',
                                      headers={'Cache-Control': 'public, max-age=3600'})


@api_bp.route('/android-release')
def android_release():
    release = current_app.config["ANDROID_RELEASE"]
    apk = Path(current_app.static_folder) / "data" / f"CagriVakti-{release['version']}.apk"
    if not apk.is_file():
        abort(503)
    payload = apk.read_bytes()
    response = jsonify(**release, bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
    response.cache_control.no_store = True
    return response


@api_bp.route('/android-cards')
@restrict_to_main_domain
def android_cards():
    from app.services.dini_gunler_service import DiniGunlerService
    from app.services.milli_gunler_service import MilliGunlerService

    today = datetime.now(ZoneInfo("Europe/Istanbul")).date()

    def upcoming(events):
        future = ({"name": item["ad"], "date": item["tarih"].isoformat(),
                   "days": item["kalan_gun"]} for item in events if item["kalan_gun"] >= 0)
        first = next(future, None)
        if first:
            first["following"] = next(future, None)
        return first

    return jsonify(day=today.isoformat(), daily=get_daily_content(),
                   religious=upcoming(DiniGunlerService.get_dini_gunler(today)),
                   national=upcoming(MilliGunlerService.get_milli_gunler(today)))


@api_bp.route('/daily_content')
@restrict_to_main_domain
def daily_content():
    return jsonify(get_daily_content())

# Public API v1
@api_bp.route('/cagri_vakitleri')
@restrict_to_main_domain
def public_api_vakitler():
    sehir = request.args.get('sehir')
    country_code = request.args.get('ulke', 'TR').upper()
    tarih = request.args.get('tarih')
    ay = request.args.get('ay')
    yil = request.args.get('yil')
    tip_param = request.args.get('tip')
    is_ramadan_request = request.args.get('ramazan') == 'true'

    if not sehir:
        return jsonify({'durum': 'hata', 'mesaj': 'sehir parametresi zorunludur.', 'yardim': '/api-dokuman'}), 400

    if not is_latin_only(sehir) or not is_latin_only(country_code) or (tarih and not is_latin_only(tarih)) or (ay and not is_latin_only(str(ay))) or (yil and not is_latin_only(str(yil))) or (tip_param and not is_latin_only(tip_param)):
        return jsonify({'durum': 'hata', 'mesaj': 'Gecersiz karakter iceren parametre.'}), 400

    sehir = CITY_ALIAS_MAPPING.get(sehir.lower(), sehir)
    if country_code == 'TR':
        country_code = get_country_for_city(sehir)
    try:
        # Timezone bilgisini al
        from app.services import get_timezone_for_city
        timezone_str = get_timezone_for_city(sehir, country_code)

        local_today = datetime.now(ZoneInfo(timezone_str)).date()
        if yil is None:
            yil = local_today.year

        if is_ramadan_request:
            if not re.fullmatch(r'[1-9][0-9]{3}', str(yil)) or int(yil)>9998:
                return jsonify(durum='hata', mesaj='Geçersiz yıl.'), 400
            start_date, end_date = RamadanService.ramadan_for_year(int(yil))
            vakitler_list = PrayerService.get_vakitler_range(sehir, country_code, start_date, end_date)
            if not complete_schedule(vakitler_list, start_date, end_date):
                return jsonify(durum='hata', mesaj='Bu şehir ve yıl için Ramazan vakitleri eksik.'), 404
            return jsonify({
                'durum': 'basarili',
                'tip': 'ramazan',
                'data': {
                    'sehir': sehir,
                    'ulke': country_code,
                    'yil': yil,
                    'vakitler': vakitler_list,
                    'timezone': timezone_str,
                    'start_date': start_date.strftime("%Y-%m-%d"),
                    'end_date': end_date.strftime("%Y-%m-%d")
                }
            })

        if ay or tip_param == 'aylik':
            ay = int(ay) if ay else local_today.month
            yil = int(yil)
            start_date = date(yil, ay, 1)
            end_date = (date(yil + 1, 1, 1) if ay == 12 else date(yil, ay + 1, 1)) - timedelta(days=1)
            vakitler_list = PrayerService.get_vakitler_range(sehir, country_code, start_date, end_date)
            return jsonify({
                'durum': 'basarili', 
                'tip': 'aylik', 
                'data': {
                    'sehir': sehir, 
                    'ulke': country_code, 
                    'ay': ay, 
                    'yil': yil, 
                    'vakitler': vakitler_list,
                    'timezone': timezone_str
                }
            })

        full_year = request.args.get('tam_yil') == 'true' or tip_param == 'yillik'
        
        if full_year:
            yil = int(yil)
            shared = current_app.extensions.get("year_cache")
            key = f"cv:year:{current_app.config.get('APP_VERSION')}:{country_code}:{sehir}:{yil}"
            if shared:
                body = shared.get(key)
                if body is not None:
                    return current_app.response_class(body, mimetype="application/json")

            start, end = date(yil, 1, 1), date(yil, 12, 31)
            rows = PrayerService.get_vakitler_range(sehir, country_code, start, end)
            response = jsonify({
                "durum": "basarili",
                "tip": "yillik",
                "data": {
                    "sehir": sehir, "ulke": country_code, "yil": yil,
                    "vakitler": rows, "timezone": timezone_str,
                },
            })
            if shared and len(rows) == (end - start).days + 1:
                shared.put(key, response.get_data())
            return response

        vakitler = PrayerService.get_vakitler(sehir, country_code, tarih)
        if vakitler and vakitler.get('imsak') != "--:--":
            # Bugünün tarihi ve ertesi günün imsak vakti aynı yerel takvimi kullanır.
            tz_info = vakitler.get('timezone') or timezone_str
            tarih = tarih or local_today.isoformat()
            
            # Vakitleri kronolojik sıraya göre düzenle
            sirali_vakitler = {}
            vakit_sirasi = ["imsak", "gunes", "ogle", "ikindi", "aksam", "yatsi"]
            for v in vakit_sirasi:
                if v in vakitler:
                    sirali_vakitler[v] = vakitler[v]
            
            # Yarının imsak vaktini de al
            yarin_tarih = (datetime.strptime(tarih, '%Y-%m-%d') + timedelta(days=1)).date().isoformat()
            yarin_vakitler = PrayerService.get_vakitler(sehir, country_code, yarin_tarih)
            yarin_imsak = yarin_vakitler.get('imsak') if yarin_vakitler else None

            return jsonify({
                'durum': 'basarili', 
                'tip': 'gunluk', 
                'data': {
                    'sehir': sehir, 
                    'ulke': country_code, 
                    'tarih': tarih,
                    'vakitler': sirali_vakitler,
                    'timezone': tz_info,
                    'fasting': RamadanService.fasting_window(date.fromisoformat(tarih)),
                    'yarin': {'imsak': yarin_imsak} if yarin_imsak else None
                }
            })
        return jsonify({'durum': 'hata', 'mesaj': 'Vakit bulunamadı.'}), 404
    except Exception as e:
        return jsonify({'durum': 'hata', 'mesaj': str(e)}), 500

@api_bp.route('/status')
def health_check():
    """
    Basit health check endpoint'i.
    """
    overall = "ok"
    http_status = 200
    
    try:
        db.session.execute(db.text('SELECT 1'))
        db.session.commit()
    except Exception:
        overall = "critical"
        http_status = 503
    
    try:
        cache.set('__healthcheck__', '1', timeout=5)
        cache.get('__healthcheck__')
    except Exception:
        if overall == "ok":
            overall = "warning"
    
    return jsonify({"status": overall}), http_status

@api_bp.route('/error/<int:code>')
def error_page(code):
    valid_codes = [400, 401, 403, 404, 405, 429, 500, 502, 503]
    if code not in valid_codes:
        code = 404
    return render_template(f'errors/{code}.html'), code


@cache.memoize(timeout=1800)
def _ramadan_provinces(day):
    from app.models import EzanVakti
    from app.services.locations import DISTRICT_PARENT

    rows = db.session.query(EzanVakti.sehir, EzanVakti.imsak, EzanVakti.aksam).filter_by(
        country_code="TR", tarih=day
    ).order_by(EzanVakti.id)
    cities = {}
    for code, dawn, sunset in rows:
        if code in DISTRICT_PARENT or not all(
            re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value or "") for value in (dawn, sunset)
        ):
            continue
        cities[code] = [CITY_DISPLAY_NAME_MAPPING.get(code, code), dawn, sunset]
    return list(cities.values())


@api_bp.get('/ramazan-akisi')
def ramadan_ticker():
    if request.args.get('preview'):
        from app.routes.views import preview_time
        day = preview_time(request.args['preview']).date()
    else:
        day = datetime.now(ZoneInfo('Europe/Istanbul')).date()
    info = RamadanService.get_ramadan_info(day)
    rows = _ramadan_provinces(day) if info['is_ramadan'] else []
    response = jsonify(day=day.isoformat(), cities=rows, active=info['is_ramadan'])
    response.cache_control.no_store = True
    return response

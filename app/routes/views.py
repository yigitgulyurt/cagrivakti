from app.services.imsakiye import complete_schedule, download_period, date_label
from flask import Blueprint, render_template, request, redirect, url_for, session, make_response, send_from_directory, current_app, abort, flash, jsonify
from functools import wraps
from app.services import RamadanService, UserService, PrayerService, get_timezone_for_city, get_daily_content, get_guide_summaries, get_guide_by_slug, get_country_for_city, CITY_DISPLAY_NAME_MAPPING, normalize_city_name
from app.services.locations import WORLD_CITIES, PROVINCE_CALENDAR, ALL_CANONICAL_CITIES, DISTRICTS, DISTRICT_PARENT
from app.services.city_cards import COUNTRY_GROUPS, COUNTRY_NAME_MAPPING, card_times, city_groups
from app.services.dini_gunler_service import DiniGunlerService
from app.services.milli_gunler_service import MilliGunlerService
from app.models import ContactMessage, DailyContent, Guide
from app.extensions import cache, db, limiter, csrf
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os
import sys
import json
import bleach
from app.services.systemd import get_systemd_service_status, run_systemctl_command
from app.services.notifications import send_async_notification
from threading import Thread
import re
import hashlib
import hmac
from itsdangerous import BadData, URLSafeTimedSerializer
from app.services.bot_manager import BotManager

views_bp = Blueprint('views', __name__)

HOME_STATS = {
    'cities': len(set(ALL_CANONICAL_CITIES) - DISTRICT_PARENT.keys()),
    'countries': len({'TR'} | {city.country for city in WORLD_CITIES.values()}),
}

views_bp.add_app_template_global(lambda city: city in PROVINCE_CALENDAR, 'uses_province_calendar')

def current_year():
    return datetime.now(ZoneInfo("Europe/Istanbul")).year


def is_latin_only(text):
    """Metnin yalnızca Latin karakterler, sayılar ve izin verilen sembollerden oluştuğunu kontrol eder."""
    if not text:
        return True
    return bool(re.match(r'^[A-Za-z0-9\-\_\s\.]+$', text))

# ======================================================
# ==== MAIN ====
# ======================================================

_PREVIEWS = {
    'sahur': ('2027-02-08 05:30', 'Sahur'),
    'iftar': ('2027-02-08 17:30', 'İftar'),
    'aksam': ('2027-02-08 20:00', 'İftar sonrası'),
    'arife': ('2027-03-08 19:00', 'Son iftar sonrası'),
}


def preview_time(key):
    if key not in _PREVIEWS:
        abort(404)
    return datetime.strptime(_PREVIEWS[key][0], '%Y-%m-%d %H:%M').replace(tzinfo=ZoneInfo('Europe/Istanbul'))


@views_bp.route('/ramazan-onizleme/<key>')
def ramadan_preview(key):
    now = preview_time(key)
    window = RamadanService.fasting_window(now.date())
    times = PrayerService.get_vakitler('Ankara', 'TR', now)
    tomorrow = PrayerService.get_vakitler('Ankara', 'TR', (now.date()+timedelta(days=1)).isoformat())
    response = make_response(render_template('main/index.html', home_stats=HOME_STATS,
                           district_parents=DISTRICT_PARENT,
        seo_title='Ramazan önizlemesi · Ankara', seo_description='Örnek saatler',
        sehir='Ankara', country_code='TR', fasting=window, preview_key=key, previews=_PREVIEWS,
        preview_epoch=int(now.timestamp()), vakit_tarihi=now.date().isoformat(),
        vakitler={**times, 'yarin': {'imsak': tomorrow['imsak']}},
        ramadan_info=dict(is_ramadan=True, status='active', current_day=window['day']),
        guides=[], daily_content=None, SHOW_LIVE_SECTION=False))
    response.headers['X-Robots-Tag'] = 'noindex'
    response.cache_control.no_store = True
    return response


@views_bp.app_template_global()
def southern_cities():
    return [key for key, city in WORLD_CITIES.items() if city.latitude < 0]


@views_bp.route('/hava/<city>')
def hava(city):
    from app.services.sky_conditions import weather_for, POINTS
    if city not in POINTS:
        abort(404)
    response = jsonify(weather_for(city))
    response.cache_control.no_store = True
    return response


@views_bp.route('/osmanli-saati')
def osmanli_saati():
    from app.services.sky_conditions import POINTS
    prefs = UserService.get_current_user_preferences()
    city = DISTRICT_PARENT.get(prefs['sehir'], prefs['sehir'])
    cities = [(k, CITY_DISPLAY_NAME_MAPPING.get(k,k), COUNTRY_NAME_MAPPING[v[0]])
              for k,v in POINTS.items()]
    return render_template('tools/ottoman.html',title='Osmanlı saati', seo_description='Şehrinizi seçip Osmanlı usulü alaturka saati görün. Gün batımını 12.00 kabul eden saat düzenini yerel vakitlere göre takip edin.',
                           city=city if city in POINTS else 'Istanbul',
                           cities=sorted(cities,key=lambda item:item[1].casefold()))


@views_bp.route('/osmanli-saati/<city>')
def osmanli_data(city):
    from app.services.sky_conditions import POINTS, sunset_anchors
    if city not in POINTS:
        abort(404)
    response = jsonify(zone=POINTS[city][1], anchors=sunset_anchors(city, datetime.now(ZoneInfo('UTC'))))
    response.cache_control.no_store = True
    return response


@views_bp.route('/zekat-hesaplayici')
def zekat():
    return render_template('tools/zekat.html', title='Zekât hesaplayıcı', seo_description='Altın, para ve diğer varlıklarınızı girerek zekât hesaplaması yapın. Nisap eşiğini ve tahmini zekât tutarını görün.')


@views_bp.route('/tesbihat')
def tesbihat():
    return render_template('tools/counter.html', title='Tesbihat', seo_description='Namaz sonrası tesbihat için dijital sayaç. Sübhanallah, Elhamdülillah ve Allahu Ekber adımlarını sırasıyla takip edin.', tesbihat=True)


@views_bp.route('/ezan-atlasi')
def ezan_atlasi():
    return render_template('tools/map.html', title='Dünya Ezan Atlası', seo_description='Dünyanın farklı şehirlerindeki namaz vakitlerini haritada karşılaştırın. Sıradaki ezanların hangi şehirlerde olduğunu görün.', atlas=True)


@views_bp.route('/ezan-atlasi/vakitler')
@cache.cached(timeout=15)
def atlas_data():
    from app.services.iftar_map import prayer_rows, POINTS
    return jsonify(points=prayer_rows(), total=len(POINTS))


@views_bp.route('/esmaul-husna')
def esma():
    from app.services.esma import NAMES
    return render_template('tools/esma.html', title='Esmaül Hüsna', seo_description='Allah’ın 99 ismini Türkçe anlamları ve Arapça yazılışlarıyla inceleyin. İsimler arasında arama yapın ve günlük ismi keşfedin.', names=NAMES)


@views_bp.route('/cami-ekrani')
def cami_ekrani():
    response = make_response(index())
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


@views_bp.route('/iftar-haritasi')
def iftar_haritasi():
    return render_template('tools/map.html', title='Dünya İftar Haritası', seo_description='İftar saatlerini dünya haritasında karşılaştırın. Bir şehir seçerek akşam vaktini ve iftara kalan süreyi görün.')


@views_bp.route('/iftar-haritasi/vakitler')
@cache.cached(timeout=60)
def iftar_data():
    from app.services.iftar_map import sunset_rows, POINTS
    return jsonify(points=sunset_rows(), total=len(POINTS))


@views_bp.route('/yakindaki-camiler')
def camiler():
    return render_template('tools/map.html', title='Yakınımdaki camiler', seo_description='Konumunuza yakın camileri haritada bulun. Cami işaretlerini seçerek mesafeyi ve yol tarifi seçeneklerini görün.', mosques=True)


@views_bp.route('/zikirmatik')
def zikirmatik():
    from app.services.esma import NAMES
    number = request.args.get('esma', 0, type=int)
    name = NAMES[number-1][0] if 1 <= number <= len(NAMES) else None
    return render_template('tools/counter.html', title='Zikirmatik', seo_description='Hedef belirleyip zikrinizi çevrimiçi sayaçla sayın. Hazır sayılardan birini seçin veya kendi hedefinizi girin.', name=name, number=number if name else 0)


@views_bp.route('/favoriler')
def favoriler():
    locations = []
    for city in ALL_CANONICAL_CITIES:
        code = get_country_for_city(city)
        name = CITY_DISPLAY_NAME_MAPPING.get(city, city)
        if city in DISTRICT_PARENT:
            name = CITY_DISPLAY_NAME_MAPPING.get(DISTRICT_PARENT[city], DISTRICT_PARENT[city]) + ' › ' + name
        locations.append(dict(key=city, code=code, name=name, url=location_url(city,code),
                              country=COUNTRY_NAME_MAPPING[code]))
    return render_template('tools/favorites.html', title='Favori şehirler', seo_description='Kaydettiğiniz şehirleri tek sayfadan açın ve namaz vakitlerine hızlıca ulaşın.', locations=locations)


@views_bp.route('/ekran-koruyucu')
def ekran_koruyucu():
    return index()


@views_bp.route('/')
def index():
    prefs        = UserService.get_current_user_preferences()
    sehir        = prefs['sehir']
    country_code = prefs['country_code']
    city_now     = datetime.now(ZoneInfo(get_timezone_for_city(sehir, country_code)))
    vakitler     = PrayerService.get_vakitler(sehir, country_code, city_now)

    window = RamadanService.fasting_window(city_now.date())
    if window['day'] or window['tomorrow']:
        tomorrow = PrayerService.get_vakitler(sehir, country_code, (city_now.date()+timedelta(days=1)).isoformat())
        vakitler = {**vakitler, 'yarin': {'imsak': tomorrow['imsak']}}

    og_image_url = url_for(
        'og.og_image',
        title     = 'Çağrı Vakti',
        subtitle  = 'Türkiye ve Dünya ülkeleri namaz vakitleri anında ve güncel elinde.',
        theme     = 'index',
        icon      = r'\udb82\udd79',
        prompt    = 'cagrivakti.com.tr',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title        = "Ezan Vakitleri ve Namaz Saatleri | Çağrı Vakti"
    description  = "Şehrinizi seçip bugünün imsak, güneş ve namaz saatlerini görün. Sıradaki vakti geri sayımla takip edin, Ramazan imsakiyesine ve kıble pusulasına ulaşın."

    if request.endpoint == 'views.ekran_koruyucu':
        title = "Tam Ekran Namaz Vakitleri | Çağrı Vakti"
        description = "Saati, günün namaz vakitlerini ve sıradaki vakte kalan süreyi seçtiğiniz şehre göre tam ekranda gösterin."
    elif request.endpoint == 'views.cami_ekrani':
        title = "Cami Ekranı | Çağrı Vakti"
        description = "Seçtiğiniz şehrin namaz vakitlerini ve sıradaki vakte kalan süreyi cami ekranında gösterin."

    return render_template('main/index.html', home_stats=HOME_STATS,
                           district_parents=DISTRICT_PARENT,
                           sehir=sehir,
                           country_code=country_code,
                           vakitler=vakitler,
                           fasting=window,
                           vakit_tarihi=city_now.date().isoformat(),
                           daily_content=get_daily_content(),
                           guides=get_guide_summaries(limit=3),
                           seo_title=title,
                           seo_description=description,
                           SHOW_LIVE_SECTION=current_app.config.get('SHOW_LIVE_SECTION', False),
                           STREAM_KEY=current_app.config.get('STREAM_KEY', ''),
                           og_image_url=og_image_url)

# ======================================================
# ==== CITY ====
# ======================================================



def city_name_index():
    names = {}
    for city in ALL_CANONICAL_CITIES:
        if city not in DISTRICT_PARENT:
            name = CITY_DISPLAY_NAME_MAPPING.get(city, city).casefold()
            names.setdefault(name, set()).add(city)
    return names


CITY_NAMES = city_name_index()


def city_namesakes(city):
    return CITY_NAMES.get(CITY_DISPLAY_NAME_MAPPING.get(city, city).casefold(), ())


@views_bp.app_template_global()
def location_url(sehir, country="TR", calendar=False, **options):
    if sehir in DISTRICT_PARENT:
        endpoint = "views.ilce_imsakiye" if calendar else "views.ilce"
        return url_for(endpoint, il=DISTRICT_PARENT[sehir], sehir=sehir, **options)
    endpoint = "views.imsakiye_detay" if calendar else "views.sehir_sayfasi"
    return url_for(endpoint, sehir=sehir, **options)


def city_page_location(sehir, il, region, calendar=False):
    from urllib.parse import urlencode

    city = sehir if sehir in CITY_DISPLAY_NAME_MAPPING else normalize_city_name(sehir)
    legacy_country = request.args.get("country")
    requested = (region or legacy_country or "").upper()
    if requested and get_country_for_city(city) != requested:
        candidates = [key for key in city_namesakes(city) if get_country_for_city(key) == requested]
        if len(candidates) == 1:
            city = candidates[0]
        elif region:
            abort(404)
    if il is not None and (il != DISTRICT_PARENT.get(city) or sehir != city):
        abort(404)
    country = get_country_for_city(city)
    path = location_url(city, country, calendar=calendar)
    if request.path != path or legacy_country is not None:
        query = urlencode([(k, v) for k, v in request.args.items(multi=True) if k != "country"])
        return city, country, redirect(path + ("?" + query if query else ""), 301)
    return city, country, None


@views_bp.route('/ilce/<il>/<sehir>', endpoint='ilce')
@views_bp.route('/sehir/<region>/<sehir>', endpoint='qualified_city')
@views_bp.route('/sehir/<sehir>')
def sehir_sayfasi(sehir, il=None, region=None):
    canonical_sehir, country_code, target = city_page_location(sehir, il, region)
    if target:
        return target

    UserService.save_user_preferences(canonical_sehir, country_code)
    vakitler = PrayerService.get_vakitler(canonical_sehir, country_code)

    # Gösterim adı (örn. "istanbul" → "İstanbul")
    sehir_adi = CITY_DISPLAY_NAME_MAPPING.get(canonical_sehir, canonical_sehir.replace('-', ' ').title())
    # Subtitle: ilk satır İmsak·Güneş·Öğle, ikinci satır İkindi·Akşam·Yatsı
    og_subtitle  = (
        f"İmsak {vakitler['imsak']} · Güneş {vakitler['gunes']} · Öğle {vakitler['ogle']}|"
        f"İkindi {vakitler['ikindi']} · Akşam {vakitler['aksam']} · Yatsı {vakitler['yatsi']}"
    )
    og_image_url = url_for(
        'og.og_image',
        title     = f"{sehir_adi} {current_year()} Namaz Vakitleri",
        subtitle  = og_subtitle,
        theme     = 'city-page',
        icon      = r"\udb80\udd46",
        prompt    = f"{sehir_adi}",
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    province = DISTRICT_PARENT.get(canonical_sehir)
    region_name = CITY_DISPLAY_NAME_MAPPING.get(province, province) if province else None
    if not region_name and country_code != "TR":
        region_name = COUNTRY_NAME_MAPPING.get(country_code)
    seo_place = f"{sehir_adi} ({region_name})" if region_name else sehir_adi
    title       = f"{seo_place} Namaz Vakitleri ve Ezan Saatleri | Çağrı Vakti"
    description = f"{seo_place} için bugün imsak, güneş, öğle, ikindi, akşam ve yatsı saatlerini öğrenin. Sıradaki vakte kalan süreyi ve günlük namaz takvimini görün."

    response = make_response(render_template('city/city_page.html',
                                             favorite_url=location_url(canonical_sehir, country_code),
                           parent=DISTRICT_PARENT.get(canonical_sehir), districts=DISTRICTS, calendar=False,
                                             sehir=canonical_sehir,
                                             country_code=country_code,
                                             vakitler=vakitler,
                                             daily_content=get_daily_content(),
                                             seo_title=title,
                                             seo_description=description,
                                             og_image_url=og_image_url))
    response.set_cookie('user_city', canonical_sehir, max_age=31536000, path='/')
    return response


@views_bp.route('/sehir')
@cache.cached(timeout=60)
def sehir_secimi():
    og_image_url = url_for(
        'og.og_image',
        title     = 'İl ve İlçe Seçimi — Çağrı Vakti',
        subtitle  = 'Hangi şehrin namaz vakitlerini görmek istiyorsunuz?',
        theme     = 'city',
        icon      = r'\udb80\udd46',
        prompt    = 'Şehrini seç',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = "Şehre Göre Namaz Vakitleri | Çağrı Vakti"
    description = "Türkiye’de ve dünyada şehir ya da ilçe arayın. Konumunuzu seçerek günlük namaz saatlerini ve imsakiyeyi görüntüleyin."

    return render_template('city/city_selection.html',
                            times=card_times(), **city_groups(),
                            og_image_url=og_image_url,
                            seo_title=title,
                            seo_description=description)

# ======================================================
# ==== RAMADAN ====
# ======================================================

@views_bp.route('/ramazan')
@cache.cached(timeout=3600)
def ramazan_nedir():
    og_image_url = url_for(
        'og.og_image',
        title     = 'Ramazan Rehberi',
        subtitle  = 'Ramazan ayının önemi, ibadetleri ve fazileti hakkında bilgi edinin.',
        theme     = 'ramadan',
        icon      = r'\udb82\udd79',
        prompt    = 'Ramazan Ayı Mübarek Olsun',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = f"Ramazan Rehberi — Çağrı Vakti"
    description = f"Ramazan ayının önemi, ibadetleri ve fazileti hakkında bilgi edinin."
    return render_template('imsakiye/what_is_ramadan.html', og_image_url=og_image_url, seo_title=title, seo_description=description)


@views_bp.route('/orucu-bozan-durumlar')
@cache.cached(timeout=3600)
def orucu_bozan_durumlar():
    og_image_url = url_for(
        'og.og_image',
        title     = 'Orucu Bozan Durumlar',
        subtitle  = 'Orucu bozan durumlar, kaza, kefaret ve fidye.',
        theme     = 'ramadan-fasting',
        icon      = r'\udb82\udd79',
        prompt    = 'Ramazan Ayı Mübarek Olsun',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = f"Oruç Rehberi | Orucu Bozan Durumlar — Çağrı Vakti"
    description = f"Orucu bozan ve bozmayan durumları örneklerle inceleyin. Kaza, kefaret ve fidye arasındaki farkı öğrenin."
    return render_template('imsakiye/things_that_break_fast.html', og_image_url=og_image_url, seo_title=title, seo_description=description)


@views_bp.route('/imsakiye')
@cache.cached(timeout=3600, key_prefix=lambda: f'imsakiye:{current_year()}')
def imsakiye_secimi():
    og_image_url = url_for(
        'og.og_image',
        title     = f"{current_year()} İmsakiyesi",
        subtitle  = 'Şehrinizi seçin, sahur ve iftar vakitlerini görün.',
        theme     = 'imsakiye',
        icon      = r'\udb82\udd79',
        prompt    = 'İmsakiye',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = f"{current_year()} Ramazan İmsakiyesi — Çağrı Vakti"
    description = f"{current_year()} Ramazan imsakiyesi için şehir veya ilçenizi seçin. Gün gün sahur, imsak ve iftar saatlerini takvim üzerinden görüntüleyin."
    return render_template('imsakiye/imsakiye_selection.html', **city_groups(), og_image_url=og_image_url, seo_title=title, seo_description=description)


def printable_period(city, country):
    zone = ZoneInfo(get_timezone_for_city(city, country) or 'Europe/Istanbul')
    period = download_period(datetime.now(zone).date())
    if not period:
        return None
    rows = PrayerService.get_vakitler_range(city, country, *period)
    if complete_schedule(rows, *period):
        return (*period, rows)


@views_bp.route('/sehir/<sehir>/imsakiye/ramazan.pdf')
@views_bp.route('/ilce/<il>/<sehir>/imsakiye/ramazan.pdf')
def ramadan_pdf(sehir, il=None):
    if sehir not in ALL_CANONICAL_CITIES or DISTRICT_PARENT.get(sehir) != il:
        abort(404)
    country = get_country_for_city(sehir)
    period = printable_period(sehir, country)
    if not period:
        abort(404)
    start, end, rows = period
    place = CITY_DISPLAY_NAME_MAPPING.get(sehir, sehir.replace('-', ' '))
    if il:
        place = CITY_DISPLAY_NAME_MAPPING.get(il, il) + ' / ' + place
    source = ('Diyanet takvimi • Yerel saatler' if country == 'TR'
              else 'AlAdhan • Yöntem 13 • Yerel takvimle farklılık gösterebilir.')
    if sehir in PROVINCE_CALENDAR:
        source += f' • {CITY_DISPLAY_NAME_MAPPING.get(il, il)} merkez vakitleri kullanılmıştır.'
    link = 'https://cagrivakti.com.tr' + location_url(sehir, country, calendar=True)
    from app.services.imsakiye_pdf import make_pdf
    from flask import Response
    pdf = make_pdf(place, start, end, rows, source, link, RamadanService.gregorian_to_hijri(start)[0])
    response = Response(pdf, mimetype='application/pdf')
    response.headers['Content-Disposition'] = f'attachment; filename="{sehir}-Ramazan-{start.year}.pdf"'
    response.headers['Cache-Control'] = 'no-store'
    return response


@views_bp.route('/imsakiye/<sehir>', endpoint='legacy_imsakiye')
@views_bp.route('/sehir/<region>/<sehir>/imsakiye', endpoint='qualified_imsakiye')
@views_bp.route('/sehir/<sehir>/imsakiye')
@views_bp.route('/ilce/<il>/<sehir>/imsakiye', endpoint='ilce_imsakiye')
def imsakiye_detay(sehir, il=None, region=None):
    canonical_sehir, country_code, target = city_page_location(sehir, il, region, calendar=True)
    if target:
        return target

    yil_param = request.args.get('yil', type=int)
    secilen_yil = yil_param if yil_param else current_year()

    arsiv_yillari = list(range(current_year() - 5, current_year() + 2))

    sehir_adi = CITY_DISPLAY_NAME_MAPPING.get(canonical_sehir, canonical_sehir.replace('-', ' ').title())
    sehir_verisi = {
        'timezone': get_timezone_for_city(canonical_sehir, country_code)
    }

    og_image_url = url_for(
        'og.og_image',
        title     =f"{sehir_adi} {secilen_yil} İmsakiyesi",
        subtitle  =f"{secilen_yil} Yılı Sahur ve İftar Vakitleri",
        theme     = 'imsakiye-page',
        icon      = r'\udb82\udd79',
        prompt    =f"{sehir_adi} İmsakiyesi",
        domain    ='cagrivakti.com.tr',
        _external =True,
    )

    province = DISTRICT_PARENT.get(canonical_sehir)
    region_name = CITY_DISPLAY_NAME_MAPPING.get(province, province) if province else None
    if not region_name and country_code != "TR":
        region_name = COUNTRY_NAME_MAPPING.get(country_code)
    seo_place = f"{sehir_adi} ({region_name})" if region_name else sehir_adi
    title       = f"{seo_place} {secilen_yil} İmsakiyesi | Sahur ve İftar Saatleri"
    description = f"{seo_place} için {secilen_yil} Ramazan imsakiyesi, günlük sahur ve iftar saatleri. Namaz vakitlerini haftalık, aylık veya yıllık takvimde inceleyin."
    period = printable_period(canonical_sehir, get_country_for_city(canonical_sehir))
    printable = None
    if period:
        start, end, _ = period
        printable = dict(year=start.year, dates=f'{date_label(start)} – {date_label(end)}',
                         url=url_for('views.ramadan_pdf', il=il, sehir=canonical_sehir))
    local_day = datetime.now(ZoneInfo(sehir_verisi['timezone'] or 'Europe/Istanbul')).date()
    week_size = min(7, 32 - local_day.day) if local_day.year == secilen_yil and local_day.month == 12 else 7
    return render_template('imsakiye/imsakiye_detail.html', printable=printable, week_size=week_size,
                           parent=DISTRICT_PARENT.get(canonical_sehir), districts=DISTRICTS, calendar=True,
                           sehir=canonical_sehir,
                           country_code=country_code,
                           sehir_verisi=sehir_verisi,
                           og_image_url=og_image_url,
                           seo_title=title,
                           seo_description=description,
                           current_year=secilen_yil,
                           arsiv_yillari=arsiv_yillari)


@views_bp.route('/dini-gunler')
def dini_gunler():
    og_image_url = url_for(
        'og.og_image',
        title     = 'Dini Günler ve Kandiller',
        subtitle  = 'Ramazan, bayramlar ve diğer önemli İslami günler hakkında bilgi.',
        theme     = 'religious-days',
        icon      = r'\udb82\udd79',
        prompt    = 'Dini Günler',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = f"Dini Günler ve Kandiller {current_year()} — Çağrı Vakti"
    description = f"Ramazan ayı, bayramlar, kandiller ve diğer önemli İslami günler hakkında güncel bilgiler ve kalan gün hesaplaması."
    return render_template('utils/religious_days.html',
                           dini_gunler=DiniGunlerService.get_dini_gunler(),
                           og_image_url=og_image_url,
                           seo_title=title,
                           seo_description=description)


@views_bp.route('/milli-gunler')
@cache.cached(timeout=3600)
def milli_gunler():
    og_image_url = url_for(
        'og.og_image',
        title     = 'Milli Günler',
        subtitle  = 'Türkiye Cumhuriyeti’nin milli ve özel günleri.',
        theme     = 'national-days',
        icon      = r'\udb80\udd89',
        prompt    = 'Milli Günler',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = f"Milli Günler {current_year()} — Çağrı Vakti"
    description = f"Türkiye Cumhuriyeti’nin milli ve özel günleri hakkında güncel bilgiler ve kalan gün hesaplaması."
    return render_template('utils/national_days.html',
                           milli_gunler=MilliGunlerService.get_milli_gunler(),
                           og_image_url=og_image_url,
                           seo_title=title,
                           seo_description=description)

# ======================================================
# ==== GUIDES ====
# ======================================================

@views_bp.route('/bilgi-kosesi')
@cache.cached(timeout=3600)
def bilgi_kosesi_liste():
    guides      = get_guide_summaries()
    title       = "Bilgi Köşesi — Çağrı Vakti"
    description = "Ezan vakitleri, kıble yönü, namaz bilgileri ve daha fazlası hakkında rehber yazılar."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Bilgi Köşesi',
        subtitle  = 'İslami bilgiler, rehberler ve daha fazlası.',
        theme     = 'knowledge',
        icon      = r'\uede2',
        prompt    = 'Bilgi Köşesi',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )



    return render_template('guide/guide_list.html',
                           guides=guides,
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)


@views_bp.route('/bilgi-kosesi/<slug>')
@cache.cached(timeout=3600)
def bilgi_kosesi_detay(slug):
    if not is_latin_only(slug):
        abort(400, description="Gecersiz karakter iceren slug.")

    guide = get_guide_by_slug(slug)
    if not guide:
        abort(404)

    guides      = get_guide_summaries()
    title       = f"{guide['title']} — Çağrı Vakti"
    description = guide['description']

    og_image_url = url_for(
        'og.og_image',
        title     = f'{guide["title"]}',
        subtitle  = description,
        theme     = 'knowledge-page',
        icon      = r'\uede2',
        prompt    = f'Bilgi Köşesi - {guide["title"]}',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('guide/guide_detail.html',
                           guide=guide,
                           guides=guides,
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)

# ======================================================
# ==== EMBED ====
# ======================================================

@views_bp.route('/sitene-ekle')
@cache.cached(timeout=86400)
def sitene_ekle():
    provinces = sorted(set(UserService.get_sehirler('TR')) - DISTRICT_PARENT.keys())
    title       = "Sitenize Ekleyin — Çağrı Vakti"
    description = "Namaz vakitleri, günün içeriği, dinî ve millî günler ya da kıble kartını seçin. Canlı önizlemeyi inceleyip sitenize ekleyin."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Sitenize Ekleyin',
        subtitle  = description,
        theme     = 'add-widget',
        icon      = r'\udb82\udd79',
        prompt    = 'Sitenize Ekleyin',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('embed/builder.html',
                           shared_calendars=sorted(PROVINCE_CALENDAR),
                           city_groups=[('Türkiye', provinces), *((COUNTRY_NAME_MAPPING[code], cities) for code, cities in COUNTRY_GROUPS.items())],
                           districts=DISTRICTS,
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)


@views_bp.route('/embed/sehir/<sehir>')
@views_bp.route('/embed/ilce/<il>/<sehir>')
@views_bp.route('/embed/sehir/<sehir>/vakitler', defaults={'countdown': True})
@views_bp.route('/embed/ilce/<il>/<sehir>/vakitler', defaults={'countdown': True})
def location_widget(sehir, il=None, countdown=False):
    if sehir not in ALL_CANONICAL_CITIES or DISTRICT_PARENT.get(sehir) != il:
        abort(404)
    if countdown:
        return desktop_card('vakitler', embedded=True, location=sehir)
    return embed_widget(sehir)


@views_bp.route('/embed/<sehir>')
def embed_widget(sehir):
    canonical_sehir = normalize_city_name(sehir)
    if canonical_sehir != sehir:
        query_params = request.query_string.decode('utf-8')
        if query_params:
            return redirect(url_for('views.embed_widget', sehir=canonical_sehir) + '?' + query_params, 301)
        else:
            return redirect(url_for('views.embed_widget', sehir=canonical_sehir), 301)

    if not is_latin_only(canonical_sehir):
        abort(400)

    country_code = request.args.get('country') or get_country_for_city(canonical_sehir) or 'TR'

    try:
        local_now = datetime.now(ZoneInfo(get_timezone_for_city(canonical_sehir, country_code)))
        vakitler = dict(PrayerService.get_vakitler(canonical_sehir, country_code, local_now))
        try:
            yarin = (local_now.date() + timedelta(days=1)).isoformat()
            yarin_vakitler = PrayerService.get_vakitler(canonical_sehir, country_code, yarin)
            if yarin_vakitler:
                vakitler['yarin'] = {'imsak': yarin_vakitler.get('imsak')}
        except Exception:
            pass
    except Exception:
        return "Şehir bulunamadı", 404

    theme      = request.args.get('theme', 'dark')
    bg_color   = request.args.get('bg', '')
    text_color = request.args.get('text', '')

    display_name    = CITY_DISPLAY_NAME_MAPPING.get(canonical_sehir, canonical_sehir.replace('-', ' ').title())
    widget_version  = current_app.config.get('APP_VERSION', '1.0')
    current_date    = local_now.date().isoformat()
    version_string  = f"{widget_version}-{canonical_sehir}-{current_date}-{theme}-{bg_color}-{text_color}"
    etag            = hashlib.md5(version_string.encode('utf-8')).hexdigest()

    if request.if_none_match and request.if_none_match.contains(etag):
        return "", 304

    response = make_response(render_template('embed/widget.html',
                                             province=DISTRICT_PARENT.get(canonical_sehir, canonical_sehir),
                                             sehir=canonical_sehir,
                                             display_name=display_name,
                                             country_code=country_code,
                                             vakitler=vakitler,
                                             theme=theme,
                                             bg_color=bg_color,
                                             text_color=text_color))
    response.headers['Cache-Control'] = 'public, no-cache'
    response.set_etag(etag)
    return response

@views_bp.after_request
def exclude_utility_urls_from_index(response):
    if request.endpoint in {'views.embed_widget', 'views.serve_sw'}:
        response.headers['X-Robots-Tag'] = 'noindex'
    return response


# ======================================================
# ==== STATIC ====
# ======================================================

@views_bp.route('/kible-pusulasi')
@cache.cached(timeout=86400)
def kible_pusulasi():
    title       = "Kıble Pusulası — Çağrı Vakti"
    description = "Pusula ve harita yardımıyla online kıble yönünü bulun. Telefonunuzun sensörlerini kullanarak en doğru kıble açısını hesaplayın."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Kıble Pusulası',
        subtitle  = 'Online Kıble yönünü bulun ve hesaplayın.',
        theme     = 'qibla-page',
        icon      = r'\udb82\udd79',
        prompt    = 'Kıble bul',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('utils/qibla_compass.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)


@views_bp.route('/neden-biz')
@cache.cached(timeout=86400, key_prefix='neden-biz-v3')
def neden_biz():

    title       = "Neden Çağrı Vakti? — Çağrı Vakti"
    description = "Doğruluk, hız ve gizlilik odaklı namaz vakitleri platformu."
    
    og_image_url = url_for(
        'og.og_image',
        title     = 'Neden Çağrı Vakti?',
        subtitle  = 'Hız, doğruluk ve gizlilik odaklı namaz vakitleri.',
        theme     = 'why-us-page',
        icon      = r'\udb82\udd79',
        prompt    = 'Neden?',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )
    
    return render_template('info/why_us.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)


@views_bp.route('/ilkelerimiz')
@cache.cached(timeout=86400,key_prefix='ilkeler-trafik-v1')
def ilkelerimiz():

    title       = "İlkelerimiz — Çağrı Vakti"
    description = "Çağrı Vakti\'nin temel değerleri ve kullanım ilkeleri."

    og_image_url = url_for(
        'og.og_image',
        title     = 'İlkelerimiz',
        subtitle  = 'Çağrı Vakti temel değerleri ve kullanım ilkeleri.',
        theme     = 'policies-page',
        icon      = r'\uf0c0',
        prompt    = 'İlkelerimiz',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )
    
    return render_template('info/policies.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)


@views_bp.route('/indir/android-apk')
def android_apk():
    version = current_app.config['ANDROID_RELEASE']['version']
    response = send_from_directory(
        current_app.static_folder, f'data/CagriVakti-{version}.apk',
        as_attachment=True, mimetype='application/vnd.android.package-archive',
    )
    response.headers['Cache-Control'] = 'no-store'
    return response


@views_bp.route('/ayca')
def ayca():
    return render_template('tools/ayca.html', title='Ayça 2.0 Yazı Ailesi',
                           seo_description='Ayça 2.0 ailesindeki 13 yazı tipini dene. Tamga Pro, Hat, Serif ve değişken kalınlık seçeneklerini keşfet. Türkçe karakter destekli TTF ve WOFF2 fontlarını indir.')


@views_bp.route('/indir')
@cache.cached(timeout=86400, key_prefix='download-qr-v1')
def indir():
    og_image_url = url_for(
        'og.og_image',
        title     = 'Çağrı Vakti\'ni İndirin',
        subtitle  = 'Rainmeter widget, Discord botu ve mobil uygulama seçenekleri.',
        theme     = 'download-page',
        icon      = r'\udb80\uddda',
        prompt    = 'İndir',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    title       = "Uygulamayı İndir — Çağrı Vakti"
    description = "Çağrı Vakti Rainmeter widget, Discord botu ve mobil uygulamamızı ücretsiz olarak indirin."



    return render_template('utils/download.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)




@views_bp.route('/Mustafa-Kemal-Ataturk')
@cache.cached(timeout=86400)
def ataturk():
    title       = "Mustafa Kemal Atatürk — Çağrı Vakti"
    description = "Mustafa Kemal Atatürk’ün hayatı, Millî Mücadele, Cumhuriyet’in ilk yıllarında eğitim ve din hizmetleri ile Gençliğe Hitabe."
    
    og_image_url = url_for(
        'og.og_image',
        title     = 'Mustafa Kemal Atatürk',
        subtitle  = description,
        theme     = 'ataturk-page',
        icon      = r'\udb82\udd79',
        prompt    = 'Mustafa Kemal Atatürk',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('main/ataturk.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)

# ======================================================
# ==== ADMIN ====
# ======================================================

ADMIN_COOKIE = '__Secure-cv_admin'
ADMIN_TTL = 8 * 3600


def _admin_signer():
    # A password change also invalidates previously issued sessions.
    return URLSafeTimedSerializer(current_app.secret_key,
                                  salt='admin-v1:' + current_app.config['ADMIN_PASS'])


def _admin_authenticated():
    user = current_app.config.get('ADMIN_USER')
    token = request.cookies.get(ADMIN_COOKIE)
    if not (user and current_app.config.get('ADMIN_PASS') and token):
        return False
    try:
        return _admin_signer().loads(token, max_age=ADMIN_TTL) == user
    except BadData:
        return False


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if _admin_authenticated():
            return f(*args, **kwargs)
        if request.method != 'GET' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(error='Oturum sona erdi.'), 401
        return redirect(url_for('views.admin_login'))
    return decorated_function


@views_bp.route('/admin/giris', methods=['GET', 'POST'])
@limiter.limit("10 per minute", methods=['POST'])
def admin_login():
    if _admin_authenticated():
        return redirect(url_for('views.admin_dashboard'))
    if request.method == 'GET':
        return render_template('admin/login.html')
    user = current_app.config.get('ADMIN_USER')
    password = current_app.config.get('ADMIN_PASS')
    if not user or not password:
        return render_template('admin/login.html', error='Yönetici girişi yapılandırılmamış.'), 503
    valid_user = hmac.compare_digest(request.form.get('username', '').strip().encode(), user.encode())
    valid_password = hmac.compare_digest(request.form.get('password', '').encode(), password.encode())
    if not (valid_user and valid_password):
        return render_template('admin/login.html', error='Kullanıcı adı veya parola hatalı.'), 401
    response = redirect(url_for('views.admin_dashboard'), code=303)
    response.set_cookie(ADMIN_COOKIE, _admin_signer().dumps(user), secure=True,
                        httponly=True, samesite='Strict', path='/admin', max_age=ADMIN_TTL)
    return response


@views_bp.route('/admin/cikis', methods=['POST'])
def admin_logout():
    response = redirect(url_for('views.admin_login'), code=303)
    response.delete_cookie(ADMIN_COOKIE, path='/admin', secure=True, httponly=True, samesite='Strict')
    return response


@views_bp.route('/admin', strict_slashes=False)
@admin_required
def admin_dashboard():
    stats = {
        'guides_count':       Guide.query.count(),
        'messages_count':     ContactMessage.query.filter_by(is_read=False).count(),
        'daily_content_count': DailyContent.query.count(),
    }
    from app.services.traffic import report
    days = request.args.get('days', default=1, type=int)
    if days not in (1, 7, 30):
        abort(400)
    traffic = report(current_app.extensions['traffic_path'], days)
    return render_template('admin/dashboard.html', stats=stats, t=traffic)


@views_bp.route('/admin/rehberler')
@admin_required
def admin_guides():
    guides = Guide.query.order_by(Guide.updated_at.desc()).all()
    return render_template('admin/guides.html', guides=guides)


@views_bp.route('/admin/rehber/ekle', methods=['GET', 'POST'])
@views_bp.route('/admin/rehber/duzenle/<int:guide_id>', methods=['GET', 'POST'])
@admin_required
def admin_guide_edit(guide_id=None):
    guide = Guide.query.get_or_404(guide_id) if guide_id else None

    if request.method == 'POST':
        title       = request.form.get('title')
        slug        = request.form.get('slug')
        category    = request.form.get('category')
        description = request.form.get('description')
        content     = request.form.get('content')
        image_url   = request.form.get('image_url')
        is_active   = 'is_active' in request.form

        if not is_latin_only(slug):
            flash('Slug yalnızca Latin karakterler içerebilir (URL uyumu için).', 'danger')
            return render_template('admin/guide_form.html', guide=guide)

        if not guide:
            guide = Guide(slug=slug)
            db.session.add(guide)

        guide.title       = title
        guide.slug        = slug
        guide.category    = category
        guide.description = description
        guide.content     = content
        guide.image_url   = image_url
        guide.is_active   = is_active

        try:
            db.session.commit()
            flash('Rehber başarıyla kaydedildi.', 'success')
            return redirect(url_for('views.admin_guides'))
        except Exception as e:
            db.session.rollback()
            flash(f'Hata oluştu: {str(e)}', 'danger')

    return render_template('admin/guide_form.html', guide=guide)


@views_bp.route('/admin/icerikler')
@admin_required
def admin_contents():
    contents = DailyContent.query.order_by(DailyContent.id.desc()).all()
    return render_template('admin/contents.html', contents=contents)


@views_bp.route('/admin/icerik/ekle', methods=['GET', 'POST'])
@views_bp.route('/admin/icerik/duzenle/<int:content_id>', methods=['GET', 'POST'])
@admin_required
def admin_content_edit(content_id=None):
    content = DailyContent.query.get_or_404(content_id) if content_id else None

    if request.method == 'POST':
        content_type = request.form.get('content_type')
        category     = request.form.get('category')
        text         = request.form.get('text')
        source       = request.form.get('source')
        day_index    = request.form.get('day_index')
        is_active    = 'is_active' in request.form

        if not content:
            content = DailyContent()
            db.session.add(content)

        content.content_type = content_type
        content.category     = category
        content.text         = text
        content.source       = source
        content.day_index    = int(day_index) if day_index else None
        content.is_active    = is_active

        try:
            db.session.commit()
            flash('İçerik başarıyla kaydedildi.', 'success')
            return redirect(url_for('views.admin_contents'))
        except Exception as e:
            db.session.rollback()
            flash(f'Hata oluştu: {str(e)}', 'danger')

    return render_template('admin/content_form.html', content=content)


@views_bp.route('/admin/mesajlar')
@admin_required
def admin_messages():
    messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).all()
    return render_template('admin/messages.html', messages=messages)


@views_bp.route('/admin/mesaj/oku/<int:message_id>')
@admin_required
def admin_message_read(message_id):
    message          = ContactMessage.query.get_or_404(message_id)
    message.is_read  = True
    db.session.commit()
    return render_template('admin/message_detail.html', message=message)


@views_bp.route('/admin/rehber/sil/<int:guide_id>', methods=['POST'])
@admin_required
def admin_guide_delete(guide_id):
    guide = Guide.query.get_or_404(guide_id)
    try:
        db.session.delete(guide)
        db.session.commit()
        flash('Rehber başarıyla silindi.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('views.admin_guides'))


@views_bp.route('/admin/icerik/sil/<int:content_id>', methods=['POST'])
@admin_required
def admin_content_delete(content_id):
    content = DailyContent.query.get_or_404(content_id)
    try:
        db.session.delete(content)
        db.session.commit()
        flash('İçerik başarıyla silindi.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('views.admin_contents'))


@views_bp.route('/admin/mesaj/sil/<int:message_id>', methods=['POST'])
@admin_required
def admin_message_delete(message_id):
    message = ContactMessage.query.get_or_404(message_id)
    try:
        db.session.delete(message)
        db.session.commit()
        flash('Mesaj başarıyla silindi.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Hata: {str(e)}', 'danger')
    return redirect(url_for('views.admin_messages'))


@views_bp.route('/admin/logs')
@admin_required
def admin_logs():
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from app.services.log_viewer import snapshot
        return jsonify(snapshot(current_app.config))
    return render_template('admin/logs.html')


@views_bp.route('/admin/botlar')
@admin_required
def admin_bots():
    bot_status = get_systemd_service_status('cagrivakti-bot.service')
    return render_template('admin/bots.html', bot_status=bot_status)


@views_bp.route('/admin/bot/<bot_name>/baslat')
@admin_required
def admin_start_bot(bot_name):
    if bot_name != 'telegram':
        flash('Geçersiz bot adı.', 'danger')
        return redirect(url_for('views.admin_bots'))
    
    success, message = run_systemctl_command(['start', 'cagrivakti-bot.service'])
    if success:
        flash('Telegram botu başarıyla başlatıldı.', 'success')
    else:
        flash(message, 'danger')
    return redirect(url_for('views.admin_bots'))


@views_bp.route('/admin/bot/<bot_name>/durdur')
@admin_required
def admin_stop_bot(bot_name):
    if bot_name != 'telegram':
        flash('Geçersiz bot adı.', 'danger')
        return redirect(url_for('views.admin_bots'))
    
    success, message = run_systemctl_command(['stop', 'cagrivakti-bot.service'])
    if success:
        flash('Telegram botu başarıyla durduruldu.', 'success')
    else:
        flash(message, 'danger')
    return redirect(url_for('views.admin_bots'))


@views_bp.route('/admin/bot/<bot_name>/yeniden-baslat')
@admin_required
def admin_restart_bot(bot_name):
    if bot_name != 'telegram':
        flash('Geçersiz bot adı.', 'danger')
        return redirect(url_for('views.admin_bots'))
    
    success, message = run_systemctl_command(['restart', 'cagrivakti-bot.service'])
    if success:
        flash('Telegram botu başarıyla yeniden başlatıldı.', 'success')
    else:
        flash(message, 'danger')
    return redirect(url_for('views.admin_bots'))


# ======================================================
# ==== EXTRA ====
# ======================================================

@views_bp.route('/asal-sayi')
@cache.cached(timeout=86400)
def prime_number():
    title       = "20000 Basamaklı Asal Sayı — Çağrı Vakti"
    description = "Asal sayı, 1 ve kendi kendisiyle sadece 2 tane bölen sayıdır."

    og_image_url = url_for(
        'og.og_image',
        title     = '20000 Basamaklı Asal Sayı',
        subtitle  = '1 ve kendisinden başka böleni olmayan sayılar.',
        theme     = 'prime-number',
        icon      = r'\uf4f7',
        prompt    = 'Asal sayı',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('extra/prime-number/prime-number.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url
                           )


@views_bp.route('/embed/kart/<kind>', defaults={'embedded': True})
@views_bp.route('/masaustu/<kind>')
def desktop_card(kind, embedded=False, location=None):
    if kind not in ('vakitler', 'icerik', 'dini', 'milli', 'kible'):
        abort(404)
    zone = ZoneInfo('Europe/Istanbul')
    context = dict(embedded=embedded, light=embedded and request.args.get('theme') == 'light')
    if kind == 'vakitler':
        # Bazı eski iframe adresleri HTML kaçışıyla doğrudan paylaşılmış.
        legacy_city = request.args.get('sehir') or (request.args.get('amp;sehir') if embedded else None)
        city = location or normalize_city_name((legacy_city or 'Ankara')[:80])
        country = (request.args.get('ulke') or get_country_for_city(city) or 'TR').upper()
        if not city or not is_latin_only(city) or not re.fullmatch('[A-Z]{2}', country):
            abort(400)
        zone = ZoneInfo(get_timezone_for_city(city, country) or 'Europe/Istanbul')
        context['city'] = CITY_DISPLAY_NAME_MAPPING.get(city, city)
        context.update(province=DISTRICT_PARENT.get(city, city), country_code=country)
    today = datetime.now(zone).date()
    if embedded and kind == 'vakitler' and city == 'Ankara' and country == 'TR' and 'demo' in request.args:
        demo = preview_time(request.args['demo'])
        context['preview_epoch'] = int(demo.timestamp())
        today = demo.date()
    tomorrow = today + timedelta(days=1)
    midnight = datetime.combine(tomorrow, datetime.min.time(), zone)
    if kind == 'vakitler':
        rows = []
        for day, names in [(today, ('imsak', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi')),
                           (tomorrow, ('imsak',))]:
            times = PrayerService.get_vakitler(city, country, day.isoformat()) or {}
            if day == tomorrow and len(rows) != 6:
                break
            for key in names:
                try:
                    clock = datetime.strptime(times.get(key) or '', '%H:%M').time()
                except ValueError:
                    break
                rows.append([times[key], int(datetime.combine(day, clock, zone).timestamp())])
        context['fasting'] = RamadanService.fasting_window(today)
        context['times'] = rows if len(rows) >= 6 else []
    elif kind == 'icerik':
        context['daily'] = get_daily_content()
    elif kind in ('dini', 'milli'):
        events = (DiniGunlerService.get_dini_gunler(today) if kind == 'dini'
                  else MilliGunlerService.get_milli_gunler(today))
        context['events'] = [event for event in events if event['kalan_gun'] >= 0][:2]
    response = make_response(render_template('embed/desktop.html', kind=kind, today=today,
                                            rollover=int(midnight.timestamp()), **context))
    response.cache_control.no_store = True
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


@views_bp.route('/rainmeter-rehber')
def rainmeter_guide():
    return redirect(url_for('views.indir', _anchor='rainmeter'), code=301)


@views_bp.route('/download-widget')
@views_bp.route('/download-widget/<filename>')
def download_widget(filename=None):
    if filename is None:
        filename = current_app.config['RAINMETER_RELEASE']['filename']
    elif not re.fullmatch(r'CagriVakti-Rainmeter-[0-9]+\.[0-9]+\.rmskin', filename):
        abort(404)
    directory = os.path.join(current_app.root_path, 'static', 'data')
    return send_from_directory(directory, filename, as_attachment=True)


# @views_bp.route('/qr-okuyucu')
# @cache.cached(timeout=86400)
# def qr_okuyucu():
#     title       = "Qr Okuyucu — Çağrı Vakti"
#     description = "Qr Okuyucu, kullanıcıların girdiği qr kodun okunmasını sağlar."

#     og_image_url = url_for(
#         'og.og_image',
#         title     = 'Qr Okuyucu',
#         subtitle  = 'Girdiğiniz QR kodların okunmasını sağlar.',
#         theme     = 'project',
#         icon      = r'\udb81\udc33',
#         prompt    = 'Qr Okuyucu',
#         domain    = 'cagrivakti.com.tr',
#         _external = True,
#     )
#     return render_template('extra/qr-reader/qr-reader.html',
#                            seo_title=title,
#                            seo_description=description,
#                            og_image_url=og_image_url
#                            )


# @views_bp.route('/r/<short_id>')
# @csrf.exempt
# def redirect_url(short_id):
#     obj           = QrRedirect.query.get_or_404(short_id)
#     obj.hit_count += 1
#     db.session.commit()
#     return redirect(obj.url)


@views_bp.route('/offline')
@cache.cached(timeout=86400)
def offline():
    return render_template('utils/offline.html')

# ======================================================
# ==== UTILS (sitemap, robots, favicon, sw, manifest) ====
# ======================================================

@views_bp.route('/sitemap.xml')
@cache.cached(timeout=86400, key_prefix='sitemap-search-metadata')
def serve_sitemap():
    pages = []

    origin = 'https://cagrivakti.com.tr'
    static_urls = [
        'views.index', 'views.sehir_secimi', 'views.imsakiye_secimi',
        'views.ramazan_nedir', 'views.orucu_bozan_durumlar',
        'views.neden_biz', 'views.indir', 'views.kible_pusulasi',
        'views.iletisim', 'views.ilkelerimiz', 'views.lisans',
        'views.bilgi_kosesi_liste', 'views.prime_number',
        'views.dini_gunler', 'views.milli_gunler', 'views.ataturk',
        'views.iftar_haritasi', 'views.camiler', 'views.zikirmatik',
        'views.ekran_koruyucu', 'views.ayca', 'views.ezan_atlasi',
        'views.tesbihat', 'views.zekat', 'views.esma',
        'views.osmanli_saati',
    ]
    paths = [url_for(endpoint) for endpoint in static_urls]

    for city in UserService.get_sehirler('ALL'):
        country = get_country_for_city(city)
        paths.append(location_url(city, country))
        if country == 'TR':
            paths.append(location_url(city, country, calendar=True))

    for guide in get_guide_summaries():
        paths.append(url_for('views.bilgi_kosesi_detay', slug=guide['slug']))

    pages = [origin + path for path in dict.fromkeys(paths)]
    sitemap_xml = render_template('utils/sitemap_template.xml', pages=pages)
    response    = make_response(sitemap_xml)
    response.headers['Content-Type'] = 'application/xml'
    return response


@views_bp.route('/robots.txt')
@cache.cached(timeout=86400)
def serve_robots():
    content  = "User-agent: *\n"
    content += "Allow: /\n"
    content += "Disallow: /admin/\n"
    content += "Disallow: /offline\n"
    content += "Disallow: /static/data/\n"
    content += "Sitemap: https://cagrivakti.com.tr/sitemap.xml\n"
    response = make_response(content)
    response.headers['Content-Type'] = 'text/plain'
    return response


@views_bp.route('/favicon.ico')
def favicon():
    return send_from_directory(current_app.static_folder, 'icons/ios/32.png', max_age=86400)


@views_bp.route('/sw.js')
def serve_sw():
    version = current_app.config.get('APP_VERSION', '1.0')
    sw_path = os.path.join(current_app.root_path, '..', 'sw.js')
    try:
        with open(sw_path, 'r', encoding='utf-8') as f:
            content = f.read()
        content = content.replace('${VERSION}', version)
        resp    = make_response(content)
        resp.headers['Content-Type']  = 'application/javascript; charset=utf-8'
        resp.headers['Cache-Control'] = 'no-cache'
        return resp
    except Exception:
        response = make_response(send_from_directory(
            os.path.join(current_app.root_path, 'static', 'js'), 'sw.js'))
        response.headers['Cache-Control'] = 'no-cache'
        return response


@views_bp.route('/manifest.json')
def serve_manifest():
    manifest_path = os.path.join(current_app.root_path, 'static', 'manifest_base.json')
    try:
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest_data = json.load(f)

        explicit_city = 'city' in request.args
        user_city = request.args.get('city') if explicit_city else request.cookies.get('user_city')
        if user_city and not is_latin_only(user_city):
            user_city = None

        if 'shortcuts' in manifest_data:
            found = False
            for shortcut in manifest_data['shortcuts']:
                if shortcut.get('url') == '/konum-bul':
                    found = True
                    if user_city:
                        display_name          = CITY_DISPLAY_NAME_MAPPING.get(user_city, user_city)
                        shortcut['name']      = f"{display_name} Vakitleri"
                        shortcut['short_name'] = display_name
                        shortcut['url']       = f"/sehir/{user_city}"
                        shortcut['icons']     = [{'src': '/static/icons/android/android-launchericon-96-96.png?v=2',
                                                   'sizes': '96x96', 'type': 'image/png'}]
                    break

            if not found and user_city:
                display_name   = CITY_DISPLAY_NAME_MAPPING.get(user_city, user_city)
                new_shortcut   = {
                    'name':       f"{display_name} Vakitleri",
                    'short_name': display_name,
                    'url':        f"/sehir/{user_city}",
                    'icons':      [{'src': '/static/icons/android/android-launchericon-96-96.png?v=2',
                                    'sizes': '96x96', 'type': 'image/png'}],
                }
                manifest_data['shortcuts'].insert(0, new_shortcut)

        response = jsonify(manifest_data)
        response.mimetype = "application/manifest+json"
        response.headers["Cache-Control"] = "private, no-cache"
        if not explicit_city:
            response.vary.add("Cookie")
        response.add_etag()
        return response.make_conditional(request)
    except Exception as e:
        current_app.logger.error(f"Manifest generation error: {e}")
        return send_from_directory(os.path.join(current_app.root_path, 'static'), 'manifest_base.json')


@views_bp.route('/konum-bul')
def konum_bul():
    title       = "Konum Bul — Çağrı Vakti"
    description = "Cihazınızın konumunu kullanarak size en yakın il\'in namaz vakitlerini anında bulun."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Konum Bul',
        subtitle  = description,
        theme     = 'location-page',
        icon      = r'\udb81\udcc0',
        prompt    = 'Konum algılanıyor',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    return render_template('city/detect_location.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)

# ======================================================
# ==== CONTACT ====
# ======================================================

@views_bp.route('/lisans')
@cache.cached(timeout=86400)
def lisans():
    title       = "Lisans — Çağrı Vakti"
    description = "Çağrı Vakti yazılımının lisans bilgileri."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Lisans',
        subtitle  = description,
        theme     = 'license-page',
        icon      = r'\uf0c0',
        prompt    = 'Lisans',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    license_path = os.path.join(os.path.dirname(current_app.root_path), 'LICENSE')
    try:
        with open(license_path, 'r', encoding='utf-8') as f:
            license_content = f.read()
    except Exception as e:
        current_app.logger.error(f"Lisans dosyası okunamadı: {e}")
        license_content = "Lisans dosyası bulunamadı."

    return render_template('info/license.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url,
                           license_content=license_content)

@views_bp.route('/iletisim', methods=['GET', 'POST'])
@limiter.limit("5 per hour", methods=['POST'])
def iletisim():
    title       = "Bizimle İletişime Geçin — Çağrı Vakti"
    description = "Soru, öneri ve geri bildirimleriniz için bizimle iletişime geçin. Görüşleriniz bizim için değerlidir."

    og_image_url = url_for(
        'og.og_image',
        title     = 'Bizimle İletişime Geçin',
        subtitle  = description,
        theme     = 'contact-page',
        icon      = r'\uf0e0',
        prompt    = 'Bize ulaşın',
        domain    = 'cagrivakti.com.tr',
        _external = True,
    )

    if request.method == 'POST':
        if request.form.get('website'):
            return redirect(url_for('views.index'))

        name    = bleach.clean(request.form.get('name', ''))
        email   = bleach.clean(request.form.get('email', ''))
        subject = bleach.clean(request.form.get('subject', ''))
        message = bleach.clean(request.form.get('message', ''))

        if not all([name, email, subject, message]):
            flash('Lütfen tüm alanları doldurun.', 'error')
            return redirect(url_for('views.iletisim'))

        if len(message) < 10:
            flash('Mesajınız çok kısa, lütfen biraz daha detay verin.', 'error')
            return redirect(url_for('views.iletisim'))

        if len(message) > 3000:
            flash('Mesajınız çok uzun, lütfen daha kısa bir mesaj gönderin.', 'error')
            return redirect(url_for('views.iletisim'))

        try:
            new_message = ContactMessage(name=name, email=email, subject=subject, message=message)
            db.session.add(new_message)
            db.session.commit()
            app = current_app._get_current_object()
            Thread(target=send_async_notification, args=(app, name, email, subject, message)).start()
            flash('Mesajınız başarıyla iletildi. Teşekkür ederiz!', 'success')
            return redirect(url_for('views.iletisim'))
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"İletişim formu hatası: {str(e)}")
            flash('Bir hata oluştu, lütfen daha sonra tekrar deneyin.', 'error')
            return redirect(url_for('views.iletisim'))

    return render_template('main/contact.html',
                           seo_title=title,
                           seo_description=description,
                           og_image_url=og_image_url)

@views_bp.route('/status')
def status():
    return redirect('https://status.cagrivakti.com.tr', code=301)

@views_bp.route('/durum')
def durum():
    return redirect('https://durum.cagrivakti.com.tr', code=301)

# ======================================================
# ==== ROOT CITY ROUTE (son olmalı!) ====
# ======================================================

@views_bp.route('/<sehir>')
def root_sehir_redirect(sehir):
    """Kök dizinden şehir adına yönlendirme (örn: /ankara → /sehir/ankara)"""
    if sehir.casefold() in {"oyun", "oyunlar"}:
        abort(404)
    query_params = {k: v for k, v in request.args.items() if k != 'sehir'}
    return redirect(url_for('views.sehir_sayfasi', sehir=sehir, **query_params), code=301)

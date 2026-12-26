import os
import json
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import pytz

# Varsayılan değerler
DEFAULT_COUNTRY = 'TR'
DEFAULT_CITY = 'Istanbul'
DEFAULT_TZ = 'Europe/Istanbul'

# Ülke kodları ve Türkçe adları eşlemesi
COUNTRY_NAME_MAPPING = {
    # Türkiye
    'TR': 'Türkiye',
    # Kuzey Amerika
    'US': 'Amerika Birleşik Devletleri',
    'CA': 'Kanada',
    'MX': 'Meksika',
    # Orta Amerika
    'CU': 'Küba',
    'GT': 'Guatemala',
    'SV': 'El Salvador',
    'HN': 'Honduras',
    'NI': 'Nikaragua',
    'CR': 'Kosta Rika',
    'PA': 'Panama',
    # Karayipler
    'JM': 'Jamaika',
    'DO': 'Dominik Cumhuriyeti',
    'HT': 'Haiti',
    'BS': 'Bahamalar',
    'BZ': 'Belize',
    'AG': 'Antigua ve Barbuda',
    'BB': 'Barbados',
    'DM': 'Dominika',
    'GD': 'Grenada',
    'KN': 'Saint Kitts ve Nevis',
    'LC': 'Saint Lucia',
    'VC': 'Saint Vincent ve Grenadinler',
    'TT': 'Trinidad ve Tobago',
    'AW': 'Aruba',
    'CW': 'Curaçao',
    # Güney Amerika
    'BR': 'Brezilya',
    'AR': 'Arjantin',
    'CL': 'Şili',
    'CO': 'Kolombiya',
    'PE': 'Peru',
    'VE': 'Venezuela',
    'EC': 'Ekvador',
    'PY': 'Paraguay',
    'UY': 'Uruguay',
    'BO': 'Bolivya',
    'GY': 'Guyana',
    'SR': 'Surinam',
    'GF': 'Fransız Guyanası',
    # Batı Avrupa
    'GB': 'Birleşik Krallık',
    'FR': 'Fransa',
    'DE': 'Almanya',
    'IT': 'İtalya',
    'ES': 'İspanya',
    'NL': 'Hollanda',
    'BE': 'Belçika',
    'AT': 'Avusturya',
    'CH': 'İsviçre',
    'PT': 'Portekiz',
    'GR': 'Yunanistan',
    'IE': 'İrlanda',
    'LU': 'Lüksemburg',
    'MC': 'Monako',
    'AD': 'Andorra',
    'MT': 'Malta',
    'SM': 'San Marino',
    'LI': 'Lihtenştayn',
    'VA': 'Vatikan',
    # Kuzey Avrupa
    'SE': 'İsveç',
    'NO': 'Norveç',
    'DK': 'Danimarka',
    'FI': 'Finlandiya',
    'IS': 'İzlanda',
    # Doğu Avrupa
    'RU': 'Rusya',
    'UA': 'Ukrayna',
    'PL': 'Polonya',
    'CZ': 'Çek Cumhuriyeti',
    'HU': 'Macaristan',
    'RO': 'Romanya',
    'BG': 'Bulgaristan',
    'RS': 'Sırbistan',
    'BA': 'Bosna Hersek',
    'MK': 'Kuzey Makedonya',
    'AL': 'Arnavutluk',
    'XK': 'Kosova',
    'HR': 'Hırvatistan',
    'SI': 'Slovenya',
    'SK': 'Slovakya',
    'MD': 'Moldova',
    'BY': 'Belarus',
    'EE': 'Estonya',
    'LV': 'Letonya',
    'LT': 'Litvanya',
    'ME': 'Karadağ',
    # Orta Doğu
    'SA': 'Suudi Arabistan',
    'AZ': 'Azerbaycan',
    'GE': 'Gürcistan',
    'AM': 'Ermenistan',
    'IQ': 'Irak',
    'IR': 'İran',
    'SY': 'Suriye',
    'LB': 'Lübnan',
    'JO': 'Ürdün',
    'IL': 'İsrail',
    'PS': 'Filistin',
    'AE': 'Birleşik Arap Emirlikleri',
    'KW': 'Kuveyt',
    'QA': 'Katar',
    'OM': 'Umman',
    'BH': 'Bahreyn',
    'YE': 'Yemen',
    'CY': 'Kıbrıs',
    # Asya
    'KZ': 'Kazakistan',
    'UZ': 'Özbekistan',
    'TM': 'Türkmenistan',
    'KG': 'Kırgızistan',
    'TJ': 'Tacikistan',
    'AF': 'Afganistan',
    'PK': 'Pakistan',
    'IN': 'Hindistan',
    'BD': 'Bangladeş',
    'LK': 'Sri Lanka',
    'NP': 'Nepal',
    'BT': 'Butan',
    'MV': 'Maldivler',
    'JP': 'Japonya',
    'KR': 'Güney Kore',
    'CN': 'Çin',
    'HK': 'Hong Kong',
    'MO': 'Makao',
    'MN': 'Moğolistan',
    'TW': 'Tayvan',
    'KP': 'Kuzey Kore',
    'ID': 'Endonezya',
    'SG': 'Singapur',
    'MY': 'Malezya',
    'TH': 'Tayland',
    'PH': 'Filipinler',
    'VN': 'Vietnam',
    'KH': 'Kamboçya',
    'LA': 'Lao',
    'MM': 'Myanmar',
    'BN': 'Brunei',
    'TL': 'Doğu Timor',
    # Okyanusya
    'AU': 'Avustralya',
    'NZ': 'Yeni Zelanda',
    'PG': 'Papua Yeni Gine',
    'FJ': 'Fiji',
    'SB': 'Solomon Adaları',
    'VU': 'Vanuatu',
    'WS': 'Samoa',
    'TO': 'Tonga',
    'FM': 'Mikronezya',
    'PW': 'Palau',
    # Kuzey Afrika
    'EG': 'Mısır',
    'LY': 'Libya',
    'TN': 'Tunus',
    'DZ': 'Cezayir',
    'MA': 'Fas',
    'SD': 'Sudan',
    # Batı Afrika
    'NG': 'Nijerya',
    'SN': 'Senegal',
    'GH': 'Gana',
    'ML': 'Mali',
    'NE': 'Nijer',
    'BF': 'Burkina Faso',
    'GN': 'Gine',
    'SL': 'Sierra Leone',
    'LR': 'Liberya',
    'CI': 'Fildişi Sahili',
    'TG': 'Togo',
    'BJ': 'Benin',
    'GM': 'Gambiya',
    'GW': 'Gine-Bissau',
    'CV': 'Cape Verde',
    'MR': 'Moritanya',
    # Orta Afrika
    'CD': 'Kongo Demokratik Cumhuriyeti',
    'CG': 'Kongo Cumhuriyeti',
    'GA': 'Gabon',
    'CM': 'Kamerun',
    'TD': 'Çad',
    'CF': 'Orta Afrika Cumhuriyeti',
    'GQ': 'Ekvator Ginesi',
    'ST': 'São Tomé ve Príncipe',
    # Doğu Afrika
    'KE': 'Kenya',
    'ET': 'Etiyopya',
    'SO': 'Somali',
    'DJ': 'Cibuti',
    'ER': 'Eritre',
    'UG': 'Uganda',
    'TZ': 'Tanzanya',
    'RW': 'Ruanda',
    'BI': 'Burundi',
    'SS': 'Güney Sudan',
    # Güney Afrika
    'ZA': 'Güney Afrika',
    'NA': 'Namibya',
    'BW': 'Botswana',
    'ZW': 'Zimbabve',
    'ZM': 'Zambiya',
    'MZ': 'Mozambik',
    'MW': 'Malavi',
    'SZ': 'Esvatini',
    'LS': 'Lesoto',
    'AO': 'Angola',
    'MG': 'Madagaskar',
    'MU': 'Mauritius',
    'SC': 'Seyşeller',
    'KM': 'Komorlar',
    'RE': 'Reunion',
    'AI': 'Anguilla',
    'AS': 'Amerikan Samoası',
    'AX': 'Åland Adaları',
    'BL': 'Saint Barthelemy',
    'BM': 'Bermuda',
    'BQ': 'Karayip Hollandası',
    'CC': 'Cocos (Keeling) Adaları',
    'CK': 'Cook Adaları',
    'CX': 'Christmas Adası',
    'FK': 'Falkland Adaları',
    'FO': 'Faroe Adaları',
    'GG': 'Guernsey',
    'GI': 'Cebelitarık',
    'GL': 'Grönland',
    'GP': 'Guadeloupe',
    'GS': 'Güney Georgia ve Güney Sandwich Adaları',
    'GU': 'Guam',
    'IM': 'Man Adası',
    'JE': 'Jersey',
    'KI': 'Kiribati',
    'KY': 'Cayman Adaları',
    'MF': 'Saint Martin',
    'MH': 'Marshall Adaları',
    'MP': 'Kuzey Mariana Adaları',
    'MQ': 'Martinik',
    'MS': 'Montserrat',
    'NC': 'Yeni Kaledonya',
    'NF': 'Norfolk Adası',
    'NR': 'Nauru',
    'NU': 'Niue',
    'PF': 'Fransız Polinezyası',
    'PM': 'Saint Pierre ve Miquelon',
    'PN': 'Pitcairn Adaları',
    'PR': 'Porto Riko',
    'SH': 'Saint Helena',
    'SX': 'Sint Maarten',
    'TC': 'Turks ve Caicos Adaları',
    'TF': 'Fransız Güney Toprakları',
    'TV': 'Tuvalu',
    'VG': 'Britanya Virjin Adaları',
    'VI': 'ABD Virjin Adaları',
    'WF': 'Wallis ve Futuna',
    'YT': 'Mayotte',
}

# Şehir isimlerini Türkçe karakterli göstermek için eşleme
CITY_DISPLAY_NAME_MAPPING = {
    # Türkiye
    "Adiyaman": "Adıyaman", "Agri": "Ağrı", "Aydin": "Aydın", "Balikesir": "Balıkesir", "Bingol": "Bingöl",
    "Bitlis": "Bitlis", "Cankiri": "Çankırı", "Corum": "Çorum", "Diyarbakir": "Diyarbakır", "Duzce": "Düzce",
    "Elazig": "Elazığ", "Gumushane": "Gümüşhane", "Igdir": "Iğdır", "Istanbul": "İstanbul", "Izmir": "İzmir",
    "Kahramanmaras": "Kahramanmaraş", "Karabuk": "Karabük", "Kirikkale": "Kırıkkale", "Kirklareli": "Kırklareli",
    "Kirsehir": "Kırşehir", "Kutahya": "Kütahya", "Mus": "Muş", "Nigde": "Niğde", "Sanliurfa": "Şanlıurfa",
    "Sirnak": "Şırnak", "Tekirdag": "Tekirdağ", "Usak": "Uşak",
}

# GeoNames city centres and time zones (CC BY 4.0, https://www.geonames.org/).
# The key is stable for existing links, saved preferences and prayer schedules.


class WorldCity(NamedTuple):
    country: str
    name: str
    zone: str
    latitude: float
    longitude: float


WORLD_CITIES = {
    key: WorldCity(*row) for key, row in
    json.loads(Path(__file__).with_name('world_cities.json').read_text(encoding='utf-8')).items()
}
CITY_DISPLAY_NAME_MAPPING.update({key: city.name for key, city in WORLD_CITIES.items()})

# Şehir isimlerini normalize etmek için alias eşlemesi (farklı yazımlar için)
# Tüm canonical şehirleri global olarak sakla
# İl -> {vakit tablosundaki benzersiz konum kodu: görünen ilçe adı}
DISTRICTS = {
    "Ankara": {
        "Akyurt": "Akyurt", "Altindag": "Altındağ", "Ayas": "Ayaş", "Bala": "Bala",
        "Beypazari": "Beypazarı", "Camlidere": "Çamlıdere", "Cankaya": "Çankaya",
        "Cubuk": "Çubuk", "Elmadag": "Elmadağ", "Etimesgut": "Etimesgut", "Evren": "Evren",
        "Golbasi": "Gölbaşı", "Gudul": "Güdül", "Haymana": "Haymana",
        "Kahramankazan": "Kahramankazan", "Kalecik": "Kalecik", "Kecioren": "Keçiören",
        "Kizilcahamam": "Kızılcahamam", "Mamak": "Mamak", "Nallihan": "Nallıhan",
        "Polatli": "Polatlı", "Pursaklar": "Pursaklar", "Sincan": "Sincan",
        "Sereflikochisar": "Şereflikoçhisar", "Yenimahalle": "Yenimahalle",
    },
    "Corum": {"Iskilip": "İskilip"},
}
DISTRICT_PARENT = {}
for province, districts in DISTRICTS.items():
    for district, name in districts.items():
        if district in CITY_DISPLAY_NAME_MAPPING:
            raise ValueError(f"Tekrarlanan konum kodu: {district}")
        DISTRICT_PARENT[district] = province
        CITY_DISPLAY_NAME_MAPPING[district] = name

# Diyanet'in ayrı takvim yayımlamadığı merkez ilçeler.
PROVINCE_CALENDAR = {
    "Altindag", "Cankaya", "Etimesgut", "Golbasi", "Kecioren",
    "Mamak", "Pursaklar", "Sincan", "Yenimahalle",
}


def calendar_location(city):
    return DISTRICT_PARENT[city] if city in PROVINCE_CALENDAR else city


ALL_CANONICAL_CITIES = list(DISTRICT_PARENT)
# Türkiye şehirleri
ALL_CANONICAL_CITIES += [
    "Adana", "Adiyaman", "Afyonkarahisar", "Agri", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan", "Artvin",
    "Aydin", "Balikesir", "Bartin", "Batman", "Bayburt", "Bilecik", "Bingol", "Bitlis", "Bolu", "Burdur", "Bursa",
    "Canakkale", "Cankiri", "Corum", "Denizli", "Diyarbakir", "Duzce", "Edirne", "Elazig", "Erzincan", "Erzurum",
    "Eskisehir", "Gaziantep", "Giresun", "Gumushane", "Hakkari", "Hatay", "Igdir", "Isparta", "Istanbul", "Izmir",
    "Kahramanmaras", "Karabuk", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kirikkale", "Kirklareli", "Kirsehir",
    "Kilis", "Kocaeli", "Konya", "Kutahya", "Malatya", "Manisa", "Mardin", "Mersin", "Mugla", "Mus", "Nevsehir",
    "Nigde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun", "Sanliurfa", "Siirt", "Sinop", "Sirnak", "Sivas",
    "Tekirdag", "Tokat", "Trabzon", "Tunceli", "Usak", "Van", "Yalova", "Yozgat", "Zonguldak"
]
ALL_CANONICAL_CITIES.extend(WORLD_CITIES)

def build_city_alias_mapping():
    mapping = {}
    all_cities = ALL_CANONICAL_CITIES

    # Türkçe karakter dönüşümü için eşleme
    tr_chars = {
        'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
        'İ': 'I', 'Ğ': 'G', 'Ü': 'U', 'Ş': 'S', 'Ö': 'O', 'Ç': 'C'
    }

    for canonical in all_cities:
        # Kendisini ekle
        mapping[canonical] = canonical

        # Küçük harf hali
        lower = canonical.lower()
        if lower not in mapping:
            mapping[lower] = canonical

        # Türkçe karakterleri çıkarılmış hali
        no_tr = canonical
        for tr_char, en_char in tr_chars.items():
            no_tr = no_tr.replace(tr_char, en_char)
        if no_tr not in mapping:
            mapping[no_tr] = canonical

        # Türkçe karakterleri çıkarılmış küçük hali
        no_tr_lower = no_tr.lower()
        if no_tr_lower not in mapping:
            mapping[no_tr_lower] = canonical

        # Display name'den de ekle
        display_name = CITY_DISPLAY_NAME_MAPPING.get(canonical, canonical)
        if display_name not in mapping:
            mapping[display_name] = canonical
        display_lower = display_name.lower()
        if display_lower not in mapping:
            mapping[display_lower] = canonical

        # Display name'in Türkçe karakterleri çıkarılmış hali
        display_no_tr = display_name
        for tr_char, en_char in tr_chars.items():
            display_no_tr = display_no_tr.replace(tr_char, en_char)
        if display_no_tr not in mapping:
            mapping[display_no_tr] = canonical
        display_no_tr_lower = display_no_tr.lower()
        if display_no_tr_lower not in mapping:
            mapping[display_no_tr_lower] = canonical

    for district, province in DISTRICT_PARENT.items():
        city = CITY_DISPLAY_NAME_MAPPING.get(province, province)
        name = CITY_DISPLAY_NAME_MAPPING[district]
        for alias in (f"{city} {name}", f"{province} {district}", f"{name} ({city})"):
            mapping[alias] = mapping[alias.lower()] = district
            mapping[alias.lower().replace("i̇", "i")] = district
    for key in WORLD_CITIES:
        mapping.setdefault(key.replace('-', ' ').lower(), key)
    for alias, key in {
        'Nur Sultan': 'Nur-Sultan', 'Capetown': 'Cape-Town', 'Makkah': 'Mecca',
        'Madinah': 'Medina', 'Kuwait City': 'Kuwait', 'Nay Pyi Taw': 'Naypyidaw',
        'Rangoon': 'Yangon', 'Bengaluru': 'Bangalore', 'Turkistan': 'Turkestan',
        'Sri Jayewardenepura Kotte': 'Sri-Jayewardenepura-Kotte',
        'Tasmania': 'Hobart', 'Tasmanya': 'Hobart', 'Buaffalo': 'Buffalo',
    }.items():
        mapping[alias] = mapping[alias.lower()] = key
    return mapping

CITY_ALIAS_MAPPING = build_city_alias_mapping()

def levenshtein_distance(s1, s2):
    """Levenshtein mesafesini hesaplar (iki string arasındaki minimum düzenleme sayısı)."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]

_SEARCH_TRANSLATION = str.maketrans("ığüşöç", "igusoc")


def _search_key(name):
    return name.lower().translate(_SEARCH_TRANSLATION)


_SEARCH_CITIES = tuple((city, _search_key(city)) for city in ALL_CANONICAL_CITIES)


def find_closest_city(input_name, all_cities, max_distance=2):
    """
    Verilen girişe en yakın şehri bulur.
    max_distance: kabul edilebilir maksimum Levenshtein mesafesi
    """
    processed_input = _search_key(input_name)
    candidates = (_SEARCH_CITIES if all_cities is ALL_CANONICAL_CITIES else
                  ((city, _search_key(city)) for city in all_cities))
    best_match = None
    min_distance = float("inf")
    for city, processed_city in candidates:
        # Uzunluk farkı, düzenleme mesafesinin alt sınırıdır.
        gap = abs(len(processed_input) - len(processed_city))
        if gap > max_distance or gap >= min_distance:
            continue
        distance = levenshtein_distance(processed_input, processed_city)
        if distance <= max_distance and distance < min_distance:
            best_match = city
            min_distance = distance
            if distance == 0:
                break
    return best_match

def normalize_city_name(input_name):
    """
    Gelen şehir ismini canonical (doğru) formata çevirir.
    Farklı yazımlar, büyük/küçük harf, Türkçe karakter farklılıklarını ve basit yazım hatalarını düzeltir.
    """
    # Girişi temizle (boşlukları vs kaldır)
    cleaned = input_name.strip()

    # Doğrudan eşleşme ara
    if cleaned in CITY_ALIAS_MAPPING:
        return CITY_ALIAS_MAPPING[cleaned]

    # Küçük harfli haliyle ara
    lower = cleaned.lower()
    if lower in CITY_ALIAS_MAPPING:
        return CITY_ALIAS_MAPPING[lower]

    # Türkçe karakterleri çıkar ve ara
    tr_chars = {
        'ı': 'i', 'ğ': 'g', 'ü': 'u', 'ş': 's', 'ö': 'o', 'ç': 'c',
        'İ': 'I', 'Ğ': 'G', 'Ü': 'U', 'Ş': 'S', 'Ö': 'O', 'Ç': 'C'
    }
    no_tr = cleaned
    for tr_char, en_char in tr_chars.items():
        no_tr = no_tr.replace(tr_char, en_char)
    if no_tr in CITY_ALIAS_MAPPING:
        return CITY_ALIAS_MAPPING[no_tr]
    no_tr_lower = no_tr.lower()
    if no_tr_lower in CITY_ALIAS_MAPPING:
        return CITY_ALIAS_MAPPING[no_tr_lower]

    # Yazım hatası kontrolü: en yakın şehri bul
    closest_city = find_closest_city(cleaned, ALL_CANONICAL_CITIES)
    if closest_city:
        return closest_city

    # Hiçbir şey bulamazsak varsayılan döndür
    return DEFAULT_CITY

# Uygulama kök dizinini al
APP_ROOT = os.path.dirname(os.path.abspath(__file__))

def world_city(sehir):
    return WORLD_CITIES.get(CITY_ALIAS_MAPPING.get((sehir or "").lower(), sehir))


def get_timezone_for_city(sehir, country_code='TR'):
    city = world_city(sehir)
    return city.zone if city else DEFAULT_TZ


def get_country_for_city(sehir):
    city = world_city(sehir)
    return city.country if city else DEFAULT_COUNTRY


def get_current_date(timezone_str=DEFAULT_TZ):
    """Verilen timezone'a göre yerel saati döndürür."""
    tz = pytz.timezone(timezone_str)
    return datetime.now(tz)

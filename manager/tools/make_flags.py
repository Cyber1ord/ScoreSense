"""The flags of all countries in data/world.json on one picture: ui/flags.webp and data/flags.json.
The drawings are flag-icons (MIT): npm pack flag-icons, unpacked beside this call.   python3 tools/make_flags.py <folder with the 4x3 svgs>"""
import json, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
CODE = {'England': 'gb-eng', 'Italy': 'it', 'Serbia': 'rs', 'Mexico': 'mx', 'France': 'fr', 'Argentina': 'ar', 'Portugal': 'pt', 'Wales': 'gb-wls', 'Scotland': 'gb-sct', 'USA': 'us', 'United States': 'us', 'Spain': 'es',
        'Hungary': 'hu', 'Ecuador': 'ec', 'Brazil': 'br', 'Netherlands': 'nl', 'Morocco': 'ma', 'Canada': 'ca', 'Uruguay': 'uy', 'Norway': 'no', 'Germany': 'de', 'Sweden': 'se', 'Greece': 'gr', 'Northern Ireland': 'gb-nir', 'Japan': 'jp',
        'Poland': 'pl', 'Congo DR': 'cd', 'Senegal': 'sn', 'Belgium': 'be', 'Switzerland': 'ch', 'Republic of Ireland': 'ie', 'Ireland': 'ie', 'Iceland': 'is', 'Jamaica': 'jm', 'South Korea': 'kr', 'Korea Republic': 'kr', 'North Korea': 'kp', 'Nigeria': 'ng', 'Austria': 'at',
        'Denmark': 'dk', 'Mali': 'ml', 'Ukraine': 'ua', 'Burkina Faso': 'bf', 'Australia': 'au', 'Türkiye': 'tr', 'Turkey': 'tr', 'Algeria': 'dz', 'Croatia': 'hr', 'Paraguay': 'py', 'Gambia': 'gm', 'Ghana': 'gh', 'Israel': 'il',
        'Colombia': 'co', 'Chile': 'cl', 'Ivory Coast': 'ci', 'Albania': 'al', 'Slovenia': 'si', 'Bosnia and Herzegovina': 'ba', 'Bosnia-Herzegovina': 'ba', 'Bulgaria': 'bg', 'Georgia': 'ge', 'Czechia': 'cz', 'Uzbekistan': 'uz', 'Cameroon': 'cm',
        'New Zealand': 'nz', 'Mozambique': 'mz', 'Haiti': 'ht', 'Slovakia': 'sk', 'Egypt': 'eg', 'Sierra Leone': 'sl', 'St Lucia': 'lc', 'Barbados': 'bb', 'Trinidad and Tobago': 'tt', 'Romania': 'ro', 'Curaçao': 'cw', 'Peru': 'pe',
        'Tunisia': 'tn', 'Benin': 'bj', 'Kazakhstan': 'kz', 'Kenya': 'ke', 'Namibia': 'na', 'Zimbabwe': 'zw', 'Indonesia': 'id', 'Guadeloupe': 'gp', 'Costa Rica': 'cr', 'Estonia': 'ee', 'Comoros Islands': 'km', 'Comoros': 'km',
        'St Kitts and Nevis': 'kn', 'Montenegro': 'me', 'Suriname': 'sr', 'Latvia': 'lv', 'Finland': 'fi', 'Martinique': 'mq', 'Bangladesh': 'bd', 'Cyprus': 'cy', 'Jordan': 'jo', 'Venezuela': 've', 'Gabon': 'ga', 'Grenada': 'gd',
        'Malawi': 'mw', 'Congo': 'cg', 'Malta': 'mt', 'Uganda': 'ug', 'South Africa': 'za', 'Moldova': 'md', 'Bermuda': 'bm', 'Guyana': 'gy', 'Dominican Republic': 'do', 'Afghanistan': 'af', 'Montserrat': 'ms', 'Burundi': 'bi',
        'Iraq': 'iq', 'Guinea-Bissau': 'gw', 'Antigua and Barbuda': 'ag', 'Faroe Islands': 'fo', 'Cuba': 'cu', 'Malaysia': 'my', 'Guinea': 'gn', 'Togo': 'tg', 'Bolivia': 'bo', 'Angola': 'ao', 'Russia': 'ru', 'North Macedonia': 'mk',
        'Cape Verde Islands': 'cv', 'Cape Verde': 'cv', 'Kosovo': 'xk', 'Armenia': 'am', 'Andorra': 'ad', 'Equatorial Guinea': 'gq', 'Philippines': 'ph', 'Panama': 'pa', 'Qatar': 'qa', 'Guatemala': 'gt', 'Luxembourg': 'lu', 'Zambia': 'zm', 'Thailand': 'th',
        'Palestine': 'ps', 'Syria': 'sy', 'Lithuania': 'lt', 'Lebanon': 'lb', 'Madagascar': 'mg', 'Niger': 'ne', 'Mauritania': 'mr', 'Chad': 'td', 'Central African Republic': 'cf', 'Tanzania': 'tz', 'Saudi Arabia': 'sa',
        'French Guiana': 'gf', 'Iran': 'ir', 'Honduras': 'hn', 'Puerto Rico': 'pr', 'Belarus': 'by', 'Azerbaijan': 'az', 'Liberia': 'lr', 'United Arab Emirates': 'ae', 'Rwanda': 'rw', 'Eswatini': 'sz', 'Botswana': 'bw', 'Lesotho': 'ls',
        'El Salvador': 'sv', 'Libya': 'ly', 'New Caledonia': 'nc', 'South Sudan': 'ss', 'Pakistan': 'pk', 'Somalia': 'so', 'Vanuatu': 'vu', 'China PR': 'cn', 'China': 'cn', 'Hong Kong': 'hk', 'Chinese Taipei': 'tw', 'Taiwan': 'tw', 'India': 'in',
        'Vietnam': 'vn', 'Sudan': 'sd', 'Ethiopia': 'et', 'Kuwait': 'kw', 'Oman': 'om', 'Bahrain': 'bh', 'Yemen': 'ye', 'Sri Lanka': 'lk', 'Nepal': 'np', 'Singapore': 'sg', 'Mauritius': 'mu', 'Nicaragua': 'ni', 'Mongolia': 'mn', 'Myanmar': 'mm',
        'Kyrgyzstan': 'kg', 'Tajikistan': 'tj', 'Turkmenistan': 'tm', 'Liechtenstein': 'li', 'San Marino': 'sm', 'Monaco': 'mc', 'Gibraltar': 'gi', 'Aruba': 'aw', 'Belize': 'bz', 'Eritrea': 'er', 'Djibouti': 'dj', 'Seychelles': 'sc',
        'São Tomé and Príncipe': 'st', 'Dominica': 'dm', 'Bahamas': 'bs', 'Réunion': 're', 'Mayotte': 'yt', 'Fiji': 'fj', 'Papua New Guinea': 'pg', 'Cambodia': 'kh', 'Laos': 'la', 'Macau': 'mo', 'Bonaire': 'bq', 'Sint Maarten': 'sx'}
W, H, COLS = 64, 48, 16

if __name__ == '__main__':
    src = Path(sys.argv[1])
    lands = json.loads((HERE / 'data/world.json').read_text())
    need = set(lands['nations']) | {l[2] for l in lands['leagues']}
    print('without a flag:', sorted(need - set(CODE)))
    codes = sorted({c for c in CODE.values()})
    rows = -(-len(codes) // COLS)
    sheet = Image.new('RGB', (COLS * W, rows * H))
    with tempfile.TemporaryDirectory() as t:
        for k, c in enumerate(codes):
            png = f'{t}/{c}.png'
            subprocess.run(['rsvg-convert', '-w', str(W * 2), '-h', str(H * 2), '-o', png, str(src / f'{c}.svg')], check=True)
            f = Image.open(png).convert('RGBA')
            white = Image.new('RGBA', f.size, 'white')
            white.alpha_composite(f)
            sheet.paste(white.convert('RGB').resize((W, H), Image.LANCZOS), (k % COLS * W, k // COLS * H))
    sheet.save(HERE / 'ui/flags.webp', quality=90, method=6)
    (HERE / 'data/flags.json').write_text(json.dumps({'cols': COLS, 'w': W, 'h': H, 'at': {n: codes.index(c) for n, c in CODE.items()}}, ensure_ascii=False, separators=(',', ':')))
    print(sheet.size, len(codes), (HERE / 'ui/flags.webp').stat().st_size)

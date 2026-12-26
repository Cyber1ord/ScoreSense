# every surname of the game as sounds an English commentator would make. Out: names.json {surname: phonemes}, best known first
import json, re, collections, sys
sys.path.insert(0, '/tmp/voice')
from phon import ipa
W = json.load(open('/home/claude/sports-prediction-app/manager/data/world.json'))
P = {"van", "von", "de", "der", "den", "di", "da", "dos", "del", "la", "le", "el", "al", "ter", "ten", "bin", "ben", "mac", "st."}


def sur(n):
    p = n.split()
    if len(p) < 2: return n
    k = len(p) - 1
    if p[k].rstrip('.') in ["Jr", "Júnior", "Junior", "Neto", "Filho", "II", "III"] and k > 1: k -= 1
    o = p[k]
    while k > 1 and p[k - 1].lower() in P:
        k -= 1; o = p[k] + ' ' + o
    return o


LANG = {}
for l, c in {
    'es': 'Spain Argentina Mexico Uruguay Colombia Chile Ecuador Peru Paraguay Venezuela Bolivia Panama Honduras Guatemala|Costa Rica|El Salvador|Dominican Republic|Cuba|Equatorial Guinea|Nicaragua|Puerto Rico',
    'pt-br': 'Brazil', 'pt': 'Portugal Angola Mozambique|Cape Verde|Cape Verde Islands|Guinea-Bissau|Cabo Verde',
    'fr-fr': "France Senegal Mali Guinea Cameroon Algeria Morocco Tunisia Gabon Congo Togo Benin Haiti Madagascar Martinique Guadeloupe Mauritania Niger Chad Burundi Comoros Luxembourg|Ivory Coast|Côte d'Ivoire|DR Congo|Congo DR|Burkina Faso|Central African Republic|Congo Republic|French Guiana",
    'de': 'Germany Austria Switzerland Liechtenstein', 'it': 'Italy Japan Greece Cyprus|San Marino', 'nl': 'Netherlands Belgium Suriname Curacao Curaçao Aruba',
    'pl': 'Poland', 'hr': 'Croatia Serbia Montenegro Slovenia Bosnia-Herzegovina|Bosnia and Herzegovina|Bosnia & Herzegovina|North Macedonia', 'cs': 'Czechia Slovakia|Czech Republic', 'hu': 'Hungary', 'ro': 'Romania Moldova',
    'tr': 'Turkey Türkiye Turkiye Azerbaijan', 'da': 'Denmark|Faroe Islands', 'nb': 'Norway', 'sv': 'Sweden', 'fi': 'Finland Estonia', 'is': 'Iceland', 'sq': 'Albania Kosovo', 'phonetic': 'Nigeria Ghana Kenya Uganda Tanzania Zambia Zimbabwe Rwanda Sierra|Sierra Leone|Liberia|Gambia|The Gambia|Malawi|Ethiopia|Sudan|South Sudan'}.items():
    for x in c.split('|'):
        for y in ([x] if x in W['nations'] or ' ' in x and x in W['nations'] else x.split()):
            LANG[y] = l
            LANG.setdefault(x, l)

# words an English speaker reads by himself
ENG = collections.Counter()
for p in W['players']:
    if W['nations'][p[4]] in ('England', 'Scotland', 'Wales', 'Republic of Ireland', 'Northern Ireland', 'Ireland'): ENG[sur(p[2])] += 1
for k, v in W['names'].items():
    if W['nations'][int(k)] in ('England', 'Scotland', 'Wales'): ENG.update(v[1]); ENG.update(v[0])


def spelled(n):
    """names from West and East Africa sound the way they are written"""
    s = n.lower()
    for a, b in (('é', 'e'), ('è', 'e'), ('ọ', 'o'), ('ẹ', 'e'), ('ṣ', 'sh')): s = s.replace(a, b)
    out = []; i = 0
    T = [('tch', 'tʃ'), ('ch', 'tʃ'), ('sh', 'ʃ'), ('gb', 'ɡb'), ('kp', 'kp'), ('gw', 'ɡw'), ('kw', 'kw'), ('nw', 'nw'), ('ny', 'nj'), ('ph', 'f'), ('mh', 'm'), ('dj', 'dʒ'), ('ou', 'uː'), ('oo', 'uː'), ('ee', 'iː'), ('ai', 'aɪ'), ('ay', 'aɪ'), ('oy', 'ɔɪ'), ('oi', 'ɔɪ'), ('au', 'aʊ'), ('ck', 'k'), ('th', 't'),
         ('a', 'æ'), ('e', 'ɛ'), ('i', 'iː'), ('o', 'ɒ'), ('u', 'uː'), ('y', 'j'), ('j', 'dʒ'), ('c', 'k'), ('g', 'ɡ'), ('q', 'k'), ('x', 'ks'), ('r', 'ɹ'), ("'", ''), ('-', ' '), (' ', ' ')]
    while i < len(s):
        for a, b in T:
            if s.startswith(a, i):
                if a == 'y' and (i == 0 or i == len(s) - 1): b = 'j' if i == 0 else 'i'
                out.append(b); i += len(a); break
        else:
            out.append(s[i]); i += 1
    V = ('æ', 'ɛ', 'iː', 'ɒ', 'uː', 'aɪ', 'ɔɪ', 'aʊ', 'i')
    v = [k for k, x in enumerate(out) if x in V]
    if not v: return None
    if out[-1] == 'ɛ': out[-1] = 'eɪ'
    if out[-1] == 'ɒ': out[-1] = 'əʊ'
    if out[-1] == 'æ': out[-1] = 'ə' if len(v) > 1 else 'ɑː'
    if out[-1] == 'iː': out[-1] = 'i'
    if s[0] in 'mn' and len(s) > 1 and s[1] in 'bcdfgkpqstvz': out.insert(0, 'ə'); v = [k + 1 for k in v]
    k = v[-2] if len(v) > 1 else v[0]                       # the last but one is the strong one
    j = k
    while j > 0 and out[j - 1] not in V and out[j - 1] not in (' ', 'ə') and (j == k): j -= 1
    out.insert(j, 'ˈ')
    return ''.join(out)


SOUND = [('ʔ', ''), ('̃', '~'), ('̯', ''), ('̩', ''), ('͡', ''), ('ʰ', ''), ('ʲ', 'j'), ('\u200d', ''), ('ʝ', 'j'), ('ʎ', 'lj'), ('ɲ', 'nj'), ('ŋʲ', 'ŋ'), ('tɕ', 'tʃ'), ('dʑ', 'dʒ'), ('ɕ', 'ʃ'), ('ʑ', 'ʒ'), ('tʂ', 'tʃ'), ('dʐ', 'dʒ'), ('ʂ', 'ʃ'), ('ʐ', 'ʒ'), ('ɟ', 'dj'), ('c', 'k'),
         ('ɣ', 'ɡ'), ('β', 'b'), ('ɫ', 'l'), ('ɭ', 'l'), ('ɬ', 'l'), ('ɽ', 'ɹ'), ('ɾ', 'ɹ'), ('ʁ', 'ɹ'), ('ʀ', 'ɹ'), ('r', 'ɹ'), ('ɻ', 'ɹ'), ('ʋ', 'v'), ('ɸ', 'f'), ('ɥ', 'w'), ('ʌj', 'ɔɪ'), ('ɧ', 'ʃ'), ('ɦ', 'h'), ('ʍ', 'w'), ('ɱ', 'm'), ('ɳ', 'n'), ('ʈ', 't'), ('ɖ', 'd'),
         ('yː', 'uː'), ('ʏ', 'ʊ'), ('y', 'uː'), ('øː', 'ɜː'), ('ø', 'ɜː'), ('œː', 'ɜː'), ('œ', 'ɜː'), ('ɵ', 'ə'), ('ʉː', 'uː'), ('ʉ', 'uː'), ('ɯ', 'ɪ'), ('ɨ', 'ɪ'), ('ɘ', 'ə'), ('ɤ', 'ə'), ('ɶ', 'ɜː'),
         ('ɐ~', 'an'), ('ɑ~', 'ɒn'), ('ɔ~', 'ɒn'), ('ɛ~', 'an'), ('œ~', 'an'), ('e~', 'ɛn'), ('o~', 'ɒn'), ('i~', 'iːn'), ('u~', 'uːn'), ('ʊ~', 'ʊ'), ('ɪ~', 'ɪ'), ('~', '')]


def english(x, lang):
    x = x.replace('g', 'ɡ')
    if lang in ('es',): x = x.replace('x', 'h').replace('χ', 'h')
    elif lang in ('de', 'nl', 'pl', 'cs', 'hr', 'sq'): x = x.replace('x', 'k').replace('χ', 'k').replace('ç', 'ʃ')
    x = x.replace('x', 'k').replace('χ', 'k').replace('ç', 'ʃ')
    for a, b in SOUND: x = x.replace(a, b)
    x = re.sub(r'(ɹ)\1+', 'ɹ', x)
    x = re.sub(r'([bdfɡklmnpstvz])\1', r'\1', x)
    # pure vowels become English ones
    x = re.sub(r'eː?(?=[ˈˌ ]|$)', 'eɪ', x); x = re.sub(r'oː?(?=[ˈˌ ]|$)', 'əʊ', x)
    x = re.sub(r'eː', 'eɪ', x); x = re.sub(r'oː', 'əʊ', x); x = re.sub(r'e(?!ɪ)', 'ɛ', x); x = re.sub(r'(?<!ə)(?<!a)o(?!ʊ)', 'ɒ', x)
    x = re.sub(r'aː', 'ɑː', x); x = re.sub(r'ɑ(?!ː)', 'a', x)
    x = re.sub(r'a(?=$|[ ])', 'ə', x) if not re.search(r'[ˈ][^aɛɪiɒuəʊæɔ]*a$', x) else re.sub(r'a$', 'ɑː', x)
    x = re.sub(r'i(?!ː)(?=.)', 'ɪ', x) if False else x
    if lang == 'es': x = re.sub(r'θ(?=$|[ ])', 'z', x).replace('θ', 's').replace('ð', 'd')
    if lang in ('pt', 'pt-br'): x = x.replace('eɪŋ', 'ɛn').replace('aŋ', 'an').replace('ɪŋ', 'ɪn').replace('ɒŋ', 'ən').replace('uŋ', 'ʊn')
    x = re.sub(r'ɜ(?!ː)', 'ə', x); x = re.sub(r'ɪ(?=$|[ ])', 'i', x) if not re.search(r'(aɪ|eɪ|ɔɪ)$', x) else x
    x = re.sub(r'ɐ', 'ə', x); x = re.sub(r'(?<=[bdfɡklmnpstvzʃʒɹθ])ː', '', x); x = re.sub(r'[^a-zæðŋɑɒɔəɛɜɡɪɹʃʊʌʒθˈˌː ]', '', x)
    x = re.sub(r'ɹ(?=$|[ ]|[bdfɡklmnpstvzʃʒ])', '', x) if lang in ('de', 'da', 'nb', 'sv') else x
    x = re.sub(r'\s+', ' ', x).strip()
    return x


# how British commentators really say them
KNOWN = {'Gyökeres': 'jˈɜːkəɹɛʃ', 'Ødegaard': 'ˈɜːdəɡɔː', 'Szoboszlai': 'sˈɒbəslaɪ', 'Mbappé': 'əmbˈapeɪ', 'Haaland': 'hˈɑːlənd', 'Salah': 'sˈalɑː', 'Osimhen': 'ˈɒsɪmɛn', 'Lookman': 'lˈʊkmən', 'Iwobi': 'ɪwˈəʊbi', 'Ndidi': 'əndˈiːdi', 'Iheanacho': 'iːhˌeɪənˈɑːtʃəʊ',
    'Chukwueze': 'tʃˌuːkwuːˈɛzeɪ', 'Bassey': 'bˈasi', 'Aina': 'aɪˈiːnə', 'Boniface': 'bˈɒnɪfeɪs', 'Nwabali': 'nwabˈɑːli', 'Eze': 'ˈɛzeɪ', 'Olise': 'əʊlˈiːseɪ', 'Saka': 'sˈakə', 'Kvaratskhelia': 'kvˌaɹatskhˈeɪliə', 'Guimarães': 'ɡˌiːməɹˈaɪnʃ', 'Nketiah': 'ənkˈɛtiə', 'Saliba': 'səlˈiːbə', 'Martinelli': 'mˌɑːtɪnˈɛli',
    'Raya': 'ɹˈaɪə', 'Calafiori': 'kˌalafiˈɔːɹi', 'Havertz': 'hˈavɜːts', 'Zubimendi': 'zˌuːbɪmˈɛndi', 'Merino': 'məɹˈiːnəʊ', 'Trossard': 'tɹˈɒsɑː', 'Mosquera': 'mɒskˈɛəɹə', 'Hincapié': 'hˌɪnkapiˈeɪ', 'Timber': 'tˈɪmbə', 'Wirtz': 'vˈɪəts', 'Ekitike': 'ˌɛkɪtˈiːkeɪ', 'Gravenberch': 'ɡɹˈavənbɜːk', 'van Dijk': 'van dˈaɪk', 'Van Dijk': 'van dˈaɪk',
    'Konaté': 'kɒnˈateɪ', 'Kerkez': 'kˈɛəkɛz', 'Frimpong': 'fɹˈɪmpɒŋ', 'Donnarumma': 'dˌɒnəɹˈuːmə', 'Doku': 'dˈɒkuː', 'Cherki': 'ʃˈɛəki', 'Reijnders': 'ɹˈaɪndəz', 'Rodri': 'ɹˈɒdɹi', 'Bernardo Silva': 'bənˈɑːdəʊ sˈɪlvə', 'Gvardiol': 'ɡvˈɑːdiɒl', 'Marmoush': 'mɑːmˈuːʃ', 'Šeško': 'ʃˈɛʃkəʊ', 'Sesko': 'ʃˈɛʃkəʊ', 'Mbeumo': 'əmbˈɜːməʊ', 'Cunha': 'kˈuːnjə',
    'Fernandes': 'fənˈandɛz', 'Caicedo': 'kaɪsˈeɪdəʊ', 'Cucurella': 'kˌuːkəɹˈɛlə', 'Neto': 'nˈɛtəʊ', 'Pedro': 'pˈɛdɹəʊ', 'João Pedro': 'ʒuːˈaʊ pˈɛdɹəʊ', 'Musiala': 'mˌuːsiˈɑːlə', 'Kane': 'kˈeɪn', 'Kimmich': 'kˈɪmɪk', 'Yamal': 'jamˈɑːl', 'Lewandowski': 'lˌɛvəndˈɒfski', 'Vinícius': 'vɪnˈɪsiəs', 'Vinicius Junior': 'vɪnˈɪsiəs dʒˈuːniə',
    'Bellingham': 'bˈɛlɪŋəm', 'Rodrygo': 'ɹɒdɹˈiːɡəʊ', 'Çalhanoğlu': 'tʃˌalhanˈəʊluː', 'Güler': 'ɡˈuːlə', 'Dembélé': 'dˌɛmbɛlˈeɪ', 'Hakimi': 'hakˈiːmi', 'Barcola': 'bˈɑːkəʊlə', 'Vitinha': 'vɪtˈiːnjə', 'Marquinhos': 'mɑːkˈiːnjɒs', 'Courtois': 'kˈɔːtwɑː', 'Oblak': 'ˈɒblak', 'Álvarez': 'ˈalvəɹɛz', 'Simeone': 'sˌɪmiˈəʊni',
    'Leão': 'leɪˈaʊ', 'Lautaro': 'laʊtˈɑːɹəʊ', 'Martínez': 'mɑːtˈiːnɛz', 'Dybala': 'dɪbˈɑːlə', 'Mitoma': 'mɪtˈəʊmə', 'Isak': 'ˈiːsak', 'Højlund': 'hˈɔɪlʊnd', 'Højbjerg': 'hˈɔɪbjɜːɡ', 'Eriksen': 'ˈɛɹɪksən', 'Son': 'sˈɒn', 'Awoniyi': 'ˌawənˈiːji', 'Onana': 'ənˈɑːnə', 'Onyeka': 'ɒnjˈɛkə', 'Onyedika': 'ˌɒnjɛdˈiːkə', 'Arokodare': 'ˌaɹɒkɒdˈɑːɹeɪ',
    'Dessers': 'dˈɛsəz', 'Ajayi': 'adʒˈaɪji', 'Ekong': 'ɛkˈɒŋ', 'Aribo': 'aɹˈiːbəʊ', 'Osayi-Samuel': 'ɒsˈaɪi sˈamjuəl', 'Adingra': 'adˈɪŋɡɹə', 'Kudus': 'kˈuːdʊs', 'Semenyo': 'səmˈɛnjəʊ', 'Partey': 'pˈɑːteɪ', 'Diomande': 'dˌiːəmˈɒndeɪ', 'Nmecha': 'ənmˈɛtʃə', 'Sané': 'sˈaneɪ', 'Kovačić': 'kˈɒvatʃɪtʃ', 'Modrić': 'mˈɒdɹɪtʃ', 'Vlahović': 'vlˈahəvɪtʃ', 'Wissa': 'wˈɪsə',
    'Raphinha': 'ɹafˈiːnjə', 'Pedri': 'pˈɛdɹi', 'Gavi': 'ɡˈɑːvi', 'Koundé': 'kuːndˈeɪ', 'Araújo': 'ˌaɹaˈuːʒəʊ', 'de Jong': 'də jˈɒŋ', 'De Jong': 'də jˈɒŋ', 'Olmo': 'ˈɒlməʊ', 'Tchouaméni': 'tʃˌuːəmˈɛni', 'Camavinga': 'kˌaməvˈɪŋɡə', 'Rüdiger': 'ɹˈuːdɪɡə', 'Valverde': 'valvˈɛədeɪ', 'Militão': 'mˌɪlɪtˈaʊ', 'Mac Allister': 'məkˈalɪstə', 'Núñez': 'nˈuːnjɛz',
    'Ugarte': 'uːɡˈɑːteɪ', 'Casemiro': 'kˌazɪmˈɪəɹəʊ', 'Dalot': 'dˈaləʊ', 'de Ligt': 'də lˈɪkt', 'De Ligt': 'də lˈɪkt', 'Yoro': 'jˈɒɹəʊ', 'Lammens': 'lˈamənz', 'Dorgu': 'dˈɔːɡuː', 'Diallo': 'diˈaləʊ', 'Zirkzee': 'zˈɜːkzeɪ', 'Micky van de Ven': 'mˈɪki van də vˈɛn', 'van de Ven': 'van də vˈɛn', 'Xhaka': 'ʒˈakə', 'Schade': 'ʃˈɑːdə', 'Gueye': 'ɡˈeɪ', 'Ndiaye': 'əndʒˈaɪ', "N'Golo": 'əŋɡˈəʊləʊ',
    'Kanté': 'kˈanteɪ', 'Benzema': 'bˈɛnzəmɑː', 'Ronaldo': 'ɹənˈaldəʊ', 'Messi': 'mˈɛsi', 'Neymar': 'nˈeɪmɑː', 'Neves': 'nˈɛvɛz', 'Milinković-Savić': 'mɪlˈɪŋkəvɪtʃ sˈavɪtʃ', 'Mané': 'mˈaneɪ', 'Koulibaly': 'kˌuːlɪbˈali', 'Mahrez': 'mˈɑːɹɛz', 'Kessié': 'kˈɛsieɪ', 'Toney': 'tˈəʊni', 'Mitrović': 'mˈɪtɹəvɪtʃ', 'Firmino': 'fəmˈiːnəʊ', 'Müller': 'mˈʊlə', 'Neuer': 'nˈɔɪə'}


KNOWN.update({'Guéhi': 'ɡwˈeɪhi', 'Pulisic': 'pjˈuːlɪsɪk', 'Becker': 'bˈɛkə', 'Alisson': 'ˈalɪsən', 'Dumfries': 'dˈʌmfɹiːs', 'Kulusevski': 'kˌuːluːsˈɛfski', 'Júnior': 'dʒˈuːniə', 'Junior': 'dʒˈuːniə', 'Costa': 'kˈɒstə', 'Silva': 'sˈɪlvə', 'da Silva': 'da sˈɪlvə', 'Da Silva': 'da sˈɪlvə', 'Santos': 'sˈantɒs', 'dos Santos': 'dəʊs sˈantɒs', 'Dos Santos': 'dəʊs sˈantɒs',
    'Souza': 'sˈuːzə', 'de Souza': 'də sˈuːzə', 'Sousa': 'sˈuːzə', 'Oliveira': 'ˌɒlɪvˈɛəɹə', 'Pereira': 'pəɹˈɛəɹə', 'Ferreira': 'fəɹˈɛəɹə', 'Rodrigues': 'ɹɒdɹˈiːɡɛz', 'Gonçalves': 'ɡɒnsˈalvɛz', 'Carvalho': 'kɑːvˈaljuː', 'Almeida': 'almˈeɪdə', 'Ribeiro': 'ɹɪbˈɛəɹəʊ', 'Lopes': 'lˈəʊpɛz', 'Gomes': 'ɡˈəʊmɛz', 'Martins': 'mˈɑːtɪnz',
    'Nunes': 'nˈuːnɛz', 'Ramos': 'ɹˈɑːmɒs', 'Henrique': 'ɛnɹˈiːkeɪ', 'Felipe': 'fɪlˈiːpeɪ', 'Gabriel': 'ɡˈeɪbɹiəl', 'Matheus': 'matˈeɪəs', 'Lucas': 'lˈuːkəs', 'Magalhães': 'mˌaɡəljˈaɪnʃ', 'Moreira': 'mɒɹˈɛəɹə', 'Teixeira': 'tɛʃˈɛəɹə', 'Andrade': 'andɹˈɑːdeɪ', 'Barbosa': 'bɑːbˈəʊzə', 'Vieira': 'viˈɛəɹə', 'Pinto': 'pˈɪntəʊ',
    'Cardoso': 'kɑːdˈəʊzəʊ', 'Soares': 'swˈɑːɹɛz', 'Alves': 'ˈalvɛz', 'Mendes': 'mˈɛndɛz', 'Dias': 'dˈiːæʃ', 'Thiago': 'tiːˈɑːɡəʊ', 'Estêvão': 'ˌɛstɛvˈaʊ', 'Ederson': 'ˈɛdəsən', 'Endrick': 'ˈɛndɹɪk', 'Antony': 'ˈantəni', 'Félix': 'fˈeɪlɪks', 'Bremer': 'bɹˈeɪmə', 'Jesus': 'ʒɛzˈuːs', 'Pedro': 'pˈɛdɹəʊ', 'Cancelo': 'kansˈɛləʊ',
    'García': 'ɡɑːsˈiːə', 'Garcia': 'ɡɑːsˈiːə', 'González': 'ɡɒnzˈɑːlɛz', 'Gonzalez': 'ɡɒnzˈɑːlɛz', 'Rodríguez': 'ɹɒdɹˈiːɡɛz', 'Rodriguez': 'ɹɒdɹˈiːɡɛz', 'Fernández': 'fənˈandɛz', 'Fernandez': 'fənˈandɛz', 'López': 'lˈəʊpɛz', 'Lopez': 'lˈəʊpɛz', 'Sánchez': 'sˈantʃɛz', 'Sanchez': 'sˈantʃɛz', 'Pérez': 'pˈɛɹɛz', 'Perez': 'pˈɛɹɛz',
    'Gómez': 'ɡˈəʊmɛz', 'Gomez': 'ɡˈəʊmɛz', 'Díaz': 'dˈiːæz', 'Diaz': 'dˈiːæz', 'Hernández': 'hɜːnˈandɛz', 'Hernandez': 'hɜːnˈandɛz', 'Ramírez': 'ɹamˈɪəɹɛz', 'Torres': 'tˈɒɹɛz', 'Suárez': 'swˈɑːɹɛz', 'Romero': 'ɹəmˈɛəɹəʊ', 'Vázquez': 'vˈæzkɛz', 'Muñoz': 'muːnjˈɒz', 'Jiménez': 'hɪmˈɛnɛz', 'Ruiz': 'ɹuːˈiːz', 'Moreno': 'məɹˈeɪnəʊ',
    'Ortiz': 'ɔːtˈiːz', 'Molina': 'məlˈiːnə', 'Castro': 'kˈastɹəʊ', 'Herrera': 'ɛɹˈɛəɹə', 'Medina': 'mɛdˈiːnə', 'Aguilar': 'ˌaɡɪlˈɑː', 'Llorente': 'jɒɹˈɛnteɪ', 'Huijsen': 'hˈaʊsən', 'Remiro': 'ɹɛmˈɪəɹəʊ', 'de Gea': 'də hˈeɪə', 'De Gea': 'də hˈeɪə', 'De Bruyne': 'də bɹˈɔɪnə', 'Mateta': 'matˈɛtə', 'Upamecano': 'ˌuːpaməkˈɑːnəʊ', 'Maignan': 'mˌaɪnjˈɒn',
    'Hjulmand': 'jˈuːlmand', 'Ryerson': 'ɹˈaɪəsən', 'Froholdt': 'fɹˈəʊhɒlt', 'Damsgaard': 'dˈamzɡɔː', 'Isaksen': 'ˈiːsaksən', 'Min-Jae': 'mˈɪn dʒˈeɪ', 'Heung-Min': 'hjˈʌŋ mˈɪn', 'Kang-In': 'kˈaŋ ˈɪn', 'Mendy': 'mˈɒndi', 'Cash': 'kˈaʃ', 'Schick': 'ʃˈɪk', 'Coufal': 'tsˈəʊfal', 'Balogun': 'bˈaləɡən', 'Solanke': 'səlˈaŋki', 'Madueke': 'mˌaduːˈeɪkeɪ',
    'Aghehowa': 'ˌaɡəhˈəʊə', 'Kayode': 'kˈaɪəʊdeɪ', 'Adeyemi': 'ˌadeɪjˈɛmi', 'Woltemade': 'vˈɒltəmˌɑːdə', 'Zaïre-Emery': 'zɑːˈɪə ˈɛməɹi', 'Verbruggen': 'vəbɹˈʊɡən', 'Kinsky': 'kˈɪnski', 'Mainoo': 'mˈeɪnuː', 'Tella': 'tˈɛlə', 'Simon': 'sˈaɪmən', 'Moses': 'mˈəʊzɪz', 'Musa': 'mˈuːsə', 'Troost-Ekong': 'tɹˈuːst ɛkˈɒŋ', 'Okoye': 'ɒkˈɔɪeɪ', 'Uzoho': 'uːzˈəʊhəʊ'})
FEW = {k: c for k, c in ENG.items() if c >= 2}


def say(n, land):
    if n in KNOWN: return KNOWN[n]
    if n in ENG and land not in LANG: return ipa(n, 'en-gb')
    if n in FEW and re.fullmatch(r"[A-Za-z' -]+", n) and not re.search(r'(ez|ic|ez|inho|ão|vic|sky|ski)$', n): return ipa(n, 'en-gb')
    l = LANG.get(land)
    if l == 'fr-fr' and re.search(r'(ández|ínez|írez|ález|ómez|érez|íguez)$', n): l = 'es'
    if l == 'hr' or re.search(r'(ovic|evic|ović|ević)$', n):
        l = 'hr'; n = re.sub(r'(?<=[a-zšžđčćA-Z])cic$', 'čić', n); n = re.sub(r'ic$', 'ić', n)
    if l == 'phonetic':
        if n in ENG or re.search(r'son$|ton$|man$|ley$|^mc|ames$', n.lower()): return ipa(n, 'en-gb')
        return spelled(n) or ipa(n, 'en-gb')
    if l is None: return ipa(n, 'en-gb')
    return english(ipa(n, l), l)


if __name__ == '__main__':
    best = {}
    for p in W['players']:
        s = sur(p[2])
        if s not in best or p[7] > best[s][0]: best[s] = (p[7], W['nations'][p[4]])
    order = sorted(best, key=lambda s: -best[s][0]); out = {}
    for i, s in enumerate(order):
        try: out[s] = say(s, best[s][1])
        except Exception as e:
            print('ERR', s, e); out[s] = ipa(s, 'en-gb')
    json.dump(out, open('/tmp/voice/names.json', 'w'), ensure_ascii=False)
    for i in range(0, 400, 4): print('   '.join(f'{s} [{best[s][1][:10]}] {out[s]}' for s in order[i:i + 4]))
    ng = [s for s in order if best[s][1] == 'Nigeria'][:60]
    print('NIGERIA', '  '.join(f'{s} {out[s]}' for s in ng))
    print(len(out), sorted(set(''.join(out.values()))))

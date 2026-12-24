"""What the best-known clubs and countries wear at home, for the 3D match. Colours and simple patterns only: no badges, no maker's marks.

To change a kit or add a club, edit one line:

    name | shirt | sleeves | shorts | socks | collar and edges | pattern and its colour

Colours are the six letters used on the web (db0007 = red). w = white, k = black, = means "like the shirt".
Patterns: stripes, rings, halves, sash, band, column, checks, slant. No pattern: leave the last part away.
Clubs that are not here wear their two colours from the shipped file (simulator.kits)."""

LINES = """
Arsenal|db0007|w|w|=|w
Aston Villa|670e36|95bfe5|w|95bfe5|95bfe5
Bournemouth|da291c|=|k|k|k|stripes k
Brentford|e30613|=|k|=|w|stripes w
Brighton|0057b8|=|=|w|w|stripes w
Burnley|6c1d45|99d6ea|w|=|99d6ea
Chelsea|034694|=|=|w|w
Crystal Palace|1b458f|=|=|=|w|stripes c4122e
Everton|003399|=|w|w|w
Fulham|w|=|k|=|k
Ipswich|0033a0|=|w|=|w
Leeds|w|=|=|=|1d428a
Leicester|003090|=|w|=|w
Liverpool|c8102e|=|=|=|w
Man City|6cabdd|=|w|=|w
Man United|da291c|=|w|k|w
Newcastle|k|=|k|k|w|stripes w
Nott'm Forest|dd0000|=|w|=|w
Southampton|d71920|=|k|=|w|stripes w
Sunderland|eb172b|=|k|k|w|stripes w
Tottenham|w|=|132257|=|132257
West Ham|7a263a|1bb1e7|w|=|1bb1e7
Wolves|fdb913|=|k|=|k

Birmingham|0033a0|=|w|=|w
Blackburn|009ee0|=|w|=|w|halves w
Bristol City|e21c2a|=|w|=|w
Cardiff|0070b5|=|=|=|w
Charlton|d4021d|=|w|=|w
Coventry|6bb2e2|=|=|=|w
Derby|w|=|k|=|k
Hull|f5a12d|=|k|=|k|stripes k
Middlesbrough|e11b22|=|w|=|w|band w
Millwall|001d5e|=|w|=|w
Norwich|fff200|=|00a650|=|00a650
Oxford|fff200|=|002147|002147|002147
Portsmouth|001489|=|w|d71920|w
Preston|w|=|001e62|=|001e62
QPR|1d5ba4|=|w|w|w|rings w
Sheffield United|ee2737|=|k|k|w|stripes w
Sheffield Weds|0e52a0|=|k|k|w|stripes w
Stoke|e03a3e|=|w|w|w|stripes w
Swansea|w|=|=|=|k
Watford|fbee23|=|k|=|k
West Brom|122f67|=|w|=|w|stripes w
Wrexham|d5001c|=|w|=|w
Barnsley|d71921|=|w|=|w
Blackpool|f68712|=|w|=|w
Bolton|w|=|132c57|=|132c57
Bradford|7b1f32|=|k|k|f9a01b|stripes f9a01b
Huddersfield|0e63ad|=|w|=|w|stripes w
Luton|f78f1e|=|002e62|=|002e62
Plymouth|00693c|=|w|=|w
Reading|004494|=|=|=|w|rings w
Rotherham|ed1b24|w|w|=|w
Wigan|1d59af|=|=|=|w|stripes w

Bayern Munich|dc052d|=|=|=|w
Dortmund|fde100|=|k|=|k
Ein Frankfurt|k|=|k|k|e1000f|stripes e1000f
FC Koln|w|=|=|=|ed1c24
Hamburg|w|=|e4002b|0a3f86|0a3f86
Hannover|e2001a|=|k|=|k
Heidenheim|e2001a|=|003b79|=|003b79
Hertha|005ca9|=|=|=|w|stripes w
Hoffenheim|1961b5|=|=|=|w
Kaiserslautern|e31b23|=|=|=|w
Leverkusen|e32221|=|k|=|k
M'gladbach|w|=|=|=|k
Mainz|c3141e|=|w|=|w
RB Leipzig|w|=|dd0741|=|dd0741
Schalke 04|004d9d|=|w|=|w
St Pauli|5e3a2a|=|=|=|w
Stuttgart|w|=|=|=|e32219|band e32219
Union Berlin|d4011d|=|w|=|w
Werder Bremen|1d9053|=|w|=|w
Wolfsburg|65b32e|=|w|=|w

Alaves|0761af|=|=|=|w|stripes w
Ath Bilbao|ee2523|=|k|k|w|stripes w
Ath Madrid|cb3524|=|272e61|=|w|stripes w
Barcelona|004d98|=|=|=|edbb00|stripes a50044
Betis|00954c|=|w|=|w|stripes w
Cadiz|fde607|=|0045a7|=|0045a7
Celta|8ac3ee|=|w|=|w
Elche|w|=|=|=|05642c|band 05642c
Espanol|007fc8|=|=|=|w|stripes w
Getafe|005999|=|=|=|w
Girona|cd2534|=|=|=|w|stripes w
La Coruna|1b5faa|=|=|=|w|stripes w
Las Palmas|ffe400|=|07529e|07529e|07529e
Levante|005ca5|=|=|=|b4053f|stripes b4053f
Mallorca|e20613|=|k|k|k
Osasuna|d91a21|=|0a346f|0a346f|0a346f
Oviedo|0b4ea2|=|w|=|w
Real Madrid|w|=|=|=|1b2a4a
Sevilla|w|=|=|=|d81920
Sociedad|0067b1|=|w|=|w|stripes w
Sp Gijon|d6001c|=|1c3f94|=|w|stripes w
Valencia|w|=|k|=|k
Valladolid|921b88|=|w|=|w|stripes w
Vallecano|w|=|=|=|e53027|sash e53027
Villarreal|ffe667|=|=|=|005187
Zaragoza|w|=|1c4c9c|=|1c4c9c

Atalanta|1e71b8|=|k|k|w|stripes k
Bari|w|=|=|=|d6001c
Bologna|a21c26|=|w|1a2f48|w|stripes 1a2f48
Cagliari|b01028|=|002350|002350|w|halves 002350
Como|0b4da2|=|=|=|w
Cremonese|8e9093|=|=|=|da291c|stripes da291c
Empoli|00579c|=|=|=|w
Fiorentina|482e92|=|=|=|w
Genoa|a6192e|=|041e42|041e42|w|halves 041e42
Inter|0a3a94|=|k|k|w|stripes k
Juventus|k|=|w|w|w|stripes w
Lazio|87d8f7|=|w|=|w
Lecce|ffed00|=|1c3f94|=|e4002b|stripes e4002b
Milan|db0a16|=|w|k|k|stripes k
Monza|ee0e36|=|=|=|w
Napoli|12a0d7|=|w|=|w
Palermo|f6b0cb|=|k|k|k
Parma|w|=|=|=|k
Pisa|0a2f6b|=|k|k|w|stripes k
Roma|8e1f2f|=|=|=|f0bc42
Salernitana|8a1538|=|=|=|w
Sampdoria|1b5497|=|w|=|w|band w
Sassuolo|00a752|=|k|k|k|stripes k
Spezia|w|=|k|=|k
Torino|7b1e2e|=|w|k|w
Udinese|k|=|k|k|w|stripes w
Venezia|k|=|=|=|e87722
Verona|1b3f8b|=|=|=|ffe74a

Angers|k|=|k|k|w|stripes w
Auxerre|w|=|=|=|0056a4
Bastia|0050a0|=|=|=|w
Brest|ed1c24|=|w|=|w
Le Havre|79bde9|=|172b4d|=|172b4d
Lens|ffe600|=|e4002b|=|e4002b|stripes e4002b
Lille|e01e13|=|20325f|=|20325f
Lorient|f58113|=|k|=|k
Lyon|w|=|=|=|1b3e8c
Marseille|w|=|=|=|2faee0
Metz|7e1a3a|=|w|=|w
Monaco|w|=|e51b22|=|e51b22|slant e51b22
Montpellier|1b3a78|=|=|=|f5822a
Nantes|fcd405|=|=|=|00834e
Nice|e30613|=|k|k|k|stripes k
Paris SG|10284a|=|=|=|da291c|column da291c
Reims|ee2223|w|w|=|w
Rennes|e13327|=|k|=|k
St Etienne|00854a|=|w|=|w
Strasbourg|009fe3|=|w|=|w
Toulouse|5f259f|=|=|=|w

AZ Alkmaar|db0021|=|w|w|w
Ajax|w|=|=|=|d2122e|column d2122e
Feyenoord|e4002b|=|k|k|w|halves w
Heerenveen|0e5faa|=|w|=|w|stripes w
PSV Eindhoven|ed1c24|=|k|=|w|stripes w
Sparta Rotterdam|e4002b|=|k|k|w|stripes w
Twente|e4002b|=|=|=|w
Benfica|d5001f|=|w|=|w
Guimaraes|w|=|=|=|k
Porto|00428c|=|=|=|w|stripes w
Rio Ave|00854a|=|w|=|w|stripes w
Sp Braga|db0028|w|w|=|w
Sp Lisbon|008057|=|k|=|w|rings w
Antwerp|d5001c|=|w|=|w
Anderlecht|5a2d8c|=|=|=|w
Club Brugge|0067b1|=|k|k|w|stripes k
Genk|1d4f9f|=|=|=|w
Gent|0a4c9a|=|=|=|w
St. Gilloise|ffdd00|=|0b4da2|=|0b4da2
Standard|d5001c|=|=|=|w
Aberdeen|e2001a|=|=|=|w
Celtic|018749|=|w|w|w|rings w
Dundee|0b1b45|=|w|=|w
Dundee United|f58220|=|k|=|k
Hearts|821433|=|w|=|w
Hibernian|00693c|w|w|=|w
Kilmarnock|1d4f9f|=|=|=|w|stripes w
Motherwell|fdb913|=|7b1e3a|=|7b1e3a|band 7b1e3a
Rangers|1b458f|=|w|k|w
St Johnstone|1d4f9f|=|w|=|w
St Mirren|k|=|k|k|w|stripes w
Besiktas|k|=|k|k|w|stripes w
Fenerbahce|ffed00|=|163962|=|163962|stripes 163962
Galatasaray|fdb912|a90432|a90432|=|a90432|halves a90432
Trabzonspor|8a1538|=|=|=|61b5e5|stripes 61b5e5
AEK|ffd200|=|k|=|k
Aris|ffd200|=|k|=|k
Olympiakos|da0812|=|w|=|w|stripes w
PAOK|k|=|k|k|w|stripes w
Panathinaikos|007a3d|=|=|=|w

Athletico-PR|d5001c|=|k|k|k|stripes k
Atlético-MG|k|=|k|w|w|stripes w
Bahia|w|=|0057a8|=|0057a8
Botafogo|k|=|k|k|w|stripes w
Corinthians|w|=|k|=|k
Cruzeiro|003a94|=|w|=|w
Flamengo|c52613|=|w|k|w|rings k
Fluminense|870a28|=|w|w|w|stripes 00613c
Grêmio|0d80bf|=|k|w|w|stripes k
Internacional|e5050f|=|w|w|w
Palmeiras|006437|=|w|=|w
Santos|w|=|=|=|k
Sport Recife|d5001c|=|k|k|k|rings k
São Paulo|w|=|=|=|k|band c8102e
Vasco da Gama|k|=|=|=|w|sash w
Argentinos Juniors|d5001c|=|=|w|w
Boca Juniors|103f79|=|=|=|f3b229|band f3b229
Estudiantes de La Plata|d5001c|=|k|k|w|stripes w
Huracán|w|=|=|=|d5001c
Independiente|e30613|=|=|=|w
Lanús|6e1a2b|=|=|=|w
Newell's Old Boys|c8102e|=|k|k|w|halves k
Racing Club|6cace4|=|0b1b45|w|w|stripes w
River Plate|w|=|k|=|k|sash e30613
Rosario Central|0b3c8c|=|=|=|ffd200|stripes ffd200
San Lorenzo|0b3c8c|=|w|=|w|stripes c8102e
Inter Miami CF|f7b5cd|=|=|=|k
LAFC|k|=|=|=|c39e6d
Al Ahli|00854a|=|w|=|w
Al Hilal|0057b7|=|w|=|w
Al Ittihad|ffd200|=|k|=|k|stripes k
Al Nassr|ffd200|=|0b3c8c|=|0b3c8c
Enyimba|1d4f9f|=|=|=|w
Rangers International|d5001c|=|w|=|w
Kaizer Chiefs|ffb81c|=|k|=|k
Mamelodi Sundowns|ffe400|=|0050a0|w|0050a0
Orlando Pirates|k|=|=|=|w

Algeria|w|=|=|=|006233
Argentina|w|=|k|=|k|stripes 75aadb
Australia|ffcd00|=|00843d|w|00843d
Austria|d5001c|=|w|=|w
Belgium|c8102e|=|=|=|ffd200
Brazil|ffdc02|=|193fa0|w|009739
Cameroon|007a5e|=|ce1126|fcd116|fcd116
Canada|d5001c|=|=|=|w
Chile|d52b1e|=|0039a6|w|w
Colombia|fcd116|=|003893|ce1126|003893
Croatia|w|=|w|1d4f9f|d5001c|checks d5001c
Czechia|d7141a|=|w|11457e|w
Denmark|c8102e|=|w|=|w
Egypt|ce1126|=|w|k|w
England|w|=|0b1f4b|=|0b1f4b
Finland|w|=|=|=|002f6c
France|1b2d5c|=|w|e4002b|w
Germany|w|=|k|=|k
Ghana|w|=|=|=|k
Greece|w|=|=|=|0d5eaf
Hungary|cd2a3e|=|w|436f4d|w
Iceland|02529c|=|=|=|w
Italy|0b58a8|=|w|=|w
Ivory Coast|ff8200|=|w|009a44|w
Japan|0b1f8c|=|=|=|w
Mexico|006847|=|w|c8102e|w
Morocco|c1272d|=|006233|=|006233
Netherlands|f36c21|=|=|=|w
Nigeria|008751|=|=|=|w
Northern Ireland|00693c|=|w|=|w
Norway|ba0c2f|=|w|00205b|w
Poland|w|=|d5001c|=|d5001c
Portugal|b3122a|=|046a38|=|046a38
Republic of Ireland|00845a|=|w|=|w
Romania|ffd500|=|=|=|002b7f
Scotland|0b1f4b|=|w|=|w
Senegal|w|=|=|=|00853f
Serbia|c8102e|=|=|w|w
South Africa|ffb81c|=|007749|=|007749
Spain|c60b1e|=|0b1f4b|0b1f4b|ffc400
Sweden|ffcd00|=|005293|=|005293
Switzerland|d5001c|=|w|=|w
Türkiye|d5001c|=|=|=|w
Ukraine|ffd500|=|005bbb|=|005bbb
Uruguay|7bafd4|=|k|k|w
Wales|c8102e|=|=|=|00693c
"""


def _colour(word, shirt):
    return shirt if word == "=" else {"w": "#ffffff", "k": "#111111"}.get(word, "#" + word)


def _read():
    out = {}
    for line in filter(None, LINES.split("\n")):
        name, first, *rest = line.split("|")
        shirt = _colour(first, None)
        sleeve, shorts, socks, trim = (_colour(w, shirt) for w in rest[:4])
        look, second = (rest[4].split() + [None])[:2] if len(rest) > 4 else (None, None)
        out[name] = {"shirt": shirt, "sleeve": sleeve, "shorts": shorts, "socks": socks, "trim": trim, "look": look, "second": second and _colour(second, shirt)}
    return out


HOME = _read()

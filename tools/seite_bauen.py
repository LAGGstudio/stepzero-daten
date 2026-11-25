"""Schreibt ausgabe/index.html: Stand, Zahlen je Art und Land, Adressen, Lizenzhinweis."""
import html, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from orte import ART_NAMEN, LAENDER  # noqa: E402

ADRESSE = 'https://laggstudio.github.io/stepzero-daten/'
REPO = 'https://github.com/LAGGstudio/stepzero-daten'
TITEL = {'garten': 'Gemeinschaftsgärten', 'fairteiler': 'Fairteiler', 'verschenkbox': 'Verschenkboxen',
         'buecherschrank': 'Bücherschränke', 'repaircafe': 'Repair-Cafés',
         'trinkbrunnen': 'Trinkbrunnen', 'refill': 'Refill-Stationen', 'markt': 'Märkte'}


def main():
    ordner = sys.argv[1] if len(sys.argv) > 1 else 'ausgabe'
    daten = {}
    for land in LAENDER:
        with open(os.path.join(ordner, land + '.json'), encoding='utf-8') as d:
            daten[land] = json.load(d)
    kopf = ''.join('<th>%s</th>' % l.upper() for l in LAENDER)
    zeilen = ''.join('<tr><td>%s</td>%s</tr>' % (TITEL[k], ''.join(
        '<td>%d</td>' % sum(1 for e in daten[l]['eintraege'] if e['k'] == k) for l in LAENDER)) for k in ART_NAMEN)
    summe = ''.join('<td><b>%d</b></td>' % len(daten[l]['eintraege']) for l in LAENDER)
    stand = ''.join('<li>%s: Stand %s, <a href="%s%s.json">%s%s.json</a> (%d Byte)</li>' % (
        l.upper(), html.escape(daten[l]['stand']), ADRESSE, l, ADRESSE, l,
        os.path.getsize(os.path.join(ordner, l + '.json'))) for l in LAENDER)
    # Runde 58: die Dateien v2 (nur für die neue App) mit ihren Quellen und den Fairteilern von
    # foodsharing, falls der Schalter an ist und der Abruf klappte.
    v2 = ''
    if all(os.path.exists(os.path.join(ordner, 'v2', l + '.json')) for l in LAENDER):
        zeilen2, quellen2 = [], {}
        for l in LAENDER:
            with open(os.path.join(ordner, 'v2', l + '.json'), encoding='utf-8') as d:
                d2 = json.load(d)
            n_fs = sum(1 for e in d2['eintraege'] if str(e['id']).startswith('fs'))
            for q in d2['quellen']:
                quellen2[q['link']] = q
            zeilen2.append('<li>%s: <a href="%sv2/%s.json">%sv2/%s.json</a> (%d Einträge, davon %d von foodsharing)</li>'
                           % (l.upper(), ADRESSE, l, ADRESSE, l, len(d2['eintraege']), n_fs))
        nennung = ''.join('<li><a href="%s">%s</a>, <a href="%s">%s</a></li>' % (
            html.escape(q['link']), html.escape(q['text']['de']), html.escape(q['lizenz_link']),
            html.escape(q['lizenz'])) for q in quellen2.values())
        v2 = ('<h2>Version 2</h2><p>Für die App ab der Version, die die Quellen aus der Datei zeigt; '
              'mit der Liste <code>quellen</code> in der Datei.</p><ul>%s</ul><p>Quellen:</p><ul>%s</ul>'
              % (''.join(zeilen2), nennung))
    seite = '''<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Step Zero Daten</title>
<style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem;color:#23301F;background:#FBF5E8}
table{border-collapse:collapse}td,th{border-bottom:1px solid #EDE3CC;padding:.3rem .8rem;text-align:right}td:first-child,th:first-child{text-align:left}</style></head>
<body><h1>Step Zero: Orte in deiner Nähe</h1>
<p>Wöchentlich aus OpenStreetMap geholte Orte für die App Step Zero (DE, AT, CH),
gleiche Orte zusammengeführt (eigene Namen unter 200 m, allgemeine wie „Brunnen“ unter 30 m). Quelle und Ablauf: <a href="%s">%s</a>.</p>
<ul>%s</ul>
<table><tr><th>Art</th>%s</tr>%s<tr><td><b>Zusammen</b></td>%s</tr></table>
<p>Daten © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap-Mitwirkende</a>,
verfügbar unter der <a href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License (ODbL) 1.0</a>.</p>
%s
</body></html>
''' % (REPO, REPO, stand, kopf, zeilen, summe, v2)
    with open(os.path.join(ordner, 'index.html'), 'w', encoding='utf-8') as d:
        d.write(seite)
    print('index.html geschrieben')


if __name__ == '__main__':
    main()

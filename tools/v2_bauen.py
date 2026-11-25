"""Baut die Dateien v2 (Runde 58): ausgabe/v2/<land>.json aus den geprüften Dateien v1
(ausgabe/<land>.json) und, wenn `foodsharing_aktiv` in konfiguration.json an ist, den
Fairteilern von foodsharing (tools/foodsharing.py, ein Abruf je Lauf).

v2 lädt nur die App ab der Version mit dieser Änderung; sie zeigt die Liste `quellen` der Datei
im Tab Lokal statt der fest eingebauten Zeile „© OpenStreetMap-Mitwirkende“. Ältere Apps laden
weiter v1 und zeigen nur diese feste Zeile, darum bleibt v1 ohne foodsharing-Daten
(tools/pruefe_orte.py prüft das).

  python3 tools/v2_bauen.py ausgabe [konfiguration.json]

Schlägt der Abruf bei foodsharing fehl, entsteht v2 ohne foodsharing (mit den OSM-Fairteilern
wie in v1), eine Warnung steht im Protokoll, und der Lauf geht weiter: v1 für alle älteren Apps
hängt nie an foodsharing.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from orte import LAENDER, LIZENZ  # noqa: E402
import foodsharing  # noqa: E402

WURZEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
KONFIGURATION = os.path.join(WURZEL, 'konfiguration.json')
VERSION = 2
ORDNER = 'v2'

OSM_QUELLE = {
    'text': {'de': '© OpenStreetMap-Mitwirkende', 'en': '© OpenStreetMap contributors'},
    'link': 'https://www.openstreetmap.org/copyright',
    'lizenz': 'ODbL 1.0',
    'lizenz_link': 'https://opendatacommons.org/licenses/odbl/1-0/',
}


def konfiguration(pfad=KONFIGURATION):
    """{'foodsharing_aktiv': bool}; fehlt die Datei oder der Schalter, ist er aus."""
    if not os.path.exists(pfad):
        return {'foodsharing_aktiv': False}
    with open(pfad, encoding='utf-8') as d:
        k = json.load(d)
    if not isinstance(k, dict) or not isinstance(k.get('foodsharing_aktiv', False), bool):
        raise SystemExit('%s: foodsharing_aktiv muss true oder false sein' % pfad)
    return {'foodsharing_aktiv': k.get('foodsharing_aktiv', False)}


def datei(v1, fs):
    """Die Datei v2 eines Lands aus seiner Datei v1 und seinen Fairteilern von foodsharing
    (leer, wenn aus oder gescheitert) → (Datei, ersetzte OSM-Fairteiler)."""
    eintraege, ersetzt = foodsharing.zusammenfuehren(v1['eintraege'], fs)
    quellen = [OSM_QUELLE] + ([foodsharing.QUELLE] if fs else [])
    return {'version': VERSION, 'stand': v1['stand'], 'lizenz': v1['lizenz'], 'quellen': quellen,
            'eintraege': eintraege}, ersetzt


def bauen(ordner, konf=None, holen=foodsharing.holen):
    """Schreibt ordner/v2/<land>.json; liefert die Zeilen fürs Protokoll. holen ist für Tests
    austauschbar (wird bei ausgeschaltetem Schalter nie aufgerufen)."""
    konf = konf or konfiguration()
    zeilen, fs = [], {}
    if konf['foodsharing_aktiv']:
        try:
            fs, zahlen = foodsharing.eintraege(holen())
            if zahlen['gueltig'] < foodsharing.MINDESTENS:
                raise foodsharing.Gescheitert('nur %d gültige Einträge (mindestens %d)'
                                              % (zahlen['gueltig'], foodsharing.MINDESTENS))
            zeilen.append('foodsharing: %d in der Antwort, %d ungültig, DE %d, AT %d (davon %d in beiden), '
                          'CH %d und %d außerhalb weggelassen, %d ohne Namen' % (
                              zahlen['roh'], zahlen['ungueltig'], len(fs['de']), len(fs['at']), zahlen['beide'],
                              zahlen['ch'], zahlen['ausserhalb'], zahlen['ohne_name']))
        except foodsharing.Gescheitert as e:
            fs = {}
            zeilen.append('::warning::foodsharing: %s; v2 ohne foodsharing (OSM-Fairteiler wie in v1)' % e)
    else:
        zeilen.append('foodsharing: aus (konfiguration.json), kein Abruf')
    os.makedirs(os.path.join(ordner, ORDNER), exist_ok=True)
    for land in LAENDER:
        with open(os.path.join(ordner, land + '.json'), encoding='utf-8') as d:
            v1 = json.load(d)
        if v1.get('lizenz') != LIZENZ:
            raise SystemExit('%s: v1 ohne die Lizenz von tools/orte.py' % land)
        neu, ersetzt = datei(v1, fs.get(land, []))
        with open(os.path.join(ordner, ORDNER, land + '.json'), 'w', encoding='utf-8') as d:
            json.dump(neu, d, ensure_ascii=False, separators=(',', ':'))
        zeilen.append('%s: v2 %d Einträge (v1 %d), foodsharing %d, ersetzte OSM-Fairteiler %d'
                      % (land, len(neu['eintraege']), len(v1['eintraege']), len(fs.get(land, [])), ersetzt))
    return zeilen


def main():
    ordner = sys.argv[1] if len(sys.argv) > 1 else 'ausgabe'
    konf = konfiguration(sys.argv[2]) if len(sys.argv) > 2 else konfiguration()
    print('\n'.join(bauen(ordner, konf)))


if __name__ == '__main__':
    main()

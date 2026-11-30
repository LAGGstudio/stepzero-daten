"""Holt die Orte je Land (DE, AT, CH) aus OpenStreetMap und schreibt
ausgabe/<land>.json (kompakt), doppelte Einträge zusammengeführt.

Quelle ist der tägliche Länderauszug (tools/geofabrik.py, braucht pyosmium:
`pip install osmium`): zuerst Geofabrik, für DE danach der Spiegel der GWDG
(seit Runde 59). Der Rückfall auf Overpass ist seit Runde 54 ganz entfernt:
Der letzte Server dafür lieferte am 21.11.2026 Daten, die vier bis sechs
Monate alt waren (README, „Wiederholung“).

Seit Runde 59 (Marcels Entscheidungen 3 und 4, 30.11.2026) steht jedes Land
für sich: Scheitern alle Quellen eines Lands, bleibt dessen zuletzt
veröffentlichte Datei v1 (von GitHub Pages, Byte für Byte), solange ihr
Stand höchstens BEHALTEN_HOECHSTENS_TAGE alt ist; die anderen Länder laufen
weiter. Ist sie älter (oder nicht zu holen), endet der Lauf mit Exit-Code 1,
nachdem alle Länder versucht wurden; nichts wird veröffentlicht, online
bleibt der alte Stand. Ein Land vom Spiegel oder behalten: eine Warnung
(`::warning::`), der Lauf bleibt grün; Quelle je Land in stand.json.

  python3 tools/hole_orte.py [ausgabe] [de at ch]
"""
import collections, datetime, http.client, json, os, re, sys, time, traceback, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from orte import ART_NAMEN, LAENDER, LIZENZ, USER_AGENT, doppelte_zusammenfuehren, eintrag  # noqa: E402

# Woher jedes Land in diesem Lauf kam, für das Protokoll und stand.json:
# 'geofabrik', 'gwdg' (Spiegel, nur DE) oder 'behalten' (die veröffentlichte
# Datei blieb; seit Runde 59). Bis Runde 54 auch 'overpass (<Server>)'.
genutzt = {}

# Runde 59, Marcels Entscheidung (30.11.2026): Eine veröffentlichte Datei
# bleibt höchstens so viele Tage nach ihrem Stand. Die App selbst kennt keine
# Grenze für veraltete Orte (OrteStand.veraltet in lib/data/orte_laden.dart
# regelt mit orteHaltbar = 7 Tage nur, wann sie neu lädt, und zeigt immer
# „Stand: <Datum>“); maßgeblich ist der Wächter im Link-Check der App
# (ORTE_HOECHSTENS_TAGE = 14 in tools/link_check.py meldet ältere Orte), mit
# einem Tag Abstand darunter.
BEHALTEN_HOECHSTENS_TAGE = 13
# Die veröffentlichte Fassung (der Workflow setzt ORTE_VEROEFFENTLICHT).
VEROEFFENTLICHT = 'https://laggstudio.github.io/stepzero-daten'


class NichtBehalten(Exception):
    """Die veröffentlichte Datei eines Lands bleibt nicht (zu alt, nicht da,
    nicht lesbar): das Land ist gescheitert."""


def holen(land):
    """Der Auszug des Lands von der ersten Quelle, die ihn vollständig
    liefert (geofabrik.QUELLEN: Geofabrik, für DE danach der Spiegel der
    GWDG); scheitern alle, geofabrik.Gescheitert der letzten Quelle."""
    import geofabrik
    letzter = None
    for kuerzel, name, url in geofabrik.QUELLEN[land]:
        try:
            roh = geofabrik.holen(land, url=url, name=name)
        except geofabrik.Gescheitert as fehler:
            print('%s: Quelle %s %s: %s' % (land, kuerzel, 'gesperrt' if fehler.sperre else 'gescheitert', fehler),
                  file=sys.stderr)
            letzter = fehler
            continue
        genutzt[land] = kuerzel
        return roh
    raise letzter or geofabrik.Gescheitert('%s: keine Quelle' % land)


def veroeffentlicht_laden(url):
    """Die Datei, wie sie auf GitHub Pages liegt (Byte); 404 und andere Fehler
    als urllib-Fehler."""
    anfrage = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(anfrage, timeout=60) as a:
        return a.read()


def behalten(land, basis, heute, laden=veroeffentlicht_laden):
    """Die veröffentlichte Datei v1 des Lands (Byte, Daten), wenn ihr Stand
    höchstens BEHALTEN_HOECHSTENS_TAGE vor `heute` liegt; sonst NichtBehalten."""
    url = basis.rstrip('/') + '/' + land + '.json'
    try:
        roh = laden(url)
        daten = json.loads(roh.decode('utf-8'))
    except (OSError, ValueError, http.client.HTTPException) as fehler:
        raise NichtBehalten('veröffentlichte Datei %s nicht zu holen oder nicht lesbar: %s' % (url, fehler))
    stand = daten.get('stand') if isinstance(daten, dict) else None
    if not (isinstance(stand, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', stand)):
        raise NichtBehalten('veröffentlichte Datei %s ohne Stand' % url)
    alter = (heute - datetime.date.fromisoformat(stand)).days
    if alter > BEHALTEN_HOECHSTENS_TAGE:
        raise NichtBehalten('veröffentlichte Datei hat Stand %s, %d Tage alt (höchstens %d)'
                            % (stand, alter, BEHALTEN_HOECHSTENS_TAGE))
    return roh, daten


def umwandeln(roh, land=''):
    """Ergebnis von geofabrik.elemente (im Format, das früher Overpass mit
    `out center tags` lieferte) → (Datei, Anzahl zusammengeführter je Art).
    Ohne Datenstand bricht es ab (seit dem 12.11.2026, Audit 11.5); vorher
    setzte es das heutige Datum ein."""
    stand = (roh.get('osm3s', {}).get('timestamp_osm_base') or '')[:10]
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', stand):
        raise SystemExit('%s: ohne Datenstand (Zeitstempel des Auszugs), '
                         'nichts geschrieben' % (land or '?'))
    gesehen, eintraege = set(), []
    for element in roh.get('elements', []):
        e = eintrag(element)
        if e and e['id'] not in gesehen:
            gesehen.add(e['id'])
            eintraege.append(e)
    eintraege.sort(key=lambda e: (e['k'], e['id']))
    eintraege, zusammengefuehrt = doppelte_zusammenfuehren(eintraege)
    return {'stand': stand, 'lizenz': LIZENZ, 'eintraege': eintraege}, zusammengefuehrt


def zusammenfassung(land, daten, zusammengefuehrt):
    """Zeilen für das Protokoll: je Art die Anzahl und wie viele zusammengeführt."""
    zeilen = []
    for k in ART_NAMEN:
        n = sum(1 for e in daten['eintraege'] if e['k'] == k)
        zeilen.append('%s:   %-15s %6d  (%d zusammengeführt)' % (land, k, n, zusammengefuehrt.get(k, 0)))
    zeilen.append('%s:   %-15s %6d  (%d zusammengeführt)'
                  % (land, 'zusammen', len(daten['eintraege']), sum(zusammengefuehrt.values())))
    return zeilen


def maerkte_zaehlen(roh, daten):
    """Runde 54, Block B: Marktplätze im Auszug (amenity=marketplace, ohne
    access=private/no und Aufgegebenes, das schon geofabrik.elemente
    weglässt), davon mit Name und mit Öffnungszeiten; aufgenommen (mit Name
    oder Öffnungszeiten, nach dem Zusammenführen) und davon mit lesbaren
    Öffnungszeiten; dazu die häufigsten nicht lesbaren Angaben."""
    roh_maerkte = [el.get('tags') or {} for el in roh.get('elements', [])
                   if (el.get('tags') or {}).get('amenity') == 'marketplace']
    maerkte = [e for e in daten['eintraege'] if e['k'] == 'markt']
    mit_oeffnung = [e for e in maerkte if 'oeffnung' in e]
    return {
        'gesamt': len(roh_maerkte),
        'mit_name': sum(1 for t in roh_maerkte if t.get('name')),
        'mit_oeffnung': sum(1 for t in roh_maerkte if t.get('opening_hours')),
        'aufgenommen': len(maerkte),
        'aufgenommen_mit_oeffnung': len(mit_oeffnung),
        'lesbar': sum(1 for e in mit_oeffnung if 'zeiten' in e),
        'nicht_lesbar': collections.Counter(e['oeffnung'] for e in mit_oeffnung if 'zeiten' not in e).most_common(10),
    }


def maerkte_zeilen(land, z):
    """Die Zahlen aus maerkte_zaehlen fürs Protokoll."""
    anteil = 100 * z['lesbar'] / z['aufgenommen_mit_oeffnung'] if z['aufgenommen_mit_oeffnung'] else 0
    zeilen = ['%s: Märkte im Auszug %d, mit Name %d, mit Öffnungszeiten %d; aufgenommen %d, davon mit '
              'Öffnungszeiten %d, lesbar %d (%.0f %%)'
              % (land, z['gesamt'], z['mit_name'], z['mit_oeffnung'], z['aufgenommen'],
                 z['aufgenommen_mit_oeffnung'], z['lesbar'], anteil)]
    for text, n in z['nicht_lesbar']:
        zeilen.append('%s:   nicht lesbar %4d× %s' % (land, n, text[:120]))
    return zeilen


def main(heute=None):
    ziel = sys.argv[1] if len(sys.argv) > 1 else 'ausgabe'
    laender = sys.argv[2:] or list(LAENDER)
    heute = heute or datetime.datetime.now(datetime.timezone.utc).date()
    basis = os.environ.get('ORTE_VEROEFFENTLICHT') or VEROEFFENTLICHT
    os.makedirs(ziel, exist_ok=True)
    gescheitert = []
    for land in laender:
        anfang = time.time()
        try:
            roh = holen(land)
            daten, zusammengefuehrt = umwandeln(roh, land)
        except (Exception, SystemExit) as fehler:
            # Runde 59: Ein Land hält die anderen nicht mehr auf.
            genutzt.pop(land, None)
            if not isinstance(fehler, SystemExit):
                traceback.print_exc()
            print('%s: kein Auszug (%s)' % (land, fehler), file=sys.stderr)
            try:
                inhalt, alt = behalten(land, basis, heute)
            except NichtBehalten as nein:
                print('::error::%s: kein Auszug, und die veröffentlichte Datei bleibt nicht: %s' % (land, nein))
                gescheitert.append(land)
                continue
            with open(os.path.join(ziel, land + '.json'), 'wb') as f:
                f.write(inhalt)
            genutzt[land] = 'behalten'
            print('::warning::%s: kein Auszug; die veröffentlichte Datei bleibt (Stand %s, %d Tage alt, '
                  'höchstens %d; %d Einträge)'
                  % (land, alt['stand'], (heute - datetime.date.fromisoformat(alt['stand'])).days,
                     BEHALTEN_HOECHSTENS_TAGE, len(alt.get('eintraege') or [])))
            continue
        with open(os.path.join(ziel, land + '.json'), 'w', encoding='utf-8') as f:
            json.dump(daten, f, ensure_ascii=False, separators=(',', ':'))
        if genutzt.get(land) != 'geofabrik':
            print('::warning::%s: Auszug von der Quelle %s, nicht von Geofabrik' % (land, genutzt.get(land, '?')))
        print('%s: %d Einträge, Stand %s, Quelle %s, %.0f s'
              % (land, len(daten['eintraege']), daten['stand'], genutzt.get(land, '?'), time.time() - anfang))
        print('\n'.join(zusammenfassung(land, daten, zusammengefuehrt)))
        print('\n'.join(maerkte_zeilen(land, maerkte_zaehlen(roh, daten))))
    print('Quellen: %s' % ', '.join('%s %s' % (land, 'GESCHEITERT' if land in gescheitert else genutzt.get(land, '?'))
                                    for land in laender))
    if gescheitert:
        raise SystemExit('Gescheitert: %s; nichts wird veröffentlicht, online bleibt der alte Stand'
                         % ', '.join(gescheitert))
    # Woher jedes Land kam, für stand.json (tools/stand.py); nicht in den
    # Ordner mit den veröffentlichten Dateien.
    if os.environ.get('ORTE_QUELLEN_DATEI'):
        with open(os.environ['ORTE_QUELLEN_DATEI'], 'w', encoding='utf-8') as f:
            json.dump({land: genutzt.get(land, '?') for land in laender}, f, ensure_ascii=False)


if __name__ == '__main__':
    main()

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
Stand höchstens BEHALTEN_HOECHSTENS_TAGE alt ist ('behalten'; v2 entsteht
daraus neu); die anderen Länder laufen weiter. Ein Land vom Spiegel oder
behalten: eine Warnung (`::warning::`), der Lauf bleibt grün; Quelle je Land
in stand.json.

Seit Runde 59b (Marcels Punkt 3): nie rückwärts. Jeder Lauf liest vorab die
veröffentlichte Datei v1 jedes Lands, das er holt; liefert eine Quelle einen
älteren Datenstand als sie, gilt die Quelle als gescheitert (weiter zum
Spiegel oder zum Behalten). Gleicher Stand gilt.

Seit Runde 59b (Marcels Punkt 2): Nennt ORTE_NUR Länder (der Nachholer
dienstags und donnerstags), holt der Lauf nur diese; die übrigen bleiben, v1
und v2 Byte für Byte wie online ('unveraendert').

Seit Runde 59b (Marcels Punkt 1, 30.11.2026): Ist die veröffentlichte Datei
älter, bleibt das Land trotzdem, v1 und v2 Byte für Byte wie online
('zu_alt'); die frischen Länder werden veröffentlicht, und erst danach macht
der Job `zu_alt` im Workflow den Lauf rot. Exit-Code 1 (nichts wird
veröffentlicht) nur noch, wenn die veröffentlichte Datei eines Lands gar
nicht zu holen ist: Ohne sie fehlte das Land nach dem Veröffentlichen auf
GitHub Pages ganz.

  python3 tools/hole_orte.py [ausgabe] [de at ch]
"""
import collections, datetime, http.client, json, os, re, sys, time, traceback, urllib.error, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from orte import ART_NAMEN, LAENDER, LIZENZ, USER_AGENT, doppelte_zusammenfuehren, eintrag  # noqa: E402

# Woher jedes Land in diesem Lauf kam, für das Protokoll und stand.json:
# 'geofabrik', 'gwdg' (Spiegel, nur DE), 'behalten' (die veröffentlichte
# Datei blieb; seit Runde 59), 'zu_alt' (blieb, obwohl älter als
# BEHALTEN_HOECHSTENS_TAGE, v1 und v2 wie online; seit Runde 59b) oder
# 'unveraendert' (der Nachholer holte es nicht, v1 und v2 wie online; seit
# Runde 59b, stand.py setzt dafür die Quelle aus der letzten stand.json).
# Bis Runde 54 auch 'overpass (<Server>)'.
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
    """Die veröffentlichte Datei eines Lands ist nicht zu haben (nicht da,
    nicht lesbar, ohne Stand): das Land ist gescheitert, und nichts darf
    veröffentlicht werden (es fehlte sonst online)."""


def nur_lesen(text, laender):
    """ORTE_NUR („at,ch“, vom Nachholer, Runde 59b) → die Länder, die neu geholt
    werden; leer heißt alle. Unbekannte Länder: SystemExit."""
    nur = [teil.strip() for teil in (text or '').split(',') if teil.strip()]
    falsch = [land for land in nur if land not in laender]
    if falsch:
        raise SystemExit('ORTE_NUR nennt unbekannte Länder: %s' % ', '.join(falsch))
    return nur or list(laender)


def holen(land, nicht_vor=None):
    """Der Auszug des Lands von der ersten Quelle, die ihn vollständig
    liefert (geofabrik.QUELLEN: Geofabrik, für DE danach der Spiegel der
    GWDG); scheitern alle, geofabrik.Gescheitert der letzten Quelle.
    `nicht_vor` (Stand der veröffentlichten Datei, „2026-11-29“): ein älterer
    Datenstand der Quelle zählt als gescheitert (Runde 59b, nie rückwärts)."""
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
        stand = ((roh.get('osm3s') or {}).get('timestamp_osm_base') or '')[:10]
        if nicht_vor and re.fullmatch(r'\d{4}-\d{2}-\d{2}', stand) and stand < nicht_vor:
            print('%s: Quelle %s gescheitert: Datenstand %s ist älter als der veröffentlichte (%s), nie rückwärts'
                  % (land, kuerzel, stand, nicht_vor), file=sys.stderr)
            letzter = geofabrik.Gescheitert('%s: Auszug von %s älter als veröffentlicht (%s < %s)'
                                            % (land, name, stand, nicht_vor))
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
    """Die veröffentlichte Datei v1 des Lands als (Byte, Daten, Alter in Tagen);
    nicht zu holen, nicht lesbar oder ohne Stand: NichtBehalten. Ob sie jung
    genug ist (BEHALTEN_HOECHSTENS_TAGE), entscheidet main()."""
    url = basis.rstrip('/') + '/' + land + '.json'
    try:
        roh = laden(url)
        daten = json.loads(roh.decode('utf-8'))
    except (OSError, ValueError, http.client.HTTPException) as fehler:
        raise NichtBehalten('veröffentlichte Datei %s nicht zu holen oder nicht lesbar: %s' % (url, fehler))
    stand = daten.get('stand') if isinstance(daten, dict) else None
    if not (isinstance(stand, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', stand)):
        raise NichtBehalten('veröffentlichte Datei %s ohne Stand' % url)
    return roh, daten, (heute - datetime.date.fromisoformat(stand)).days


def v2_behalten(land, basis, laden=veroeffentlicht_laden):
    """Die veröffentlichte Datei v2 des Lands (Byte), für 'zu_alt' (Runde 59b);
    None, wenn es online keine gibt (404, dann baut v2_bauen sie aus v1). Jeder
    andere Fehler: NichtBehalten (sie bliebe sonst nicht Byte für Byte)."""
    url = basis.rstrip('/') + '/v2/' + land + '.json'
    try:
        roh = laden(url)
        json.loads(roh.decode('utf-8'))
    except urllib.error.HTTPError as fehler:
        if fehler.code == 404:
            return None
        raise NichtBehalten('veröffentlichte Datei %s nicht zu holen: %s' % (url, fehler))
    except (OSError, ValueError, http.client.HTTPException) as fehler:
        raise NichtBehalten('veröffentlichte Datei %s nicht zu holen oder nicht lesbar: %s' % (url, fehler))
    return roh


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
    zu_holen = nur_lesen(os.environ.get('ORTE_NUR'), laender)
    if len(zu_holen) < len(laender):
        print('Nachholen: nur %s neu, die anderen bleiben wie online' % ', '.join(zu_holen))
    gescheitert = []
    for land in laender:
        anfang = time.time()
        if land not in zu_holen:
            # Runde 59b: v1 und v2 Byte für Byte wie online, kein Download.
            try:
                inhalt, alt, alter = behalten(land, basis, heute)
                v2 = v2_behalten(land, basis)
            except NichtBehalten as nein:
                print('::error::%s: soll unverändert bleiben, aber die veröffentlichte Datei ist nicht zu haben: %s; '
                      'nichts wird veröffentlicht' % (land, nein))
                gescheitert.append(land)
                continue
            with open(os.path.join(ziel, land + '.json'), 'wb') as f:
                f.write(inhalt)
            if v2 is not None:
                os.makedirs(os.path.join(ziel, 'v2'), exist_ok=True)
                with open(os.path.join(ziel, 'v2', land + '.json'), 'wb') as f:
                    f.write(v2)
            genutzt[land] = 'unveraendert'
            print('%s: unverändert wie online (Stand %s, %d Tage, %d Einträge%s)'
                  % (land, alt['stand'], alter, len(alt.get('eintraege') or []),
                     '' if v2 is not None else '; v2 gibt es online nicht, sie entsteht aus v1'))
            continue
        # Runde 59b: die veröffentlichte Datei vorab, für „nie rückwärts“ und das Behalten.
        try:
            vorher, vorher_fehler = behalten(land, basis, heute), None
        except NichtBehalten as nein:
            vorher, vorher_fehler = None, nein
        try:
            roh = holen(land, nicht_vor=vorher[1]['stand'] if vorher else None)
            daten, zusammengefuehrt = umwandeln(roh, land)
        except (Exception, SystemExit) as fehler:
            # Runde 59: Ein Land hält die anderen nicht mehr auf.
            genutzt.pop(land, None)
            if not isinstance(fehler, SystemExit):
                traceback.print_exc()
            print('%s: kein Auszug (%s)' % (land, fehler), file=sys.stderr)
            try:
                if vorher is None:
                    raise vorher_fehler
                inhalt, alt, alter = vorher
                v2 = v2_behalten(land, basis) if alter > BEHALTEN_HOECHSTENS_TAGE else None
            except NichtBehalten as nein:
                print('::error::%s: kein Auszug, und die veröffentlichte Datei ist nicht zu haben: %s; '
                      'nichts wird veröffentlicht' % (land, nein))
                gescheitert.append(land)
                continue
            with open(os.path.join(ziel, land + '.json'), 'wb') as f:
                f.write(inhalt)
            if alter <= BEHALTEN_HOECHSTENS_TAGE:
                genutzt[land] = 'behalten'
                print('::warning::%s: kein Auszug; die veröffentlichte Datei bleibt (Stand %s, %d Tage alt, '
                      'höchstens %d; %d Einträge)'
                      % (land, alt['stand'], alter, BEHALTEN_HOECHSTENS_TAGE, len(alt.get('eintraege') or [])))
                continue
            # Runde 59b: zu alt, bleibt trotzdem (v1 und v2 wie online); der Lauf wird erst
            # nach dem Veröffentlichen rot (Job zu_alt).
            genutzt[land] = 'zu_alt'
            if v2 is not None:
                os.makedirs(os.path.join(ziel, 'v2'), exist_ok=True)
                with open(os.path.join(ziel, 'v2', land + '.json'), 'wb') as f:
                    f.write(v2)
            print('::error::%s: kein Auszug, und die veröffentlichte Datei ist zu alt (Stand %s, %d Tage, '
                  'höchstens %d); sie bleibt %s, die anderen Länder werden veröffentlicht, der Lauf endet danach rot'
                  % (land, alt['stand'], alter, BEHALTEN_HOECHSTENS_TAGE,
                     'mit v1 und v2 wie online' if v2 is not None else 'wie online (v2 gibt es online nicht, '
                     'sie entsteht aus v1)'))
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
        raise SystemExit('Gescheitert: %s (veröffentlichte Datei nicht zu haben); nichts wird veröffentlicht, '
                         'online bleibt der alte Stand' % ', '.join(gescheitert))
    # Woher jedes Land kam, für stand.json (tools/stand.py); nicht in den
    # Ordner mit den veröffentlichten Dateien.
    if os.environ.get('ORTE_QUELLEN_DATEI'):
        with open(os.environ['ORTE_QUELLEN_DATEI'], 'w', encoding='utf-8') as f:
            json.dump({land: genutzt.get(land, '?') for land in laender}, f, ensure_ascii=False)


if __name__ == '__main__':
    main()

"""Prüft ausgabe/<land>.json vor dem Veröffentlichen: Schema, Koordinaten im
Land, Größe höchstens 8 MB, Lizenz mit OpenStreetMap und der URI der ODbL,
und die Anzahl gegen die zuletzt veröffentlichte Datei (fällt eine Art mit
mindestens 20 Einträgen oder das ganze Land um mehr als 30 %, schlägt es fehl).
Exit-Code 1 bei jedem Fehler; dann wird nichts veröffentlicht.

  python3 tools/pruefe_orte.py ausgabe [vorher]
  python3 tools/pruefe_orte.py --v2 ausgabe [konfiguration.json]

`vorher` ist ein Ordner oder eine Basis-URL (die veröffentlichte Seite);
fehlt eine Datei dort (erste Veröffentlichung), entfällt der Vergleich.
Seit Runde 59b entfällt die Altersgrenze (MAX_ALTER_TAGE) für eine Datei, die
genau der veröffentlichten gleicht (ein Land, das wie online bleibt): Sie
erneut zu veröffentlichen ändert nichts, und sonst hielte ein altes Land die
frischen auf. Alle anderen Prüfungen gelten auch für sie.

Seit Runde 58: v1 (ausgabe/<land>.json, für alle älteren Apps) enthält nie foodsharing-Daten
und keine `quellen`; `--v2` prüft ausgabe/v2/<land>.json gegen v1 (pruefen_v2): dieselben
OSM-Einträge, weggelassen nur OSM-Fairteiler unter 50 m von einem Fairteiler von foodsharing,
foodsharing nur bei eingeschaltetem Schalter, nur in DE und AT, nur erlaubte Felder, `quellen`
mit OpenStreetMap zuerst und foodsharing genau dann, wenn die Datei Fairteiler von dort hat.
"""
import json, os, re, sys, urllib.error, urllib.request
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
from orte import ART_NAMEN, LAENDER, ODBL_URI, RAHMEN, USER_AGENT  # noqa: E402

MAX_BYTES = 8 * 1024 * 1024
MAX_RUECKGANG = 0.30
# Der Rückgang einer Art zählt erst ab so vielen Einträgen in der Vorgängerin
# (am 12.11.2026 in AT: refill 1, repaircafe 9, verschenkbox 11, fairteiler 17).
MIN_VORHER = 20
# Untergrenzen, damit auch die erste Veröffentlichung nichts Leeres oder
# Veraltetes durchlässt (am 9.11.2026 ging so eine leere DE-Datei raus):
# je Land mindestens so viele Einträge (gemessen DE 17 006, AT 9 304,
# CH 16 151) und ein Stand höchstens so viele Tage alt.
MIN_EINTRAEGE = 1000
MAX_ALTER_TAGE = 30
FELDER = {'id', 'k', 'lat', 'lon', 'name', 'adresse', 'oeffnung', 'zeiten'}


def schema_fehler(land, daten, heute=None, alter_pruefen=True):
    import datetime
    f = []
    if not isinstance(daten, dict):
        return ['%s: kein Objekt' % land]
    if set(daten) != {'stand', 'lizenz', 'eintraege'}:
        f.append('%s: Felder %s' % (land, sorted(daten)))
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(daten.get('stand'))):
        f.append('%s: stand %r' % (land, daten.get('stand')))
    elif alter_pruefen:
        alter = ((heute or datetime.date.today()) - datetime.date.fromisoformat(daten['stand'])).days
        if alter > MAX_ALTER_TAGE:
            f.append('%s: stand %s ist %d Tage alt (höchstens %d)' % (land, daten['stand'], alter, MAX_ALTER_TAGE))
    if 'OpenStreetMap' not in str(daten.get('lizenz')):
        f.append('%s: lizenz ohne OpenStreetMap' % land)
    if ODBL_URI not in str(daten.get('lizenz')):
        f.append('%s: lizenz ohne %s' % (land, ODBL_URI))
    eintraege = daten.get('eintraege')
    if not isinstance(eintraege, list):
        return f + ['%s: eintraege keine Liste' % land]
    if len(eintraege) < MIN_EINTRAEGE:
        f.append('%s: nur %d Einträge (mindestens %d)' % (land, len(eintraege), MIN_EINTRAEGE))
    s, n, w, o = RAHMEN[land]
    ids = set()
    for e in eintraege:
        if not isinstance(e, dict) or not FELDER >= set(e) or not {'id', 'k', 'lat', 'lon'} <= set(e):
            f.append('%s: Eintrag %r' % (land, e)); continue
        if not re.fullmatch(r'[nwr]\d+', str(e['id'])) or e['id'] in ids:
            f.append('%s: id %r' % (land, e['id']))
        ids.add(e['id'])
        if e['k'] not in ART_NAMEN:
            f.append('%s %s: Art %r' % (land, e['id'], e['k']))
        for achse in ('lat', 'lon'):
            v = e[achse]
            if not isinstance(v, (int, float)) or isinstance(v, bool) or round(v, 5) != v:
                f.append('%s %s: %s %r' % (land, e['id'], achse, v))
        if isinstance(e['lat'], (int, float)) and isinstance(e['lon'], (int, float)):
            if not (s <= e['lat'] <= n and w <= e['lon'] <= o):
                f.append('%s %s: außerhalb des Lands (%s, %s)' % (land, e['id'], e['lat'], e['lon']))
        for feld in ('name', 'adresse', 'oeffnung'):
            if feld in e and (not isinstance(e[feld], str) or not e[feld].strip()):
                f.append('%s %s: %s leer' % (land, e['id'], feld))
        # Runde 54: lesbare Öffnungszeiten nur bei Märkten, je ein Text
        # deutsch und englisch, nur neben den rohen.
        if 'zeiten' in e:
            z = e['zeiten']
            if (e['k'] != 'markt' or 'oeffnung' not in e or not isinstance(z, dict) or set(z) != {'de', 'en'}
                    or not all(isinstance(v, str) and v.strip() for v in z.values())):
                f.append('%s %s: zeiten %r' % (land, e['id'], z))
    return f


def v1_foodsharing_fehler(land, daten):
    """Runde 58: foodsharing-Daten nur in v2. Ältere Apps zeigen die Quellen einer Datei nicht
    an; ein Fairteiler von foodsharing in v1 stünde dort ohne die verlangte Namensnennung."""
    f = []
    if not isinstance(daten, dict):
        return f
    if 'quellen' in daten:
        f.append('%s: v1 mit quellen (nur in v2)' % land)
    for e in daten.get('eintraege') or []:
        if isinstance(e, dict) and (str(e.get('id', '')).startswith('fs') or 'link' in e):
            f.append('%s %s: foodsharing-Daten in v1 (nur in v2 erlaubt)' % (land, e.get('id')))
    return f


V2_SCHLUESSEL = {'version', 'stand', 'lizenz', 'quellen', 'eintraege'}
QUELLE_SCHLUESSEL = {'text', 'link', 'lizenz', 'lizenz_link'}
FS_FELDER = {'id', 'k', 'lat', 'lon', 'name', 'link'}


def _quellen_fehler(land, quellen, osm_quelle):
    f = []
    if not isinstance(quellen, list) or not quellen:
        return ['%s: v2 quellen keine Liste' % land]
    if quellen[0] != osm_quelle:
        f.append('%s: v2 quellen beginnt nicht mit OpenStreetMap' % land)
    for q in quellen:
        if not isinstance(q, dict) or set(q) != QUELLE_SCHLUESSEL:
            f.append('%s: v2 Quelle %r' % (land, q)); continue
        t = q['text']
        if (not isinstance(t, dict) or set(t) != {'de', 'en'}
                or not all(isinstance(v, str) and v.strip() for v in t.values())):
            f.append('%s: v2 Quelle ohne Text de/en: %r' % (land, q))
        for feld in ('link', 'lizenz_link'):
            if not (isinstance(q[feld], str) and q[feld].startswith('https://')):
                f.append('%s: v2 Quelle %s nicht https: %r' % (land, feld, q[feld]))
        if not (isinstance(q['lizenz'], str) and q['lizenz'].strip()):
            f.append('%s: v2 Quelle ohne lizenz' % land)
    return f


def pruefen_v2(ordner, konf=None):
    """Prüft ausgabe/v2/<land>.json gegen ausgabe/<land>.json (v1). Liste der Fehler."""
    import foodsharing, grenzen, v2_bauen
    from orte import abstand_m
    konf = konf or v2_bauen.konfiguration()
    fehler = []
    for land in LAENDER:
        pfad1 = os.path.join(ordner, land + '.json')
        pfad2 = os.path.join(ordner, v2_bauen.ORDNER, land + '.json')
        if not os.path.exists(pfad2):
            fehler.append('%s: v2 fehlt' % land); continue
        if os.path.getsize(pfad2) > MAX_BYTES:
            fehler.append('%s: v2 mehr als 8 MB' % land)
        try:
            with open(pfad1, encoding='utf-8') as d:
                v1 = json.load(d)
            with open(pfad2, encoding='utf-8') as d:
                v2 = json.load(d)
        except (OSError, ValueError) as e:
            fehler.append('%s: v1 oder v2 nicht lesbar (%s)' % (land, e)); continue
        if not isinstance(v2, dict) or set(v2) != V2_SCHLUESSEL:
            fehler.append('%s: v2 Felder %s' % (land, sorted(v2) if isinstance(v2, dict) else v2)); continue
        if v2['version'] != v2_bauen.VERSION:
            fehler.append('%s: v2 version %r' % (land, v2['version']))
        if v2['stand'] != v1.get('stand') or v2['lizenz'] != v1.get('lizenz'):
            fehler.append('%s: v2 stand oder lizenz anders als v1' % land)
        fehler += _quellen_fehler(land, v2['quellen'], v2_bauen.OSM_QUELLE)
        eintraege = v2['eintraege']
        if not isinstance(eintraege, list) or not all(isinstance(e, dict) for e in eintraege):
            fehler.append('%s: v2 eintraege keine Liste von Objekten' % land); continue
        if len(eintraege) < MIN_EINTRAEGE:
            fehler.append('%s: v2 nur %d Einträge (mindestens %d)' % (land, len(eintraege), MIN_EINTRAEGE))
        fs = [e for e in eintraege if foodsharing.ist_foodsharing(e)]
        osm = [e for e in eintraege if not foodsharing.ist_foodsharing(e)]
        alt = {e['id']: e for e in v1.get('eintraege') or []}
        for e in osm:
            if alt.get(e.get('id')) != e:
                fehler.append('%s %s: v2 OSM-Eintrag nicht wie in v1' % (land, e.get('id')))
        for i in sorted(set(alt) - {e.get('id') for e in osm}):
            e = alt[i]
            if e['k'] != foodsharing.ART or not any(
                    abstand_m(e, f) < foodsharing.ABSTAND_OSM_M for f in fs if _lage(f)):
                fehler.append('%s %s: fehlt in v2 (nur OSM-Fairteiler unter %d m von foodsharing '
                              'dürfen fehlen)' % (land, i, foodsharing.ABSTAND_OSM_M))
        if fs and not konf['foodsharing_aktiv']:
            fehler.append('%s: v2 mit %d foodsharing-Einträgen, obwohl foodsharing_aktiv aus ist'
                          % (land, len(fs)))
        if fs and land not in foodsharing.LAENDER:
            fehler.append('%s: foodsharing-Einträge, aber nur %s erlaubt' % (land, '/'.join(foodsharing.LAENDER)))
        mit_quelle = foodsharing.QUELLE in (v2['quellen'] if isinstance(v2['quellen'], list) else [])
        if bool(fs) != mit_quelle:
            fehler.append('%s: Quelle foodsharing %s, aber %d Einträge von dort'
                          % (land, 'genannt' if mit_quelle else 'fehlt', len(fs)))
        ids = set()
        for e in fs:
            if set(e) != FS_FELDER:
                fehler.append('%s %s: foodsharing-Felder %s (erlaubt: %s)'
                              % (land, e.get('id'), sorted(e), sorted(FS_FELDER))); continue
            if not re.fullmatch(r'fs[1-9]\d*', str(e['id'])) or e['id'] in ids:
                fehler.append('%s: foodsharing-id %r' % (land, e['id'])); continue
            ids.add(e['id'])
            if e['k'] != foodsharing.ART:
                fehler.append('%s %s: Art %r' % (land, e['id'], e['k']))
            if not (isinstance(e['name'], str) and e['name'].strip()):
                fehler.append('%s %s: ohne Namen' % (land, e['id']))
            if e['link'] != foodsharing.SEITE % int(e['id'][2:]):
                fehler.append('%s %s: link %r' % (land, e['id'], e['link']))
            if not _lage(e):
                fehler.append('%s %s: Lage %r, %r' % (land, e['id'], e['lat'], e['lon']))
            elif land not in grenzen.laender_von(e['lat'], e['lon']):
                fehler.append('%s %s: liegt nicht in %s' % (land, e['id'], land.upper()))
    return fehler


def _lage(e):
    return all(isinstance(e.get(a), (int, float)) and not isinstance(e.get(a), bool)
               and round(e[a], 5) == e[a] for a in ('lat', 'lon'))


def anzahlen(daten):
    return Counter(e['k'] for e in daten['eintraege'])


def rueckgang_fehler(land, neu, alt):
    """Je Art erst ab MIN_VORHER Einträgen in der Vorgängerin (Audit 11.4:
    in AT fiel eine einzige Refill-Station von 1 auf 0 und hätte jeden Lauf
    gestoppt); die Summe des Lands immer."""
    f = []
    for k, vorher in alt.items():
        if vorher >= MIN_VORHER and neu.get(k, 0) < vorher * (1 - MAX_RUECKGANG):
            f.append('%s: %s fällt von %d auf %d (mehr als %d %%)'
                     % (land, k, vorher, neu.get(k, 0), MAX_RUECKGANG * 100))
    summe_alt, summe_neu = sum(alt.values()), sum(neu.values())
    if summe_alt and summe_neu < summe_alt * (1 - MAX_RUECKGANG):
        f.append('%s: zusammen fällt von %d auf %d (mehr als %d %%)'
                 % (land, summe_alt, summe_neu, MAX_RUECKGANG * 100))
    return f


def vorher_laden(quelle, land):
    if not quelle:
        return None
    if quelle.startswith('http'):
        url = quelle.rstrip('/') + '/' + land + '.json'
        try:
            anfrage = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(anfrage, timeout=60) as a:
                return json.load(a)
        except urllib.error.HTTPError as fehler:
            if fehler.code == 404:
                return None
            raise
    pfad = os.path.join(quelle, land + '.json')
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding='utf-8') as d:
        return json.load(d)


def pruefen(ordner, vorher=None, heute=None):
    fehler = []
    for land in LAENDER:
        pfad = os.path.join(ordner, land + '.json')
        if not os.path.exists(pfad):
            fehler.append('%s: Datei fehlt' % land); continue
        groesse = os.path.getsize(pfad)
        if groesse > MAX_BYTES:
            fehler.append('%s: %d Byte, mehr als 8 MB' % (land, groesse))
        with open(pfad, encoding='utf-8') as d:
            try:
                daten = json.load(d)
            except ValueError as e:
                fehler.append('%s: kein JSON (%s)' % (land, e)); continue
        alt = vorher_laden(vorher, land)
        # Runde 59b: gleicht die Datei der veröffentlichten, ohne Altersgrenze (Docstring).
        wie_online = alt is not None and alt == daten
        f = schema_fehler(land, daten, heute, alter_pruefen=not wie_online) + v1_foodsharing_fehler(land, daten)
        fehler += f
        if f:
            continue
        if alt is not None:
            fehler += rueckgang_fehler(land, anzahlen(daten), anzahlen(alt))
    return fehler


def main():
    if sys.argv[1:2] == ['--v2']:
        import v2_bauen
        konf = v2_bauen.konfiguration(sys.argv[3]) if len(sys.argv) > 3 else None
        fehler = pruefen_v2(sys.argv[2] if len(sys.argv) > 2 else 'ausgabe', konf)
        for f in fehler:
            print('FEHLER', f, file=sys.stderr)
        print('Prüfung v2: %s' % ('gescheitert, %d Fehler' % len(fehler) if fehler else 'ok'))
        sys.exit(1 if fehler else 0)
    fehler = pruefen(sys.argv[1] if len(sys.argv) > 1 else 'ausgabe', sys.argv[2] if len(sys.argv) > 2 else None)
    for f in fehler:
        print('FEHLER', f, file=sys.stderr)
    print('Prüfung: %s' % ('gescheitert, %d Fehler' % len(fehler) if fehler else 'ok'))
    sys.exit(1 if fehler else 0)


if __name__ == '__main__':
    main()

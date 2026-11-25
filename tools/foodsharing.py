"""Fairteiler von foodsharing für die Dateien v2 (Runde 58).

Abmachung mit der foodsharing-IT (Marcel, 25.11.2026): genau dieser Endpunkt, nicht
rechenintensiv, ein täglicher Abruf wäre in Ordnung; wir fragen einmal je Lauf (wöchentlich), mit
eindeutiger Kennung (USER_AGENT_FOODSHARING in tools/orte.py), kein anderer Endpunkt und keine
Abrufe je Fairteiler. Lizenz laut https://devdocs.foodsharing.network/api/ („API license“):
CC BY-NC 4.0 für alle Daten ohne Angaben über Nutzer; Namensnennung „foodsharing e.V. –
foodsharing API“ mit Link auf https://foodsharing.de (der Lizenz-Link auf jener Seite zeigt auf
CC BY-SA 4.0; Marcel fragt nach, siehe README).

Antwort (am 25.11.2026 einmal gelesen, 1518 Einträge, 46 585 Byte): eine Liste von Objekten
{"id": 11, "name": "…", "lat": 50.915579, "lon": 6.964157, "categoryType": null}. Übernommen
werden nur id, Lage und Name (FELDER); alles andere, was die Antwort heute oder später
mitbringt, fällt weg, damit nie ein personenbezogenes Feld in eine Datei gerät.

Nur Punkte in DE und AT (tools/grenzen.py), Art „fairteiler“ (Kategorie „Teilen“ in der App);
ein Punkt in den Umrissen von DE und AT (Saum an der Grenze) kommt seit Runde 58b in beide
Dateien, einer in DE und CH nur nach DE.
Liegt ein OSM-Fairteiler (amenity=food_sharing) unter 50 m von einem Fairteiler von
foodsharing, gilt der von foodsharing. Fehlt ein Name: „Fairteiler (foodsharing)“. Jeder
Fairteiler hat bei foodsharing eine eigene Seite, https://foodsharing.de/fairteiler/<id> (am
25.11.2026 für id 11 geprüft: 200 ohne Weiterleitung, die Seite der Plattform mit der Komponente
FoodSharePoint und id 11; der Inhalt braucht JavaScript); sie kommt als `link` dazu.
"""
import json, math, sys, time, urllib.error, urllib.request

from orte import USER_AGENT_FOODSHARING, abstand_m
import grenzen

ENDPUNKT = 'https://foodsharing.de/api/map/markers/food-share-points'
SEITE = 'https://foodsharing.de/fairteiler/%d'
NAME_OHNE = 'Fairteiler (foodsharing)'
ART = 'fairteiler'
LAENDER = ('de', 'at')
ABSTAND_OSM_M = 50
FELDER = ('id', 'name', 'lat', 'lon')  # mehr wird aus der Antwort nie gelesen
ID_VORSATZ = 'fs'                      # „fs11“: nie verwechselbar mit OSM (n, w, r)
# Weniger gültige Einträge in der ganzen Antwort heißt: etwas stimmt nicht (am 25.11.2026: 1518).
MINDESTENS = 100
HOECHSTENS_BYTE = 8 * 1024 * 1024
ZEITLIMIT = 60
# Zwei Versuche, dazwischen 120 s, nur bei Netzfehler, Zeitüberschreitung oder 5xx; bei 4xx
# (etwa 403 oder 429: die API will uns nicht) keiner mehr.
VERSUCHE = 2
PAUSE = 120

QUELLE = {
    'text': {'de': 'foodsharing e.V. – foodsharing API', 'en': 'foodsharing e.V. – foodsharing API'},
    'link': 'https://foodsharing.de',
    'lizenz': 'CC BY-NC 4.0',
    'lizenz_link': 'https://creativecommons.org/licenses/by-nc/4.0/',
}


class Gescheitert(Exception):
    """Der Abruf brachte keine brauchbare Liste; v2 entsteht dann ohne foodsharing."""


def holen(oeffner=None, schlafen=time.sleep):
    """Die rohe Liste vom Endpunkt; Gescheitert nach VERSUCHE Versuchen oder bei 4xx."""
    oeffner = oeffner or urllib.request.urlopen
    letzter = None
    for versuch in range(1, VERSUCHE + 1):
        anfrage = urllib.request.Request(ENDPUNKT, headers={'User-Agent': USER_AGENT_FOODSHARING})
        anfrage.add_header('Accept', 'application/json')
        try:
            with oeffner(anfrage, timeout=ZEITLIMIT) as antwort:
                roh = antwort.read(HOECHSTENS_BYTE + 1)
            if len(roh) > HOECHSTENS_BYTE:
                raise Gescheitert('Antwort größer als %d Byte' % HOECHSTENS_BYTE)
            try:
                daten = json.loads(roh.decode('utf-8'))
            except ValueError as e:
                raise Gescheitert('kein JSON: %s' % e)
            if not isinstance(daten, list):
                raise Gescheitert('keine Liste, sondern %s' % type(daten).__name__)
            return daten
        except urllib.error.HTTPError as e:
            letzter = 'HTTP %d' % e.code
            if e.code < 500:
                break
        except Gescheitert:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            letzter = '%s: %s' % (type(e).__name__, getattr(e, 'reason', e))
        print('foodsharing: Versuch %d von %d gescheitert: %s' % (versuch, VERSUCHE, letzter))
        if versuch < VERSUCHE:
            schlafen(PAUSE)
    raise Gescheitert('Endpunkt nicht lesbar (%s)' % letzter)


def _zahl(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def eintraege(roh):
    """Rohe Liste → ({land: [Eintrag, …]} für DE und AT, Zahlen fürs Protokoll). Liest je
    Objekt nur FELDER; ungültige Objekte übergeht es (gezählt)."""
    je_land = {land: [] for land in LAENDER}
    zahlen = {'roh': len(roh), 'ungueltig': 0, 'ohne_name': 0, 'ausserhalb': 0, 'ch': 0, 'beide': 0}
    gesehen = set()
    for obj in roh:
        if not isinstance(obj, dict):
            zahlen['ungueltig'] += 1
            continue
        fid, name, lat, lon = (obj.get(f) for f in FELDER)
        if (not isinstance(fid, int) or isinstance(fid, bool) or fid < 1 or fid in gesehen
                or not _zahl(lat) or not _zahl(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180):
            zahlen['ungueltig'] += 1
            continue
        gesehen.add(fid)
        alle = grenzen.laender_von(lat, lon)
        laender = [land for land in alle if land in LAENDER]
        if not laender:
            zahlen['ch' if 'ch' in alle else 'ausserhalb'] += 1
            continue
        if len(laender) > 1:
            zahlen['beide'] += 1
        name = name.strip() if isinstance(name, str) else ''
        if not name:
            zahlen['ohne_name'] += 1
            name = NAME_OHNE
        for land in laender:
            je_land[land].append({'id': '%s%d' % (ID_VORSATZ, fid), 'k': ART, 'lat': round(lat, 5),
                                  'lon': round(lon, 5), 'name': name, 'link': SEITE % fid})
    for liste in je_land.values():
        liste.sort(key=lambda e: int(e['id'][len(ID_VORSATZ):]))
    zahlen['gueltig'] = zahlen['roh'] - zahlen['ungueltig']
    return je_land, zahlen


def ist_foodsharing(e):
    return isinstance(e.get('id'), str) and e['id'].startswith(ID_VORSATZ)


def zusammenfuehren(osm, fs):
    """OSM-Einträge eines Lands und seine Fairteiler von foodsharing → (Einträge, Zahl der
    ersetzten OSM-Fairteiler). Ein OSM-Fairteiler unter ABSTAND_OSM_M von einem Fairteiler von
    foodsharing fällt weg; alles andere aus OSM bleibt, wie es ist."""
    raus, ersetzt = [], 0
    for e in osm:
        if e['k'] == ART and any(abstand_m(e, f) < ABSTAND_OSM_M for f in fs):
            ersetzt += 1
            continue
        raus.append(e)
    raus += fs
    raus.sort(key=lambda e: (e['k'], e['id']))
    return raus, ersetzt


if __name__ == '__main__':
    print('Nur über tools/v2_bauen.py', file=sys.stderr)
    sys.exit(2)

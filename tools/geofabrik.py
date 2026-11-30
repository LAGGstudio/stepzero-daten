"""Die Auszüge für tools/hole_orte.py (Geofabrik seit dem 10.11.2026
Hauptquelle, seit Runde 54 ohne Rückfall auf Overpass, seit Runde 59 für DE
dazu der Spiegel der GWDG): die Orte eines Lands aus dem Länderauszug
(.osm.pbf), gelesen mit pyosmium (`pip install osmium`).

Das OSM-Wiki empfiehlt Auszüge plus osmium, wenn man viele Daten braucht.
Liefert das Format, das früher Overpass lieferte (`elements` mit `tags`, bei
Wegen und Relationen `center` als Mitte des umschließenden Rechtecks), damit
dieselbe Umwandlung (`hole_orte.umwandeln`) und dieselbe Prüfung greifen.

Der Download (seit dem 12.11.2026, Audit 11.5) muss so lang sein wie
Content-Length und zur .md5 passen, sonst gilt er als gescheitert. Geofabrik
leitet `-latest.osm.pbf` weiter (AT, CH auf die Datei mit Datum, DE auf den
Spiegel der GWDG; am 12.11.2026 gab `germany-latest.osm.pbf.md5` bei Geofabrik
404; seit dem 20.11.2026 zuerst per 301 auf `europe/<land>/<land>-latest…`),
darum gilt zuerst die .md5 neben der Datei, die wirklich kam, sonst die neben
der `-latest`-Adresse.

Seit dem 20.11.2026 (der Lauf vom 16.11.2026 scheiterte nach drei Versuchen
in vier Minuten, jedes Mal sofort mit „Network is unreachable“): bis zu fünf
Versuche mit wachsender Pause (PAUSEN), zusammen höchstens ZEITGRENZE; nach
einem Verbindungsfehler schreibt `netz_diagnose` je Adresse des Hosts, was
der Verbindungsaufbau ergab. Scheitert alles, wirft `laden` Gescheitert (bis
Runde 58 war der Lauf damit rot; seit Runde 59 entscheidet hole_orte.py über
die nächste Quelle oder das Behalten der veröffentlichten Datei).

Seit Runde 59 (30.11.2026): Die Quellen stehen je Land in QUELLEN, für DE
nach Geofabrik der Spiegel der GWDG (gleiche Prüfung: Länge, .md5, Datenstand
aus dem Kopf der Datei); AT und CH hat der Spiegel nicht. Nach jedem
Verbindungsfehler prüft `netz_diagnose` jede Adresse des Hosts; verweigern
alle IPv4-Adressen die Verbindung („Connection refused“), gilt das als Sperre
(`gesperrt`): kein weiterer Versuch und keine Pause für diese Quelle. So sah
jeder Lauf auf AWS-Runnern seit dem 16.11.2026 aus (zuletzt 23.11. und
30.11.), andere Fehler bekommen weiter die Pausen.

Seit Runde 54 nach Geofabriks „Download responsibly!“ (10.09.2025), Punkt 3
(„build in appropriate catches so that you don't end up downloading the same
file 1000 times just because your disk is full“): Was eine Wiederholung nicht
heilt, bekommt keine (Geofabrik sperrt oder bremst, ABLEHNUNG; `Endgueltig`:
auf dem Runner ist zu wenig Platz für die angekündigte Länge, das Schreiben
scheitert). Je Land und Lauf höchstens HOECHSTENS_DOWNLOADS-mal die Länge des
Auszugs, danach kein weiterer Versuch (eine falsche Prüfsumme kostet so
höchstens zwei ganze Downloads statt fünf). Jeder Versuch schreibt ins
Protokoll, wie viel er geladen hat.
"""
import errno, hashlib, http.client, os, re, shutil, socket, sys, tempfile, time, urllib.error, urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from orte import ARTEN, USER_AGENT, art, ausgeschlossen  # noqa: E402

REGION = {'de': 'europe/germany', 'at': 'europe/austria', 'ch': 'europe/switzerland'}
QUELLE = 'https://download.geofabrik.de/%s-latest.osm.pbf'
# Runde 59, Marcels Entscheidung 2: der Spiegel der GWDG (Göttingen) als zweite
# Quelle für DE; er spiegelt Geofabrik, hat aber nur Deutschland (AT und CH dort
# 404, am 30.11.2026 geprüft). robots.txt von ftp.gwdg.de am 30.11.2026:
# „User-agent: * / Disallow:“, also alles erlaubt.
SPIEGEL_DE = 'https://ftp.gwdg.de/pub/misc/openstreetmap/download.geofabrik.de/germany-latest.osm.pbf'
# Je Land die Quellen in dieser Reihenfolge: (Kürzel für stand.json, Name im
# Protokoll, Adresse). Tests ersetzen das.
QUELLEN = {
    'de': (('geofabrik', 'Geofabrik', QUELLE % REGION['de']), ('gwdg', 'GWDG-Spiegel', SPIEGEL_DE)),
    'at': (('geofabrik', 'Geofabrik', QUELLE % REGION['at']),),
    'ch': (('geofabrik', 'Geofabrik', QUELLE % REGION['ch']),),
}

# Alle Etiketten aus ARTEN als (Schlüssel, Wert) für den Filter in C++; was
# genau passt (etwa garden:type=community), entscheidet danach `art`.
ETIKETTEN = sorted({kv for _, varianten in ARTEN for etiketten in varianten for kv in etiketten.items()})


# Pausen in Sekunden nach dem 1., 2., 3. und 4. gescheiterten Versuch, also
# bis zu fünf Versuche; bis zum 20.11.2026 drei Versuche mit je 120 s.
PAUSEN = (60, 120, 240, 480)
# Je Land für alle Versuche zusammen: Würde die nächste Pause darüber
# hinausführen, gibt es keinen weiteren Versuch (ein Download von DE dauerte
# in den Läufen bis zum 13.11.2026 zwischen 31 und 388 s).
ZEITGRENZE = 30 * 60
# Je Land und Lauf höchstens so viele ganze Längen des Auszugs laden (Runde
# 54, Geofabriks Punkt 3): Danach beginnt kein weiterer Versuch.
HOECHSTENS_DOWNLOADS = 2
# Antworten, die eine Wiederholung nicht heilt: Wir sind gesperrt oder zu
# viele (401, 403, 429 „Too Many Requests“). Ein 404 dagegen wird wiederholt:
# Am 21.11.2026 um 01:06 UTC (Lauf 44848127410) gab der Auszug für DE 404,
# vermutlich weil `-latest` schon auf eine Datei zeigte, die noch nicht da
# war; ein 404 überträgt keine Datei, die Pausen kosten nur Zeit.
ABLEHNUNG = (401, 403, 429)
# So viel Platz bleibt auf dem Runner frei, über die angekündigte Länge hinaus.
RESERVE = 64 * 1024 * 1024


class Unvollstaendig(Exception):
    """Ein Versuch lieferte nicht die ganze Datei (Länge, Prüfsumme)."""


class Endgueltig(Exception):
    """Ein Versuch, den eine Wiederholung nicht heilt (Runde 54): auf dem
    Runner fehlt Platz, oder das Schreiben scheitert. Danach kein weiterer
    Versuch (ebenso nach einer Antwort aus ABLEHNUNG)."""


def freier_platz(ordner):
    """Freie Byte im Ordner (Tests ersetzen das)."""
    return shutil.disk_usage(ordner).free


class Gescheitert(SystemExit):
    """Der Auszug kam von dieser Quelle nach allen Versuchen nicht vollständig
    (Exit-Code ungleich 0). `sperre` ist True, wenn die Quelle gesperrt war
    (Runde 59). Was danach kommt (nächste Quelle, veröffentlichte Datei
    behalten), entscheidet tools/hole_orte.py."""
    sperre = False


def netz_diagnose(url, aus=None, warten=10):
    """Nach einem Verbindungsfehler: jede Adresse des Hosts einzeln. Python
    meldet von allen Adressen nur den Fehler der letzten; am 16.11.2026 stand
    so nur „Network is unreachable“ im Protokoll, ohne Host und ohne Adresse.
    Gibt seit Runde 59 je Adresse (Familie 'IPv4'/'IPv6', Adresse, errno oder
    None bei stehender Verbindung; Zeitüberschreitung ETIMEDOUT, ein Fehler
    ohne errno -1) zurück, für `gesperrt` und tools/erreichbarkeit.py."""
    aus = aus or sys.stderr
    teile = urllib.parse.urlsplit(url)
    host, port = teile.hostname, teile.port or (443 if teile.scheme == 'https' else 80)
    try:
        adressen = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as fehler:
        print('Diagnose %s: Namensauflösung gescheitert: %s' % (host, fehler), file=aus)
        return []
    ergebnisse = []
    for familie, typ, proto, _, adresse in adressen:
        s = socket.socket(familie, typ, proto)
        s.settimeout(warten)
        nummer = None
        try:
            s.connect(adresse)
            ergebnis = 'Verbindung steht'
        except OSError as fehler:
            # Eine Zeitüberschreitung trägt keine errno; bis Runde 59b sah sie darum aus wie
            # eine stehende Verbindung (None). Für `gesperrt` war das gleich, für die Messung nicht.
            nummer = fehler.errno if fehler.errno is not None else (
                errno.ETIMEDOUT if isinstance(fehler, TimeoutError) else -1)
            ergebnis = str(fehler) or type(fehler).__name__
        finally:
            s.close()
        art = 'IPv6' if familie == socket.AF_INET6 else 'IPv4'
        ergebnisse.append((art, adresse[0], nummer))
        print('Diagnose %s: %s %s Port %d: %s' % (host, art, adresse[0], port, ergebnis), file=aus)
    return ergebnisse


def gesperrt(ergebnisse):
    """Runde 59, Marcels Entscheidung 1: Sperre, wenn es IPv4-Adressen gibt und
    jede die Verbindung verweigert („Connection refused“). IPv6 zählt nicht
    (vom Runner aus meist gar nicht erreichbar), eine Zeitüberschreitung oder
    eine stehende Verbindung ist keine Sperre."""
    ipv4 = [nummer for art, _, nummer in ergebnisse or () if art == 'IPv4']
    return bool(ipv4) and all(nummer == errno.ECONNREFUSED for nummer in ipv4)


def _md5_lesen(url):
    anfrage = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(anfrage, timeout=60) as a:
        text = a.read(4096).decode('ascii', 'replace')
    treffer = re.match(r'\s*([0-9a-f]{32})\b', text)
    if not treffer:
        raise Unvollstaendig('%s: keine Prüfsumme' % url)
    return treffer.group(1)


def _pruefsumme(ende, url):
    """Die .md5 neben der Datei, die wirklich kam, sonst die neben `url`."""
    for kandidat in dict.fromkeys((ende + '.md5', url + '.md5')):
        try:
            return _md5_lesen(kandidat)
        except urllib.error.HTTPError as fehler:
            if fehler.code != 404:
                raise
    raise Unvollstaendig('keine .md5 zu %s' % ende)


def _einmal_laden(url, ziel, zaehler):
    """Lädt `url` nach `ziel` und gibt (Adresse nach Weiterleitungen, md5)
    zurück; zu kurz oder ohne Content-Length: Unvollstaendig. Pythons
    `read(amt)` meldet einen abgebrochenen Download nicht selbst. In
    `zaehler` stehen danach (auch nach einem Fehler) `byte` (in diesem
    Versuch geladen) und `laenge` (angekündigt). Zu wenig Platz oder ein
    gescheitertes Schreiben: Endgueltig."""
    anfrage = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    summe = hashlib.md5()
    zaehler['byte'] = 0
    with urllib.request.urlopen(anfrage, timeout=120) as a:
        laenge = a.headers.get('Content-Length')
        if laenge is None or not laenge.strip().isdigit():
            raise Unvollstaendig('ohne Content-Length')
        laenge = int(laenge)
        zaehler['laenge'] = laenge
        ordner = os.path.dirname(os.path.abspath(ziel))
        frei = freier_platz(ordner)
        if frei < laenge + RESERVE:
            raise Endgueltig('zu wenig Platz: %d Byte frei, der Auszug hat %d' % (frei, laenge))
        try:
            d = open(ziel, 'wb')
        except OSError as fehler:
            raise Endgueltig('Datei nicht anzulegen: %s' % fehler)
        with d:
            while True:
                stueck = a.read(1 << 20)
                if not stueck:
                    break
                try:
                    d.write(stueck)
                except OSError as fehler:
                    raise Endgueltig('Schreiben gescheitert: %s' % fehler)
                summe.update(stueck)
                zaehler['byte'] += len(stueck)
        ende = a.geturl()
    if zaehler['byte'] != laenge:
        raise Unvollstaendig('%d von %d Byte' % (zaehler['byte'], laenge))
    return ende, summe.hexdigest()


def laden(land, ziel, quelle=QUELLE, pausen=PAUSEN, grenze=ZEITGRENZE, schlafen=None, uhr=None, url=None,
          name='Geofabrik'):
    """Lädt den Auszug nach `ziel` (Datei), in Stücken, geprüft gegen
    Content-Length und .md5; ein Versuch mehr als `pausen`, nach dem n-ten
    gescheiterten `pausen[n-1]` Sekunden Pause, alles zusammen höchstens
    `grenze` Sekunden. `url` (seit Runde 59, etwa der Spiegel der GWDG) geht
    vor `quelle % REGION[land]`; `name` steht im Protokoll. Gibt die Adresse
    zurück, von der er kam; sonst Gescheitert (mit `sperre`, wenn alle
    IPv4-Adressen die Verbindung verweigerten)."""
    url = url or quelle % REGION[land]
    # Erst beim Aufruf nachsehen, nicht als Vorgabewert binden.
    schlafen, uhr = schlafen or time.sleep, uhr or time.monotonic
    versuche = len(pausen) + 1
    anfang = uhr()
    zaehler = {'byte': 0, 'laenge': None}
    gesamt = 0
    sperre = False
    for versuch in range(1, versuche + 1):
        try:
            try:
                ende, summe = _einmal_laden(url, ziel, zaehler)
            finally:
                gesamt += zaehler['byte']
            erwartet = _pruefsumme(ende, url)
            if summe != erwartet:
                raise Unvollstaendig('Prüfsumme %s, erwartet %s' % (summe, erwartet))
            print('%s: %d Byte in %d Versuch(en) geladen (%s)' % (land, gesamt, versuch, name), file=sys.stderr)
            return ende
        except urllib.error.HTTPError as fehler:
            print('%s: Versuch %d von %d gescheitert: %s (%s)'
                  % (land, versuch, versuche, fehler, fehler.geturl() or fehler.filename), file=sys.stderr)
            if fehler.code in ABLEHNUNG:
                print('%s: %s lehnt ab (%d), kein weiterer Versuch' % (land, name, fehler.code), file=sys.stderr)
                break
        except Endgueltig as fehler:
            print('%s: Versuch %d von %d gescheitert: %s; kein weiterer Versuch' % (land, versuch, versuche, fehler),
                  file=sys.stderr)
            break
        except (Unvollstaendig, OSError, http.client.HTTPException) as fehler:
            print('%s: Versuch %d von %d gescheitert: %s (%d Byte geladen)'
                  % (land, versuch, versuche, fehler, zaehler['byte']), file=sys.stderr)
            # Kam gar keine Antwort (kein HTTP-Status), sagt die Diagnose, woran;
            # seit Runde 59 nach jedem solchen Versuch, weil sie die Sperre erkennt.
            if isinstance(fehler, OSError) and gesperrt(netz_diagnose(url)):
                sperre = True
                print('%s: Sperre: alle IPv4-Adressen von %s verweigern die Verbindung, kein weiterer Versuch '
                      'und keine Pause bei %s' % (land, urllib.parse.urlsplit(url).hostname, name), file=sys.stderr)
                break
        if versuch == versuche:
            break
        if zaehler['laenge'] and gesamt >= HOECHSTENS_DOWNLOADS * zaehler['laenge']:
            print('%s: schon %d Byte geladen (%d-mal die Länge des Auszugs), kein weiterer Versuch'
                  % (land, gesamt, HOECHSTENS_DOWNLOADS), file=sys.stderr)
            break
        pause = pausen[versuch - 1]
        if uhr() - anfang + pause > grenze:
            print('%s: Zeitgrenze von %d s erreicht, kein weiterer Versuch' % (land, grenze), file=sys.stderr)
            break
        schlafen(pause)
    gescheitert = Gescheitert('%s: Auszug von %s nach %d Versuchen nicht vollständig%s'
                              % (land, name, versuch, ' (Sperre)' if sperre else ''))
    gescheitert.sperre = sperre
    raise gescheitert


def _mitte(punkte):
    if not punkte:
        return None
    lats = [p[0] for p in punkte]
    lons = [p[1] for p in punkte]
    return {'lat': (min(lats) + max(lats)) / 2, 'lon': (min(lons) + max(lons)) / 2}


def elemente(pfad):
    """Liest den Auszug in vier Durchgängen und liefert ein Overpass-artiges
    Ergebnis {'osm3s': {'timestamp_osm_base': …}, 'elements': […]}."""
    import osmium
    from osmium.filter import IdFilter, TagFilter

    tagfilter = TagFilter(*ETIKETTEN)
    kopf = osmium.io.Reader(pfad, osmium.osm.NOTHING)
    stand = kopf.header().get('osmosis_replication_timestamp') or ''
    kopf.close()

    # 1. Wege und Relationen mit unseren Etiketten.
    wege, relationen = {}, {}
    for o in osmium.FileProcessor(pfad, osmium.osm.WAY | osmium.osm.RELATION).with_filter(tagfilter):
        tags = {t.k: t.v for t in o.tags}
        if ausgeschlossen(tags) or art(tags) is None:
            continue
        if o.is_way():
            wege[o.id] = (tags, [n.ref for n in o.nodes])
        else:
            relationen[o.id] = (tags, [m.ref for m in o.members if m.type == 'w'],
                                [m.ref for m in o.members if m.type == 'n'])
    # 2. Die Wege, aus denen die Relationen bestehen.
    teilwege = {}
    gesucht = {w for _, ws, _ in relationen.values() for w in ws}
    if gesucht:
        for o in osmium.FileProcessor(pfad, osmium.osm.WAY).with_filter(IdFilter(gesucht)):
            teilwege[o.id] = [n.ref for n in o.nodes]
    # 3. Knoten mit unseren Etiketten.
    knoten = []
    for o in osmium.FileProcessor(pfad, osmium.osm.NODE).with_filter(tagfilter):
        tags = {t.k: t.v for t in o.tags}
        if ausgeschlossen(tags) or art(tags) is None or not o.location.valid():
            continue
        knoten.append({'type': 'node', 'id': o.id, 'lat': o.location.lat, 'lon': o.location.lon, 'tags': tags})
    # 4. Koordinaten der Knoten, die Wege und Relationen brauchen.
    noetig = {n for _, ns in wege.values() for n in ns}
    noetig |= {n for ns in teilwege.values() for n in ns}
    noetig |= {n for _, _, ns in relationen.values() for n in ns}
    lage = {}
    if noetig:
        for o in osmium.FileProcessor(pfad, osmium.osm.NODE).with_filter(IdFilter(noetig)):
            if o.location.valid():
                lage[o.id] = (o.location.lat, o.location.lon)
    raus = list(knoten)
    for wid, (tags, ns) in wege.items():
        m = _mitte([lage[n] for n in ns if n in lage])
        if m:
            raus.append({'type': 'way', 'id': wid, 'center': m, 'tags': tags})
    for rid, (tags, ws, ns) in relationen.items():
        punkte = [lage[n] for w in ws for n in teilwege.get(w, []) if n in lage]
        punkte += [lage[n] for n in ns if n in lage]
        m = _mitte(punkte)
        if m:
            raus.append({'type': 'relation', 'id': rid, 'center': m, 'tags': tags})
    return {'osm3s': {'timestamp_osm_base': stand}, 'elements': raus}


def holen(land, url=None, name='Geofabrik'):
    """Lädt den Auszug von `url` (sonst Geofabrik) und liest ihn; scheitert der
    Download, Gescheitert."""
    with tempfile.TemporaryDirectory() as tmp:
        pfad = os.path.join(tmp, land + '.osm.pbf')
        anfang = time.time()
        ende = laden(land, pfad, url=url, name=name)
        print('%s: Auszug (%s) %d Byte in %.0f s, Länge und md5 geprüft (%s)'
              % (land, name, os.path.getsize(pfad), time.time() - anfang, ende))
        anfang = time.time()
        roh = elemente(pfad)
        print('%s: %d Elemente gelesen in %.0f s' % (land, len(roh['elements']), time.time() - anfang))
        return roh

"""Erreichbarkeit der Quellen, gemessen vor dem Holen (Runde 59b, Marcels Punkt 4).

Jeder Lauf prüft download.geofabrik.de, ftp.gwdg.de und planet.osm.ch: je Adresse den
Verbindungsaufbau auf Port 443 (wie geofabrik.netz_diagnose) und einen HEAD auf eine kleine
Datei; geladen wird nichts. Das Ergebnis steht mit dem Anbieter des Runners (aus den
DMI-Angaben unter /sys/class/dmi/id, falls erkennbar) in der Zusammenfassung des Laufs
($GITHUB_STEP_SUMMARY) und im Protokoll. So zeigt jeder Lauf, ob eine Sperre am Runner hängt
(AWS gegen Azure) und ob eine zweite Quelle für CH (planet.osm.ch, Backlog der App) von dort
erreichbar wäre.

Die Messung lässt den Lauf nie scheitern: Was immer schiefgeht, steht in der Zusammenfassung,
und das Skript endet mit Exit-Code 0.

Die Ziele und ihre robots.txt (am 30.11.2026 gelesen): Geofabrik sperrt *.osm.pbf, state.txt,
*updates* und *.md5 für alle, darum ein HEAD auf /robots.txt selbst; ftp.gwdg.de erlaubt alles
(„User-agent: * / Disallow:“), HEAD auf die .md5 des DE-Spiegels; planet.osm.ch hat keine
robots.txt (404), HEAD auf replication/hour/state.txt.

  python3 tools/erreichbarkeit.py
"""
import os, sys, time

ZIELE = (
    ('download.geofabrik.de', 'https://download.geofabrik.de/robots.txt'),
    ('ftp.gwdg.de', 'https://ftp.gwdg.de/pub/misc/openstreetmap/download.geofabrik.de/germany-latest.osm.pbf.md5'),
    ('planet.osm.ch', 'https://planet.osm.ch/replication/hour/state.txt'),
)
DMI = '/sys/class/dmi/id'
# Wartezeit je Adresse beim Verbindungsaufbau und für den HEAD (Sekunden).
WARTEN_VERBINDUNG = 5
WARTEN_KOPF = 15


def anbieter(dmi=DMI):
    """(Anbieter, Angaben) aus den DMI-Dateien des Runners: AWS, Azure, Google Cloud oder
    „unbekannt“; Angaben sind die gelesenen Werte (lesbar für jeden, kein root nötig)."""
    werte = {}
    for name in ('sys_vendor', 'bios_vendor', 'product_name'):
        try:
            with open(os.path.join(dmi, name), encoding='utf-8', errors='replace') as d:
                werte[name] = d.read().strip()
        except OSError:
            pass
    text = ' '.join(werte.values())
    if 'Amazon' in text:
        name = 'AWS'
    elif 'Microsoft' in text:
        name = 'Azure'
    elif 'Google' in text:
        name = 'Google Cloud'
    else:
        name = 'unbekannt'
    return name, ', '.join('%s=%s' % kv for kv in werte.items()) or 'keine DMI-Angaben'


def _zusammenfassen(ergebnisse, art):
    """„4 von 4 verbunden“ oder „0 von 4 verbunden (4× ECONNREFUSED)“ für eine Familie."""
    import errno
    teil = [nummer for a, _, nummer in ergebnisse if a == art]
    if not teil:
        return 'keine Adresse'
    ok = sum(1 for n in teil if n is None)
    fehler = {}
    for n in teil:
        if n is not None:
            name = errno.errorcode.get(n, 'Fehler %d' % n)
            fehler[name] = fehler.get(name, 0) + 1
    text = '%d von %d verbunden' % (ok, len(teil))
    if fehler:
        text += ' (%s)' % ', '.join('%d× %s' % (k, name) for name, k in sorted(fehler.items()))
    return text


def kopf(url, warten=WARTEN_KOPF):
    """HEAD auf `url`: „200 in 85 ms“ oder der Fehler; lädt keinen Inhalt."""
    import urllib.error, urllib.request
    from orte import USER_AGENT
    anfang = time.monotonic()
    anfrage = urllib.request.Request(url, method='HEAD', headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(anfrage, timeout=warten) as a:
            status = a.status
    except urllib.error.HTTPError as fehler:
        status = fehler.code
    except Exception as fehler:  # noqa: BLE001 – jeder Fehler ist ein Messergebnis
        return 'Fehler: %s' % (str(fehler) or type(fehler).__name__)
    return '%d in %.0f ms' % (status, (time.monotonic() - anfang) * 1000)


def messen(ziele=ZIELE, dmi=DMI, warten=WARTEN_VERBINDUNG):
    """Die Zusammenfassung als Markdown."""
    import io
    import geofabrik
    name, angaben = anbieter(dmi)
    zeilen = ['### Erreichbarkeit der Quellen (vor dem Holen)', '',
              'Runner: **%s** (%s)' % (name, angaben), '',
              '| Host | IPv4 (Port 443) | IPv6 (Port 443) | HEAD |', '|---|---|---|---|']
    for host, url in ziele:
        try:
            ergebnisse = geofabrik.netz_diagnose(url, aus=io.StringIO(), warten=warten)
            v4, v6 = _zusammenfassen(ergebnisse, 'IPv4'), _zusammenfassen(ergebnisse, 'IPv6')
            if not ergebnisse:
                v4 = v6 = 'Namensauflösung gescheitert'
        except Exception as fehler:  # noqa: BLE001
            v4 = v6 = 'Messung gescheitert: %s' % fehler
        zeilen.append('| %s | %s | %s | %s |' % (host, v4, v6, kopf(url)))
    zeilen += ['', 'HEAD auf: %s. Geladen wird nichts; die Messung lässt den Lauf nie scheitern.'
               % ', '.join(url for _, url in ziele)]
    return '\n'.join(zeilen) + '\n'


def main(ziele=ZIELE, dmi=DMI, ausgabe=None):
    """Misst, schreibt nach $GITHUB_STEP_SUMMARY (falls gesetzt) und ins Protokoll; endet immer
    mit Exit-Code 0."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        try:
            text = messen(ziele, dmi)
        except Exception as fehler:  # noqa: BLE001
            text = '### Erreichbarkeit der Quellen\n\nMessung gescheitert: %s (der Lauf geht weiter)\n' % fehler
        print(text)
        ziel = ausgabe or os.environ.get('GITHUB_STEP_SUMMARY')
        if ziel:
            try:
                with open(ziel, 'a', encoding='utf-8') as d:
                    d.write(text + '\n')
            except OSError as fehler:
                print('Zusammenfassung nicht geschrieben: %s' % fehler)
    except BaseException as fehler:  # noqa: BLE001 – auch SystemExit und Unerwartetes
        print('Erreichbarkeit: Messung abgebrochen: %r (der Lauf geht weiter)' % fehler)
    sys.exit(0)


if __name__ == '__main__':
    main()

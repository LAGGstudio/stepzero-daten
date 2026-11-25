"""Runde 58: Dateien v2 mit `quellen` und den Fairteilern von foodsharing (ohne Netz; der Abruf
ist ersetzt, ein Test spricht mit einem Server auf 127.0.0.1)."""
import contextlib, http.server, io, json, os, sys, tempfile, threading, unittest, urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import foodsharing  # noqa: E402
import grenzen  # noqa: E402
import orte  # noqa: E402
import pruefe_orte  # noqa: E402
import v2_bauen  # noqa: E402

AN, AUS = {'foodsharing_aktiv': True}, {'foodsharing_aktiv': False}

# Punkte zum Prüfen der Grenzen (Breite, Länge).
KOELN, WIEN, ZUERICH = (50.93759, 6.96016), (48.20817, 16.37382), (47.37689, 8.54169)
KONSTANZ = (47.66053, 9.16476)   # Fairteiler Palmenhaus (foodsharing 552), in DE und CH-Saum
BASEL, SALZBURG, FREILASSING = (47.55960, 7.58858), (47.80949, 13.05501), (47.84090, 12.97760)
STRASSBURG, OSLO, LONDON = (48.58392, 7.74553), (59.91387, 10.75225), (51.50735, -0.12776)
# Runde 58b: Wals-Siezenheim (Land Salzburg) an der Saalach, 1 km tief im Umriss von AT und 28 m
# im Saum des Umrisses von DE (am 25.11.2026 gerechnet).
SALZBURG_SAUM = (47.786, 12.96)


def marker(i, lat, lon, name='Fairteiler %d', **mehr):
    m = {'id': i, 'name': name % i if '%d' in name else name, 'lat': lat, 'lon': lon, 'categoryType': None}
    m.update(mehr)
    return m


def roh(n_de=150, n_at=3):
    """Eine Antwort wie vom Endpunkt: n_de Punkte in Köln, n_at in Wien, einer in Zürich, einer in
    Oslo (genug für MINDESTENS)."""
    liste = [marker(i, round(KOELN[0] + i * 0.001, 6), KOELN[1]) for i in range(1, n_de + 1)]
    liste += [marker(1000 + i, WIEN[0], round(WIEN[1] + i * 0.001, 6)) for i in range(n_at)]
    liste += [marker(2000, *ZUERICH), marker(2001, *OSLO)]
    return liste


def osm(i, k, lat, lon, **mehr):
    e = {'id': 'n%d' % i, 'k': k, 'lat': round(lat, 5), 'lon': round(lon, 5)}
    e.update(mehr)
    return e


def v1_ordner():
    """ausgabe/ mit v1-Dateien: in DE ein OSM-Fairteiler 30 m neben foodsharing 1 (fällt weg),
    einer 80 m daneben (bleibt), ein Trinkbrunnen 5 m daneben (bleibt)."""
    d = tempfile.mkdtemp()
    lat1 = round(KOELN[0] + 0.001, 6)
    de = [osm(1, 'fairteiler', lat1 + 0.00027, KOELN[1], name='Alt'),          # rund 30 m
          osm(2, 'fairteiler', lat1, KOELN[1] + 0.00115, name='Nebenan'),      # rund 80 m
          osm(3, 'trinkbrunnen', lat1 + 0.00004, KOELN[1]),                      # rund 5 m
          ] + [osm(10 + i, 'buecherschrank', 50.9, 6.9 + i * 0.01) for i in range(5)]
    inhalte = {'de': de, 'at': [osm(20 + i, 'trinkbrunnen', 48.2, 16.3 + i * 0.01) for i in range(5)],
               'ch': [osm(30 + i, 'fairteiler', 47.4, 8.5 + i * 0.01) for i in range(5)]}
    for land, eintraege in inhalte.items():
        eintraege.sort(key=lambda e: (e['k'], e['id']))
        with open(os.path.join(d, land + '.json'), 'w', encoding='utf-8') as f:
            json.dump({'stand': '2026-11-23', 'lizenz': orte.LIZENZ, 'eintraege': eintraege}, f)
    return d


def lesen(*teile):
    with open(os.path.join(*teile), encoding='utf-8') as f:
        return json.load(f)


class Grenzen(unittest.TestCase):
    def test_bekannte_orte(self):
        for (lat, lon), land in ((KOELN, 'de'), (WIEN, 'at'), (ZUERICH, 'ch'), (BASEL, 'ch'),
                                 (SALZBURG, 'at'), (FREILASSING, 'de'), (STRASSBURG, None),
                                 (OSLO, None), (LONDON, None)):
            self.assertEqual(grenzen.land_von(lat, lon), land, (lat, lon))

    def test_im_saum_zweier_laender_gewinnt_das_tiefere(self):
        """Konstanz liegt in den Umrissen von DE und CH (Saum); gewinnt DE."""
        self.assertTrue(grenzen.umriss('de').enthaelt(*KONSTANZ))
        self.assertTrue(grenzen.umriss('ch').enthaelt(*KONSTANZ))
        self.assertEqual(grenzen.land_von(*KONSTANZ), 'de')

    def test_punkt_in_zwei_umrissen_gilt_fuer_beide(self):
        """Runde 58b: ein Punkt im Saum zweier Umrisse (Salzburg/Freilassing) gilt für beide Länder."""
        self.assertEqual(grenzen.laender_von(*SALZBURG_SAUM), ['de', 'at'])
        self.assertEqual(grenzen.land_von(*SALZBURG_SAUM), 'at')
        self.assertEqual(grenzen.laender_von(*KONSTANZ), ['de', 'ch'])
        self.assertEqual(grenzen.laender_von(*WIEN), ['at'])
        self.assertEqual(grenzen.laender_von(*OSLO), [])

    def test_umrisse_unveraendert_von_geofabrik(self):
        import hashlib
        erwartet = {'de': '95a1710cb613629c6cf2875c852a9af09935b6e9ee7b873c5d604a56a7e5e0bd',
                    'at': '64254d2b4cb9a3c7fb1d9ad9c5c2ce2184c0d632c921d1877a0d2a9139d22248',
                    'ch': '4f254d87aaa51f0903df76052c114685672ccf2de043a334c246d7a3fb8db179'}
        for land, sha in erwartet.items():
            with open(os.path.join(grenzen.ORDNER, land + '.poly'), 'rb') as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), sha, land)


class Umwandeln(unittest.TestCase):
    def test_nur_erlaubte_felder_auch_wenn_die_antwort_mehr_bringt(self):
        """Personenbezogenes kommt nie in eine Datei, gleich was der Endpunkt mitschickt."""
        persoenlich = marker(5, *KOELN, email='a@b.example', telefon='0221 1', ansprechpartner='Erika',
                             description='Bei Erika klingeln', street='Weg 1', picture='/x.jpg',
                             user={'id': 7, 'name': 'Erika'})
        je_land, _ = foodsharing.eintraege([persoenlich])
        e = je_land['de'][0]
        self.assertEqual(set(e), {'id', 'k', 'lat', 'lon', 'name', 'link'})
        self.assertEqual(e, {'id': 'fs5', 'k': 'fairteiler', 'lat': 50.93759, 'lon': 6.96016,
                             'name': 'Fairteiler 5', 'link': 'https://foodsharing.de/fairteiler/5'})
        self.assertNotIn('Erika', json.dumps(je_land))

    def test_nur_de_und_at_ohne_name_mit_standardnamen(self):
        je_land, zahlen = foodsharing.eintraege([
            marker(1, *KOELN), marker(2, *WIEN, name='  '), marker(3, *ZUERICH), marker(4, *OSLO),
            marker(5, *KONSTANZ), marker(6, *STRASSBURG)])
        self.assertEqual([e['id'] for e in je_land['de']], ['fs1', 'fs5'])
        self.assertEqual([e['id'] for e in je_land['at']], ['fs2'])
        self.assertEqual(je_land['at'][0]['name'], 'Fairteiler (foodsharing)')
        self.assertEqual((zahlen['ch'], zahlen['ausserhalb'], zahlen['ohne_name']), (1, 2, 1))

    def test_punkt_in_salzburg_kommt_in_beide_dateien(self):
        """Runde 58b: im Saum von DE und AT in beide Dateien; in DE und CH nur nach DE (CH hat keine
        Fairteiler von foodsharing)."""
        je_land, zahlen = foodsharing.eintraege([marker(7, *SALZBURG_SAUM), marker(8, *KONSTANZ)])
        self.assertEqual([e['id'] for e in je_land['de']], ['fs7', 'fs8'])
        self.assertEqual([e['id'] for e in je_land['at']], ['fs7'])
        self.assertEqual(je_land['de'][0], je_land['at'][0])
        self.assertEqual((zahlen['beide'], zahlen['ch']), (1, 0))

    def test_ungueltiges_wird_uebergangen(self):
        je_land, zahlen = foodsharing.eintraege([
            'kein Objekt', {'id': 'x', 'lat': 50.9, 'lon': 6.9}, {'id': 0, 'lat': 50.9, 'lon': 6.9},
            {'id': True, 'lat': 50.9, 'lon': 6.9}, {'id': 9, 'lat': None, 'lon': 6.9},
            {'id': 10, 'lat': 'x', 'lon': 6.9}, {'id': 11, 'lat': float('nan'), 'lon': 6.9},
            marker(12, *KOELN), marker(12, *KOELN)])
        self.assertEqual(zahlen['ungueltig'], 8)
        self.assertEqual([e['id'] for e in je_land['de']], ['fs12'])

    def test_osm_fairteiler_unter_50_m_wird_ersetzt(self):
        fs = [{'id': 'fs1', 'k': 'fairteiler', 'lat': 50.9, 'lon': 6.9, 'name': 'F',
               'link': foodsharing.SEITE % 1}]
        nah = osm(1, 'fairteiler', 50.9004, 6.9)      # rund 44 m
        weit = osm(2, 'fairteiler', 50.90046, 6.9)    # rund 51 m
        brunnen = osm(3, 'trinkbrunnen', 50.9, 6.9)   # 0 m, andere Art
        self.assertLess(orte.abstand_m(nah, fs[0]), 50)
        self.assertGreater(orte.abstand_m(weit, fs[0]), 50)
        raus, ersetzt = foodsharing.zusammenfuehren([nah, weit, brunnen], fs)
        self.assertEqual(ersetzt, 1)
        self.assertEqual(sorted(e['id'] for e in raus), ['fs1', 'n2', 'n3'])


class Bauen(unittest.TestCase):
    def setUp(self):
        self.min_alt = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1
        self.ordner = v1_ordner()
        self.v1_vorher = {l: open(os.path.join(self.ordner, l + '.json'), 'rb').read() for l in orte.LAENDER}

    def tearDown(self):
        pruefe_orte.MIN_EINTRAEGE = self.min_alt

    def test_aus_kein_abruf_und_v2_wie_v1_mit_quellen(self):
        aufrufe = []
        zeilen = v2_bauen.bauen(self.ordner, AUS, holen=lambda: aufrufe.append(1) or roh())
        self.assertEqual(aufrufe, [])
        self.assertIn('foodsharing: aus (konfiguration.json), kein Abruf', zeilen)
        for land in orte.LAENDER:
            v1, v2 = lesen(self.ordner, land + '.json'), lesen(self.ordner, 'v2', land + '.json')
            self.assertEqual(v2['eintraege'], v1['eintraege'])
            self.assertEqual(v2['quellen'], [v2_bauen.OSM_QUELLE])
            self.assertEqual((v2['version'], v2['stand'], v2['lizenz']), (2, v1['stand'], v1['lizenz']))
        self.assertEqual(pruefe_orte.pruefen_v2(self.ordner, AUS), [])

    def test_an_foodsharing_nur_in_de_und_at_und_v1_unveraendert(self):
        zeilen = v2_bauen.bauen(self.ordner, AN, holen=roh)
        de, at, ch = (lesen(self.ordner, 'v2', l + '.json') for l in ('de', 'at', 'ch'))
        self.assertEqual(sum(1 for e in de['eintraege'] if e['id'].startswith('fs')), 150)
        self.assertEqual(sum(1 for e in at['eintraege'] if e['id'].startswith('fs')), 3)
        self.assertFalse(any(e['id'].startswith('fs') for e in ch['eintraege']))
        self.assertEqual(de['quellen'], [v2_bauen.OSM_QUELLE, foodsharing.QUELLE])
        self.assertEqual(ch['quellen'], [v2_bauen.OSM_QUELLE])
        ids = {e['id'] for e in de['eintraege']}
        self.assertNotIn('n1', ids)   # 30 m neben fs1
        self.assertIn('n2', ids)      # 80 m
        self.assertIn('n3', ids)      # Trinkbrunnen
        self.assertIn('de: v2 157 Einträge (v1 8), foodsharing 150, ersetzte OSM-Fairteiler 1', zeilen)
        for land in orte.LAENDER:  # v1 bleibt Byte für Byte, wie die Prüfung sie sah
            self.assertEqual(open(os.path.join(self.ordner, land + '.json'), 'rb').read(), self.v1_vorher[land])
        self.assertEqual(pruefe_orte.pruefen_v2(self.ordner, AN), [])
        self.assertEqual(pruefe_orte.pruefen(self.ordner, heute=__import__('datetime').date(2026, 11, 25)), [])

    def test_salzburg_in_beiden_dateien_und_pruefung_gruen(self):
        v2_bauen.bauen(self.ordner, AN, holen=lambda: roh() + [marker(3000, *SALZBURG_SAUM)])
        for land in ('de', 'at'):
            ids = {e['id'] for e in lesen(self.ordner, 'v2', land + '.json')['eintraege']}
            self.assertIn('fs3000', ids, land)
        self.assertNotIn('fs3000', {e['id'] for e in lesen(self.ordner, 'v2', 'ch.json')['eintraege']})
        self.assertEqual(pruefe_orte.pruefen_v2(self.ordner, AN), [])

    def test_abruf_scheitert_v2_ohne_foodsharing_und_warnung(self):
        def kaputt():
            raise foodsharing.Gescheitert('Endpunkt nicht lesbar (HTTP 503)')
        zeilen = v2_bauen.bauen(self.ordner, AN, holen=kaputt)
        self.assertTrue(any(z.startswith('::warning::foodsharing: Endpunkt nicht lesbar') for z in zeilen))
        de = lesen(self.ordner, 'v2', 'de.json')
        self.assertEqual(de['eintraege'], lesen(self.ordner, 'de.json')['eintraege'])
        self.assertEqual(de['quellen'], [v2_bauen.OSM_QUELLE])
        self.assertEqual(pruefe_orte.pruefen_v2(self.ordner, AN), [])

    def test_zu_wenige_gueltige_gilt_als_gescheitert(self):
        zeilen = v2_bauen.bauen(self.ordner, AN, holen=lambda: roh(n_de=5, n_at=0))
        self.assertTrue(any('nur 7 gültige Einträge' in z for z in zeilen), zeilen)
        self.assertEqual(lesen(self.ordner, 'v2', 'de.json')['quellen'], [v2_bauen.OSM_QUELLE])

    def test_konfiguration_im_repo_und_ohne_datei_aus(self):
        k = v2_bauen.konfiguration()
        self.assertIsInstance(k['foodsharing_aktiv'], bool)
        self.assertEqual(v2_bauen.konfiguration(os.path.join(self.ordner, 'gibt-es-nicht.json')),
                         {'foodsharing_aktiv': False})
        falsch = os.path.join(self.ordner, 'k.json')
        with open(falsch, 'w') as f:
            f.write('{"foodsharing_aktiv": "ja"}')
        with self.assertRaises(SystemExit):
            v2_bauen.konfiguration(falsch)


class Pruefen(unittest.TestCase):
    """Die Prüfung vor dem Veröffentlichen, mit roten Proben."""

    def setUp(self):
        self.min_alt = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1
        self.ordner = v1_ordner()
        v2_bauen.bauen(self.ordner, AN, holen=roh)

    def tearDown(self):
        pruefe_orte.MIN_EINTRAEGE = self.min_alt

    def aendern(self, land, wie, v2=True):
        pfad = os.path.join(self.ordner, 'v2' if v2 else '', land + '.json')
        d = lesen(pfad)
        wie(d)
        with open(pfad, 'w', encoding='utf-8') as f:
            json.dump(d, f)

    def test_foodsharing_punkt_in_v1_ist_rot(self):
        """Die rote Probe aus dem Auftrag: ein Fairteiler von foodsharing in einer Datei v1."""
        fs = next(e for e in lesen(self.ordner, 'v2', 'de.json')['eintraege'] if e['id'].startswith('fs'))
        self.aendern('de', lambda d: d['eintraege'].append(fs), v2=False)
        f = pruefe_orte.pruefen(self.ordner, heute=__import__('datetime').date(2026, 11, 25))
        self.assertIn('de fs1: foodsharing-Daten in v1 (nur in v2 erlaubt)', f)

    def test_quellen_in_v1_ist_rot(self):
        self.aendern('at', lambda d: d.update(quellen=[v2_bauen.OSM_QUELLE]), v2=False)
        f = pruefe_orte.pruefen(self.ordner, heute=__import__('datetime').date(2026, 11, 25))
        self.assertIn('at: v1 mit quellen (nur in v2)', f)

    def test_foodsharing_bei_ausgeschaltetem_schalter_ist_rot(self):
        f = pruefe_orte.pruefen_v2(self.ordner, AUS)
        self.assertIn('de: v2 mit 150 foodsharing-Einträgen, obwohl foodsharing_aktiv aus ist', f)

    def test_persoenliches_feld_in_v2_ist_rot(self):
        self.aendern('de', lambda d: next(e for e in d['eintraege'] if e['id'] == 'fs1').update(email='a@b.example'))
        f = pruefe_orte.pruefen_v2(self.ordner, AN)
        self.assertTrue(any(x.startswith('de fs1: foodsharing-Felder') for x in f), f)

    def test_foodsharing_in_ch_ist_rot(self):
        fs = dict(next(e for e in lesen(self.ordner, 'v2', 'de.json')['eintraege'] if e['id'] == 'fs1'),
                  lat=ZUERICH[0], lon=ZUERICH[1])
        self.aendern('ch', lambda d: (d['eintraege'].append(fs), d['quellen'].append(foodsharing.QUELLE)))
        f = pruefe_orte.pruefen_v2(self.ordner, AN)
        self.assertIn('ch: foodsharing-Einträge, aber nur de/at erlaubt', f)

    def test_punkt_im_falschen_land_ist_rot(self):
        self.aendern('de', lambda d: next(e for e in d['eintraege'] if e['id'] == 'fs1').update(
            lat=WIEN[0], lon=WIEN[1]))
        self.assertIn('de fs1: liegt nicht in DE', pruefe_orte.pruefen_v2(self.ordner, AN))

    def test_osm_eintrag_fehlt_oder_geaendert_ist_rot(self):
        self.aendern('de', lambda d: d['eintraege'].remove(next(e for e in d['eintraege'] if e['id'] == 'n2')))
        self.assertTrue(any(x.startswith('de n2: fehlt in v2') for x in pruefe_orte.pruefen_v2(self.ordner, AN)))
        self.aendern('at', lambda d: next(e for e in d['eintraege'] if e['id'] == 'n20').update(name='Neu'))
        self.assertTrue(any('v2 OSM-Eintrag nicht wie in v1' in x for x in pruefe_orte.pruefen_v2(self.ordner, AN)))

    def test_quelle_fehlt_oder_osm_nicht_zuerst_ist_rot(self):
        self.aendern('de', lambda d: d.update(quellen=[v2_bauen.OSM_QUELLE]))
        self.assertIn('de: Quelle foodsharing fehlt, aber 150 Einträge von dort', pruefe_orte.pruefen_v2(self.ordner, AN))
        self.aendern('de', lambda d: d.update(quellen=[foodsharing.QUELLE, v2_bauen.OSM_QUELLE]))
        self.assertIn('de: v2 quellen beginnt nicht mit OpenStreetMap', pruefe_orte.pruefen_v2(self.ordner, AN))


class Quelle(unittest.TestCase):
    def test_namensnennung_und_lizenz_wie_vorgegeben(self):
        """Runde 58b, vor dem Einschalten: Marcels Vorgabe und die Lizenz der API wörtlich."""
        self.assertEqual(foodsharing.QUELLE, {
            'text': {'de': 'foodsharing e.V. – foodsharing API', 'en': 'foodsharing e.V. – foodsharing API'},
            'link': 'https://foodsharing.de',
            'lizenz': 'CC BY-NC 4.0',
            'lizenz_link': 'https://creativecommons.org/licenses/by-nc/4.0/'})
        self.assertEqual((v2_bauen.OSM_QUELLE['lizenz'], v2_bauen.OSM_QUELLE['lizenz_link']),
                         ('ODbL 1.0', 'https://opendatacommons.org/licenses/odbl/1-0/'))
        with open(os.path.join(os.path.dirname(__file__), '..', 'README.md'), encoding='utf-8') as d:
            readme = d.read()
        for teil in ('| OpenStreetMap | © OpenStreetMap-Mitwirkende', '[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)',
                     '| foodsharing | foodsharing e.V. – foodsharing API, <https://foodsharing.de>',
                     '[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)'):
            self.assertIn(teil, readme)


class Kennung(unittest.TestCase):
    def test_marcels_kennung_kommt_beim_server_an(self):
        self.assertEqual(orte.USER_AGENT_FOODSHARING,
                         'StepZero-Daten/1.0 (+https://laggstudio.de; info.laggstudio@gmail.com)')
        gesehen = []

        class Antwort(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                gesehen.append((self.path, self.headers.get('User-Agent'), self.headers.get('Accept')))
                koerper = json.dumps([marker(1, *KOELN)]).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(koerper)))
                self.end_headers()
                self.wfile.write(koerper)

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Antwort)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        alt = foodsharing.ENDPUNKT
        foodsharing.ENDPUNKT = 'http://127.0.0.1:%d/api/map/markers/food-share-points' % server.server_port
        try:
            daten = foodsharing.holen(schlafen=lambda s: None)
        finally:
            foodsharing.ENDPUNKT = alt
            server.shutdown()
            server.server_close()
        self.assertEqual(gesehen, [('/api/map/markers/food-share-points', orte.USER_AGENT_FOODSHARING,
                                    'application/json')])
        self.assertEqual(daten[0]['id'], 1)

    def test_ein_endpunkt_und_hoechstens_zwei_versuche(self):
        anfragen, pausen = [], []

        def netz(req, timeout=None):
            anfragen.append(req.full_url)
            raise urllib.error.URLError('Network is unreachable')
        with self.assertRaises(foodsharing.Gescheitert), contextlib.redirect_stdout(io.StringIO()):
            foodsharing.holen(oeffner=netz, schlafen=pausen.append)
        self.assertEqual(anfragen, [foodsharing.ENDPUNKT] * 2)
        self.assertEqual(pausen, [120])
        anfragen.clear()

        def gesperrt(req, timeout=None):
            anfragen.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, 429, 'Too Many Requests', {}, io.BytesIO())
        with self.assertRaises(foodsharing.Gescheitert), contextlib.redirect_stdout(io.StringIO()):
            foodsharing.holen(oeffner=gesperrt, schlafen=pausen.append)
        self.assertEqual(anfragen, [foodsharing.ENDPUNKT])  # bei 4xx kein zweiter Versuch
        # Kein anderer Endpunkt, keine Abrufe je Fairteiler im Code.
        with open(os.path.join(os.path.dirname(__file__), '..', 'tools', 'foodsharing.py'), encoding='utf-8') as d:
            code = d.read()
        self.assertEqual(code.count('https://foodsharing.de/api/'), 1)
        self.assertEqual(code.count('urllib.request.Request('), 1)


class Workflow(unittest.TestCase):
    def test_v2_nach_der_pruefung_von_v1_und_vor_der_veroeffentlichung(self):
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            text = d.read()
        reihenfolge = ['run: python3 tools/hole_orte.py ausgabe',
                       'run: python3 tools/pruefe_orte.py ausgabe "https://',
                       'run: python3 tools/v2_bauen.py ausgabe',
                       'run: python3 tools/pruefe_orte.py --v2 ausgabe',
                       'run: python3 tools/seite_bauen.py ausgabe',
                       'uses: actions/upload-pages-artifact']
        stellen = [text.index(s) for s in reihenfolge]
        self.assertEqual(stellen, sorted(stellen))


if __name__ == '__main__':
    unittest.main()

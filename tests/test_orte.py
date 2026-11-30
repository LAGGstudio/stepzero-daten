"""Tests für Umwandlung und Prüfung (ohne Netz): python3 -m unittest discover -s tests"""
import datetime, errno, hashlib, http.server, io, json, os, socket, sys, tempfile, threading, time, unittest


def freier_port():
    """Ein Port auf 127.0.0.1, auf dem niemand lauscht (Verbindung wird verweigert)."""
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


# Runde 59: hole_orte.main holt für ein gescheitertes Land die veröffentlichte Datei. Im Test nie
# von GitHub Pages (im ersten Testlauf von Runde 59 geschah das fünfmal, bevor es diese Zeile
# gab): Vorgabe ist ein Port ohne Dienst; Tests mit veröffentlichter Datei setzen ihren Server.
KEIN_PAGES = 'http://127.0.0.1:%d' % freier_port()
os.environ['ORTE_VEROEFFENTLICHT'] = KEIN_PAGES

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import hole_orte  # noqa: E402
import pruefe_orte  # noqa: E402
import orte  # noqa: E402
from orte import abstand_m, adresse, allerweltsname, art, ausgeschlossen, doppelte_zusammenfuehren, eintrag, name_schluessel  # noqa: E402


def knoten(i, tags, lat=50.93759, lon=6.96016):
    return {'type': 'node', 'id': i, 'lat': lat, 'lon': lon, 'tags': tags}


class Umwandlung(unittest.TestCase):
    def test_arten(self):
        self.assertEqual(art({'leisure': 'garden', 'garden:type': 'community'}), 'garten')
        self.assertIsNone(art({'leisure': 'garden', 'garden:type': 'residential'}))
        self.assertEqual(art({'amenity': 'food_sharing'}), 'fairteiler')
        self.assertEqual(art({'amenity': 'give_box'}), 'verschenkbox')
        self.assertEqual(art({'amenity': 'public_bookcase'}), 'buecherschrank')
        self.assertEqual(art({'repair_cafe': 'yes'}), 'repaircafe')
        self.assertEqual(art({'repair': 'assisted_self_service'}), 'repaircafe')
        self.assertEqual(art({'amenity': 'drinking_water'}), 'trinkbrunnen')
        self.assertEqual(art({'shop': 'bakery', 'drinking_water:refill': 'yes'}), 'refill')
        # Trinkbrunnen mit Refill-Etikett bleibt Trinkbrunnen (erste Art gewinnt).
        self.assertEqual(art({'amenity': 'drinking_water', 'drinking_water:refill': 'yes'}), 'trinkbrunnen')
        self.assertIsNone(art({'amenity': 'cafe'}))

    def test_ausschluesse(self):
        self.assertTrue(ausgeschlossen({'amenity': 'drinking_water', 'access': 'private'}))
        self.assertTrue(ausgeschlossen({'amenity': 'drinking_water', 'access': 'no'}))
        self.assertTrue(ausgeschlossen({'amenity': 'drinking_water', 'drinking_water': 'no'}))
        self.assertTrue(ausgeschlossen({'amenity': 'public_bookcase', 'disused:amenity': 'public_bookcase'}))
        self.assertTrue(ausgeschlossen({'abandoned:amenity': 'give_box'}))
        self.assertFalse(ausgeschlossen({'amenity': 'drinking_water', 'access': 'yes'}))
        self.assertIsNone(eintrag(knoten(1, {'amenity': 'drinking_water', 'access': 'private'})))

    def test_eintrag_knoten_und_weg(self):
        e = eintrag(knoten(123, {'amenity': 'public_bookcase', 'name': 'Bücherschrank am Ring',
                                 'addr:street': 'Ring', 'addr:housenumber': '1', 'addr:postcode': '50667',
                                 'addr:city': 'Köln', 'opening_hours': '24/7'}, 50.937594, 6.960163))
        self.assertEqual(e, {'id': 'n123', 'k': 'buecherschrank', 'lat': 50.93759, 'lon': 6.96016,
                             'name': 'Bücherschrank am Ring', 'adresse': 'Ring 1, 50667 Köln', 'oeffnung': '24/7'})
        w = eintrag({'type': 'way', 'id': 45, 'center': {'lat': 48.2, 'lon': 16.37},
                     'tags': {'leisure': 'garden', 'garden:type': 'community'}})
        self.assertEqual(w, {'id': 'w45', 'k': 'garten', 'lat': 48.2, 'lon': 16.37})
        self.assertIsNone(eintrag({'type': 'relation', 'id': 6, 'tags': {'amenity': 'give_box'}}))

    def test_adresse(self):
        self.assertEqual(adresse({'addr:street': 'Ring', 'addr:housenumber': '1'}), 'Ring 1')
        self.assertEqual(adresse({'addr:postcode': '1010', 'addr:city': 'Wien'}), '1010 Wien')
        self.assertIsNone(adresse({'addr:housenumber': '1'}))

    def test_ohne_datenstand_abbrechen_statt_heute(self):
        # Bis zum 12.11.2026 setzte umwandeln dann das heutige Datum ein (Audit 11.5).
        for roh in ({'elements': [knoten(1, {'amenity': 'give_box'})]},
                    {'osm3s': {'timestamp_osm_base': ''}, 'elements': [knoten(1, {'amenity': 'give_box'})]},
                    {'osm3s': {'timestamp_osm_base': 'gestern'}, 'elements': []}):
            with self.assertRaises(SystemExit) as ctx:
                hole_orte.umwandeln(roh, 'at')
            self.assertIn('at: ohne Datenstand', str(ctx.exception))

    def test_lizenz_mit_uri_der_odbl(self):
        # ODbL 4.2.b: Lizenz oder URI in der Datenbank (Audit 11.10).
        self.assertIn('https://opendatacommons.org/licenses/odbl/1-0/', orte.LIZENZ)
        self.assertIn('OpenStreetMap', orte.LIZENZ)
        d, _ = hole_orte.umwandeln({'osm3s': {'timestamp_osm_base': '2026-11-09T18:00:00Z'}, 'elements': []})
        self.assertEqual(d['lizenz'], orte.LIZENZ)

    def test_umwandeln_kompakt_sortiert_ohne_doppel(self):
        roh = {'osm3s': {'timestamp_osm_base': '2026-11-09T18:00:00Z'}, 'elements': [
            knoten(2, {'amenity': 'drinking_water'}), knoten(1, {'amenity': 'give_box'}),
            knoten(2, {'amenity': 'drinking_water'}), knoten(3, {'shop': 'kiosk'})]}
        d, zusammengefuehrt = hole_orte.umwandeln(roh)
        self.assertEqual(zusammengefuehrt, {})
        self.assertEqual(d['stand'], '2026-11-09')
        self.assertIn('OpenStreetMap', d['lizenz'])
        self.assertEqual([e['id'] for e in d['eintraege']], ['n2', 'n1'])
        self.assertNotIn(' ', json.dumps(d['eintraege'][0], separators=(',', ':')))


class Rueckfall(unittest.TestCase):
    def test_mitte_des_rechtecks(self):
        import geofabrik
        self.assertEqual(geofabrik._mitte([(50.0, 7.0), (51.0, 9.0), (50.2, 7.5)]), {'lat': 50.5, 'lon': 8.0})
        self.assertIsNone(geofabrik._mitte([]))

    def test_etiketten_fuer_den_filter(self):
        import geofabrik
        self.assertIn(('leisure', 'garden'), geofabrik.ETIKETTEN)
        self.assertIn(('repair', 'assisted_self_service'), geofabrik.ETIKETTEN)
        self.assertIn(('drinking_water:refill', 'yes'), geofabrik.ETIKETTEN)

    def test_nur_der_auszug_ohne_overpass(self):
        # Runde 54 (Marcels Auftrag): Der Rückfall auf Overpass ist ganz
        # entfernt, auch der Handstart mit ORTE_QUELLE=overpass.
        import geofabrik
        aufrufe = []
        alt_g = geofabrik.holen
        try:
            geofabrik.holen = lambda land, **k: aufrufe.append(land) or {'elements': []}
            os.environ['ORTE_QUELLE'] = 'overpass'
            self.assertEqual(hole_orte.holen('ch'), {'elements': []})
            self.assertEqual(aufrufe, ['ch'], 'auch mit ORTE_QUELLE=overpass der Auszug')
            self.assertEqual(hole_orte.genutzt['ch'], 'geofabrik')
        finally:
            os.environ.pop('ORTE_QUELLE', None)
            geofabrik.holen = alt_g

    def test_kein_overpass_mehr_im_code_und_im_workflow(self):
        wurzel = os.path.join(os.path.dirname(__file__), '..')
        for teil in ('hole_orte', 'geofabrik', 'pruefe_orte', 'nachholen', 'stand', 'seite_bauen'):
            with open(os.path.join(wurzel, 'tools', teil + '.py'), encoding='utf-8') as d:
                code = d.read()
            for wort in ('interpreter', 'private.coffee', 'overpass-api', 'OVERPASS_URL', 'ORTE_QUELLE ='):
                self.assertNotIn(wort, code, '%s: %s' % (teil, wort))
        for name in ('ENDPUNKTE', 'overpass_holen', 'brauchbar', 'abfrage', 'Unbrauchbar'):
            self.assertFalse(hasattr(hole_orte, name), name)
        with open(os.path.join(wurzel, '.github', 'workflows', 'orte.yml'), encoding='utf-8') as d:
            workflow = d.read()
        self.assertNotIn('ORTE_QUELLE:', workflow)
        self.assertNotIn('quelle:', workflow.split('workflow_dispatch:', 1)[1].split('\npermissions:', 1)[0])


class Maerkte(unittest.TestCase):
    """Runde 54, Block B: amenity=marketplace als Art `markt`, nur mit Name
    oder Öffnungszeiten; lesbare Öffnungszeiten deutsch und englisch."""

    def test_art_und_aufnahme(self):
        import geofabrik
        self.assertEqual(art({'amenity': 'marketplace'}), 'markt')
        self.assertIn(('amenity', 'marketplace'), geofabrik.ETIKETTEN)
        self.assertEqual(orte.ART_NAMEN[-1], 'markt', 'als letzte Art, die anderen gewinnen vorher')
        self.assertEqual(orte.STANDARDNAMEN['markt'], ('Markt', 'Market'))
        # Ohne Name und ohne Öffnungszeiten: weglassen.
        self.assertIsNone(eintrag(knoten(1, {'amenity': 'marketplace'})))
        self.assertIsNone(eintrag(knoten(1, {'amenity': 'marketplace', 'name': ''})))
        # Nur Name: aufgenommen, ohne Zeiten.
        self.assertEqual(eintrag(knoten(2, {'amenity': 'marketplace', 'name': 'Wochenmarkt Ehrenfeld'})),
                         {'id': 'n2', 'k': 'markt', 'lat': 50.93759, 'lon': 6.96016, 'name': 'Wochenmarkt Ehrenfeld'})
        # Nur Öffnungszeiten, lesbar: roh und als Text.
        e = eintrag(knoten(3, {'amenity': 'marketplace', 'opening_hours': 'We,Sa 08:00-13:00'}))
        self.assertEqual(e['oeffnung'], 'We,Sa 08:00-13:00')
        self.assertEqual(e['zeiten'], {'de': 'Mi, Sa 8–13 Uhr', 'en': 'Wed, Sat 8 a.m.–1 p.m.'})
        self.assertNotIn('name', e)
        # Nicht lesbar: roh ja, Text nein.
        e = eintrag(knoten(4, {'amenity': 'marketplace', 'opening_hours': 'Apr-Oct Sa 08:00-13:00'}))
        self.assertEqual(e['oeffnung'], 'Apr-Oct Sa 08:00-13:00')
        self.assertNotIn('zeiten', e)
        # Ausschlüsse gelten auch hier; andere Arten bekommen keinen Text.
        self.assertIsNone(eintrag(knoten(5, {'amenity': 'marketplace', 'name': 'X', 'access': 'private'})))
        self.assertNotIn('zeiten', eintrag(knoten(6, {'amenity': 'public_bookcase', 'opening_hours': 'Sa 08:00-13:00'})))

    def test_flaeche_als_mitte(self):
        w = eintrag({'type': 'way', 'id': 7, 'center': {'lat': 50.123456, 'lon': 6.987654},
                     'tags': {'amenity': 'marketplace', 'name': 'Marktplatz'}})
        self.assertEqual((w['id'], w['lat'], w['lon']), ('w7', 50.12346, 6.98765))

    def test_doppelte_maerkte_unter_200_m(self):
        # Fläche und Punkt desselben Wochenmarkts liegen oft weit auseinander;
        # „Wochenmarkt“ wäre sonst ein Straßenwort (30 m).
        self.assertTrue(allerweltsname('Wochenmarkt'))
        nah = [ort('n1', 'Wochenmarkt', k='markt'), ort('w2', 'Wochenmarkt', k='markt', lat=50.9 + 0.00135)]
        self.assertAlmostEqual(abstand_m(nah[0], nah[1]), 150, delta=1)
        self.assertEqual([e['id'] for e in doppelte_zusammenfuehren(nah)[0]], ['n1'])
        weit = [ort('n1', 'Wochenmarkt', k='markt'), ort('w2', 'Wochenmarkt', k='markt', lat=50.9 + 0.0023)]
        self.assertGreater(abstand_m(weit[0], weit[1]), 250)
        self.assertEqual([e['id'] for e in doppelte_zusammenfuehren(weit)[0]], ['n1', 'w2'])
        # Andere Arten wie bisher: „Wochenmarkt“-Brunnen 150 m auseinander bleiben zwei.
        brunnen = [dict(e, k='trinkbrunnen') for e in nah]
        self.assertEqual(len(doppelte_zusammenfuehren(brunnen)[0]), 2)

    def test_zaehlen_fuer_das_protokoll(self):
        roh = {'osm3s': {'timestamp_osm_base': '2026-11-20T00:00:00Z'}, 'elements': [
            knoten(1, {'amenity': 'marketplace'}),
            knoten(2, {'amenity': 'marketplace', 'name': 'Markt A'}, lat=50.0),
            knoten(3, {'amenity': 'marketplace', 'opening_hours': 'Sa 08:00-12:00'}, lat=51.0),
            knoten(4, {'amenity': 'marketplace', 'name': 'Markt B', 'opening_hours': 'PH off'}, lat=52.0),
            knoten(5, {'amenity': 'drinking_water'})]}
        daten, _ = hole_orte.umwandeln(roh, 'de')
        z = hole_orte.maerkte_zaehlen(roh, daten)
        self.assertEqual({k: v for k, v in z.items() if k != 'nicht_lesbar'},
                         {'gesamt': 4, 'mit_name': 2, 'mit_oeffnung': 2, 'aufgenommen': 3,
                          'aufgenommen_mit_oeffnung': 2, 'lesbar': 1})
        self.assertEqual(z['nicht_lesbar'], [('PH off', 1)])
        zeilen = hole_orte.maerkte_zeilen('de', z)
        self.assertEqual(zeilen[0], 'de: Märkte im Auszug 4, mit Name 2, mit Öffnungszeiten 2; aufgenommen 3, '
                                    'davon mit Öffnungszeiten 2, lesbar 1 (50 %)')
        self.assertEqual(zeilen[1], 'de:   nicht lesbar    1× PH off')

    def test_pruefung_der_zeiten(self):
        def fehler(e):
            daten = {'stand': HEUTE.isoformat(), 'lizenz': orte.LIZENZ,
                     'eintraege': [e] + [ort('n%d' % i, k='garten') for i in range(10, 1010)]}
            return pruefe_orte.schema_fehler('de', daten, heute=HEUTE)
        gut = ort('n1', 'Markt', k='markt', oeffnung='Sa 08:00-12:00', zeiten={'de': 'Sa 8–12 Uhr', 'en': 'Sat'})
        self.assertEqual(fehler(gut), [])
        for schlecht in (dict(gut, zeiten={'de': 'Sa 8–12 Uhr'}),
                         dict(gut, zeiten={'de': 'Sa 8–12 Uhr', 'en': ''}),
                         dict(gut, zeiten='Sa 8–12 Uhr'),
                         dict(gut, k='garten'),
                         {k: v for k, v in gut.items() if k != 'oeffnung'}):
            self.assertTrue(any('zeiten' in f for f in fehler(schlecht)), schlecht)

    def test_uebersicht_kennt_jede_art(self):
        import seite_bauen
        self.assertEqual(set(seite_bauen.TITEL), set(orte.ART_NAMEN))
        self.assertEqual(seite_bauen.TITEL['markt'], 'Märkte')


class Oeffnungszeiten(unittest.TestCase):
    """Runde 54, Block B, tools/oeffnungszeiten.py: feste Regeln, kein
    Sprachmodell; was nicht sicher passt, bekommt keinen Text."""

    def test_lesbare_muster(self):
        from oeffnungszeiten import lesbar
        for roh, de, en in (
            ('We,Sa 08:00-13:00', 'Mi, Sa 8–13 Uhr', 'Wed, Sat 8 a.m.–1 p.m.'),
            ('Mo-Fr 08:00-12:00,14:00-18:00', 'Mo–Fr 8–12, 14–18 Uhr', 'Mon–Fri 8 a.m.–12 p.m., 2 p.m.–6 p.m.'),
            ('08:00-13:00', 'täglich 8–13 Uhr', 'daily 8 a.m.–1 p.m.'),
            ('Tu,Fr 08:00-13:00; Sa 07:00-12:00', 'Di, Fr 8–13 Uhr; Sa 7–12 Uhr',
             'Tue, Fri 8 a.m.–1 p.m.; Sat 7 a.m.–12 p.m.'),
            ('Mo-Sa 07:30-12:00; Su off', 'Mo–Sa 7:30–12 Uhr', 'Mon–Sat 7:30 a.m.–12 p.m.'),
            ('Th 14:00-18:30', 'Do 14–18:30 Uhr', 'Thu 2 p.m.–6:30 p.m.'),
            ('Sa 12:00-13:00', 'Sa 12–13 Uhr', 'Sat 12 p.m.–1 p.m.'),
            ('Fr 17:00-24:00', 'Fr 17–24 Uhr', 'Fri 5 p.m.–midnight'),
            ('Su 00:00-01:00', 'So 0–1 Uhr', 'Sun 12 a.m.–1 a.m.'),
            ('Mo - Fr 8:00 - 12:30', 'Mo–Fr 8–12:30 Uhr', 'Mon–Fri 8 a.m.–12:30 p.m.'),
            ('Mo-We,Fr 09:00-12:00', 'Mo–Mi, Fr 9–12 Uhr', 'Mon–Wed, Fri 9 a.m.–12 p.m.'),
            ('Fr-Mo 10:00-12:00', 'Fr–Mo 10–12 Uhr', 'Fri–Mon 10 a.m.–12 p.m.'),
            ('Sa 08:00-13:00;', 'Sa 8–13 Uhr', 'Sat 8 a.m.–1 p.m.'),
            ('  Sa   08:00-13:00 ', 'Sa 8–13 Uhr', 'Sat 8 a.m.–1 p.m.'),
        ):
            self.assertEqual(lesbar(roh), {'de': de, 'en': en}, roh)

    def test_nicht_sicher_also_kein_text(self):
        from oeffnungszeiten import lesbar
        for roh in (
            None, '', ' ', 'x' * 201,
            'Apr-Oct Sa 08:00-13:00',          # Monate
            'Sa 08:00-13:00; PH off',           # Feiertage
            'Mo-Fr 08:00-18:00; SH off',        # Schulferien
            'Sa[1] 08:00-14:00',                # n-ter Wochentag
            '24/7',
            'Sa 08:00+',                        # offenes Ende
            'Sa sunrise-sunset',
            'Sa 08:00-13:00 "bei Regen nicht"',
            'Sa 08:00-12:00 || "nach Absprache"',
            'Mo-Fr 08:00-12:00, Sa 09:00-12:00',  # Komma zwischen Regeln
            'Fr 22:00-02:00',                   # über Mitternacht
            'Sa 13:00-08:00',
            'Sa 08:00-08:00',
            'Sa 25:00-26:00',
            'Sa 08:60-09:00',
            'Sa 24:00-24:30',
            'Mo-Fr 08:00-12:00; We 14:00-18:00',  # We in zwei Regeln
            'Mo-Su 08:00-12:00; We off',        # „off“ widerspricht
            'Su off',                           # nur geschlossen
            'Mo,Mo 08:00-12:00',
            'Sa 08:00-12:00,11:00-13:00',       # Spannen überlappen
            'Saturday 08:00-13:00',
            'Sa: 08:00-13:00',
            'Sa 8-13',
            'Sa 08:00-13:00;; Su 09:00-12:00',
            'Sa 08:00-12:00 open',
        ):
            self.assertIsNone(lesbar(roh), roh)


def ort(i, name=None, lat=50.9, lon=6.9, k='garten', **mehr):
    e = {'id': i, 'k': k, 'lat': lat, 'lon': lon}
    if name is not None:
        e['name'] = name
    e.update(mehr)
    return e


class Doppelte(unittest.TestCase):
    # 0,00179° Breite sind etwa 199 m, 0,00181° etwa 201 m (seit dem
    # 12.11.2026 liegt die Grenze für eigene Namen bei 200 m, vorher bei
    # 100 m); 0,00026° etwa 28,9 m, 0,00028° etwa 31,1 m (seit dem
    # 13.11.2026 die Grenze für allgemeine Namen, vorher nie).
    NAH, WEIT = 50.9 + 0.00179, 50.9 + 0.00181
    NAH_ALLGEMEIN, WEIT_ALLGEMEIN = 50.9 + 0.00026, 50.9 + 0.00028

    def ids(self, eintraege):
        return [e['id'] for e in doppelte_zusammenfuehren(eintraege)[0]]

    def test_abstaende_der_testpunkte(self):
        self.assertEqual(orte.DOPPEL_ABSTAND_M, 200)
        self.assertEqual(orte.DOPPEL_ABSTAND_ALLGEMEIN_M, 30)
        self.assertLess(abstand_m(ort('n1'), ort('n2', lat=self.NAH)), 200)
        self.assertGreater(abstand_m(ort('n1'), ort('n2', lat=self.WEIT)), 200)
        self.assertLess(abstand_m(ort('n1'), ort('n2', lat=self.NAH_ALLGEMEIN)), 30)
        self.assertGreater(abstand_m(ort('n1'), ort('n2', lat=self.WEIT_ALLGEMEIN)), 30)
        # Gleiche Rechnung wie die App: 1° Breite = 111,195 km.
        self.assertAlmostEqual(abstand_m(ort('n1', lat=50), ort('n2', lat=51)), 111195.08, places=1)

    def test_name_schluessel(self):
        self.assertEqual(name_schluessel('Quer-Beet '), 'querbeet')
        self.assertEqual(name_schluessel('„Querbeet“'), 'querbeet')
        self.assertEqual(name_schluessel('Bücherschrank am Ring'), name_schluessel('BÜCHERSCHRANK  Am-Ring.'))
        # Gegenprobe: Buchstaben und Ziffern bleiben.
        self.assertNotEqual(name_schluessel('Garten 1'), name_schluessel('Garten 2'))
        self.assertNotEqual(name_schluessel('Rosengarten'), name_schluessel('Rosen garten Süd'))

    def test_name_schluessel_umschrift(self):
        self.assertEqual(name_schluessel('Gießwasser'), 'giesswasser')
        self.assertEqual(name_schluessel('Repair-Café'), 'repaircafe')
        self.assertEqual(name_schluessel('Offener Bücherschrank'), 'offenerbuecherschrank')
        self.assertEqual(name_schluessel('Bücherschrank'), name_schluessel('Buecherschrank'))
        self.assertEqual(name_schluessel('GÄRTEN'), 'gaerten')
        # Gegenprobe: ohne Umlaut bleibt der Name, wie er ist.
        self.assertNotEqual(name_schluessel('Garten'), name_schluessel('Gärten'))

    def test_liste_der_allerweltsnamen(self):
        self.assertEqual(sorted(orte.ALLERWELTSNAMEN), sorted([
            'brunnen', 'trinkbrunnen', 'trinkwasser', 'wasser', 'wasch', 'giesswasser',
            'wasserstelle', 'buecherschrank', 'offenerbuecherschrank', 'buecherbox',
            'buecherzelle', 'givebox', 'verschenkbox', 'verschenkregal', 'fairteiler',
            'foodsharing', 'gemeinschaftsgarten', 'garten', 'repaircafe', 'refill',
            'wasserhahn', 'fontana', 'fontaine', 'fontaene', 'laufbrunnen', 'zierbrunnen',
            'trinkwasserspender', 'thermalwassertrinkbrunnen', 'eurotrinkbrunnen', 'kastenbrunnen']))
        for n in orte.ALLERWELTSNAMEN:
            self.assertEqual(name_schluessel(n), n, 'normalisiert wie beim Vergleich')
        self.assertEqual(set(orte.STANDARDNAMEN), set(orte.ART_NAMEN), 'jede Art')

    def test_allgemeine_namen_nur_unter_30_m(self):
        # Seit dem 13.11.2026: unter 30 m derselbe Ort, darüber zwei (bis
        # dahin wurden allgemeine Namen nie zusammengeführt).
        for k, name in (('trinkbrunnen', 'Brunnen'), ('trinkbrunnen', 'Gießwasser'),
                        ('trinkbrunnen', 'Wasch'), ('trinkbrunnen', 'Wasser-Stelle'),
                        ('buecherschrank', 'Offener Bücherschrank'), ('buecherschrank', 'Bücher-Box'),
                        ('buecherschrank', 'Bücherzelle'), ('verschenkbox', 'Give-Box'),
                        ('fairteiler', 'Foodsharing'), ('garten', 'Garten'),
                        ('repaircafe', 'Repair Café'), ('refill', 'REFILL'),
                        ('trinkbrunnen', 'Wasserhahn'), ('trinkbrunnen', 'Fontana'),
                        ('trinkbrunnen', 'Fontaine'), ('trinkbrunnen', 'Fontäne'),
                        ('trinkbrunnen', 'Lauf-Brunnen'), ('trinkbrunnen', 'Zierbrunnen'),
                        ('trinkbrunnen', 'Trinkwasserspender'),
                        ('trinkbrunnen', 'Thermalwasser-Trinkbrunnen'),
                        ('trinkbrunnen', 'Euro-Trinkbrunnen'), ('trinkbrunnen', 'Kastenbrunnen')):
            self.assertTrue(allerweltsname(name), name)
            nah = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.NAH_ALLGEMEIN)]
            self.assertEqual(self.ids(nah), ['n1'], name)
            weit = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.WEIT_ALLGEMEIN)]
            self.assertEqual(self.ids(weit), ['n1', 'n2'], name)
        # Gegenprobe: ein Name, der ein Allerweltswort nur enthält, ist eigen
        # und gilt bis 200 m.
        for k, name in (('trinkbrunnen', 'Brunnen am Markt'), ('buecherschrank', 'Bücherschrank am Ring'),
                        ('garten', 'Garten am Mer'), ('trinkbrunnen', 'Fontana di Piazza'),
                        ('trinkbrunnen', 'Wasserhahn Friedhof Süd')):
            self.assertFalse(allerweltsname(name), name)
            e = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.NAH)]
            self.assertEqual(self.ids(e), ['n1'], name)

    def test_trinkwasserspender_150_m_bleiben_zwei(self):
        e = [ort('n1', 'Trinkwasserspender', k='trinkbrunnen'),
             ort('n2', 'Trinkwasserspender', k='trinkbrunnen', lat=50.9 + 0.001349)]
        self.assertAlmostEqual(abstand_m(e[0], e[1]), 150.0, delta=0.5)
        behalten, zusammen = doppelte_zusammenfuehren(e)
        self.assertEqual([x['id'] for x in behalten], ['n1', 'n2'])
        self.assertEqual(zusammen, {})

    def test_trinkwasserspender_10_m_werden_einer(self):
        e = [ort('n1', 'Trinkwasserspender', k='trinkbrunnen'),
             ort('n2', 'Trinkwasserspender', k='trinkbrunnen', lat=50.9 + 0.00009)]
        self.assertAlmostEqual(abstand_m(e[0], e[1]), 10.0, delta=0.5)
        behalten, zusammen = doppelte_zusammenfuehren(e)
        self.assertEqual([x['id'] for x in behalten], ['n1'])
        self.assertEqual(zusammen, {'trinkbrunnen': 1})

    def test_standardnamen_gelten_fuer_jede_art(self):
        # Die Standardnamen der App, deutsch und englisch, seit Runde 39 für
        # jede Art: auch zwei Trinkbrunnen namens „Refill-Station“ 31 m
        # auseinander bleiben zwei und ein Garten namens „Drinking fountain“.
        # Seit Runde 54 acht Arten (dazu `markt`, „Markt“ / „Market“).
        alle = [(k, n) for k, namen in orte.STANDARDNAMEN.items() for n in namen]
        self.assertEqual(len(alle), 16)
        for k_name, name in alle:
            for k in orte.ART_NAMEN:
                self.assertTrue(allerweltsname(name), name)
                weit = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.WEIT_ALLGEMEIN)]
                if k == 'markt':
                    # Märkte: immer die Grenze der eigenen Namen (200 m).
                    self.assertEqual(self.ids(weit), ['n1'], (k, name))
                    weit = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.WEIT)]
                self.assertEqual(self.ids(weit), ['n1', 'n2'], (k, name))
                nah = [ort('n1', name, k=k), ort('n2', name, k=k, lat=self.NAH_ALLGEMEIN)]
                self.assertEqual(self.ids(nah), ['n1'], (k, name))
        # Gegenprobe: ein Name, der einen Standardnamen nur enthält, ist eigen.
        for name in ('Refill-Station am Markt', 'Trinkbrunnen Domplatte', 'Community garden Ehrenfeld'):
            self.assertFalse(allerweltsname(name), name)
            e = [ort('n1', name, k='trinkbrunnen'), ort('n2', name, k='trinkbrunnen', lat=self.NAH)]
            self.assertEqual(self.ids(e), ['n1'], name)

    def test_strassennamen_ohne_zusatz_sind_allgemein(self):
        for name in ('Dorfstrasse', 'Dorfstraße', 'Karl-Marx-Straße', 'Hauptstr.', 'Lindenweg',
                     'Brunngasse', 'Mittelgässli', 'Marktplatz', 'Lange Gasse', 'Alter Markt',
                     'Am Alten Markt', 'Am Markt', 'An der Allee', 'Rue du Marché', 'Via Cantonale',
                     'Place de la Gare'):
            self.assertTrue(orte.strassenname(name), name)
            self.assertTrue(allerweltsname(name), name)
        # Gegenprobe: mit Hausnummer, mit Zusatz oder ohne Straßenwort eigen;
        # darunter Namen vom 11.11.2026, die eine Regel nach der Endung (-e,
        # -er) für Straßennamen hielt. „Kölner Straße“ (Adjektiv nicht in der
        # Liste) zählt darum auch als eigen.
        for name in ('Dorfstrasse 5', 'Brunnen Dorfstrasse', 'Brunnen am Markt', 'Brunnen Marktplatz',
                     'Gemeinschaftsgarten Lindenweg', 'Fontaine de la Place', 'Der Läufer', 'Querbeet',
                     'Rue', 'Am Brunnen', 'Die Lesebank', 'Bücherzelle am Markt', 'Trinkwassersäule Markt',
                     'Bücherzelle Danziger Straße', 'Trinkwasserspender am Roßweiner Markt',
                     'Kölner Straße'):
            self.assertFalse(orte.strassenname(name), name)
            self.assertFalse(allerweltsname(name), name)

    def test_dorfstrasse_zwei_brunnen(self):
        # Zwei Trinkbrunnen „Dorfstrasse“ in CH (Auszug vom 11.11.2026) 193 m
        # auseinander: Mit 200 m für alle Namen fiel n1094418955 weg (Pages-Stand
        # vom 12.11.2026); als Straßenname gelten 30 m, beide bleiben.
        e = [ort('n1094418955', 'Dorfstrasse', k='trinkbrunnen', lat=47.53396, lon=8.25474),
             ort('n791450067', 'Dorfstrasse', k='trinkbrunnen', lat=47.53267, lon=8.25646)]
        self.assertAlmostEqual(abstand_m(e[0], e[1]), 193.0, places=0)
        self.assertEqual(self.ids(e), ['n1094418955', 'n791450067'])

    def test_allgemein_gilt_fuer_die_ganze_gruppe(self):
        # „Dorf Strasse“ allein wäre eigen (kein Adjektiv vor „Strasse“), hat
        # aber denselben Schlüssel wie der Straßenname „Dorfstrasse“: Die Gruppe
        # gilt als allgemein, 100 m auseinander bleiben beide.
        self.assertFalse(allerweltsname('Dorf Strasse'))
        e = [ort('n1', 'Dorf Strasse', k='trinkbrunnen'),
             ort('n2', 'Dorfstrasse', k='trinkbrunnen', lat=50.9 + 0.0009)]
        self.assertEqual(self.ids(e), ['n1', 'n2'])
        self.assertEqual(self.ids(list(reversed(e))), ['n2', 'n1'])

    def test_querbeet_koeln_eine_einrichtung(self):
        # Die drei Knoten des Gartens „Querbeet“ in Köln (Auszug vom
        # 11.11.2026, Betreiber Querbeet e.V.): 113 m, 128 m und 17 m
        # auseinander, alle ohne Adresse und Öffnungszeiten. Ein eigener Name,
        # also 200 m: Es bleibt einer, der mit der kleinsten ID. Bis zum
        # 12.11.2026 (100 m) blieben zwei.
        e = [ort('n11199147603', 'Querbeet', lat=50.9384, lon=6.93289),
             ort('n11199147604', 'Querbeet', lat=50.93846, lon=6.9345),
             ort('n11199147605', 'Querbeet', lat=50.93854, lon=6.9347)]
        self.assertAlmostEqual(abstand_m(e[0], e[1]), 113.0, places=0)
        self.assertAlmostEqual(abstand_m(e[0], e[2]), 127.8, places=1)
        self.assertAlmostEqual(abstand_m(e[1], e[2]), 16.6, places=1)
        self.assertFalse(allerweltsname('Querbeet'))
        behalten, zusammen = doppelte_zusammenfuehren(e)
        self.assertEqual([x['id'] for x in behalten], ['n11199147603'])
        self.assertEqual(zusammen, {'garten': 2})

    def test_gleiche_art_gleicher_name_unter_200_m(self):
        e = [ort('n1', 'Querbeet'), ort('n2', 'querbeet', lat=self.NAH)]
        behalten, zusammen = doppelte_zusammenfuehren(e)
        self.assertEqual([x['id'] for x in behalten], ['n1'])
        self.assertEqual(zusammen, {'garten': 1})

    def test_gegenproben_nicht_zusammenfuehren(self):
        # Knapp über 200 m.
        self.assertEqual(self.ids([ort('n1', 'Querbeet'), ort('n2', 'Querbeet', lat=self.WEIT)]), ['n1', 'n2'])
        # Andere Art, gleicher Name, gleiche Stelle.
        self.assertEqual(self.ids([ort('n1', 'Am Markt', k='trinkbrunnen'),
                                   ort('n2', 'Am Markt', k='buecherschrank')]), ['n1', 'n2'])
        # Anderer Name an derselben Stelle.
        self.assertEqual(self.ids([ort('n1', 'Querbeet'), ort('n2', 'Querbeet 2')]), ['n1', 'n2'])
        # Ohne Namen nie, auch an derselben Stelle; ebenso ein Name nur aus Satzzeichen.
        self.assertEqual(self.ids([ort('n1', k='trinkbrunnen'), ort('n2', k='trinkbrunnen')]), ['n1', 'n2'])
        self.assertEqual(self.ids([ort('n1', '-'), ort('n2', '–')]), ['n1', 'n2'])
        self.assertEqual(self.ids([ort('n1', 'Querbeet'), ort('n2')]), ['n1', 'n2'])

    def test_behalten_wird_der_mit_den_meisten_angaben(self):
        e = [ort('n1', 'Querbeet', adresse='Ring 1'),
             ort('n2', 'Querbeet', adresse='Ring 1', oeffnung='Mo-Fr 10:00-18:00'),
             ort('n3', 'Querbeet')]
        behalten, zusammen = doppelte_zusammenfuehren(e)
        self.assertEqual([x['id'] for x in behalten], ['n2'])
        self.assertEqual(behalten[0]['oeffnung'], 'Mo-Fr 10:00-18:00')
        self.assertEqual(zusammen, {'garten': 2})
        # Öffnungszeiten zählen wie eine Adresse.
        self.assertEqual(self.ids([ort('n1', 'A'), ort('n2', 'A', oeffnung='24/7')]), ['n2'])

    def test_gleichstand_kleinere_id(self):
        # Als Zahl, nicht als Text: n9 vor n10 (als Text wäre n10 kleiner).
        self.assertEqual(self.ids([ort('n10', 'A'), ort('n9', 'A')]), ['n9'])
        # Typ in OSM-Reihenfolge: Knoten vor Weg vor Relation.
        self.assertEqual(self.ids([ort('w1', 'A'), ort('n5', 'A')]), ['n5'])
        self.assertEqual(self.ids([ort('r1', 'A'), ort('w7', 'A')]), ['w7'])

    def test_keine_ketten(self):
        # n1 und n3 liegen 360 m auseinander, n2 dazwischen: n2 geht in n1 auf,
        # n3 bleibt, weil es von n1 zu weit weg ist (Grenze 200 m).
        schritt = 0.00162  # etwa 180 m
        e = [ort('n1', 'A'), ort('n2', 'A', lat=50.9 + schritt), ort('n3', 'A', lat=50.9 + 2 * schritt)]
        self.assertEqual(self.ids(e), ['n1', 'n3'])

    def test_reihenfolge_bleibt(self):
        e = [ort('n5', 'B', k='fairteiler'), ort('n1', 'A'), ort('n3', 'C', k='refill'), ort('n2', 'A')]
        self.assertEqual(self.ids(e), ['n5', 'n1', 'n3'])

    def test_umwandeln_fuehrt_zusammen_und_zaehlt(self):
        roh = {'osm3s': {'timestamp_osm_base': '2026-11-09T18:00:00Z'}, 'elements': [
            knoten(1, {'leisure': 'garden', 'garden:type': 'community', 'name': 'Querbeet'}),
            knoten(2, {'leisure': 'garden', 'garden:type': 'community', 'name': 'Quer beet',
                       'opening_hours': 'Sa 10:00-14:00'}, lat=50.93759 + 0.0005),
            knoten(3, {'amenity': 'drinking_water'}), knoten(4, {'amenity': 'drinking_water'})]}
        d, zusammen = hole_orte.umwandeln(roh)
        self.assertEqual([e['id'] for e in d['eintraege']], ['n2', 'n3', 'n4'])
        self.assertEqual(zusammen, {'garten': 1})
        zeilen = hole_orte.zusammenfassung('de', d, zusammen)
        self.assertEqual(len(zeilen), len(orte.ART_NAMEN) + 1)
        self.assertIn('garten', zeilen[0])
        self.assertTrue(zeilen[0].endswith('1  (1 zusammengeführt)'), zeilen[0])
        self.assertTrue(zeilen[-1].endswith('3  (1 zusammengeführt)'), zeilen[-1])


HEUTE = datetime.date(2026, 11, 9)


def datei(eintraege, stand='2026-11-09'):
    return {'stand': stand, 'lizenz': orte.LIZENZ, 'eintraege': eintraege}


def gueltig(land='de', n=10, k='trinkbrunnen'):
    lat, lon = {'de': (50.9, 6.9), 'at': (48.2, 16.4), 'ch': (47.4, 8.5)}[land]
    return [{'id': 'n%d' % i, 'k': k, 'lat': lat, 'lon': lon} for i in range(n)]


class Pruefung(unittest.TestCase):
    # Die Testdateien sind klein; die Untergrenze prüfen eigene Tests.
    def setUp(self):
        self.min_alt = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1

    def tearDown(self):
        pruefe_orte.MIN_EINTRAEGE = self.min_alt

    def pruefen(self, ordner, vorher=None):
        return pruefe_orte.pruefen(ordner, vorher, heute=HEUTE)

    def ordner(self, inhalte, roh=None):
        d = tempfile.mkdtemp()
        for land in ('de', 'at', 'ch'):
            with open(os.path.join(d, land + '.json'), 'w', encoding='utf-8') as f:
                if roh and land in roh:
                    f.write(roh[land])
                else:
                    json.dump(inhalte.get(land, datei(gueltig(land))), f, separators=(',', ':'))
        return d

    def test_gueltig(self):
        self.assertEqual(self.pruefen(self.ordner({})), [])

    def test_koordinate_ausserhalb(self):
        e = gueltig('ch')
        e[0]['lat'] = 52.5  # Berlin
        f = self.pruefen(self.ordner({'ch': datei(e)}))
        self.assertTrue(any('außerhalb' in x for x in f), f)

    def test_schema(self):
        e = gueltig()
        e[0]['k'] = 'leihladen'
        e[1]['lat'] = 50.123456
        e[2]['farbe'] = 'gruen'
        e[3]['id'] = 'n0'
        f = self.pruefen(self.ordner({'de': datei(e, stand='9.11.2026')}))
        self.assertTrue(any("Art 'leihladen'" in x for x in f), f)
        self.assertTrue(any('lat 50.123456' in x for x in f), f)
        self.assertTrue(any('farbe' in x for x in f), f)
        self.assertTrue(any("id 'n0'" in x for x in f), f)
        self.assertTrue(any('stand' in x for x in f), f)

    def test_kaputtes_json_und_fehlende_datei(self):
        d = self.ordner({}, roh={'at': '{"stand":'})
        os.remove(os.path.join(d, 'ch.json'))
        f = self.pruefen(d)
        self.assertTrue(any('at: kein JSON' in x for x in f), f)
        self.assertTrue(any('ch: Datei fehlt' in x for x in f), f)

    def test_rueckgang_ueber_30_prozent(self):
        vorher = self.ordner({'de': datei(gueltig(n=100))})
        self.assertEqual(self.pruefen(self.ordner({'de': datei(gueltig(n=70))}), vorher), [])
        f = self.pruefen(self.ordner({'de': datei(gueltig(n=69))}), vorher)
        self.assertTrue(any('fällt von 100 auf 69' in x for x in f), f)
        # Eine Art verschwindet ganz.
        f = self.pruefen(self.ordner({'de': datei(gueltig(n=100, k='refill'))}), vorher)
        self.assertTrue(any('trinkbrunnen fällt von 100 auf 0' in x for x in f), f)

    def test_ohne_vorherige_datei_kein_vergleich(self):
        leer = tempfile.mkdtemp()
        self.assertEqual(self.pruefen(self.ordner({'de': datei(gueltig(n=1))}), leer), [])

    def test_untergrenze_eintraege(self):
        # Am 9.11.2026 ging ohne sie eine leere DE-Datei raus.
        pruefe_orte.MIN_EINTRAEGE = 1000
        self.assertEqual(self.pruefen(self.ordner({l: datei(gueltig(l, n=1000)) for l in ('de', 'at', 'ch')})), [])
        f = self.pruefen(self.ordner({l: datei(gueltig(l, n=1000)) for l in ('at', 'ch')} | {'de': datei([])}))
        self.assertEqual(f, ['de: nur 0 Einträge (mindestens 1000)'])
        f = self.pruefen(self.ordner({l: datei(gueltig(l, n=1000)) for l in ('de', 'ch')} | {'at': datei(gueltig('at', n=999))}))
        self.assertEqual(f, ['at: nur 999 Einträge (mindestens 1000)'])

    def test_altersgrenze_entfaellt_nur_fuer_die_veroeffentlichte_datei(self):
        # Runde 59b: Ein Land, das wie online bleibt (zu_alt), hält die frischen nicht auf. Eine
        # geänderte Datei mit demselben alten Stand fällt weiter durch.
        alt_min = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1
        try:
            neu, vorher = tempfile.mkdtemp(), tempfile.mkdtemp()
            for land in orte.LAENDER:
                d = datei(gueltig(land, n=3), stand='2026-10-01')  # 39 Tage vor HEUTE + 30
                for ordner in (neu, vorher):
                    with open(os.path.join(ordner, land + '.json'), 'w', encoding='utf-8') as f:
                        json.dump(d, f)
            heute = datetime.date(2026, 11, 9)
            self.assertEqual(pruefe_orte.pruefen(neu, vorher, heute=heute), [])
            d = datei(gueltig('at', n=4), stand='2026-10-01')
            with open(os.path.join(neu, 'at.json'), 'w', encoding='utf-8') as f:
                json.dump(d, f)
            self.assertEqual(pruefe_orte.pruefen(neu, vorher, heute=heute),
                             ['at: stand 2026-10-01 ist 39 Tage alt (höchstens 30)'])
            self.assertIn('de: stand 2026-10-01 ist 39 Tage alt (höchstens 30)', pruefe_orte.pruefen(neu, None, heute=heute))
        finally:
            pruefe_orte.MIN_EINTRAEGE = alt_min

    def test_stand_hoechstens_30_tage_alt(self):
        self.assertEqual(self.pruefen(self.ordner({'de': datei(gueltig(), stand='2026-10-10')})), [])
        f = self.pruefen(self.ordner({'de': datei(gueltig(), stand='2026-10-09')}))
        self.assertEqual(f, ['de: stand 2026-10-09 ist 31 Tage alt (höchstens 30)'])

    def test_groesse_ueber_8_mb(self):
        d = self.ordner({})
        with open(os.path.join(d, 'de.json'), 'a', encoding='utf-8') as f:
            f.write(' ' * (8 * 1024 * 1024))
        f = self.pruefen(d)
        self.assertTrue(any('mehr als 8 MB' in x for x in f), f)


    def test_lizenz_ohne_uri(self):
        d = datei(gueltig())
        d['lizenz'] = 'ODbL 1.0, © OpenStreetMap-Mitwirkende'
        f = self.pruefen(self.ordner({'de': d}))
        self.assertEqual(f, ['de: lizenz ohne https://opendatacommons.org/licenses/odbl/1-0/'])


class Rueckgang(unittest.TestCase):
    """Audit 11.4: Der Rückgang einer Art zählt erst ab 20 Einträgen vorher,
    die Summe des Lands immer."""

    # So stand AT am 12.11.2026 online (gemessen).
    AT = {'buecherschrank': 567, 'fairteiler': 17, 'garten': 196, 'refill': 1,
          'repaircafe': 9, 'trinkbrunnen': 8489, 'verschenkbox': 11}

    def test_faelle_aus_dem_audit_laufen_durch(self):
        neu = dict(self.AT, refill=0, repaircafe=6)
        self.assertEqual(pruefe_orte.rueckgang_fehler('at', neu, self.AT), [])
        # Auch kleine Arten ganz weg (verschenkbox 11 → 0, fairteiler 17 → 0).
        neu = dict(self.AT, refill=0, verschenkbox=0, fairteiler=0)
        self.assertEqual(pruefe_orte.rueckgang_fehler('at', neu, self.AT), [])

    def test_echter_einbruch_scheitert(self):
        f = pruefe_orte.rueckgang_fehler('at', dict(self.AT, trinkbrunnen=5000), self.AT)
        self.assertEqual(f, ['at: trinkbrunnen fällt von 8489 auf 5000 (mehr als 30 %)',
                             'at: zusammen fällt von 9290 auf 5801 (mehr als 30 %)'])
        f = pruefe_orte.rueckgang_fehler('at', dict(self.AT, buecherschrank=300), self.AT)
        self.assertEqual(f, ['at: buecherschrank fällt von 567 auf 300 (mehr als 30 %)'])

    def test_grenze_bei_20(self):
        self.assertEqual(pruefe_orte.MIN_VORHER, 20)
        alt = {'refill': 20, 'trinkbrunnen': 5000}
        self.assertEqual(pruefe_orte.rueckgang_fehler('de', {'refill': 14, 'trinkbrunnen': 5000}, alt), [])
        self.assertEqual(pruefe_orte.rueckgang_fehler('de', {'refill': 13, 'trinkbrunnen': 5000}, alt),
                         ['de: refill fällt von 20 auf 13 (mehr als 30 %)'])
        alt = {'refill': 19, 'trinkbrunnen': 5000}
        self.assertEqual(pruefe_orte.rueckgang_fehler('de', {'trinkbrunnen': 5000}, alt), [])

    def test_summe_immer(self):
        # Lauter kleine Arten, jede unter 20: die Summe fällt trotzdem auf.
        alt = {k: 19 for k in orte.ART_NAMEN}
        f = pruefe_orte.rueckgang_fehler('ch', {k: 9 for k in orte.ART_NAMEN}, alt)
        n = len(orte.ART_NAMEN)
        self.assertEqual(n, 8, 'seit Runde 54 mit markt')
        self.assertEqual(f, ['ch: zusammen fällt von %d auf %d (mehr als 30 %%)' % (19 * n, 9 * n)])

    def test_ueber_pruefen_mit_vorheriger_datei(self):
        alt_min = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1
        try:
            vorher = tempfile.mkdtemp()
            neu = tempfile.mkdtemp()
            for ordner, refill in ((vorher, 1), (neu, 0)):
                for land in ('de', 'at', 'ch'):
                    e = gueltig(land, n=100) + [dict(gueltig(land, n=1, k='refill')[0], id='n9%d' % i)
                                                 for i in range(refill)]
                    with open(os.path.join(ordner, land + '.json'), 'w', encoding='utf-8') as d:
                        json.dump(datei(e), d)
            self.assertEqual(pruefe_orte.pruefen(neu, vorher, heute=HEUTE), [])
        finally:
            pruefe_orte.MIN_EINTRAEGE = alt_min


class _Geofabrik(http.server.BaseHTTPRequestHandler):
    """Lokaler Ersatz für download.geofabrik.de: `antworten` je Pfad eine
    Liste von (Status, Kopfzeilen, Körper); die letzte gilt weiter."""
    antworten = {}
    anfragen = []

    def do_GET(self):
        type(self).anfragen.append(self.path)
        liste = type(self).antworten.get(self.path) or [(404, {}, b'')]
        status, kopf, koerper = liste.pop(0) if len(liste) > 1 else liste[0]
        self.send_response(status)
        for k, v in kopf.items():
            self.send_header(k, v)
        if 'Content-Length' not in kopf and status != 307:
            self.send_header('Content-Length', str(len(koerper)))
        self.end_headers()
        self.wfile.write(koerper)
        self.close_connection = True

    def log_message(self, *a):
        pass


class _MitGeofabrik:
    """Der lokale Server für die Download-Tests (selbst ohne Tests)."""
    INHALT = b'PBF' * 400  # 1200 Byte

    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(('127.0.0.1', 0), _Geofabrik)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.basis = 'http://127.0.0.1:%d/' % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        import geofabrik
        self.geofabrik = geofabrik
        _Geofabrik.anfragen = []
        md5 = hashlib.md5(self.INHALT).hexdigest()
        # Wie Geofabrik: -latest leitet auf die Datei mit Datum weiter.
        _Geofabrik.antworten = {
            '/europe/switzerland-latest.osm.pbf': [(307, {'Location': '/europe/switzerland-261111.osm.pbf'}, b'')],
            '/europe/switzerland-261111.osm.pbf': [(200, {}, self.INHALT)],
            '/europe/switzerland-261111.osm.pbf.md5': [(200, {}, ('%s  switzerland-261111.osm.pbf\n' % md5).encode())],
        }
        self.ziel = os.path.join(tempfile.mkdtemp(), 'ch.osm.pbf')
        self.stderr = sys.stderr
        sys.stderr = io.StringIO()

    def tearDown(self):
        sys.stderr = self.stderr

    def pbf_abrufe(self):
        return [p for p in _Geofabrik.anfragen if p.endswith('261111.osm.pbf')]


class Download(_MitGeofabrik, unittest.TestCase):
    """Audit 11.5: Länge und .md5 prüfen; hier mit drei Versuchen."""

    def laden(self):
        return self.geofabrik.laden('ch', self.ziel, quelle=self.basis + '%s-latest.osm.pbf', pausen=(0, 0))

    def test_vollstaendig_und_md5_neben_der_datei(self):
        ende = self.laden()
        self.assertTrue(ende.endswith('/europe/switzerland-261111.osm.pbf'), ende)
        with open(self.ziel, 'rb') as d:
            self.assertEqual(d.read(), self.INHALT)
        self.assertEqual(len(self.pbf_abrufe()), 1)

    def test_md5_der_latest_adresse_als_rueckfall(self):
        a = _Geofabrik.antworten
        a['/europe/switzerland-latest.osm.pbf.md5'] = a.pop('/europe/switzerland-261111.osm.pbf.md5')
        self.laden()
        self.assertIn('/europe/switzerland-latest.osm.pbf.md5', _Geofabrik.anfragen)

    def test_halber_download_dreimal_dann_abbruch(self):
        # Content-Length 1200, nach 600 Byte zu: Pythons read(amt) meldet das nicht selbst.
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [
            (200, {'Content-Length': str(len(self.INHALT))}, self.INHALT[:600])]
        with self.assertRaises(SystemExit) as ctx:
            self.laden()
        self.assertIn('nach 3 Versuchen', str(ctx.exception))
        self.assertEqual(len(self.pbf_abrufe()), 3)
        self.assertIn('600 von 1200 Byte', sys.stderr.getvalue())

    def test_falsche_pruefsumme_zweimal_dann_abbruch(self):
        # Bis Runde 53 dreimal (alle Versuche); seit Runde 54 höchstens zwei
        # ganze Längen je Land und Lauf (Geofabriks „Download responsibly!“).
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf.md5'] = [
            (200, {}, b'0123456789abcdef0123456789abcdef  switzerland-261111.osm.pbf\n')]
        with self.assertRaises(SystemExit):
            self.laden()
        self.assertEqual(len(self.pbf_abrufe()), 2)
        self.assertIn('Prüfsumme', sys.stderr.getvalue())
        self.assertIn('schon 2400 Byte geladen (2-mal die Länge des Auszugs), kein weiterer Versuch',
                      sys.stderr.getvalue())

    def test_ohne_md5_abbruch(self):
        del _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf.md5']
        with self.assertRaises(SystemExit):
            self.laden()
        self.assertIn('keine .md5', sys.stderr.getvalue())

    def test_erst_503_dann_200(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [
            (503, {}, b'busy'), (200, {}, self.INHALT)]
        self.laden()
        self.assertEqual(len(self.pbf_abrufe()), 2)
        self.assertIn('Versuch 1 von 3 gescheitert', sys.stderr.getvalue())
        with open(self.ziel, 'rb') as d:
            self.assertEqual(d.read(), self.INHALT)

    def test_gesperrt_oder_zu_viele_ohne_wiederholung(self):
        # Runde 54: Sperrt oder bremst Geofabrik (401, 403, 429), kein
        # weiterer Versuch.
        self.assertEqual(self.geofabrik.ABLEHNUNG, (401, 403, 429))
        for status in self.geofabrik.ABLEHNUNG:
            _Geofabrik.anfragen = []
            _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [(status, {}, b'nein')]
            with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
                self.laden()
            self.assertEqual(len(self.pbf_abrufe()), 1, status)
            self.assertIn('nach 1 Versuchen', str(ctx.exception))
            self.assertIn('Geofabrik lehnt ab (%d), kein weiterer Versuch' % status, sys.stderr.getvalue())
            # Die Adresse nach der Weiterleitung steht im Protokoll.
            self.assertIn('(%seurope/switzerland-261111.osm.pbf)' % self.basis, sys.stderr.getvalue())

    def test_404_und_andere_werden_wiederholt(self):
        # Wie am 21.11.2026 um 01:06 UTC (Lauf 44848127410): DE gab einmal
        # 404; bis zur Korrektur brach das den Lauf sofort ab.
        for status in (404, 408, 410, 500, 502, 503):
            _Geofabrik.anfragen = []
            _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [(status, {}, b'x'), (200, {}, self.INHALT)]
            self.laden()
            self.assertEqual(len(self.pbf_abrufe()), 2, status)

    def test_zu_wenig_platz_ohne_wiederholung_und_ohne_datei(self):
        alt = self.geofabrik.freier_platz
        try:
            self.geofabrik.freier_platz = lambda ordner: len(self.INHALT) + self.geofabrik.RESERVE - 1
            with self.assertRaises(self.geofabrik.Gescheitert):
                self.laden()
        finally:
            self.geofabrik.freier_platz = alt
        self.assertEqual(len(self.pbf_abrufe()), 1, 'kein zweiter Versuch')
        self.assertIn('zu wenig Platz', sys.stderr.getvalue())
        self.assertIn('kein weiterer Versuch', sys.stderr.getvalue())
        self.assertFalse(os.path.exists(self.ziel), 'nichts angefangen')
        # Mit genau genug Platz klappt es.
        try:
            self.geofabrik.freier_platz = lambda ordner: len(self.INHALT) + self.geofabrik.RESERVE
            self.laden()
        finally:
            self.geofabrik.freier_platz = alt

    def test_schreiben_scheitert_ohne_wiederholung(self):
        import errno
        echt = open

        class VolleDatei:
            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def write(self, stueck):
                raise OSError(errno.ENOSPC, 'No space left on device')
        self.geofabrik.open = lambda pfad, modus='r', *a, **k: (VolleDatei() if modus == 'wb'
                                                                 else echt(pfad, modus, *a, **k))
        try:
            with self.assertRaises(self.geofabrik.Gescheitert):
                self.laden()
        finally:
            del self.geofabrik.open
        self.assertEqual(len(self.pbf_abrufe()), 1)
        self.assertIn('Schreiben gescheitert', sys.stderr.getvalue())

    def test_protokoll_nennt_die_geladenen_byte(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [
            (200, {'Content-Length': str(len(self.INHALT))}, self.INHALT[:600]), (200, {}, self.INHALT)]
        self.laden()
        protokoll = sys.stderr.getvalue()
        self.assertIn('Versuch 1 von 3 gescheitert: 600 von 1200 Byte (600 Byte geladen)', protokoll)
        self.assertIn('ch: 1800 Byte in 2 Versuch(en) geladen', protokoll)

    def test_ohne_content_length(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [
            (200, {'Content-Length': 'x'}, self.INHALT)]
        with self.assertRaises(SystemExit):
            self.laden()
        self.assertIn('ohne Content-Length', sys.stderr.getvalue())


class Wiederholung(_MitGeofabrik, unittest.TestCase):
    """Seit dem 20.11.2026: wachsende Pausen, Zeitgrenze, Diagnose. Der Lauf
    vom 16.11.2026 gab nach drei Versuchen in vier Minuten auf."""

    def setUp(self):
        super().setUp()
        self.pausen = []

    def laden(self, **mehr):
        mehr.setdefault('schlafen', self.pausen.append)
        return self.geofabrik.laden('ch', self.ziel, quelle=self.basis + '%s-latest.osm.pbf', **mehr)

    def test_vorgabe_fuenf_versuche_in_hoechstens_30_minuten(self):
        self.assertEqual(self.geofabrik.PAUSEN, (60, 120, 240, 480))
        self.assertEqual(list(self.geofabrik.PAUSEN), sorted(set(self.geofabrik.PAUSEN)), 'jede Pause länger')
        self.assertLessEqual(sum(self.geofabrik.PAUSEN), self.geofabrik.ZEITGRENZE)
        self.assertEqual(self.geofabrik.ZEITGRENZE, 30 * 60)

    def test_wachsende_pause_bis_es_klappt(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [
            (503, {}, b'busy'), (503, {}, b'busy'), (503, {}, b'busy'), (200, {}, self.INHALT)]
        ende = self.laden()
        self.assertTrue(ende.endswith('/europe/switzerland-261111.osm.pbf'))
        self.assertEqual(self.pausen, [60, 120, 240])
        self.assertEqual(len(self.pbf_abrufe()), 4)
        self.assertIn('Versuch 3 von 5 gescheitert', sys.stderr.getvalue())
        with open(self.ziel, 'rb') as d:
            self.assertEqual(d.read(), self.INHALT)

    def test_fuenf_versuche_dann_gescheitert(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [(503, {}, b'busy')]
        with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
            self.laden()
        self.assertIn('nach 5 Versuchen', str(ctx.exception))
        self.assertIsInstance(ctx.exception, SystemExit)
        self.assertNotEqual(ctx.exception.code, 0)
        self.assertEqual(self.pausen, [60, 120, 240, 480])
        self.assertEqual(len(self.pbf_abrufe()), 5)
        # Der Server hat geantwortet (503): keine Netz-Diagnose.
        self.assertNotIn('Diagnose', sys.stderr.getvalue())

    def test_zeitgrenze_beendet_die_versuche(self):
        _Geofabrik.antworten['/europe/switzerland-261111.osm.pbf'] = [(503, {}, b'busy')]
        # Jeder Versuch kostet 500 s: Nach dem zweiten stehen 1000 s auf der
        # Uhr, mit der Pause von 120 s wären es mehr als die Grenze von 1100 s.
        zeit = iter(range(0, 100000, 500))
        with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
            self.laden(grenze=1100, uhr=lambda: next(zeit))
        self.assertEqual(self.pausen, [60])
        self.assertEqual(len(self.pbf_abrufe()), 2)
        self.assertIn('nach 2 Versuchen', str(ctx.exception))
        self.assertIn('Zeitgrenze von 1100 s erreicht', sys.stderr.getvalue())

    def test_sperre_alle_ipv4_verweigern_kein_weiterer_versuch(self):
        # Runde 59, Marcels Entscheidung 1: wie am 23.11. und 30.11.2026 auf AWS (alle vier
        # IPv4-Adressen „Connection refused“): ein Versuch, keine Pause, Gescheitert mit sperre.
        # Bis Runde 58 lief derselbe Fall (Port ohne Dienst) fünfmal mit allen Pausen.
        port = freier_port()
        with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
            self.geofabrik.laden('ch', self.ziel, quelle='http://127.0.0.1:%d/%%s-latest.osm.pbf' % port,
                                 schlafen=self.pausen.append)
        self.assertEqual(self.pausen, [], 'keine Pause')
        self.assertTrue(ctx.exception.sperre)
        self.assertIn('nach 1 Versuchen nicht vollständig (Sperre)', str(ctx.exception))
        protokoll = sys.stderr.getvalue()
        self.assertEqual(protokoll.count('gescheitert: <urlopen error'), 1)
        self.assertIn('Diagnose 127.0.0.1: IPv4 127.0.0.1 Port %d: ' % port, protokoll)
        self.assertIn('Connection refused', protokoll.split('Diagnose', 1)[1])
        self.assertIn('ch: Sperre: alle IPv4-Adressen von 127.0.0.1 verweigern die Verbindung, kein weiterer '
                      'Versuch und keine Pause bei Geofabrik', protokoll)

    def test_verbindungsfehler_ohne_sperre_weiter_mit_pausen(self):
        # Verweigert nur eine von zwei IPv4-Adressen (die andere läuft in eine Zeitüberschreitung),
        # ist das keine Sperre: fünf Versuche mit allen Pausen wie bisher, Diagnose nach jedem.
        port = freier_port()
        diagnosen = []
        alt = self.geofabrik.netz_diagnose
        self.geofabrik.netz_diagnose = lambda url, **k: diagnosen.append(url) or [
            ('IPv4', '192.0.2.1', errno.ECONNREFUSED), ('IPv4', '192.0.2.2', errno.ETIMEDOUT),
            ('IPv6', '2001:db8::1', errno.ENETUNREACH)]
        try:
            with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
                self.geofabrik.laden('ch', self.ziel, quelle='http://127.0.0.1:%d/%%s-latest.osm.pbf' % port,
                                     schlafen=self.pausen.append)
        finally:
            self.geofabrik.netz_diagnose = alt
        self.assertFalse(ctx.exception.sperre)
        self.assertEqual(self.pausen, [60, 120, 240, 480])
        self.assertEqual(len(diagnosen), 5, 'eine Diagnose je Versuch')
        self.assertNotIn('Sperre', sys.stderr.getvalue())

    def test_gesperrt_nur_wenn_jede_ipv4_verweigert(self):
        g, R, T, U = self.geofabrik.gesperrt, errno.ECONNREFUSED, errno.ETIMEDOUT, errno.ENETUNREACH
        wie_am_30_11 = [('IPv4', a, R) for a in ('95.216.245.185', '95.217.45.61', '95.216.245.233',
                                                 '95.217.63.98')] + [('IPv6', '2a01:4f9:4a:1767::2', U)]
        self.assertTrue(g(wie_am_30_11))
        self.assertTrue(g([('IPv4', '192.0.2.1', R)]))
        self.assertFalse(g(wie_am_30_11 + [('IPv4', '192.0.2.9', None)]), 'eine Verbindung steht')
        self.assertFalse(g(wie_am_30_11[:3] + [('IPv4', '192.0.2.9', T)]), 'Zeitüberschreitung')
        self.assertFalse(g([('IPv4', '192.0.2.1', U)]), 'Netz nicht erreichbar ist keine Sperre')
        self.assertFalse(g([('IPv6', '2001:db8::1', R)]), 'nur IPv6 zählt nicht')
        self.assertFalse(g([]), 'Namensauflösung gescheitert')
        self.assertFalse(g(None), 'ersetzte Diagnose ohne Ergebnis')

    def test_diagnose_meldet_auch_eine_erreichbare_adresse(self):
        aus = io.StringIO()
        ergebnisse = self.geofabrik.netz_diagnose(self.basis + 'x', aus=aus)
        self.assertIn('IPv4 127.0.0.1 Port %d: Verbindung steht' % self.server.server_port, aus.getvalue())
        self.assertEqual(ergebnisse, [('IPv4', '127.0.0.1', None)])
        self.assertFalse(self.geofabrik.gesperrt(ergebnisse))
        port = freier_port()
        self.assertEqual(self.geofabrik.netz_diagnose('http://127.0.0.1:%d/x' % port, aus=aus),
                         [('IPv4', '127.0.0.1', errno.ECONNREFUSED)])
        self.assertEqual(self.geofabrik.netz_diagnose('https://gibt-es-nicht.invalid/x', aus=aus), [])
        self.assertIn('Diagnose gibt-es-nicht.invalid: Namensauflösung gescheitert', aus.getvalue())


class _Pages(http.server.BaseHTTPRequestHandler):
    """Lokaler Ersatz für GitHub Pages: `dateien` je Pfad (Byte), sonst 404."""
    dateien = {}
    anfragen = []

    def do_GET(self):
        type(self).anfragen.append((self.path, self.headers.get('User-Agent')))
        inhalt = type(self).dateien.get(self.path)
        self.send_response(200 if inhalt is not None else 404)
        self.send_header('Content-Length', str(len(inhalt or b'')))
        self.end_headers()
        self.wfile.write(inhalt or b'')

    def log_message(self, *a):
        pass


class LandFuerLand(unittest.TestCase):
    """Runde 59 (Marcels Entscheidungen 2 bis 5, 30.11.2026): DE nach Geofabrik vom Spiegel der
    GWDG; scheitern alle Quellen eines Lands, bleibt seine veröffentlichte Datei, solange ihr Stand
    höchstens 13 Tage alt ist; ein gescheitertes Land hält die anderen nicht auf. Bis Runde 58
    endete der Lauf beim ersten gescheiterten Auszug (Klasse OhneRueckfall)."""
    HEUTE = datetime.date(2026, 11, 30)

    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(('127.0.0.1', 0), _Pages)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pages = 'http://127.0.0.1:%d' % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        import geofabrik
        self.geofabrik = geofabrik
        self.alt = (geofabrik.holen, geofabrik._einmal_laden, geofabrik.netz_diagnose, geofabrik.elemente,
                    geofabrik.QUELLEN, geofabrik.time.sleep)
        self.pausen = []
        geofabrik.time.sleep = self.pausen.append
        # Auch stdout: geofabrik.holen schreibt „de: Auszug (GWDG-Spiegel) …“; im Protokoll des
        # echten Laufs 46481197652 stand das vor den echten Zeilen und sah aus wie ein Rückfall.
        self.stderr, self.stdout = sys.stderr, sys.stdout
        sys.stderr, sys.stdout = io.StringIO(), io.StringIO()
        hole_orte.genutzt.clear()
        _Pages.dateien, _Pages.anfragen = {}, []
        os.environ.pop('ORTE_QUELLEN_DATEI', None)
        os.environ.pop('ORTE_NUR', None)
        os.environ['ORTE_VEROEFFENTLICHT'] = self.pages
        self.quellen = os.path.join(tempfile.mkdtemp(), 'quellen.json')
        self.ziel = tempfile.mkdtemp()

    def tearDown(self):
        sys.stderr, sys.stdout = self.stderr, self.stdout
        (self.geofabrik.holen, self.geofabrik._einmal_laden, self.geofabrik.netz_diagnose, self.geofabrik.elemente,
         self.geofabrik.QUELLEN, self.geofabrik.time.sleep) = self.alt
        os.environ.pop('ORTE_QUELLEN_DATEI', None)
        os.environ.pop('ORTE_NUR', None)
        os.environ['ORTE_VEROEFFENTLICHT'] = KEIN_PAGES

    MITTE = {'de': (50.93759, 6.96016), 'at': (48.20817, 16.37382), 'ch': (47.37689, 8.54169)}

    def frisch(self, n=1, stand=None, land='de'):
        lat, lon = self.MITTE[land]
        return {'osm3s': {'timestamp_osm_base': (stand or self.HEUTE - datetime.timedelta(days=1)).isoformat()
                          + 'T21:21:00Z'},
                'elements': [knoten(i, {'amenity': 'drinking_water'}, lat=lat, lon=lon) for i in range(1, n + 1)]}

    def veroeffentlichen(self, land, alter_tage, n=3, v2=False):
        """Legt <land>.json (und mit v2 auch v2/<land>.json, passend zu v1, ohne foodsharing) auf den
        lokalen Pages-Ersatz, Stand alter_tage vor HEUTE; gibt die Byte von v1 (mit v2: beide)."""
        import v2_bauen
        stand = (self.HEUTE - datetime.timedelta(days=alter_tage)).isoformat()
        d1 = datei(gueltig(land, n=n), stand=stand)
        inhalt = json.dumps(d1, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        _Pages.dateien['/%s.json' % land] = inhalt
        if not v2:
            return inhalt
        d2 = {'version': 2, 'stand': stand, 'lizenz': d1['lizenz'], 'quellen': [v2_bauen.OSM_QUELLE],
              'eintraege': d1['eintraege']}
        # Mit Leerzeichen geschrieben, damit ein Neubau (kompakt) sich in den Byte unterscheidet.
        inhalt2 = json.dumps(d2, ensure_ascii=False).encode('utf-8')
        _Pages.dateien['/v2/%s.json' % land] = inhalt2
        return inhalt, inhalt2

    def main(self, *laender):
        """hole_orte.main mit ORTE_QUELLEN_DATEI; gibt (Exit-Code oder None, stdout) zurück."""
        os.environ['ORTE_QUELLEN_DATEI'] = self.quellen
        argv, stdout = sys.argv, sys.stdout
        sys.argv, sys.stdout = ['hole_orte.py', self.ziel] + list(laender), io.StringIO()
        code = None
        try:
            hole_orte.main(heute=self.HEUTE)
        except SystemExit as e:
            code = e.code
        finally:
            ausgabe = sys.stdout.getvalue()
            sys.argv, sys.stdout = argv, stdout
        return code, ausgabe

    def auszuege(self, scheitern=(), sperre=False):
        """geofabrik.holen ersetzt: für Länder in `scheitern` Gescheitert (jede Quelle), sonst frisch."""
        aufrufe = []

        def holen(land, url=None, name='Geofabrik'):
            aufrufe.append((land, name))
            if land in scheitern:
                g = self.geofabrik.Gescheitert('%s: Auszug von %s nach 1 Versuchen nicht vollständig' % (land, name))
                g.sperre = sperre
                raise g
            return self.frisch(2, land=land)
        self.geofabrik.holen = holen
        return aufrufe

    def quellen_lesen(self):
        with open(self.quellen, encoding='utf-8') as d:
            return json.load(d)

    # --- Quellen je Land -------------------------------------------------------------------

    def test_quellen_je_land(self):
        q = {land: [(k, url) for k, _, url in self.geofabrik.QUELLEN[land]] for land in orte.LAENDER}
        self.assertEqual(q, {
            'de': [('geofabrik', 'https://download.geofabrik.de/europe/germany-latest.osm.pbf'),
                   ('gwdg', 'https://ftp.gwdg.de/pub/misc/openstreetmap/download.geofabrik.de/germany-latest.osm.pbf')],
            'at': [('geofabrik', 'https://download.geofabrik.de/europe/austria-latest.osm.pbf')],
            'ch': [('geofabrik', 'https://download.geofabrik.de/europe/switzerland-latest.osm.pbf')],
        })

    def test_wie_am_16_11_netz_nicht_erreichbar_dann_gwdg_dann_gescheitert(self):
        # Der Fehler aus dem Protokoll des Laufs 43860656823, ohne Sperre (die Diagnose sagt
        # nichts): je Quelle fünf Versuche mit allen Pausen, erst Geofabrik, dann der Spiegel.
        import urllib.error
        versuche, diagnosen = [], []

        def einmal(url, ziel, zaehler):
            versuche.append(url)
            raise urllib.error.URLError(OSError(101, 'Network is unreachable'))
        self.geofabrik._einmal_laden = einmal
        self.geofabrik.netz_diagnose = lambda url, **k: diagnosen.append(url)
        with self.assertRaises(self.geofabrik.Gescheitert) as ctx:
            hole_orte.holen('de')
        self.assertNotEqual(ctx.exception.code, 0)
        self.assertFalse(ctx.exception.sperre)
        self.assertEqual(versuche, ['https://download.geofabrik.de/europe/germany-latest.osm.pbf'] * 5
                         + [self.geofabrik.SPIEGEL_DE] * 5)
        self.assertEqual(self.pausen, [60, 120, 240, 480] * 2)
        self.assertEqual(diagnosen, versuche, 'eine Diagnose nach jedem Versuch')
        self.assertNotIn('de', hole_orte.genutzt)
        self.assertIn('de: Quelle geofabrik gescheitert', sys.stderr.getvalue())
        self.assertIn('de: Quelle gwdg gescheitert', sys.stderr.getvalue())

    def spiegel_server(self, md5_falsch=False):
        """Geofabrik: ein Port ohne Dienst (verweigert wie am 30.11.); GWDG: der lokale Server
        mit dem Pfad des Spiegels und der .md5 daneben, wie am 30.11.2026 gesehen."""
        inhalt = b'PBF' * 400
        pfad = '/pub/misc/openstreetmap/download.geofabrik.de/germany-latest.osm.pbf'
        md5 = '0123456789abcdef0123456789abcdef' if md5_falsch else hashlib.md5(inhalt).hexdigest()
        _Pages.dateien[pfad] = inhalt
        _Pages.dateien[pfad + '.md5'] = ('%s  germany-261129.osm.pbf\n' % md5).encode()
        self.geofabrik.QUELLEN = dict(self.alt[4], de=(
            ('geofabrik', 'Geofabrik', 'http://127.0.0.1:%d/europe/germany-latest.osm.pbf' % freier_port()),
            ('gwdg', 'GWDG-Spiegel', self.pages + pfad)))
        gelesen = []
        self.geofabrik.elemente = lambda p: gelesen.append(open(p, 'rb').read()) or self.frisch(3)
        return pfad, inhalt, gelesen

    def test_rueckfall_auf_gwdg_nach_sperre(self):
        pfad, inhalt, gelesen = self.spiegel_server()
        roh = hole_orte.holen('de')
        self.assertEqual(hole_orte.genutzt['de'], 'gwdg')
        self.assertEqual(len(roh['elements']), 3)
        self.assertEqual(gelesen, [inhalt], 'genau die Datei vom Spiegel, Länge und md5 geprüft')
        self.assertEqual(self.pausen, [], 'Sperre bei Geofabrik: keine Pause; Spiegel beim ersten Versuch')
        protokoll = sys.stderr.getvalue()
        self.assertIn('de: Quelle geofabrik gesperrt', protokoll)
        self.assertIn('de: 1200 Byte in 1 Versuch(en) geladen (GWDG-Spiegel)', protokoll)
        abrufe = [p for p, _ in _Pages.anfragen]
        self.assertEqual(abrufe, [pfad, pfad + '.md5'])
        self.assertEqual({ua for _, ua in _Pages.anfragen}, {orte.USER_AGENT})

    def test_falsche_md5_beim_spiegel_abgelehnt(self):
        pfad, inhalt, gelesen = self.spiegel_server(md5_falsch=True)
        with self.assertRaises(self.geofabrik.Gescheitert):
            hole_orte.holen('de')
        self.assertEqual(gelesen, [], 'nichts gelesen')
        self.assertNotIn('de', hole_orte.genutzt)
        protokoll = sys.stderr.getvalue()
        self.assertIn('Prüfsumme', protokoll)
        self.assertIn('de: Quelle gwdg gescheitert', protokoll)
        # Höchstens zweimal die Länge des Auszugs, wie bei Geofabrik.
        self.assertEqual([p for p, _ in _Pages.anfragen].count(pfad), 2)
        self.assertEqual(self.pausen, [60])

    # --- Behalten ---------------------------------------------------------------------------

    def test_at_innerhalb_der_grenze_behalten(self):
        import stand
        self.assertEqual(hole_orte.BEHALTEN_HOECHSTENS_TAGE, 13)
        alt = self.veroeffentlichen('at', 13)
        aufrufe = self.auszuege(scheitern=('at',), sperre=True)
        code, ausgabe = self.main()
        self.assertIsNone(code, 'grün')
        self.assertEqual([l for l, _ in aufrufe], ['de', 'at', 'ch'])
        with open(os.path.join(self.ziel, 'at.json'), 'rb') as d:
            self.assertEqual(d.read(), alt, 'Byte für Byte die veröffentlichte Datei')
        self.assertEqual(self.quellen_lesen(), {'de': 'geofabrik', 'at': 'behalten', 'ch': 'geofabrik'})
        self.assertIn('::warning::at: kein Auszug; die veröffentlichte Datei bleibt (Stand 2026-11-17, 13 Tage '
                      'alt, höchstens 13; 3 Einträge)', ausgabe)
        self.assertIn('Quellen: de geofabrik, at behalten, ch geofabrik', ausgabe)
        # Seit Runde 59b je Land einmal die veröffentlichte v1 (nie rückwärts), DE und CH hier 404.
        self.assertEqual(_Pages.anfragen, [(p, orte.USER_AGENT) for p in ('/de.json', '/at.json', '/ch.json')])
        daten = stand.berechnen(self.ziel, heute=self.HEUTE)
        self.assertEqual(daten['quelle'], {'de': 'geofabrik', 'at': 'behalten', 'ch': 'geofabrik'})
        self.assertEqual(daten['stand']['at'], '2026-11-17')
        self.assertEqual(stand.rueckfall(daten), 'DE: geofabrik (Stand 2026-11-29); AT: behalten (Stand 2026-11-17); '
                                                 'CH: geofabrik (Stand 2026-11-29)')

    def test_behaltene_datei_wird_zu_v2_mit_foodsharing(self):
        # Entscheidung 3: v2 entsteht für ein behaltenes Land aus der behaltenen v1 plus foodsharing.
        import foodsharing, v2_bauen
        alt = self.veroeffentlichen('at', 9)
        self.auszuege(scheitern=('at',))
        self.assertIsNone(self.main()[0])
        marker = [{'id': i, 'name': 'Fairteiler %d' % i, 'lat': 48.2, 'lon': round(16.3 + i * 0.0005, 6),
                   'categoryType': None} for i in range(1, foodsharing.MINDESTENS + 1)]
        v2_bauen.bauen(self.ziel, {'foodsharing_aktiv': True}, holen=lambda: marker)
        with open(os.path.join(self.ziel, 'v2', 'at.json'), encoding='utf-8') as d:
            v2 = json.load(d)
        v1 = json.loads(alt)
        self.assertEqual(v2['stand'], v1['stand'])
        self.assertEqual([e for e in v2['eintraege'] if not e['id'].startswith('fs')], v1['eintraege'])
        self.assertEqual(sum(1 for e in v2['eintraege'] if e['id'].startswith('fs')), foodsharing.MINDESTENS)
        self.assertEqual(v2['quellen'], [v2_bauen.OSM_QUELLE, foodsharing.QUELLE])

    def test_at_zu_alt_bleibt_wie_online_de_wird_veroeffentlicht(self):
        # Runde 59b, Marcels Punkt 1 und Probe: AT 14 Tage alt, DE frisch → DE wird veröffentlicht,
        # AT bleibt Byte für Byte (v1 und v2), der Lauf endet erst nach dem Veröffentlichen rot.
        # Bis Runde 59 war das „rot, nichts veröffentlicht“.
        import stand, v2_bauen
        v1_alt, v2_alt = self.veroeffentlichen('at', 14, v2=True)
        aufrufe = self.auszuege(scheitern=('at',))
        code, ausgabe = self.main()
        self.assertIsNone(code, 'der Schritt „Orte holen“ bleibt grün, damit veröffentlicht wird')
        self.assertEqual([l for l, _ in aufrufe], ['de', 'at', 'ch'], 'CH läuft nach AT trotzdem')
        with open(os.path.join(self.ziel, 'at.json'), 'rb') as d:
            self.assertEqual(d.read(), v1_alt)
        self.assertEqual(self.quellen_lesen(), {'de': 'geofabrik', 'at': 'zu_alt', 'ch': 'geofabrik'})
        self.assertIn('::error::at: kein Auszug, und die veröffentlichte Datei ist zu alt (Stand 2026-11-16, 14 '
                      'Tage, höchstens 13); sie bleibt mit v1 und v2 wie online', ausgabe)
        self.assertIn('Quellen: de geofabrik, at zu_alt, ch geofabrik', ausgabe)
        self.assertEqual([p for p, _ in _Pages.anfragen], ['/de.json', '/at.json', '/v2/at.json', '/ch.json'])
        # v2: AT bleibt wie online, DE und CH entstehen neu; kein foodsharing-Abruf nötig (aus).
        zeilen = v2_bauen.bauen(self.ziel, {'foodsharing_aktiv': False}, quellen=self.quellen_lesen())
        self.assertIn('at: v2 bleibt Byte für Byte wie online (zu_alt)', zeilen)
        with open(os.path.join(self.ziel, 'v2', 'at.json'), 'rb') as d:
            self.assertEqual(d.read(), v2_alt)
        with open(os.path.join(self.ziel, 'v2', 'de.json'), encoding='utf-8') as d:
            self.assertEqual(json.load(d)['stand'], '2026-11-29')
        # Die Prüfungen lassen das durch (AT gleicht der veröffentlichten Datei).
        alt_min = pruefe_orte.MIN_EINTRAEGE
        pruefe_orte.MIN_EINTRAEGE = 1
        try:
            self.assertEqual(pruefe_orte.pruefen(self.ziel, self.pages, heute=self.HEUTE), [])
            self.assertEqual(pruefe_orte.pruefen_v2(self.ziel, {'foodsharing_aktiv': False}), [])
        finally:
            pruefe_orte.MIN_EINTRAEGE = alt_min
        daten = stand.berechnen(self.ziel, heute=self.HEUTE)
        self.assertEqual(stand.zu_alt(daten), 'at')
        self.assertEqual(daten['stand']['at'], '2026-11-16')

    def test_zu_alt_ohne_v2_online_entsteht_v2_aus_v1(self):
        import v2_bauen
        v1_alt = self.veroeffentlichen('at', 20)
        self.auszuege(scheitern=('at',))
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertIn('sie bleibt wie online (v2 gibt es online nicht, sie entsteht aus v1)', ausgabe)
        self.assertFalse(os.path.exists(os.path.join(self.ziel, 'v2', 'at.json')))
        zeilen = v2_bauen.bauen(self.ziel, {'foodsharing_aktiv': False}, quellen=self.quellen_lesen())
        self.assertIn('at: v2 gibt es online nicht, sie entsteht aus v1 (zu_alt)', zeilen)
        with open(os.path.join(self.ziel, 'v2', 'at.json'), encoding='utf-8') as d:
            self.assertEqual(json.load(d)['eintraege'], json.loads(v1_alt)['eintraege'])

    def test_zu_alt_v2_nicht_abrufbar_nichts_veroeffentlicht(self):
        import urllib.error
        v1 = self.veroeffentlichen('at', 20)

        def laden(url):
            if url.endswith('/v2/at.json'):
                raise urllib.error.URLError(ConnectionResetError(104, 'reset'))
            return v1
        with self.assertRaises(hole_orte.NichtBehalten):
            hole_orte.v2_behalten('at', self.pages, laden=laden)
        self.assertIsNone(hole_orte.v2_behalten('ch', self.pages), '404: keine v2 online')

    def test_behalten_baut_v2_neu_zu_alt_nicht(self):
        # Innerhalb der Grenze entsteht v2 neu aus v1 (Runde 59); nur zu_alt behält die v2 von online.
        import v2_bauen
        self.veroeffentlichen('at', 13, v2=True)
        self.auszuege(scheitern=('at',))
        self.assertIsNone(self.main()[0])
        self.assertEqual(self.quellen_lesen()['at'], 'behalten')
        self.assertEqual([p for p, _ in _Pages.anfragen], ['/de.json', '/at.json', '/ch.json'], 'v2 nicht geholt')
        self.assertNotIn('at: v2 bleibt', '\n'.join(
            v2_bauen.bauen(self.ziel, {'foodsharing_aktiv': False}, quellen=self.quellen_lesen())))

    def test_de_scheitert_at_und_ch_laufen_trotzdem(self):
        # DE scheitert an beiden Quellen (Marcels Antwort: DE behält wie AT und CH).
        alt = self.veroeffentlichen('de', 4)
        aufrufe = self.auszuege(scheitern=('de',), sperre=True)
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(aufrufe, [('de', 'Geofabrik'), ('de', 'GWDG-Spiegel'), ('at', 'Geofabrik'),
                                   ('ch', 'Geofabrik')])
        self.assertEqual(self.quellen_lesen(), {'de': 'behalten', 'at': 'geofabrik', 'ch': 'geofabrik'})
        with open(os.path.join(self.ziel, 'de.json'), 'rb') as d:
            self.assertEqual(d.read(), alt)
        for land in ('at', 'ch'):
            with open(os.path.join(self.ziel, land + '.json'), encoding='utf-8') as d:
                self.assertEqual(json.load(d)['stand'], '2026-11-29', land)

    def test_de_ohne_veroeffentlichte_datei_rot_at_und_ch_trotzdem_geholt(self):
        # Wie bis Runde 58 bleibt nichts Halbes: Exit ungleich 0, keine Quellen-Datei; aber AT und
        # CH sind trotzdem geholt (bis Runde 58 endete der Lauf beim ersten Land).
        aufrufe = self.auszuege(scheitern=('de',))
        code, ausgabe = self.main()
        self.assertNotIn(code, (0, None))
        self.assertEqual([l for l, _ in aufrufe], ['de', 'de', 'at', 'ch'])
        self.assertEqual(sorted(os.listdir(self.ziel)), ['at.json', 'ch.json'])
        self.assertFalse(os.path.exists(self.quellen))
        self.assertIn('::error::de: kein Auszug, und die veröffentlichte Datei ist nicht zu haben: veröffentlichte '
                      'Datei %s/de.json nicht zu holen' % self.pages, ausgabe)
        self.assertIn('nichts wird veröffentlicht', str(code))

    def test_abgebrochene_oder_kaputte_veroeffentlichte_datei_bleibt_nicht(self):
        import http.client
        for fehler in (http.client.IncompleteRead(b'{"st'), ConnectionResetError(104, 'reset')):
            def laden(url, fehler=fehler):
                raise fehler
            with self.assertRaises(hole_orte.NichtBehalten):
                hole_orte.behalten('at', self.pages, self.HEUTE, laden=laden)
        for inhalt in (b'{"stand": "gestern"}', b'[1]', b'\xff\xfe', b'{"st'):
            with self.assertRaises(hole_orte.NichtBehalten, msg=inhalt):
                hole_orte.behalten('at', self.pages, self.HEUTE, laden=lambda url, i=inhalt: i)

    def test_ohne_datenstand_im_auszug_behalten(self):
        # Ein Auszug ohne Zeitstempel bricht nicht mehr den ganzen Lauf ab: das Land behält.
        alt = self.veroeffentlichen('ch', 2)
        self.geofabrik.holen = lambda land, **k: (dict(self.frisch(2), osm3s={}) if land == 'ch' else self.frisch(2))
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(self.quellen_lesen()['ch'], 'behalten')
        self.assertIn('ch: kein Auszug (ch: ohne Datenstand', sys.stderr.getvalue())
        with open(os.path.join(self.ziel, 'ch.json'), 'rb') as d:
            self.assertEqual(d.read(), alt)

    # --- Nie rückwärts (Runde 59b, Punkt 3) -------------------------------------------------

    def staende(self, je_quelle):
        """geofabrik.holen ersetzt: je (Land, Name der Quelle) ein Datenstand (Datum), oder
        Gescheitert, wenn nicht genannt."""
        aufrufe = []

        def holen(land, url=None, name='Geofabrik'):
            aufrufe.append((land, name))
            if (land, name) not in je_quelle:
                raise self.geofabrik.Gescheitert('%s: Auszug von %s nach 1 Versuchen nicht vollständig' % (land, name))
            return self.frisch(2, stand=je_quelle[(land, name)], land=land)
        self.geofabrik.holen = holen
        return aufrufe

    def test_nie_rueckwaerts_geofabrik_aelter_dann_spiegel(self):
        self.veroeffentlichen('de', 3)  # Stand 2026-11-27
        alle = {(l, 'Geofabrik'): datetime.date(2026, 11, 29) for l in ('at', 'ch')}
        alle.update({('de', 'Geofabrik'): datetime.date(2026, 11, 25), ('de', 'GWDG-Spiegel'): datetime.date(2026, 11, 29)})
        aufrufe = self.staende(alle)
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(aufrufe[:2], [('de', 'Geofabrik'), ('de', 'GWDG-Spiegel')])
        self.assertEqual(self.quellen_lesen()['de'], 'gwdg')
        self.assertIn('de: Quelle geofabrik gescheitert: Datenstand 2026-11-25 ist älter als der veröffentlichte '
                      '(2026-11-27), nie rückwärts', sys.stderr.getvalue())
        with open(os.path.join(self.ziel, 'de.json'), encoding='utf-8') as d:
            self.assertEqual(json.load(d)['stand'], '2026-11-29')

    def test_nie_rueckwaerts_beide_aelter_dann_behalten(self):
        alt = self.veroeffentlichen('de', 3)
        self.staende({('de', 'Geofabrik'): datetime.date(2026, 11, 25), ('de', 'GWDG-Spiegel'): datetime.date(2026, 11, 26),
                      ('at', 'Geofabrik'): datetime.date(2026, 11, 29), ('ch', 'Geofabrik'): datetime.date(2026, 11, 29)})
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(self.quellen_lesen()['de'], 'behalten')
        with open(os.path.join(self.ziel, 'de.json'), 'rb') as d:
            self.assertEqual(d.read(), alt, 'die neuere veröffentlichte Datei bleibt')

    def test_gleicher_stand_gilt_und_ohne_veroeffentlichte_kein_vergleich(self):
        self.veroeffentlichen('at', 1)  # Stand 2026-11-29
        self.staende({('de', 'Geofabrik'): datetime.date(2020, 1, 1), ('at', 'Geofabrik'): datetime.date(2026, 11, 29),
                      ('ch', 'Geofabrik'): datetime.date(2026, 11, 29)})
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(self.quellen_lesen(), {'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'},
                         'AT: gleicher Stand gilt; DE: nichts veröffentlicht (404), also kein Vergleich')

    # --- Nachholen (Runde 59b, Punkt 2) -----------------------------------------------------

    def test_nachholen_holt_nur_at_de_und_ch_bleiben_wie_online(self):
        import stand, v2_bauen
        de1, de2 = self.veroeffentlichen('de', 2, v2=True)
        ch1, ch2 = self.veroeffentlichen('ch', 2, v2=True)
        aufrufe = self.auszuege()
        os.environ['ORTE_NUR'] = 'at'
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(aufrufe, [('at', 'Geofabrik')], 'kein zweiter Download von DE')
        self.assertIn('Nachholen: nur at neu, die anderen bleiben wie online', ausgabe)
        for land, (v1, v2) in (('de', (de1, de2)), ('ch', (ch1, ch2))):
            with open(os.path.join(self.ziel, land + '.json'), 'rb') as d:
                self.assertEqual(d.read(), v1, land)
            with open(os.path.join(self.ziel, 'v2', land + '.json'), 'rb') as d:
                self.assertEqual(d.read(), v2, land)
        self.assertEqual(self.quellen_lesen(), {'de': 'unveraendert', 'at': 'geofabrik', 'ch': 'unveraendert'})
        zeilen = v2_bauen.bauen(self.ziel, {'foodsharing_aktiv': False}, quellen=self.quellen_lesen())
        self.assertIn('de: v2 bleibt Byte für Byte wie online (unveraendert)', zeilen)
        with open(os.path.join(self.ziel, 'v2', 'de.json'), 'rb') as d:
            self.assertEqual(d.read(), de2, 'v2_bauen ließ DE stehen')
        with open(os.path.join(self.ziel, 'v2', 'at.json'), encoding='utf-8') as d:
            self.assertEqual(json.load(d)['stand'], '2026-11-29')
        # stand.json: DE und CH behalten die Quelle des letzten Laufs; kein Rückfall in diesem Lauf.
        vorher = os.path.join(tempfile.mkdtemp(), 'stand.json')
        with open(vorher, 'w', encoding='utf-8') as d:
            json.dump({'lauf': '2026-11-30', 'quelle': {'de': 'gwdg', 'at': 'behalten', 'ch': 'geofabrik'}}, d)
        daten = stand.berechnen(self.ziel, heute=self.HEUTE, vorher=vorher)
        self.assertEqual(daten['quelle'], {'de': 'gwdg', 'at': 'geofabrik', 'ch': 'geofabrik'})
        self.assertEqual(daten['stand'], {'de': '2026-11-28', 'at': '2026-11-29', 'ch': '2026-11-28'})
        lauf = stand.quelle_aus(self.quellen)
        self.assertEqual(stand.rueckfall(daten, lauf), '', 'DE kam diesmal nicht vom Spiegel')
        self.assertEqual(stand.zu_alt(daten, lauf), '')

    def test_nachholen_unveraendertes_land_nicht_zu_haben_nichts_veroeffentlicht(self):
        self.veroeffentlichen('ch', 2, v2=True)
        aufrufe = self.auszuege()
        os.environ['ORTE_NUR'] = 'at'
        code, ausgabe = self.main()
        self.assertNotIn(code, (0, None))
        self.assertEqual(aufrufe, [('at', 'Geofabrik')])
        self.assertIn('::error::de: soll unverändert bleiben, aber die veröffentlichte Datei ist nicht zu haben', ausgabe)
        self.assertFalse(os.path.exists(self.quellen))

    def test_nur_lesen(self):
        self.assertEqual(hole_orte.nur_lesen('', orte.LAENDER), ['de', 'at', 'ch'])
        self.assertEqual(hole_orte.nur_lesen(None, orte.LAENDER), ['de', 'at', 'ch'])
        self.assertEqual(hole_orte.nur_lesen('at, ch', orte.LAENDER), ['at', 'ch'])
        with self.assertRaises(SystemExit):
            hole_orte.nur_lesen('at,fr', orte.LAENDER)

    def test_spiegel_meldet_warnung(self):
        self.spiegel_server()
        self.geofabrik.QUELLEN = dict(self.geofabrik.QUELLEN, at=(), ch=())
        self.veroeffentlichen('at', 1)
        self.veroeffentlichen('ch', 1)
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertIn('::warning::de: Auszug von der Quelle gwdg, nicht von Geofabrik', ausgabe)
        self.assertIn('de: 3 Einträge, Stand 2026-11-29, Quelle gwdg', ausgabe)

    def test_quellen_datei_fuer_stand_json(self):
        import stand
        self.auszuege()
        code, ausgabe = self.main()
        self.assertIsNone(code)
        self.assertEqual(ausgabe.count('Quelle geofabrik'), 3)
        self.assertNotIn('::warning::', ausgabe)
        self.assertEqual(self.quellen_lesen(), {'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'})
        self.assertEqual(stand.quelle_aus(self.quellen), {'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'})
        daten = stand.berechnen(self.ziel, heute=self.HEUTE)
        self.assertEqual(daten['quelle'], {'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'})
        self.assertEqual(stand.rueckfall(daten), '', 'alle von Geofabrik: kein Rückfall')
        with open(self.quellen, 'w', encoding='utf-8') as d:
            json.dump({'de': 'gwdg', 'at': 'geofabrik'}, d)
        self.assertEqual(stand.quelle_aus(self.quellen), {'de': 'gwdg', 'at': 'geofabrik', 'ch': '?'})
        self.assertIsNone(stand.quelle_aus(self.quellen + '.fehlt'))
        self.assertEqual([p for p, _ in _Pages.anfragen], ['/de.json', '/at.json', '/ch.json'],
                         'je Land einmal die veröffentlichte v1 (Runde 59b, nie rückwärts), keine v2')


class _Kopf(http.server.BaseHTTPRequestHandler):
    """Antwortet auf HEAD mit 200 und zählt GET (die Messung darf nichts laden)."""
    heads, gets = [], []

    def do_HEAD(self):
        type(self).heads.append((self.path, self.headers.get('User-Agent')))
        self.send_response(200)
        self.send_header('Content-Length', '123456789')
        self.end_headers()

    def do_GET(self):
        type(self).gets.append(self.path)
        self.send_response(500)
        self.end_headers()

    def log_message(self, *a):
        pass


class Erreichbarkeit(unittest.TestCase):
    """Runde 59b, Marcels Punkt 4: Messung vor dem Holen, nie ein Grund für einen roten Lauf."""

    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(('127.0.0.1', 0), _Kopf)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.offen = 'http://127.0.0.1:%d/robots.txt' % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        import erreichbarkeit
        self.e = erreichbarkeit
        _Kopf.heads, _Kopf.gets = [], []
        self.dmi = tempfile.mkdtemp()
        self.stdout = sys.stdout
        sys.stdout = io.StringIO()

    def tearDown(self):
        sys.stdout = self.stdout

    def dmi_schreiben(self, **werte):
        for name, wert in werte.items():
            with open(os.path.join(self.dmi, name), 'w', encoding='utf-8') as d:
                d.write(wert + '\n')

    def test_ziele_und_robots(self):
        self.assertEqual([h for h, _ in self.e.ZIELE], ['download.geofabrik.de', 'ftp.gwdg.de', 'planet.osm.ch'])
        geofabrik = dict(self.e.ZIELE)['download.geofabrik.de']
        self.assertEqual(geofabrik, 'https://download.geofabrik.de/robots.txt',
                         'Geofabriks robots.txt sperrt .osm.pbf, state.txt, .md5 für alle')
        for _, url in self.e.ZIELE:
            self.assertFalse(url.endswith('.osm.pbf'), url)

    def test_anbieter_aus_dmi(self):
        self.assertEqual(self.e.anbieter(self.dmi), ('unbekannt', 'keine DMI-Angaben'))
        self.dmi_schreiben(sys_vendor='Amazon EC2', bios_vendor='Amazon EC2', product_name='m7i.xlarge')
        self.assertEqual(self.e.anbieter(self.dmi),
                         ('AWS', 'sys_vendor=Amazon EC2, bios_vendor=Amazon EC2, product_name=m7i.xlarge'))
        self.dmi_schreiben(sys_vendor='Microsoft Corporation', bios_vendor='Microsoft Corporation',
                           product_name='Virtual Machine')
        self.assertEqual(self.e.anbieter(self.dmi)[0], 'Azure')
        self.assertEqual(self.e.anbieter(os.path.join(self.dmi, 'fehlt'))[0], 'unbekannt')

    def test_messung_offen_verweigert_nichts_geladen(self):
        zu = 'http://127.0.0.1:%d/state.txt' % freier_port()
        self.dmi_schreiben(sys_vendor='Amazon EC2')
        text = self.e.messen((('offen.test', self.offen), ('zu.test', zu)), dmi=self.dmi)
        self.assertIn('Runner: **AWS** (sys_vendor=Amazon EC2)', text)
        self.assertRegex(text, r'\| offen\.test \| 1 von 1 verbunden \| keine Adresse \| 200 in \d+ ms \|')
        self.assertIn('| zu.test | 0 von 1 verbunden (1× ECONNREFUSED) | keine Adresse | Fehler: ', text)
        self.assertEqual(_Kopf.heads, [('/robots.txt', orte.USER_AGENT)])
        self.assertEqual(_Kopf.gets, [], 'nichts geladen')

    def test_zeitueberschreitung_ist_keine_stehende_verbindung(self):
        import geofabrik

        class Langsam:
            def __init__(self, *a):
                pass

            def settimeout(self, t):
                pass

            def connect(self, adresse):
                raise TimeoutError('timed out')

            def close(self):
                pass
        alt = geofabrik.socket.socket
        geofabrik.socket.socket = Langsam
        try:
            ergebnisse = geofabrik.netz_diagnose(self.offen, aus=io.StringIO())
        finally:
            geofabrik.socket.socket = alt
        self.assertEqual(ergebnisse, [('IPv4', '127.0.0.1', errno.ETIMEDOUT)])
        self.assertEqual(self.e._zusammenfassen(ergebnisse, 'IPv4'), '0 von 1 verbunden (1× ETIMEDOUT)')
        self.assertFalse(geofabrik.gesperrt(ergebnisse))

    def test_schreibt_die_zusammenfassung_und_endet_immer_mit_0(self):
        ziel = os.path.join(tempfile.mkdtemp(), 'summary.md')
        with self.assertRaises(SystemExit) as ctx:
            self.e.main((('offen.test', self.offen),), dmi=self.dmi, ausgabe=ziel)
        self.assertEqual(ctx.exception.code, 0)
        with open(ziel, encoding='utf-8') as d:
            self.assertIn('### Erreichbarkeit der Quellen (vor dem Holen)', d.read())
        # Scheitert die Messung, die Zusammenfassung oder etwas Unerwartetes: trotzdem Exit 0.
        alt = self.e.messen
        for fehler in (RuntimeError('kaputt'), SystemExit(3), KeyError('x')):
            def messen(*a, **k):
                raise fehler
            self.e.messen = messen
            try:
                with self.assertRaises(SystemExit) as ctx:
                    self.e.main((), dmi=self.dmi, ausgabe=self.dmi)  # ausgabe ist ein Ordner
            finally:
                self.e.messen = alt
            self.assertEqual(ctx.exception.code, 0, fehler)
        self.assertIn('Messung gescheitert: kaputt (der Lauf geht weiter)', sys.stdout.getvalue())
        self.assertIn('Erreichbarkeit: Messung abgebrochen: SystemExit(3)', sys.stdout.getvalue())

    def test_im_workflow_vor_dem_holen_ohne_sonderrechte(self):
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            text = d.read()
        bauen = text.split('\n  bauen:\n', 1)[1]
        self.assertIn('        run: timeout 90 python3 tools/erreichbarkeit.py || echo "::warning::Erreichbarkeit nach '
                      '90 s abgebrochen (Exit $?), der Lauf geht weiter"\n', bauen)
        self.assertLess(bauen.index('tools/erreichbarkeit.py'), bauen.index('tools/hole_orte.py'))
        self.assertLess(bauen.index("pip install 'osmium"), bauen.index('tools/erreichbarkeit.py'))

    def schritt(self, skript, grenze):
        """Führt den Befehl des Schritts aus orte.yml mit bash -e (wie GitHub) in einem Ordner aus,
        dessen tools/erreichbarkeit.py `skript` ist; die 90 s des Workflows werden zu `grenze`
        (die Suite soll nicht 90 s warten; Nachtrag 59b). Gibt (Exit-Code, stdout, Sekunden)."""
        import subprocess
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            text = d.read()
        zeile = text.split('      - name: Erreichbarkeit der Quellen messen\n        run: ', 1)[1].split('\n', 1)[0]
        self.assertTrue(zeile.startswith('timeout 90 python3 tools/erreichbarkeit.py'), zeile)
        ordner = tempfile.mkdtemp()
        os.makedirs(os.path.join(ordner, 'tools'))
        with open(os.path.join(ordner, 'tools', 'erreichbarkeit.py'), 'w', encoding='utf-8') as d:
            d.write(skript)
        anfang = time.monotonic()
        lauf = subprocess.run(['bash', '-e', '-c', zeile.replace('timeout 90 ', 'timeout %s ' % grenze, 1)],
                              cwd=ordner, capture_output=True, text=True)
        return lauf.returncode, lauf.stdout, time.monotonic() - anfang

    def test_erreichbarkeit_hoechstens_90_s(self):
        # Nachtrag 59b: ein Skript, das hängt (hier 30 s statt 120 s, Grenze 2 s statt 90 s), wird
        # abgebrochen; der Schritt ist grün mit Warnung und wartet nicht auf das Skript.
        code, ausgabe, dauer = self.schritt('import time\ntime.sleep(30)\n', 2)
        self.assertEqual(code, 0, 'grün')
        self.assertIn('::warning::Erreichbarkeit nach 90 s abgebrochen (Exit 124), der Lauf geht weiter', ausgabe)
        self.assertLess(dauer, 10, 'nach der Grenze abgebrochen, nicht erst nach 30 s')
        self.assertGreaterEqual(dauer, 2)
        # Ein Skript, das gleich fertig ist: keine Warnung.
        code, ausgabe, _ = self.schritt('print("gemessen")\n', 2)
        self.assertEqual((code, ausgabe), (0, 'gemessen\n'))

    def test_einziges_oder_im_job_bauen(self):
        # Das „|| echo“ der Messung darf sich nicht auf andere Schritte ausbreiten: Holen, Prüfen
        # und Veröffentlichen scheitern weiter hart.
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            text = d.read()
        bauen = text.split('\n  bauen:\n', 1)[1].split('\n  veroeffentlichen:\n', 1)[0]
        zeilen = [z for z in bauen.splitlines() if '||' in z and not z.strip().startswith('#')]
        self.assertEqual(len(zeilen), 1, zeilen)
        self.assertIn('timeout 90 python3 tools/erreichbarkeit.py ||', zeilen[0])


class Kennung(unittest.TestCase):
    """Runde 54: Jeder Abruf nennt Projekt, Repo-Adresse und Kontakt."""

    def test_eine_kennung_fuer_alle_abrufe(self):
        import geofabrik
        self.assertEqual(orte.USER_AGENT, 'StepZero-Daten/1.0 (+https://github.com/LAGGstudio/stepzero-daten; '
                                          'info.laggstudio@gmail.com)')
        self.assertIs(geofabrik.USER_AGENT, orte.USER_AGENT)
        self.assertIs(pruefe_orte.USER_AGENT, orte.USER_AGENT)
        wurzel = os.path.join(os.path.dirname(__file__), '..', 'tools')
        for datei in sorted(os.listdir(wurzel)):
            if not datei.endswith('.py'):
                continue
            with open(os.path.join(wurzel, datei), encoding='utf-8') as d:
                code = d.read()
            # Jede Anfrage baut einen Request mit der Kennung, keine eigene. Einzige Ausnahme
            # (Runde 58): der eine Abruf bei foodsharing mit Marcels Kennung für die API
            # (USER_AGENT_FOODSHARING, test_v2.py prüft den Wortlaut), nur in foodsharing.py.
            fs = code.count("headers={'User-Agent': USER_AGENT_FOODSHARING}")
            self.assertEqual(code.count('urllib.request.Request('),
                             code.count("headers={'User-Agent': USER_AGENT}") + fs, datei)
            self.assertEqual(fs, 1 if datei == 'foodsharing.py' else 0, datei)
            self.assertNotIn("'StepZero-Daten/1.0 (info", code, datei)

    def test_kennung_kommt_beim_server_an(self):
        gesehen = []

        class Antwort(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                gesehen.append(self.headers.get('User-Agent'))
                koerper = b'{"stand": "2026-11-20", "eintraege": []}'
                self.send_response(200)
                self.send_header('Content-Length', str(len(koerper)))
                self.end_headers()
                self.wfile.write(koerper)

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Antwort)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            pruefe_orte.vorher_laden('http://127.0.0.1:%d' % server.server_port, 'de')
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(gesehen, [orte.USER_AGENT])


class Nachholen(unittest.TestCase):
    """Der zweite geplante Lauf dienstags (Runde 52, Block D). Seit Runde 58b
    arbeitet er, wenn seit dem letzten planmäßigen Montag kein Lauf grün war
    (`lauf` in stand.json); bis dahin, wenn ein veröffentlichter Stand älter als
    7 Tage war, und das verpasste den 24.11.2026."""
    DIENSTAG = datetime.date(2026, 11, 24)

    def setUp(self):
        import nachholen
        self.nachholen = nachholen
        self.stderr = sys.stderr
        sys.stderr = io.StringIO()

    def tearDown(self):
        sys.stderr = self.stderr

    def stand(self, inhalt):
        pfad = os.path.join(tempfile.mkdtemp(), 'stand.json')
        if inhalt is not None:
            with open(pfad, 'w', encoding='utf-8') as f:
                f.write(inhalt if isinstance(inhalt, str) else json.dumps(inhalt))
        return pfad

    def test_fall_vom_24_11(self):
        """Grün am 19.11., Montag 23.11. rot (kein neues stand.json), Dienstag
        24.11.: läuft. Mit der alten 7-Tage-Regel lief er nicht (5 Tage)."""
        lauf = self.nachholen.lauf_lesen(self.stand({'lauf': '2026-11-19'}))
        self.assertEqual(lauf, datetime.date(2026, 11, 19))
        self.assertEqual(self.nachholen.letzter_montag(self.DIENSTAG), datetime.date(2026, 11, 23))
        self.assertTrue(self.nachholen.noetig(lauf, self.DIENSTAG))
        self.assertLess((self.DIENSTAG - lauf).days, 7, 'die alte Regel hätte nicht gearbeitet')

    def test_montag_gruen_dienstag_ohne_abruf(self):
        for lauf in ('2026-11-23', '2026-11-24'):
            self.assertFalse(self.nachholen.noetig(self.nachholen.lauf_lesen(self.stand({'lauf': lauf})),
                                                   self.DIENSTAG), lauf)
        # Ein grüner Handstart am Sonntag zählt nicht für die Woche ab Montag.
        self.assertTrue(self.nachholen.noetig(datetime.date(2026, 11, 22), self.DIENSTAG))

    def test_unlesbar_arbeitet(self):
        for inhalt in (None, 'kein json', {'lauf': 'gestern'}, {'stand': {}}, '[1]'):
            self.assertTrue(self.nachholen.noetig(self.nachholen.lauf_lesen(self.stand(inhalt)), self.DIENSTAG),
                            inhalt)
        self.assertIn('nicht lesbar', sys.stderr.getvalue())

    def test_behaltene_laender_werden_nachgeholt(self):
        # Runde 59b, Punkt 2: Montag grün, aber AT behalten → Dienstag und Donnerstag holen nur AT.
        donnerstag = datetime.date(2026, 11, 26)
        for quelle, erwartet in (({'de': 'gwdg', 'at': 'behalten', 'ch': 'geofabrik'}, (True, ['at'])),
                                 ({'de': 'geofabrik', 'at': 'zu_alt', 'ch': 'behalten'}, (True, ['at', 'ch'])),
                                 ({'de': 'gwdg', 'at': 'geofabrik', 'ch': 'geofabrik'}, (False, [])),
                                 ('geofabrik', (False, []))):
            pfad = self.stand({'lauf': '2026-11-23', 'quelle': quelle})
            for tag in (self.DIENSTAG, donnerstag):
                self.assertEqual(self.nachholen.entscheiden(pfad, tag), erwartet, (quelle, tag))
        # Seit Montag kein Lauf grün (lauf vom Sonntag): alle Länder, auch wenn AT behalten war.
        pfad = self.stand({'lauf': '2026-11-22', 'quelle': {'de': 'geofabrik', 'at': 'behalten', 'ch': 'geofabrik'}})
        self.assertEqual(self.nachholen.entscheiden(pfad, donnerstag), (True, []))
        self.assertEqual(self.nachholen.entscheiden(self.stand(None), donnerstag), (True, []))

    def vorab(self, plan, lauf, quelle=None):
        """Führt den Schritt „Seit Montag schon grün, etwas behalten?“ aus orte.yml mit bash aus,
        gegen eine stand.json mit dem gegebenen Laufdatum (und Quellen); gibt die Ausgabe zurück."""
        import re, subprocess
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            text = d.read()
        block = text.split('        id: pruefen\n', 1)[1].split('        run: |\n', 1)[1].split('\n\n', 1)[0]
        skript = '\n'.join(z[10:] for z in block.splitlines())
        pfad = self.stand(dict({'lauf': lauf.isoformat()}, **({'quelle': quelle} if quelle else {})))
        self.assertIn(' stand.json ', skript)
        skript = skript.replace(' stand.json ', ' "%s" ' % pfad)
        self.assertNotIn('${{', skript)
        ausgabe = os.path.join(tempfile.mkdtemp(), 'github_output')
        open(ausgabe, 'w').close()
        lauf = subprocess.run(['bash', '-e', '-c', skript], capture_output=True, text=True,
                              cwd=os.path.join(os.path.dirname(__file__), '..'),
                              env=dict(os.environ, PLAN=plan, GITHUB_OUTPUT=ausgabe))
        self.assertEqual(lauf.returncode, 0, lauf.stderr)
        with open(ausgabe, encoding='utf-8') as f:
            return f.read().strip()

    def test_dienstag_seit_montag_gruen_ohne_abruf(self):
        heute = datetime.datetime.now(datetime.timezone.utc).date()
        for plan in ('23 3 * * 2', '23 3 * * 4'):
            self.assertEqual(self.vorab(plan, heute), 'noetig=false\nnur=', plan)

    def test_dienstag_ohne_gruenen_lauf_seit_montag_arbeitet(self):
        heute = datetime.datetime.now(datetime.timezone.utc).date()
        for plan in ('23 3 * * 2', '23 3 * * 4'):
            self.assertEqual(self.vorab(plan, heute - datetime.timedelta(days=9)), 'noetig=true\nnur=', plan)

    def test_dienstag_und_donnerstag_holen_nur_behaltene(self):
        heute = datetime.datetime.now(datetime.timezone.utc).date()
        quelle = {'de': 'gwdg', 'at': 'behalten', 'ch': 'zu_alt'}
        for plan in ('23 3 * * 2', '23 3 * * 4'):
            self.assertEqual(self.vorab(plan, heute, quelle), 'noetig=true\nnur=at,ch', plan)

    def test_montag_und_von_hand_arbeiten_immer(self):
        heute = datetime.datetime.now(datetime.timezone.utc).date()
        quelle = {'de': 'gwdg', 'at': 'behalten', 'ch': 'zu_alt'}
        self.assertEqual(self.vorab('23 3 * * 1', heute, quelle), 'noetig=true\nnur=', 'Montag holt alle')
        self.assertEqual(self.vorab('', heute, quelle), 'noetig=true\nnur=', 'workflow_dispatch hat keinen Plan')


class Stand(unittest.TestCase):
    """stand.json auf main (Audit 11.6)."""

    def test_berechnen_schreiben_kurz(self):
        import stand
        ordner = tempfile.mkdtemp()
        for land, n in (('de', 3), ('at', 2), ('ch', 1)):
            with open(os.path.join(ordner, land + '.json'), 'w', encoding='utf-8') as d:
                json.dump(datei(gueltig(land, n=n), stand='2026-11-1%d' % n), d)
        quelle = {'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'}
        daten = stand.berechnen(ordner, heute=datetime.date(2026, 11, 16), quelle=quelle)
        self.assertEqual(daten, {'lauf': '2026-11-16', 'quelle': quelle,
                                 'stand': {'de': '2026-11-13', 'at': '2026-11-12', 'ch': '2026-11-11'},
                                 'eintraege': {'de': 3, 'at': 2, 'ch': 1}})
        pfad = os.path.join(ordner, 'stand.json')
        stand.schreiben(daten, pfad)
        with open(pfad, encoding='utf-8') as d:
            self.assertEqual(json.load(d), daten)
        self.assertEqual(stand.kurz(daten), 'DE 2026-11-13 (3), AT 2026-11-12 (2), CH 2026-11-11 (1)')
        self.assertEqual(stand.rueckfall(daten), '')

    def test_quelle_je_land_und_rueckfall(self):
        # Runde 59, Entscheidung 5: stand.json nennt je Land Quelle und Stand.
        import stand
        daten = {'lauf': '2026-11-30', 'quelle': {'de': 'gwdg', 'at': 'behalten', 'ch': 'geofabrik'},
                 'stand': {'de': '2026-11-29', 'at': '2026-11-19', 'ch': '2026-11-29'},
                 'eintraege': {'de': 17050, 'at': 9310, 'ch': 16170}}
        self.assertEqual(stand.kurz(daten), 'DE 2026-11-29 (17050, gwdg), AT 2026-11-19 (9310, behalten), '
                                            'CH 2026-11-29 (16170)')
        self.assertEqual(stand.rueckfall(daten), 'DE: gwdg (Stand 2026-11-29); AT: behalten (Stand 2026-11-19); '
                                                 'CH: geofabrik (Stand 2026-11-29)')
        # Eine stand.json bis Runde 58 (quelle als Text) lässt sich weiter kurz fassen.
        alt = dict(daten, quelle='geofabrik')
        self.assertEqual(stand.kurz(alt), 'DE 2026-11-29 (17050), AT 2026-11-19 (9310), CH 2026-11-29 (16170)')
        self.assertEqual(stand.rueckfall(alt), '')

    def test_ausgabe_fuer_github_output(self):
        import subprocess
        ordner = tempfile.mkdtemp()
        for land in orte.LAENDER:
            with open(os.path.join(ordner, land + '.json'), 'w', encoding='utf-8') as d:
                json.dump(datei(gueltig(land, n=2), stand='2026-11-29'), d)
        quellen = os.path.join(ordner, 'quellen.json')
        for inhalt, rueckfall, alt in (
                ({'de': 'geofabrik', 'at': 'geofabrik', 'ch': 'geofabrik'}, 'rueckfall=', 'zu_alt='),
                ({'de': 'gwdg', 'at': 'geofabrik', 'ch': 'geofabrik'},
                 'rueckfall=DE: gwdg (Stand 2026-11-29); AT: geofabrik (Stand 2026-11-29); '
                 'CH: geofabrik (Stand 2026-11-29)', 'zu_alt='),
                ({'de': 'geofabrik', 'at': 'zu_alt', 'ch': 'zu_alt'},
                 'rueckfall=DE: geofabrik (Stand 2026-11-29); AT: zu_alt (Stand 2026-11-29); '
                 'CH: zu_alt (Stand 2026-11-29)', 'zu_alt=at,ch')):
            with open(quellen, 'w', encoding='utf-8') as d:
                json.dump(inhalt, d)
            lauf = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '..', 'tools', 'stand.py'),
                                   ordner], capture_output=True, text=True,
                                  env=dict(os.environ, ORTE_QUELLEN_DATEI=quellen, PYTHONDONTWRITEBYTECODE='1'))
            self.assertEqual(lauf.returncode, 0, lauf.stderr)
            zeilen = lauf.stdout.splitlines()
            self.assertEqual(len(zeilen), 3, zeilen)
            self.assertTrue(zeilen[0].startswith('stand={'))
            self.assertEqual(json.loads(zeilen[0][6:])['quelle'], inhalt)
            self.assertEqual(zeilen[1:], [rueckfall, alt])
        # Runde 59b: Nachholer, DE unverändert (kam zuletzt vom Spiegel): stand.json nennt gwdg,
        # aber dieser Lauf hatte keinen Rückfall.
        vorher = os.path.join(ordner, 'stand_vorher.json')
        with open(vorher, 'w', encoding='utf-8') as d:
            json.dump({'lauf': '2026-11-30', 'quelle': {'de': 'gwdg', 'at': 'behalten', 'ch': 'geofabrik'}}, d)
        with open(quellen, 'w', encoding='utf-8') as d:
            json.dump({'de': 'unveraendert', 'at': 'geofabrik', 'ch': 'unveraendert'}, d)
        lauf = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '..', 'tools', 'stand.py'),
                               ordner], capture_output=True, text=True,
                              env=dict(os.environ, ORTE_QUELLEN_DATEI=quellen, ORTE_STAND_VORHER=vorher,
                                       PYTHONDONTWRITEBYTECODE='1'))
        self.assertEqual(lauf.returncode, 0, lauf.stderr)
        zeilen = lauf.stdout.splitlines()
        self.assertEqual(json.loads(zeilen[0][6:])['quelle'], {'de': 'gwdg', 'at': 'geofabrik', 'ch': 'geofabrik'})
        self.assertEqual(zeilen[1:], ['rueckfall=', 'zu_alt='])


class Workflow(unittest.TestCase):
    """Eckpunkte von .github/workflows/orte.yml (ohne YAML-Leser, als Text)."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'orte.yml'),
                  encoding='utf-8') as d:
            cls.text = d.read()

    def job(self, name):
        """Der Job bis zum nächsten Job (zwei Leerzeichen eingerückt) oder zum Ende."""
        import re
        teile = self.text.split('\n  %s:\n' % name, 1)
        self.assertEqual(len(teile), 2, name)
        return re.split(r'\n  [a-z_]+:\n', teile[1], maxsplit=1)[0]

    def test_runner_fest_auf_ubuntu_24_04(self):
        # Seit dem 14.11.2026: GitHub stellt ubuntu-latest auf Ubuntu 26 um (Hinweis in den
        # Läufen); jeder Job läuft fest auf ubuntu-24.04.
        import re
        runner = re.findall(r'^    runs-on: (\S+)$', self.text, re.M)
        self.assertEqual(runner, ['ubuntu-24.04'] * 7,
                         'vorab, bauen, veroeffentlichen, stand, rueckfall, zu_alt, melden')
        self.assertNotIn('ubuntu-latest', self.text)

    def test_krumme_minute_und_osmium_gepinnt(self):
        self.assertIn("- cron: '23 3 * * 1'", self.text)
        self.assertIn("pip install 'osmium==4.3.*'", self.text)
        self.assertNotIn('pip install osmium\n', self.text)

    def test_fehlerprobe_vor_jedem_abruf(self):
        bauen = self.job('bauen')
        self.assertIn('fehlerprobe:', self.text)
        probe = bauen.index('if: ${{ inputs.fehlerprobe }}')
        self.assertLess(probe, bauen.index('actions/checkout'))
        self.assertLess(probe, bauen.index('hole_orte.py'))
        self.assertIn('exit 1', bauen[probe:bauen.index('actions/checkout')])

    def test_gescheiterter_abruf_veroeffentlicht_nichts(self):
        # Seit dem 20.11.2026 festgehalten: Erst holen, dann prüfen, dann das
        # Artefakt für Pages; kein Schritt läuft trotz Fehler weiter, und nur
        # ein grüner Job `bauen` führt zur Veröffentlichung.
        bauen = self.job('bauen')
        self.assertLess(bauen.index('hole_orte.py ausgabe'), bauen.index('pruefe_orte.py ausgabe'))
        self.assertLess(bauen.index('pruefe_orte.py ausgabe'), bauen.index('actions/upload-pages-artifact'))
        self.assertNotIn('continue-on-error', self.text)
        self.assertNotIn('always()', self.text)
        self.assertNotIn('|| true', self.text)
        veroeffentlichen = self.job('veroeffentlichen')
        self.assertIn('needs: bauen', veroeffentlichen)
        self.assertNotIn('if:', veroeffentlichen)
        self.assertIn('actions/deploy-pages', veroeffentlichen)
        self.assertNotIn('deploy-pages', bauen)

    def test_zweiter_lauf_dienstags_nur_bei_bedarf(self):
        # Runde 52, Block D: 24 Stunden nach dem Montagslauf.
        self.assertIn("- cron: '23 3 * * 1'", self.text)
        self.assertIn("- cron: '23 3 * * 2'", self.text)
        vorab = self.job('vorab')
        self.assertIn('noetig: ${{ steps.pruefen.outputs.noetig }}', vorab)
        self.assertIn('PLAN: ${{ github.event.schedule }}', vorab)
        self.assertIn('if [ "$PLAN" = \'23 3 * * 2\' ] || [ "$PLAN" = \'23 3 * * 4\' ]; then', vorab)
        # Runde 59b: Donnerstag, und nur die behaltenen Länder.
        self.assertIn("- cron: '23 3 * * 4'", self.text)
        self.assertIn('nur: ${{ steps.pruefen.outputs.nur }}', vorab)
        holen = self.job('bauen')
        holen = holen[holen.index('- name: Orte holen'):holen.index('hole_orte.py ausgabe')]
        self.assertIn('ORTE_NUR: ${{ needs.vorab.outputs.nur }}', holen)
        stand = self.job('bauen').split('- name: Stand für stand.json', 1)[1].split('- name:', 1)[0]
        self.assertIn('ORTE_STAND_VORHER: stand.json', stand)
        self.assertIn('tools/nachholen.py', vorab)
        bauen = self.job('bauen')
        self.assertIn('needs: vorab', bauen)
        self.assertIn("if: ${{ needs.vorab.outputs.noetig == 'true' }}", bauen)
        # Ohne Bedarf hängen die übrigen an bauen und fallen mit weg.
        self.assertIn('needs: bauen', self.job('veroeffentlichen'))
        self.assertIn('needs: [bauen, veroeffentlichen]', self.job('stand'))
        self.assertLess(self.text.index('\n  vorab:\n'), self.text.index('\n  bauen:\n'))

    def test_zeitgrenze_und_quellen_datei(self):
        bauen = self.job('bauen')
        self.assertIn('\n    timeout-minutes: 240\n', bauen)
        # holen, v2 (seit Runde 59b: welche v2 wie online bleiben) und stand
        self.assertEqual(bauen.count('ORTE_QUELLEN_DATEI: ${{ runner.temp }}/quellen.json'), 3)

    def test_melden_bei_fehler_nur_mit_issues_write(self):
        melden = self.job('melden')
        self.assertIn('needs: [vorab, bauen, veroeffentlichen, stand, rueckfall, zu_alt]', melden)
        self.assertIn('if: ${{ failure() }}', melden)
        rechte = melden.split('permissions:\n', 1)[1].split('\n    env:', 1)[0]
        self.assertEqual(rechte.split(), ['issues:', 'write'])
        self.assertIn('--label lauf-gescheitert', melden)
        self.assertIn('gh issue comment', melden)

    def test_rueckfall_gruen_mit_warnung_und_issue(self):
        # Runde 59, Entscheidung 5: Spiegel oder behalten → grün, Warnung, Issue-Kommentar.
        bauen = self.job('bauen')
        self.assertIn('rueckfall: ${{ steps.stand.outputs.rueckfall }}', bauen)
        holen = bauen[bauen.index('- name: Orte holen'):bauen.index('hole_orte.py ausgabe')]
        self.assertIn('ORTE_VEROEFFENTLICHT: "https://${{ github.repository_owner }}.github.io/'
                      '${{ github.event.repository.name }}"', holen)
        rueckfall = self.job('rueckfall')
        self.assertIn('needs: [bauen, veroeffentlichen]', rueckfall)
        self.assertIn("if: ${{ needs.bauen.outputs.rueckfall != '' && needs.bauen.outputs.zu_alt == '' }}",
                      rueckfall)
        rechte = rueckfall.split('permissions:\n', 1)[1].split('\n    env:', 1)[0]
        self.assertEqual(rechte.split(), ['issues:', 'write'])
        self.assertIn('RUECKFALL: ${{ needs.bauen.outputs.rueckfall }}', rueckfall)
        skript = rueckfall.split('        run: |\n', 1)[1]
        self.assertNotIn('${{', skript, 'Werte nur über env, nie in das Skript eingesetzt')
        self.assertLess(self.text.index('\n  rueckfall:\n'), self.text.index('\n  melden:\n'))

    def rueckfall_skript(self, offen, job='rueckfall', **env):
        """Führt den (einzigen) Schritt des Jobs mit bash aus, gh durch ein Skript ersetzt, das
        seine Argumente mitschreibt; `offen` ist die Nummer des offenen Issues oder ''. Gibt
        (stdout, Aufrufe von gh, Exit-Code) zurück; ohne `env` mit dem Text eines Rückfalls."""
        import subprocess
        zeilen = []
        for z in self.job(job).split('        run: |\n', 1)[1].splitlines():
            if z.strip() and not z.startswith(' ' * 10):
                break  # Ende des Blocks (etwa die Kommentare vor dem Job melden)
            zeilen.append(z[10:])
        skript = '\n'.join(zeilen)
        ordner = tempfile.mkdtemp()
        protokoll = os.path.join(ordner, 'gh.txt')
        with open(os.path.join(ordner, 'gh'), 'w', encoding='utf-8') as d:
            d.write('#!/bin/bash\nprintf "%%s\\n---\\n" "$*" >> "%s"\n'
                    'if [ "$1 $2" = "issue list" ]; then echo "%s"; fi\n' % (protokoll, offen))
        os.chmod(os.path.join(ordner, 'gh'), 0o755)
        env = env or {'RUECKFALL': 'DE: gwdg (Stand 2026-11-29); AT: behalten (Stand 2026-11-19); '
                                   'CH: behalten (Stand 2026-11-19)'}
        lauf = subprocess.run(['bash', '-e', '-c', skript], capture_output=True, text=True, env=dict(
            os.environ, PATH=ordner + os.pathsep + os.environ['PATH'], LAUF='https://example.invalid/runs/1',
            ANLASS='schedule', **env))
        gh = ''
        if os.path.exists(protokoll):
            with open(protokoll, encoding='utf-8') as d:
                gh = d.read()
        return lauf.stdout, gh, lauf.returncode

    def test_rueckfall_kommentiert_das_offene_issue(self):
        ausgabe, gh, code = self.rueckfall_skript('3')
        self.assertEqual(code, 0)
        self.assertIn('::warning::Lauf mit Rückfall: DE: gwdg (Stand 2026-11-29); AT: behalten', ausgabe)
        self.assertIn('issue comment 3 --body Lauf mit Rückfall (schedule, ', gh)
        self.assertIn('Quelle je Land: DE: gwdg (Stand 2026-11-29); AT: behalten (Stand 2026-11-19)', gh)
        self.assertNotIn('issue create', gh)

    def test_rueckfall_legt_ein_issue_an(self):
        _, gh, code = self.rueckfall_skript('')
        self.assertEqual(code, 0)
        self.assertIn("issue create --title Orte: Lauf mit Rückfall --label lauf-gescheitert --body Lauf mit "
                      "Rückfall (schedule, ", gh)
        self.assertNotIn('issue comment', gh)

    def test_zu_alt_rot_erst_nach_veroeffentlichen_und_stand(self):
        # Runde 59b, Punkt 1: der Lauf wird erst rot, wenn veröffentlicht und stand.json committet ist.
        bauen = self.job('bauen')
        self.assertIn('zu_alt: ${{ steps.stand.outputs.zu_alt }}', bauen)
        v2 = bauen[bauen.index('- name: Dateien v2'):bauen.index('tools/v2_bauen.py ausgabe')]
        self.assertIn('ORTE_QUELLEN_DATEI: ${{ runner.temp }}/quellen.json', v2)
        zu_alt = self.job('zu_alt')
        self.assertIn('needs: [bauen, veroeffentlichen, stand]', zu_alt)
        self.assertIn("if: ${{ needs.bauen.outputs.zu_alt != '' }}", zu_alt)
        self.assertIn('permissions: {}', zu_alt)
        self.assertLess(self.text.index('\n  stand:\n'), self.text.index('\n  zu_alt:\n'))
        ausgabe, gh, code = self.rueckfall_skript('', job='zu_alt', ZU_ALT='at')
        self.assertEqual(code, 1, 'der Job scheitert')
        self.assertIn('::error::Zu alt und ohne Quelle: at (blieb wie online)', ausgabe)
        self.assertEqual(gh, '', 'kein gh in diesem Job')

    def test_melden_nennt_zu_alt_und_die_quellen(self):
        _, gh, code = self.rueckfall_skript('3', job='melden', ZU_ALT='at',
                                            RUECKFALL='DE: geofabrik (Stand 2026-11-29); AT: zu_alt (Stand 2026-11-16); '
                                                      'CH: geofabrik (Stand 2026-11-29)')
        self.assertEqual(code, 0)
        self.assertIn('issue comment 3 --body Lauf rot nach dem Veröffentlichen (schedule, ', gh)
        self.assertIn('Quelle je Land: DE: geofabrik (Stand 2026-11-29); AT: zu_alt (Stand 2026-11-16)', gh)
        self.assertIn('Zu alt und ohne Quelle: at. Diese Länder blieben Byte für Byte wie online (v1 und v2)', gh)
        _, gh, code = self.rueckfall_skript('', job='melden', ZU_ALT='', RUECKFALL='')
        self.assertIn("issue create --title Orte: Lauf gescheitert --label lauf-gescheitert --body Lauf gescheitert "
                      "(schedule, ", gh)
        self.assertIn('Online bleibt die zuletzt veröffentlichte Fassung.', gh)

    def test_stand_nach_der_veroeffentlichung_nur_mit_contents_write(self):
        stand = self.job('stand')
        self.assertIn('needs: [bauen, veroeffentlichen]', stand)
        rechte = stand.split('permissions:\n', 1)[1].split('\n    steps:', 1)[0]
        self.assertEqual(rechte.split(), ['contents:', 'write'])
        self.assertIn('git push origin HEAD:main', stand)


if __name__ == '__main__':
    unittest.main()

"""In welchem Land liegt ein Punkt? Für die Fairteiler von foodsharing (Runde 58), die ohne
Land kommen.

Die Umrisse sind die .poly-Dateien, mit denen Geofabrik die Auszüge von DE, AT und CH
schneidet (tools/grenzen/<land>.poly, unverändert von
https://download.geofabrik.de/europe/germany.poly, …/austria/austria.poly,
…/switzerland/switzerland.poly, geholt am 25.11.2026; Geofabriks robots.txt sperrt .poly
nicht). Es sind also dieselben Grenzen, aus denen die OSM-Orte jeder Datei kommen: der Grenze
folgend mit einem kleinen Saum. Seit Runde 58b gilt ein Punkt in zwei Umrissen (im Saum an
einer gemeinsamen Grenze, etwa Salzburg/Freilassing, Bregenz/Lindau, Passau) für beide Länder
(`laender_von`), so wie die OSM-Auszüge beider Länder ihn enthalten; `land_von` nennt das Land,
in dem er tiefer liegt (größerer Abstand zum Rand). Punkte im Saum zu einem Nachbarland
außerhalb von DACH zählen zum Land des Umrisses, wie bei den OSM-Auszügen.

Format (.poly, OSM-Wiki „Osmosis/Polygon Filter File Format“): Name, dann je Ring eine Zeile mit
dem Namen (ein „!“ davor: Loch), Zeilen „Länge Breite“, „END“; am Schluss noch ein „END“.
Nur Python-Standardbibliothek.
"""
import math, os

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'grenzen')
LAENDER = ('de', 'at', 'ch')
_ERDE_M = 6371008.8 * math.pi / 180  # Meter je Grad auf dem Großkreis


def lesen(pfad):
    """Liste von (loch, [(lon, lat), …]) aus einer .poly-Datei."""
    with open(pfad, encoding='utf-8') as d:
        zeilen = [z.strip() for z in d if z.strip()]
    ringe, ring, loch = [], None, False
    for z in zeilen[1:]:
        if z == 'END':
            if ring is None:
                break
            if len(ring) < 3:
                raise ValueError('%s: Ring mit weniger als 3 Punkten' % pfad)
            ringe.append((loch, ring))
            ring = None
        elif ring is None:
            loch, ring = z.startswith('!'), []
        else:
            lon, lat = z.split()
            ring.append((float(lon), float(lat)))
    if not ringe:
        raise ValueError('%s: kein Ring' % pfad)
    return ringe


def _im_ring(ring, lon, lat):
    drin = False
    j = len(ring) - 1
    for i in range(len(ring)):
        x1, y1 = ring[i]
        x2, y2 = ring[j]
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            drin = not drin
        j = i
    return drin


class Umriss:
    def __init__(self, ringe):
        self.ringe = ringe
        punkte = [p for _, r in ringe for p in r]
        self.rahmen = (min(p[1] for p in punkte), max(p[1] for p in punkte),
                       min(p[0] for p in punkte), max(p[0] for p in punkte))

    def enthaelt(self, lat, lon):
        s, n, w, o = self.rahmen
        if not (s <= lat <= n and w <= lon <= o):
            return False
        return (any(_im_ring(r, lon, lat) for loch, r in self.ringe if not loch)
                and not any(_im_ring(r, lon, lat) for loch, r in self.ringe if loch))

    def randabstand_m(self, lat, lon):
        """Kleinster Abstand zum Rand in Metern (eben genähert, Länge mit cos(Breite))."""
        k = math.cos(math.radians(lat))
        best = float('inf')
        for _, r in self.ringe:
            for i in range(len(r)):
                ax, ay = (r[i - 1][0] - lon) * k, r[i - 1][1] - lat
                bx, by = (r[i][0] - lon) * k, r[i][1] - lat
                dx, dy = bx - ax, by - ay
                laenge = dx * dx + dy * dy
                t = 0.0 if laenge == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / laenge))
                px, py = ax + t * dx, ay + t * dy
                best = min(best, px * px + py * py)
        return math.sqrt(best) * _ERDE_M


_UMRISSE = {}


def umriss(land):
    if land not in _UMRISSE:
        _UMRISSE[land] = Umriss(lesen(os.path.join(ORDNER, land + '.poly')))
    return _UMRISSE[land]


def laender_von(lat, lon):
    """Alle Länder, in deren Umriss der Punkt liegt (Runde 58b), in der Reihenfolge LAENDER."""
    return [land for land in LAENDER if umriss(land).enthaelt(lat, lon)]


def land_von(lat, lon):
    """'de', 'at', 'ch' oder None (außerhalb aller drei Umrisse); in zwei Umrissen das, in dem
    der Punkt tiefer liegt."""
    treffer = laender_von(lat, lon)
    if len(treffer) <= 1:
        return treffer[0] if treffer else None
    return max(treffer, key=lambda land: umriss(land).randabstand_m(lat, lon))

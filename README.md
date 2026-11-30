# stepzero-daten

Orte für den Tab Lokal der App **Step Zero** von LAGGstudio: Gemeinschaftsgärten,
Fairteiler, Verschenkboxen, Bücherschränke, Repair-Cafés, Trinkbrunnen und
Refill-Stationen in Deutschland, Österreich und der Schweiz, wöchentlich aus
OpenStreetMap geholt und über GitHub Pages veröffentlicht.

## Daten und Lizenz

Die Daten stammen aus OpenStreetMap: **© OpenStreetMap-Mitwirkende**, siehe
<https://www.openstreetmap.org/copyright>. Sie stehen unter der
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Wer sie weiterverwendet, nennt OpenStreetMap als Quelle und gibt abgeleitete
Datenbanken unter derselben Lizenz weiter.

Seit Runde 58 (25.11.2026) enthalten die Dateien **v2** (siehe unten) zusätzlich Fairteiler von
**foodsharing**, solange der Schalter `foodsharing_aktiv` in `konfiguration.json` an ist. An seit
Runde 58b (25.11.2026, Marcels Auftrag): foodsharing hat die Nutzung in einer App mit
In-App-Käufen bestätigt (Marcel, 25.11.2026). Lizenz laut
<https://devdocs.foodsharing.network/api/> („API license“): „The documentation, statistical data
and all data that does not contain any information about users provided by the API is, unless
otherwise noted, licensed under CC BY-NC 4.0“; Namensnennung **„foodsharing e.V. – foodsharing
API“** mit Link auf <https://foodsharing.de>. Der Lizenz-Link auf jener Seite zeigt auf CC BY-SA
4.0, nicht auf BY-NC; die Dateien nennen den Wortlaut der Seite, CC BY-NC 4.0. Die Fairteiler
von foodsharing stehen nie in v1 und nie in `de.json`, `at.json`, `ch.json`.

**Lizenz je Quelle** (so steht es auch in `quellen` jeder Datei v2, mit Text, Link, `lizenz` und
`lizenz_link`):

| Quelle | Namensnennung | Lizenz | In welchen Dateien |
| --- | --- | --- | --- |
| OpenStreetMap | © OpenStreetMap-Mitwirkende, <https://www.openstreetmap.org/copyright> | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | alle (v1 und v2) |
| foodsharing | foodsharing e.V. – foodsharing API, <https://foodsharing.de> | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) | nur v2 von DE und AT, wenn sie Fairteiler von dort enthalten |

Fehlt ein Ort oder stimmt etwas nicht, gehört die Korrektur in OpenStreetMap
selbst (<https://www.openstreetmap.org>); die nächste wöchentliche Abfrage
übernimmt sie.

## Dateien

Auf GitHub Pages (nicht im Repo; im Repo liegt nur die kleine `stand.json`
des letzten Laufs, siehe „Wächter“) unter <https://laggstudio.github.io/stepzero-daten/>:
[`de.json`](https://laggstudio.github.io/stepzero-daten/de.json),
[`at.json`](https://laggstudio.github.io/stepzero-daten/at.json),
[`ch.json`](https://laggstudio.github.io/stepzero-daten/ch.json) und eine
[Übersicht](https://laggstudio.github.io/stepzero-daten/) (`index.html`). Das
Repo liegt seit dem 10.11.2026 unter <https://github.com/LAGGstudio/stepzero-daten>;
die frühere Adresse unter moonblazer420 gilt nicht mehr. Jede Datei ist
kompaktes JSON:

```json
{"stand":"2026-11-09","lizenz":"ODbL 1.0 (https://opendatacommons.org/licenses/odbl/1-0/), © OpenStreetMap-Mitwirkende, https://www.openstreetmap.org/copyright",
 "eintraege":[{"id":"n123","k":"buecherschrank","lat":50.93759,"lon":6.96016,"name":"…","adresse":"Ring 1, 50667 Köln","oeffnung":"24/7"}]}
```

`lizenz` nennt seit dem 12.11.2026 auch die URI der ODbL 1.0 (ODbL 4.2.b
verlangt Lizenz oder URI in der Datenbank). `id`: OSM-Typ (`n`, `w`, `r`) und Nummer. `k`: Art. `lat`, `lon`: 5
Nachkommastellen, bei Wegen und Relationen die Mitte. `name`, `adresse`
(Straße Nr, PLZ Ort) und `oeffnung` (`opening_hours` roh) nur, wenn vorhanden.
Seit Runde 54 bei Märkten (`k` = `markt`) dazu `zeiten`, die Öffnungszeiten
als lesbarer Text, `{"de": "Mi, Sa 8–13 Uhr", "en": "Wed, Sat 8 a.m.–1 p.m."}`,
nur wenn `tools/oeffnungszeiten.py` sie sicher versteht (feste Regeln für
Tage, Tagesbereiche, Zeiten und mehrere Regeln mit Semikolon, kein
Sprachmodell; was nicht passt, etwa Feiertage, Monate oder n-te Wochentage,
bekommt keinen Text; Einzelheiten im Kopf der Datei). Ältere Apps übergehen
die Art und das Feld.

### Version 2 (seit Runde 58)

[`v2/de.json`](https://laggstudio.github.io/stepzero-daten/v2/de.json),
[`v2/at.json`](https://laggstudio.github.io/stepzero-daten/v2/at.json),
[`v2/ch.json`](https://laggstudio.github.io/stepzero-daten/v2/ch.json): lädt nur die App ab der
Version, die die Quellen aus der Datei zeigt (App-Repo `docs/claude/lokal.md`, „Quellen in der
Datei“); ältere Apps laden weiter v1 und zeigen fest „© OpenStreetMap-Mitwirkende“.

```json
{"version":2,"stand":"2026-11-23","lizenz":"ODbL 1.0 (…), © OpenStreetMap-Mitwirkende, …",
 "quellen":[{"text":{"de":"© OpenStreetMap-Mitwirkende","en":"© OpenStreetMap contributors"},"link":"https://www.openstreetmap.org/copyright","lizenz":"ODbL 1.0","lizenz_link":"https://opendatacommons.org/licenses/odbl/1-0/"},
            {"text":{"de":"foodsharing e.V. – foodsharing API","en":"foodsharing e.V. – foodsharing API"},"link":"https://foodsharing.de","lizenz":"CC BY-NC 4.0","lizenz_link":"https://creativecommons.org/licenses/by-nc/4.0/"}],
 "eintraege":[{"id":"fs11","k":"fairteiler","lat":50.91558,"lon":6.96416,"name":"Fairteiler am K11","link":"https://foodsharing.de/fairteiler/11"}, …]}
```

- `stand`, `lizenz` und alle OSM-Einträge genau wie in v1; `quellen` zuerst OpenStreetMap, die
  von foodsharing genau dann, wenn die Datei Fairteiler von dort hat. Die App zeigt `quellen`
  im Tab Lokal, so braucht eine künftige Quelle kein App-Update.
- **Fairteiler von foodsharing** (`tools/foodsharing.py`, gebaut von `tools/v2_bauen.py`), nur
  mit `foodsharing_aktiv: true`: ein Abruf je Lauf, nur der Endpunkt
  `https://foodsharing.de/api/map/markers/food-share-points` (Abmachung mit der
  foodsharing-IT: nicht rechenintensiv, täglich wäre in Ordnung), Kennung
  `StepZero-Daten/1.0 (+https://laggstudio.de; info.laggstudio@gmail.com)`
  (`USER_AGENT_FOODSHARING`), keine Abrufe je Fairteiler; zwei Versuche mit 120 s Pause nur bei
  Netzfehler und 5xx, bei 4xx keiner mehr. Übernommen werden nur `id`, `lat`, `lon` und `name`,
  nie ein anderes Feld der Antwort (am 25.11.2026: `id`, `name`, `lat`, `lon`, `categoryType`,
  1518 Einträge). Ohne Namen „Fairteiler (foodsharing)“; `id` mit Vorsatz `fs`; `link` die
  Seite des Fairteilers bei foodsharing (`https://foodsharing.de/fairteiler/<id>`, am 25.11.2026
  für id 11 als Seite der Plattform mit der Komponente FoodSharePoint gesehen; sie braucht
  JavaScript).
- **Nur DE und AT:** Die Antwort hat kein Land. `tools/grenzen.py` ordnet jeden Punkt mit den
  `.poly`-Umrissen zu, mit denen Geofabrik die Auszüge schneidet (`tools/grenzen/<land>.poly`,
  unverändert, am 25.11.2026 geholt, sha256 im Test): also dieselben Grenzen samt kleinem Saum
  wie die OSM-Orte. Liegt ein Punkt in den Umrissen von DE und AT (Saum an der Grenze, etwa
  Salzburg/Freilassing, Bregenz/Lindau, Passau), kommt er seit Runde 58b in beide Dateien, so
  wie die OSM-Auszüge beider Länder ihn enthalten; einer in DE und CH (Konstanz) nur nach DE.
  Punkte nur in CH und außerhalb fallen weg (25.11.2026: 1246 DE, 130 AT, keiner in beiden,
  122 CH, 20 außerhalb).
- **Doppelte:** Liegt ein OSM-Fairteiler (`amenity=food_sharing`) unter 50 m von einem
  Fairteiler von foodsharing, fällt er in v2 weg (25.11.2026 gerechnet mit den Dateien vom
  23.11.: DE 115 von 172, AT 14 von 17).
- **Scheitert der Abruf** (oder bringt er weniger als 100 gültige Einträge), entsteht v2 ohne
  foodsharing, mit den OSM-Fairteilern wie in v1; eine Warnung steht im Protokoll. v1 für alle
  älteren Apps hängt nie an foodsharing.
- **Prüfung** (`tools/pruefe_orte.py --v2 ausgabe`, im Workflow nach der Prüfung von v1):
  OSM-Einträge wie in v1, gefehlt dürfen nur OSM-Fairteiler unter 50 m; foodsharing nur mit
  eingeschaltetem Schalter, nur in DE und AT, nur `id`, `k`, `lat`, `lon`, `name`, `link`, jeder
  Punkt im Umriss seines Lands; `quellen` vollständig. v1 enthält nie einen Eintrag mit `fs`-ID
  oder `link` und keine `quellen` (sonst rot, Test `test_foodsharing_punkt_in_v1_ist_rot`).
- Größe am 25.11.2026 mit allen Fairteilern: DE 1 558 669 Byte (v1 1 383 164), AT 700 161,
  CH 1 164 458 (nur die Quellen dazu).

## Arten und Etiketten

| Art (`k`) | OSM-Etiketten |
| --- | --- |
| `garten` | `leisure=garden` mit `garden:type=community` |
| `fairteiler` | `amenity=food_sharing` |
| `verschenkbox` | `amenity=give_box` |
| `buecherschrank` | `amenity=public_bookcase` |
| `repaircafe` | `repair_cafe=yes` oder `repair=assisted_self_service` |
| `trinkbrunnen` | `amenity=drinking_water` |
| `refill` | `drinking_water:refill=yes` |
| `markt` | `amenity=marketplace` (seit Runde 54; Punkte, Flächen als Mitte; nur mit `name` oder `opening_hours`) |

Ein Ort bekommt die erste passende Art in dieser Reihenfolge. Ausgeschlossen:
`access=private` oder `no`, `drinking_water=no` und alles mit `disused:` oder
`abandoned:`.

`repaircafe`: `repair_cafe=yes` ist kein dokumentiertes Etikett und war am
9.11.2026 weltweit nicht in Gebrauch (taginfo). Die Wiki-Seite
[Repair cafe](https://wiki.openstreetmap.org/wiki/Repair_cafe) erfasst
Repair-Cafés mit `repair=assisted_self_service` (Status „in use“, 531
weltweit, 143 in Deutschland), darum zählt es mit.

Leihläden fehlen bewusst: Das Wiki nennt kein dafür dokumentiertes und
verbreitetes Etikett. `amenity=tool_library` ist dokumentiert, aber weltweit
nur 53-mal und in Deutschland 2-mal in Gebrauch, `amenity=library_of_things`
ist nicht dokumentiert (2), `amenity=toy_library` meint Spielzeug und
`shop=rental` gewerbliche Vermietung (taginfo, 9.11.2026).

## Doppelte

OpenStreetMap enthält manche Orte mehrfach (am 9.11.2026 in Deutschland 90
Paare gleicher Art und gleichen Namens unter 100 m, etwa zwei „Querbeet“ in
Köln 17 m auseinander). Die Pipeline führt sie zusammen
(`tools/orte.py`, `doppelte_zusammenfuehren`):

- gleich sind Einträge derselben Art mit demselben Namen, verglichen klein,
  mit umschriebenen Umlauten (ä→ae, ö→oe, ü→ue, ß→ss), ohne andere Akzente
  und ohne Leer- und Satzzeichen („Quer-Beet“ = „querbeet“, „Gießwasser“ =
  „giesswasser“);
- bei einem eigenen Namen (etwa „Querbeet“) unter 200 m (Haversine,
  Erdradius 6371,0088 km wie in der App; bis zum 12.11.2026 unter 100 m, dann
  blieb der Garten „Querbeet“ in Köln mit zwei Knoten 113 m auseinander
  doppelt);
- bei Märkten (seit Runde 54) immer unter 200 m, auch bei allgemeinen
  Namen: Ein Markt steht oft als Fläche und als Punkt in OSM, die Mitte der
  Fläche liegt weit vom Punkt, und fast jeder heißt „Wochenmarkt“ oder
  „Markt“;
- bei einem allgemeinen Namen nur unter 30 m (seit dem 13.11.2026; bis dahin
  wurden Gattungswörter und Standardnamen nie zusammengeführt, und ein
  Straßenname galt als eigener Name: zwei Trinkbrunnen „Dorfstrasse“ 193 m
  auseinander wurden zu einem). Allgemein ist ein
  Gattungswort aus `ALLERWELTSNAMEN` in `tools/orte.py` (`brunnen`,
  `trinkbrunnen`, `trinkwasser`, `wasser`, `wasch`, `giesswasser`,
  `wasserstelle`, `buecherschrank`, `offenerbuecherschrank`, `buecherbox`,
  `buecherzelle`, `givebox`, `verschenkbox`, `verschenkregal`, `fairteiler`,
  `foodsharing`, `gemeinschaftsgarten`, `garten`, `repaircafe`, `refill`,
  `wasserhahn`, `fontana`, `fontaine`, `fontaene`, `laufbrunnen`,
  `zierbrunnen`, `trinkwasserspender`, `thermalwassertrinkbrunnen`;
  normalisiert wie beim Vergleich), einer der Namen, die die App für Orte ohne
  Namen zeigt, deutsch oder englisch, für jede Art (etwa „Trinkbrunnen“,
  „Drinking fountain“, „Refill-Station“), oder nur ein Straßenname ohne
  Hausnummer und ohne weiteren Zusatz („Dorfstrasse“, „Karl-Marx-Straße“,
  „Lange Gasse“, „Am Markt“, „Rue du Marché“; `strassenname`). Zwei „Brunnen“
  50 m auseinander sind meist zwei Brunnen, zwei „Bücherzelle“ 1 m
  auseinander dieselbe. Sobald ein Name einer Gruppe allgemein ist, gilt
  für die Gruppe die kleinere Grenze. Die Standardnamen (`STANDARDNAMEN` in
  `tools/orte.py`) gehören zu `ortGarten` … `ortRefill` in den ARB-Dateien
  der App; wer das eine ändert, ändert das andere;
- behalten wird der Eintrag mit den meisten Angaben (Adresse, Öffnungszeiten),
  bei Gleichstand der mit der kleineren ID (erst Knoten, dann Weg, dann
  Relation, darin die kleinere Nummer);
- jeder weitere fällt nur weg, wenn er unter der Grenze von einem behaltenen
  liegt; so entstehen keine Ketten über mehrere hundert Meter;
- Einträge ohne Namen werden nie zusammengeführt (die meisten Trinkbrunnen).

Jeder Lauf gibt je Land und Art die Anzahl und die Zahl der zusammengeführten
aus.

## Ablauf

GitHub Actions (`.github/workflows/orte.yml`) läuft montags um 03:23 UTC (seit
dem 12.11.2026 eine krumme Minute; die GitHub-Doku: „High load times include the
start of every hour. If the load is sufficiently high enough, some queued jobs
may be dropped.“), alle Jobs fest auf `ubuntu-24.04` (seit dem 14.11.2026; GitHub
meldete in den Läufen, dass `ubuntu-latest` auf Ubuntu 26 umgestellt wird), und per Hand: Tests, je Land der tägliche Geofabrik-Auszug
(`tools/hole_orte.py` mit `tools/geofabrik.py`, siehe unten; seit Runde 59 für DE
sonst der Spiegel der GWDG, und ohne Auszug bleibt die veröffentlichte Datei
höchstens 13 Tage nach ihrem Stand), Zusammenführen der
Doppelten, Prüfung gegen die veröffentlichte Fassung (`tools/pruefe_orte.py`:
Schema, Koordinaten im Land, höchstens 8 MB, Lizenz mit OpenStreetMap und der
URI der ODbL, je Land mindestens 1000 Einträge, Stand höchstens 30 Tage alt;
keine Art mit mindestens 20 Einträgen in der Vorgängerin und nicht das ganze
Land fällt um mehr als 30 %), dann die Übersicht und die Veröffentlichung auf
GitHub Pages. Schlägt die Prüfung fehl, bleibt die alte Fassung online.

Kleine Arten (unter 20 Einträgen vorher) zählen seit dem 12.11.2026 beim
Rückgang nicht mehr einzeln: In AT gab es online eine Refill-Station (refill 1),
9 Repair-Cafés, 11 Verschenkboxen und 17 Fairteiler; verschwand die eine
Refill-Station aus OSM, hätte jeder Lauf gegen dieselbe Vorgängerin
gescheitert und DE, AT und CH eingefroren. Die Summe des Lands prüft die
Pipeline immer.

### Wächter

- **Issue bei Fehlschlag:** Scheitert ein Job, legt der letzte Job `melden`
  (nur `issues: write`) per `gh` ein Issue mit dem Label `lauf-gescheitert`
  an; ist schon eins offen, kommt ein Kommentar mit dem Link zum Lauf dazu.
  Wer das Repo beobachtet („Watch“), bekommt das als Benachrichtigung. Ein
  Handstart mit `fehlerprobe` (`gh workflow run orte.yml -R
  LAGGstudio/stepzero-daten -f fehlerprobe=true`) scheitert absichtlich vor
  jedem Abruf und jeder Veröffentlichung und zeigt, dass das Issue entsteht.
- **Lauf mit Rückfall** (seit Runde 59): Kam ein Land vom Spiegel der GWDG oder
  blieb seine veröffentlichte Datei (siehe „Wiederholung, Sperre und Rückfall“),
  ist der Lauf grün, aber nicht still: `hole_orte.py` schreibt je Land eine
  Warnung (`::warning::`) an den Lauf, und der Job `rueckfall` (nur
  `issues: write`, nach der Veröffentlichung) kommentiert das offene Issue mit
  dem Label `lauf-gescheitert` oder legt eins an („Orte: Lauf mit Rückfall“),
  mit Quelle und Stand je Land. Bleibt ein Land `zu_alt`, übernimmt das
  `melden` (der Lauf ist dann rot, Runde 59b).
- **Erreichbarkeit** (seit Runde 59b, Marcels Punkt 4): Vor dem Holen misst
  `tools/erreichbarkeit.py` je Adresse von `download.geofabrik.de`,
  `ftp.gwdg.de` und `planet.osm.ch` den Verbindungsaufbau auf Port 443 und
  macht einen HEAD auf eine kleine Datei (Geofabrik: `/robots.txt`, weil die
  robots.txt `.osm.pbf`, `state.txt` und `.md5` sperrt; GWDG: die `.md5` des
  DE-Spiegels; planet.osm.ch: `replication/hour/state.txt`). Geladen wird
  nichts. Das Ergebnis steht mit dem Anbieter des Runners (AWS, Azure, aus
  `/sys/class/dmi/id`, falls erkennbar) in der Zusammenfassung des Laufs. Die
  Messung lässt den Lauf nie scheitern: Das Skript endet immer mit Exit-Code 0,
  und der Schritt ist auf 90 Sekunden begrenzt (`timeout 90 … || echo
  "::warning::…"`, Nachtrag 59b), damit eine hängende Namensauflösung den Lauf
  nicht bis zur Job-Grenze aufhält; danach steht nur eine Warnung am Lauf. Es
  ist das einzige `||` im Job `bauen` (ein Test hält das fest).
- **stand.json:** Jeder erfolgreiche Lauf committet nach der Veröffentlichung
  `stand.json` auf `main` (Job `stand`, nur `contents: write`): Laufdatum,
  Quelle (seit Runde 59 je Land: `geofabrik`, `gwdg`, `behalten`, seit 59b
  `zu_alt`; bis Runde 58 ein Text), Datenstand und Zahl der Einträge je Land, Commit als
  `github-actions[bot]`; ohne Änderung kein Commit. Vorher erzeugte ein Lauf
  keinen Commit.
- **60-Tage-Regel:** „In a public repository, scheduled workflows are
  automatically disabled when no repository activity has occurred in 60 days.“
  ([Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule),
  ebenso [Disabling and enabling a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)).
  Was als „repository activity“ zählt und ob GitHub vorher warnt, sagt die
  Doku nicht (12.11.2026 nachgelesen); ob der Commit von `github-actions[bot]`
  zählt, also auch nicht. Wieder an geht es laut derselben Seite so: „if a user
  with `write` permissions to the repository makes a commit that changes the
  `cron` schedule on the workflow, the workflow will be reactivated“, oder über
  „Enable workflow“ unter Actions.
- **Wer benachrichtigt wird:** „Notifications for scheduled workflows are sent
  to the user who last modified the cron syntax in the workflow file.“
  (Events-Seite) bzw. „… sent to the user who initially created the
  workflow.“ ([Notifications for workflow runs](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs));
  die Cron-Zeilen änderte zuletzt moonblazer420 (30.11.2026, Runde 59b: Donnerstag dazu).

Lokal: `python3 -m unittest discover -s tests`, `python3 tools/hole_orte.py`,
`python3 tools/pruefe_orte.py ausgabe [vorher]`, `python3 tools/v2_bauen.py ausgabe`
(seit Runde 58; ruft foodsharing nur mit eingeschaltetem Schalter),
`python3 tools/pruefe_orte.py --v2 ausgabe`, `python3 tools/seite_bauen.py`,
`python3 tools/stand.py ausgabe`, `python3 tools/nachholen.py BASIS-URL`.
Bis auf pyosmium für den Auszug nur Python-Standardbibliothek.

### Hauptquelle: Geofabrik-Auszug

Seit dem 10.11.2026 liest `tools/hole_orte.py` den täglichen Auszug von
Geofabrik (`download.geofabrik.de/europe/germany`, `austria`, `switzerland`,
`.osm.pbf`) mit pyosmium (`tools/geofabrik.py`; im Workflow seit dem
12.11.2026 `osmium==4.3.*`, die Version des letzten grünen Laufs 42780352071
war 4.3.2). Seit dem 12.11.2026 muss der Download so lang sein wie
Content-Length und zur `.md5` passen, sonst gilt der Versuch als gescheitert
(auch bei 503; Versuche und Pausen unter „Wiederholung, Sperre und Rückfall“).
Geofabrik leitet `-latest.osm.pbf` per 307 weiter, AT und CH auf die Datei mit
Datum (`switzerland-261111.osm.pbf`), DE auf den Spiegel der GWDG; am
12.11.2026 gab `germany-latest.osm.pbf.md5` bei Geofabrik 404, die Spiegel und
die Dateien mit Datum haben eine `.md5`. Seit dem 20.11.2026 liegen die Dateien
bei Geofabrik unter `europe/<land>/<land>-…`; die alte Adresse leitet per 301
dorthin (am selben Tag gegen 11:10 UTC für einige Minuten in einer Schleife,
jede Weiterleitung hängte `/<land>` an, und Dateien mit Datum kamen als 502). Darum gilt zuerst die `.md5` neben der Datei, die
wirklich kam, sonst die neben der `-latest`-Adresse. Fehlt der Zeitstempel im
Auszug, bricht der Lauf ab (bis zum 12.11.2026 setzte er das heutige Datum ein).
Weiter wie bisher:
dieselben Etiketten und Ausschlüsse, bei Wegen und Relationen die Mitte des
umschließenden Rechtecks wie bei Overpass `center`, `stand` aus dem
Zeitstempel des Auszugs. Das OSM-Wiki empfiehlt Auszüge plus osmium
ausdrücklich, wenn man viele Daten braucht. Die Auszüge folgen den Grenzen mit
einem kleinen Saum; die Prüfung fängt nur grobe Ausreißer.

### Wiederholung, Sperre und Rückfall

Der zeitgesteuerte Lauf vom 16.11.2026 (43860656823, der erste auf
`ubuntu-24.04`; der Runner stand bei AWS in us-east-1, alle grünen Läufe davor
bei Azure) scheiterte im Schritt „Orte holen“ schon beim Auszug für DE:
dreimal in vier Minuten `<urlopen error [Errno 101] Network is unreachable>`,
jedes Mal sofort. Welche Adresse nicht erreichbar war, steht nicht im
Protokoll: Python meldet von allen Adressen eines Hosts nur den Fehler der
letzten. Seit dem 20.11.2026 deshalb:

- **Auszug:** bis zu fünf Versuche je Quelle mit wachsender Pause (60, 120,
  240, 480 s), zusammen höchstens 30 Minuten je Land und Quelle (`PAUSEN`,
  `ZEITGRENZE` in `tools/geofabrik.py`). Kam gar keine Verbindung zustande,
  schreibt `netz_diagnose` je Adresse des Hosts (IPv4, IPv6), was der
  Verbindungsaufbau ergab (bis Runde 58 nach dem letzten Versuch, seit Runde 59
  nach jedem).
- **Sperre** (seit Runde 59, 30.11.2026, Marcels Entscheidung 1): Jeder Lauf auf
  einem AWS-Runner seit dem 16.11.2026 (zuletzt 23.11. und 30.11., us-west-2)
  bekam von allen vier IPv4-Adressen von `download.geofabrik.de`
  (95.216.245.185, 95.217.45.61, 95.216.245.233, 95.217.63.98) „Connection
  refused“, IPv6 war vom Runner aus nicht erreichbar; andere Cloud-Plattformen
  melden dasselbe mit denselben Adressen, sehr wahrscheinlich sperrt Geofabrik
  Cloud-Adressbereiche. Verweigern bei einem Versuch alle IPv4-Adressen einer
  Quelle die Verbindung (`gesperrt`), gilt das als endgültig: kein weiterer
  Versuch und keine Pause für diese Quelle. Andere Fehler (Zeitüberschreitung,
  5xx, unvollständig, nur ein Teil der Adressen verweigert) bekommen weiter die
  Pausen.
- **Zweite Quelle für DE** (seit Runde 59, Entscheidung 2): nach Geofabrik der
  Spiegel der GWDG,
  `https://ftp.gwdg.de/pub/misc/openstreetmap/download.geofabrik.de/germany-latest.osm.pbf`
  mit der `.md5` daneben (`SPIEGEL_DE`, `QUELLEN` in `tools/geofabrik.py`),
  dieselbe Prüfung wie bei Geofabrik (Länge, `.md5`, Datenstand aus dem Kopf
  der Datei). `robots.txt` von `ftp.gwdg.de` am 30.11.2026: „User-agent: * /
  Disallow:“ (alles erlaubt). Am selben Tag per HEAD gesehen: 4 893 680 620
  Byte, Last-Modified 30.11.2026 00:37 GMT, die `.md5` nennt
  `germany-261129.osm.pbf`. AT und CH führt der Spiegel nicht (404).
- **Behalten** (seit Runde 59, Entscheidung 3 und Marcels Antworten vom
  30.11.2026): Scheitern alle Quellen eines Lands (auch DE), bleibt dessen
  zuletzt veröffentlichte Datei v1, Byte für Byte von GitHub Pages
  (`ORTE_VEROEFFENTLICHT`), solange ihr Stand höchstens 13 Tage alt ist
  (`BEHALTEN_HOECHSTENS_TAGE` in `tools/hole_orte.py`). Die App kennt selbst
  keine Grenze für veraltete Orte (`OrteStand.veraltet` regelt mit 7 Tagen nur,
  wann sie neu lädt, sie zeigt immer „Stand: …“); die 13 Tage liegen einen Tag
  unter dem Wächter im Link-Check der App (14 Tage). v2 entsteht für so ein
  Land wie gewohnt aus der behaltenen v1 plus foodsharing.
- **Nie rückwärts** (seit Runde 59b, Marcels Punkt 3): Jeder Lauf holt vorab
  die veröffentlichte v1 jedes Lands, das er neu holt (ein Abruf auf GitHub
  Pages je Land). Liefert eine Quelle einen älteren Datenstand als sie, gilt
  die Quelle als gescheitert, weiter zum Spiegel oder zum Behalten; gleicher
  Stand gilt. Ohne veröffentlichte Datei (erste Veröffentlichung) kein
  Vergleich. So bringt auch ein hängender Spiegel nie ältere Orte online.
- **Jedes Land für sich** (Entscheidung 4): Ein gescheitertes Land hält die
  anderen nicht auf; erst wenn alle versucht sind, entscheidet sich der Lauf.
  Ein Auszug ohne Datenstand zählt wie ein gescheiterter (bis Runde 58 brach
  er den ganzen Lauf ab).
- **Zu alt** (seit Runde 59b, Marcels Punkt 1): Ist die veröffentlichte Datei
  eines Lands ohne Quelle älter als 13 Tage, bleibt sie trotzdem, v1 und v2
  Byte für Byte wie online (`zu_alt`; gibt es online keine v2, entsteht sie aus
  v1). Die frischen Länder werden veröffentlicht, `stand.json` committet, und
  erst danach macht der Job `zu_alt` den Lauf rot; `melden` kommentiert das
  Issue mit Quelle je Land. `pruefe_orte.py` lässt dafür die 30-Tage-Grenze
  weg, aber nur für eine Datei, die der veröffentlichten genau gleicht (sie
  erneut zu veröffentlichen ändert nichts). Bis Runde 59 war „zu alt“ rot ohne
  Veröffentlichen. Nur wenn die veröffentlichte Datei eines Lands gar nicht zu
  holen ist, endet `hole_orte.py` weiter mit Exit-Code 1 und nichts wird
  veröffentlicht: Das Land fehlte sonst danach auf GitHub Pages.
- **Kein Rückfall auf Overpass** (seit Runde 54, 21.11.2026): Bis dahin fragte
  ein Land, dessen Auszug nicht kam, Overpass (`overpass.private.coffee`).
  Dieser Server lieferte am 21.11.2026 Daten, die vier bis sechs Monate alt
  waren (AT Stand 31.05.2026, CH 24.07.2026), auf GitHub lief der Rückfall nie;
  auf Marcels Auftrag ist er ganz entfernt, auch der Handstart mit
  `ORTE_QUELLE=overpass` und die Eingabe `quelle` des Workflows.
- **Woher ein Land kam,** steht im Protokoll („Quelle geofabrik“, am Ende
  „Quellen: de …, at …, ch …“) und in `stand.json` unter `quelle`, je Land
  `geofabrik`, `gwdg` oder `behalten` (bis Runde 58 ein Text, seit Runde 54
  immer `geofabrik`). Spiegel oder Behalten: Warnung und Issue-Kommentar
  (Abschnitt „Wächter“).

- **Zweiter Lauf dienstags** (seit Runde 52): 24 Stunden nach dem Montagslauf,
  03:23 UTC. Der Job `vorab` liest seit Runde 58b (25.11.2026) `lauf` aus
  `stand.json` (`tools/nachholen.py`): War seit dem letzten Montag (00:00 UTC)
  ein Lauf grün, werden alle weiteren Jobs übersprungen und der Lauf ist grün,
  ohne Abruf; sonst (oder ist `stand.json` nicht lesbar) arbeitet er wie
  montags. Montags und von Hand arbeitet `vorab` nicht, dort gilt immer
  `noetig=true`. Bis Runde 58b arbeitete er nur, wenn ein veröffentlichter
  Stand älter als 7 Tage war: Am 24.11.2026 lief er darum nicht, obwohl der
  Montag gescheitert war (grün zuletzt am 20.11. mit Stand 19.11., 5 Tage).
- **Nachholen nach Behalten** (seit Runde 59b, Marcels Punkt 2): Der Nachholer
  läuft dienstags und donnerstags (03:23 UTC). Er arbeitet auch, wenn der
  letzte Lauf ein Land behalten hat (`quelle` in `stand.json` `behalten` oder
  `zu_alt`), und holt dann nur diese Länder (`nur=at,ch` aus
  `tools/nachholen.py`, an `hole_orte.py` als `ORTE_NUR`). Die übrigen bleiben
  v1 und v2 Byte für Byte, wie sie online sind (`unveraendert`, kein zweiter
  Download von DE, wenn DE frisch ist); `stand.json` übernimmt für sie die
  Quelle aus der letzten `stand.json`, und ein Rückfall zählt nur, was der Lauf
  selbst geholt hat. War seit Montag kein Lauf grün, holt er alle Länder.

Ein zweiter Server für AT und CH fehlt: `download.openstreetmap.fr` schließt
sich selbst aus (`robots.txt`: „Disallow: /“, am 20.11.2026 gelesen), der
Spiegel der GWDG führt nur DE (Recherche zu AT und CH: App-Repo,
`docs/claude/recherche-quellen-at-ch.md`).

### Sorgsam laden (Geofabrik, „Download responsibly!“)

Geofabriks Blog-Beitrag
[„Download responsibly!“](https://blog.geofabrik.de/index.php/2025/09/10/download-responsibly/)
(Frederik Ramm, 10.09.2025, am 21.11.2026 gelesen) bittet um drei Dinge. So
setzt das Repo sie um (Runde 54):

1. „If you want data for the whole planet, don't download it piecemeal“: passt
   nicht, wir brauchen nur DE, AT und CH.
2. „If you want a large region … updated daily, use … pyosmium-up-to-date“:
   **nicht umgesetzt.** Wir laden drei mittlere Länder einmal pro Woche
   (montags, dienstags nur, wenn der Montag scheiterte), nicht täglich eine
   große Region. Die Aktualisierung bräuchte die Auszüge von Lauf zu Lauf
   (rund 6,2 GB im Cache von GitHub Actions, der Einträge nach 7 Tagen ohne
   Zugriff verwirft, also genau in unserem Takt) und die Ordner
   `*-updates*`, die Geofabriks `robots.txt` für alle User-Agents sperrt.
   Steht im Backlog der App (`docs/claude/backlog.md`).
3. „Monitor what your script is doing or build in appropriate catches so that
   you don't end up downloading the same file 1000 times just because your
   disk is full“: **umgesetzt** in `tools/geofabrik.py`:
   - Was eine Wiederholung nicht heilt, bekommt keine: eine Sperre oder Bremse
     von Geofabrik (401, 403, 429 „Too Many Requests“, `ABLEHNUNG`), zu wenig
     Platz auf dem Runner für die angekündigte Länge plus 64 MB (`RESERVE`,
     geprüft vor dem ersten Byte), ein gescheitertes Schreiben (volle Platte;
     beides `Endgueltig`). Ein 404 wird wiederholt: Im ersten Lauf mit dieser
     Regel (21.11.2026, 01:06 UTC, Lauf 44848127410) gab der Auszug für DE
     einmal 404, und die erste Fassung, die alle 4xx sofort aufgab, ließ den
     Lauf damit scheitern; ein 404 überträgt keine Datei. Jede gescheiterte
     Antwort nennt seitdem die Adresse nach der Weiterleitung.
   - Je Land und Lauf höchstens zweimal die Länge des Auszugs
     (`HOECHSTENS_DOWNLOADS`); eine falsche Prüfsumme kostet so höchstens zwei
     ganze Downloads statt fünf. Abgebrochene Downloads zählen mit ihren Byte.
   - Jeder Versuch schreibt ins Protokoll, wie viel er geladen hat, und am
     Ende steht je Land die Summe („de: … Byte in 1 Versuch(en) geladen“).
   - Weiter wie bisher: kein paralleler Abruf (ein Land nach dem anderen,
     `concurrency: pages` im Workflow), feste Pausen zwischen Versuchen, eine
     Zeitgrenze je Land.

Dazu nennt jeder Abruf des Repos (Geofabrik, GitHub Pages) seit Runde 54
Projekt, Repo-Adresse und Kontakt: `USER_AGENT` in `tools/orte.py`,
`StepZero-Daten/1.0 (+https://github.com/LAGGstudio/stepzero-daten;
info.laggstudio@gmail.com)` (bis dahin ohne Repo-Adresse);
`tests/test_orte.py` (`Kennung`) prüft, dass jede Anfrage im Code sie trägt
und dass sie beim Server ankommt.

# stepzero-daten – Regeln für Claude Code

Öffentliches Daten-Repo der App Step Zero (App-Repo `~/StepZero`, dort
ausführlich in `docs/claude/lokal.md`, Abschnitt „Lokal V1.5b“; bis 10.11.2026
stand das in der CLAUDE.md des App-Repos). Hier entstehen wöchentlich
die Orte-Dateien `de.json`, `at.json`, `ch.json` aus OpenStreetMap
(ODbL), veröffentlicht unter `https://laggstudio.github.io/stepzero-daten/`.
Ablauf, Arten, Etiketten und Prüfungen stehen im README.

## Feste Regeln

- Nur Python-Standardbibliothek, für den Geofabrik-Auszug pyosmium. Daten im Repo nur
  `stand.json`, `konfiguration.json` und die festen Umrisse `tools/grenzen/*.poly` (Geofabrik,
  für die Zuordnung der Fairteiler von foodsharing, Runde 58). Tests:
  `python3 -m unittest discover -s tests` (kein Linter konfiguriert); Exit-Code
  aus einer Datei lesen, nie hinter einer Pipe.
- Keine Daten im Repo (`ausgabe/` steht in `.gitignore`); veröffentlicht wird
  nur über GitHub Actions (`.github/workflows/orte.yml`, Pages-Quelle „GitHub
  Actions“). Handstart: `gh workflow run orte.yml -R LAGGstudio/stepzero-daten`
  (die Eingabe `quelle` gibt es seit Runde 54 nicht mehr); ein Handstart
  veröffentlicht für echte Nutzer, also erst nach grünen Tests. Einzige Ausnahme im Repo: `stand.json`, die jeder
  erfolgreiche Lauf als `github-actions[bot]` auf `main` committet (vor eigenem
  Push `git pull`). Rote Probe des Wächters: `-f fehlerprobe=true`, dann das
  Issue mit dem Label `lauf-gescheitert` prüfen und schließen (README,
  „Wächter“).
- Quellen (seit Runde 59, Marcels Entscheidungen vom 30.11.2026): je Land der
  Geofabrik-Auszug, für DE danach der Spiegel der GWDG (`QUELLEN` in
  `tools/geofabrik.py`); je Quelle fünf Versuche mit wachsender Pause, höchstens
  30 Minuten. Verweigern alle IPv4-Adressen einer Quelle die Verbindung, gilt
  das als Sperre: sofort weiter, ohne Pause. Kommt ein Land von keiner Quelle,
  bleibt seine veröffentlichte Datei, solange ihr Stand höchstens 13 Tage alt
  ist (`BEHALTEN_HOECHSTENS_TAGE`); älter: Sie bleibt trotzdem, v1 und v2 wie
  online (`zu_alt`), die frischen Länder werden veröffentlicht, danach ist der
  Lauf rot (Runde 59b). Nichts veröffentlicht wird nur, wenn die
  veröffentlichte Datei eines Lands nicht zu holen ist. Der Nachholer
  (dienstags, donnerstags) holt nach einem Behalten nur die behaltenen Länder,
  die anderen bleiben Byte für Byte (`ORTE_NUR`). Nie rückwärts: Eine Quelle
  mit älterem Datenstand als die veröffentlichte Datei gilt als gescheitert.
  Vor dem Holen misst `tools/erreichbarkeit.py` Geofabrik, GWDG und
  planet.osm.ch (nur Verbindung und HEAD, höchstens 90 s, scheitert nie). Jedes Land für sich; Spiegel oder Behalten heißt grün mit
  Warnung und Kommentar im Issue `lauf-gescheitert`, `stand.json` nennt die
  Quelle je Land. Kein Rückfall auf Overpass (seit Runde 54, der Server lieferte
  Monate alte Daten). README, „Wiederholung, Sperre und Rückfall“. Vor einem
  neuen Server dessen Nutzungsregeln lesen (`robots.txt`, OSM-Wiki), bevor ihn
  irgendein Abruf trifft.
- Sorgsam laden (Geofabrik, „Download responsibly!“, README): Was eine
  Wiederholung nicht heilt (401, 403, 429, zu wenig Platz, Schreibfehler),
  wird nicht wiederholt (ein 404 schon, am 21.11.2026 war er vorübergehend); je Land und Lauf höchstens zweimal die Länge des Auszugs. Jeder
  Abruf trägt `USER_AGENT` aus `tools/orte.py` (Projekt, Repo, Kontakt); kein
  Abruf ohne ihn. Den `.osm.pbf` lädt nur der Lauf auf GitHub, nie eine
  Sitzung von Claude (Geofabriks `robots.txt` sperrt `*.osm.pbf` für alle
  User-Agents; beim Spiegel der GWDG höchstens HEAD und die `.md5`).
  Tests rufen nie GitHub Pages ab (`ORTE_VEROEFFENTLICHT` zeigt im Test auf
  einen lokalen Port).
- Ändert sich das Format der Dateien (Felder, Arten `k`), muss die App es
  lesen können: unbekannte Arten übergeht sie, fehlende Pflichtfelder machen
  die Datei für sie kaputt; die App verwirft außerdem neue Dateien mit weniger
  als 100 Einträgen.
- **v1 und v2 (seit Runde 58):** `de.json`, `at.json`, `ch.json` (v1) lesen alle älteren Apps
  und bleiben, wie sie sind: nie foodsharing-Daten, nie `quellen` (`pruefe_orte.py` prüft das).
  `v2/<land>.json` liest nur die neue App: dieselben OSM-Einträge, dazu `quellen` und, nur mit
  `foodsharing_aktiv: true` in `konfiguration.json`, die Fairteiler von foodsharing (DE und AT,
  nur `id`, Lage, Name, `link`; README, „Version 2“). Der Schalter ist seit Runde 58b an
  (Marcels Auftrag, 25.11.2026: foodsharing hat die Nutzung in einer App mit In-App-Käufen
  bestätigt); ausschalten nur auf Marcels Wort. Der Abruf bei foodsharing: genau ein Endpunkt, einmal je
  Lauf, Kennung `USER_AGENT_FOODSHARING`; eine Sitzung von Claude ruft ihn nicht ab (einmal am
  25.11.2026 zum Lesen des Formats, Runde 58).
- **`STANDARDNAMEN` in `tools/orte.py` und `ortGarten` … `ortRefill`, `ortMarkt` in
  `lib/l10n/app_de.arb` und `app_en.arb` der App gehören zusammen** (die
  Namen, die die App für Orte ohne Namen zeigt; sie gelten wie die
  Gattungswörter und Straßennamen als allgemein, Einträge mit ihnen werden
  nur unter 30 m zusammengeführt, eigene Namen unter 200 m; README,
  „Doppelte“): Wer das eine ändert, ändert das andere.
  Kommt eine Art dazu, braucht sie hier einen Eintrag und in der App einen
  Standardnamen.

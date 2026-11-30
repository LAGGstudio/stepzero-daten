"""Der Nachholer (seit Runde 52, Block D): dienstags, etwa 24 Stunden nach dem
Montagslauf, seit Runde 59b auch donnerstags. Seit Runde 58b arbeitet er, wenn seit dem letzten
planmäßigen Montag (00:00 UTC) kein Lauf grün war; sonst endet er gleich grün
(orte.yml: Job `vorab`, `bauen` nur mit `noetig=true`).

  python3 tools/nachholen.py stand.json    # Zeilen `noetig=true|false` und `nur=…` für $GITHUB_OUTPUT

Seit Runde 59b (Marcels Punkt 2) auch donnerstags, und er arbeitet auch, wenn
der letzte Lauf ein Land behalten hat (`quelle` in stand.json `behalten` oder
`zu_alt`). Dann holt er nur diese Länder neu (`nur=at,ch`, an hole_orte.py
als ORTE_NUR); die übrigen bleiben Byte für Byte, wie sie online sind, und
DE wird nicht noch einmal geladen, wenn es frisch ist. War seit Montag kein
Lauf grün, holt er alle (`nur=` leer).

Grün heißt: Der Lauf hat veröffentlicht und `stand.json` mit dem Laufdatum
`lauf` auf main committet (Job `stand`, README „Wächter“). Ist `lauf` älter als
der letzte Montag, ist der Montagslauf gescheitert (oder nie gelaufen), und
der Dienstag holt nach. Fehlt die Datei oder ist `lauf` kein Datum, arbeitet
der Lauf lieber, als still zu schweigen.

Bis Runde 58b galt: arbeiten, wenn ein veröffentlichter Stand älter als 7 Tage
ist. Das verpasste den 24.11.2026: Montag, 23.11., scheiterte, der Stand vom
19.11. war am Dienstag erst 5 Tage alt, und der Dienstag lief nicht.
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from orte import LAENDER  # noqa: E402

# Quellen in stand.json, nach denen ein Land neu geholt wird (Runde 59b).
BEHALTEN = ('behalten', 'zu_alt')


def stand_lesen(pfad):
    """stand.json als Objekt, sonst {} (Datei fehlt, kein JSON, kein Objekt)."""
    try:
        with open(pfad, encoding='utf-8') as d:
            daten = json.load(d)
    except (OSError, ValueError) as fehler:
        print('%s nicht lesbar: %s' % (pfad, fehler), file=sys.stderr)
        return {}
    return daten if isinstance(daten, dict) else {}


def lauf_lesen(pfad):
    """Das Datum `lauf` aus stand.json, sonst None (Datei fehlt, kein JSON,
    kein Datum)."""
    lauf = stand_lesen(pfad).get('lauf')
    if isinstance(lauf, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', lauf):
        return datetime.date.fromisoformat(lauf)
    print('%s: lauf %r ist kein Datum' % (pfad, lauf), file=sys.stderr)
    return None


def behaltene(pfad):
    """Die Länder, die der letzte Lauf behalten hat (Quelle in BEHALTEN), in der
    Reihenfolge von LAENDER; `quelle` als Text (bis Runde 58) heißt keins."""
    quelle = stand_lesen(pfad).get('quelle')
    if not isinstance(quelle, dict):
        return []
    return [land for land in LAENDER if quelle.get(land) in BEHALTEN]


def letzter_montag(heute):
    """Der letzte Montag bis einschließlich heute."""
    return heute - datetime.timedelta(days=heute.weekday())


def noetig(lauf, heute):
    """True, wenn seit dem letzten planmäßigen Montag kein Lauf grün war."""
    return lauf is None or lauf < letzter_montag(heute)


def entscheiden(pfad, heute):
    """(arbeiten, nur): seit Montag kein grüner Lauf → (True, []) für alle Länder;
    sonst behielt der letzte Lauf Länder → (True, diese); sonst (False, [])."""
    if noetig(lauf_lesen(pfad), heute):
        return True, []
    nur = behaltene(pfad)
    return bool(nur), nur


def main():
    pfad = sys.argv[1] if len(sys.argv) > 1 else 'stand.json'
    heute = datetime.datetime.now(datetime.timezone.utc).date()
    arbeiten, nur = entscheiden(pfad, heute)
    print('Letzter Lauf: %s; letzter Montag: %s; behalten: %s'
          % (lauf_lesen(pfad) or 'unbekannt', letzter_montag(heute), ', '.join(behaltene(pfad)) or 'keins'),
          file=sys.stderr)
    if arbeiten and not nur:
        print('Seit Montag kein grüner Lauf: der Lauf holt alle Länder.', file=sys.stderr)
    elif arbeiten:
        print('Der letzte Lauf hat %s behalten: nur diese werden neu geholt, die anderen bleiben wie online.'
              % ', '.join(nur), file=sys.stderr)
    else:
        print('Seit Montag grün und kein Land behalten: der Lauf endet ohne Abruf.', file=sys.stderr)
    print('noetig=%s' % ('true' if arbeiten else 'false'))
    print('nur=%s' % ','.join(nur))


if __name__ == '__main__':
    main()

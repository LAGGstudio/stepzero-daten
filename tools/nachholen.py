"""Der zweite geplante Lauf (seit Runde 52, Block D): dienstags, etwa 24 Stunden
nach dem Montagslauf. Seit Runde 58b arbeitet er, wenn seit dem letzten
planmäßigen Montag (00:00 UTC) kein Lauf grün war; sonst endet er gleich grün
(orte.yml: Job `vorab`, `bauen` nur mit `noetig=true`).

  python3 tools/nachholen.py stand.json    # Zeile `noetig=true|false` für $GITHUB_OUTPUT

Grün heißt: Der Lauf hat veröffentlicht und `stand.json` mit dem Laufdatum
`lauf` auf main committet (Job `stand`, README „Wächter“). Ist `lauf` älter als
der letzte Montag, ist der Montagslauf gescheitert (oder nie gelaufen), und
der Dienstag holt nach. Fehlt die Datei oder ist `lauf` kein Datum, arbeitet
der Lauf lieber, als still zu schweigen.

Bis Runde 58b galt: arbeiten, wenn ein veröffentlichter Stand älter als 7 Tage
ist. Das verpasste den 24.11.2026: Montag, 23.11., scheiterte, der Stand vom
19.11. war am Dienstag erst 5 Tage alt, und der Dienstag lief nicht.
"""
import datetime, json, re, sys


def lauf_lesen(pfad):
    """Das Datum `lauf` aus stand.json, sonst None (Datei fehlt, kein JSON,
    kein Datum)."""
    try:
        with open(pfad, encoding='utf-8') as d:
            lauf = json.load(d).get('lauf')
    except (OSError, ValueError, AttributeError) as fehler:
        print('%s nicht lesbar: %s' % (pfad, fehler), file=sys.stderr)
        return None
    if isinstance(lauf, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', lauf):
        return datetime.date.fromisoformat(lauf)
    print('%s: lauf %r ist kein Datum' % (pfad, lauf), file=sys.stderr)
    return None


def letzter_montag(heute):
    """Der letzte Montag bis einschließlich heute."""
    return heute - datetime.timedelta(days=heute.weekday())


def noetig(lauf, heute):
    """True, wenn seit dem letzten planmäßigen Montag kein Lauf grün war."""
    return lauf is None or lauf < letzter_montag(heute)


def main():
    pfad = sys.argv[1] if len(sys.argv) > 1 else 'stand.json'
    heute = datetime.datetime.now(datetime.timezone.utc).date()
    lauf = lauf_lesen(pfad)
    montag = letzter_montag(heute)
    ergebnis = noetig(lauf, heute)
    print('Letzter grüner Lauf: %s; letzter Montag: %s' % (lauf or 'unbekannt', montag), file=sys.stderr)
    print('%s' % ('Seit Montag kein grüner Lauf: der Lauf arbeitet.' if ergebnis
                  else 'Seit Montag schon grün: der Lauf endet ohne Abruf.'), file=sys.stderr)
    print('noetig=%s' % ('true' if ergebnis else 'false'))


if __name__ == '__main__':
    main()

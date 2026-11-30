"""Die kleine stand.json, die jeder erfolgreiche Lauf auf main committet
(seit dem 12.11.2026, Audit 11.6): Laufdatum, Quelle, Datenstand und Zahl der
Einträge je Land. Sie ist zugleich Aktivität im öffentlichen Repo, ohne die
GitHub zeitgesteuerte Läufe nach 60 Tagen abschaltet (README, „Wächter“).

Seit Runde 59 steht `quelle` je Land da ({"de": "gwdg", "at": "behalten", …}):
`geofabrik`, `gwdg` (Spiegel, nur DE) oder `behalten` (die veröffentlichte
Datei blieb, ihr Stand steht unter `stand`), seit Runde 59b auch `zu_alt`
(blieb, obwohl älter als 13 Tage; der Lauf endet rot). Bis Runde 58 war
`quelle` ein Text („geofabrik“ oder „de: …, at: …“). Ein Land, das der
Nachholer nicht neu holte (`unveraendert` von hole_orte.py, Runde 59b), behält
in stand.json die Quelle aus der letzten stand.json (ORTE_STAND_VORHER, sonst
stand.json im Arbeitsordner): Seine Datei kam von dort. `rueckfall=` und
`zu_alt=` zählen nur, was dieser Lauf selbst geholt oder behalten hat.

  python3 tools/stand.py ausgabe            # Zeilen `stand=…`, `rueckfall=…`, `zu_alt=…` für $GITHUB_OUTPUT
  STAND='…' python3 tools/stand.py --schreiben stand.json
  python3 tools/stand.py --kurz stand.json  # eine Zeile für die Commit-Nachricht
"""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from orte import LAENDER  # noqa: E402

# Die Quelle, die keinen Rückfall bedeutet.
REGEL = 'geofabrik'
# Von hole_orte.py: der Nachholer holte das Land nicht (Runde 59b).
UNVERAENDERT = 'unveraendert'


def vorher_quelle(pfad):
    """Die Quelle je Land aus der letzten stand.json ({} ohne Datei); als Text (bis
    Runde 58) für jedes Land derselbe."""
    try:
        with open(pfad, encoding='utf-8') as d:
            quelle = json.load(d).get('quelle')
    except (OSError, ValueError, AttributeError):
        return {}
    if isinstance(quelle, str):
        return {land: quelle for land in LAENDER}
    return quelle if isinstance(quelle, dict) else {}


def quelle_aus(pfad):
    """Die Quelle je Land aus der Datei, die tools/hole_orte.py schreibt
    (ORTE_QUELLEN_DATEI): {land: kürzel}, ein fehlendes Land als '?'. Ohne
    Datei None."""
    if not pfad or not os.path.exists(pfad):
        return None
    with open(pfad, encoding='utf-8') as d:
        je_land = json.load(d)
    return {land: je_land.get(land, '?') for land in LAENDER}


def berechnen(ordner, heute=None, quelle=None, vorher=None):
    """stand.json für diesen Lauf; `unveraendert` wird zur Quelle aus `vorher`
    (Pfad der letzten stand.json), wenn sie dort steht."""
    quelle = quelle or quelle_aus(os.environ.get('ORTE_QUELLEN_DATEI')) or {land: '?' for land in LAENDER}
    alt = vorher_quelle(vorher or os.environ.get('ORTE_STAND_VORHER') or 'stand.json')
    quelle = {land: (alt.get(land) or q) if q == UNVERAENDERT else q for land, q in quelle.items()}
    stand, eintraege = {}, {}
    for land in LAENDER:
        with open(os.path.join(ordner, land + '.json'), encoding='utf-8') as d:
            daten = json.load(d)
        stand[land] = daten['stand']
        eintraege[land] = len(daten['eintraege'])
    return {
        'lauf': (heute or datetime.datetime.now(datetime.timezone.utc).date()).isoformat(),
        'quelle': quelle,
        'stand': stand,
        'eintraege': eintraege,
    }


def rueckfall(daten, lauf=None):
    """Ein Text für den Workflow (Job `rueckfall`), wenn dieser Lauf ein Land
    nicht von Geofabrik geholt hat (`lauf`: die Quellen dieses Laufs aus
    hole_orte.py, sonst die aus `daten`), sonst ''. Unverändert gebliebene
    Länder lösen ihn nicht aus."""
    quelle = lauf or daten['quelle']
    if not isinstance(quelle, dict) or all(quelle.get(land) in (REGEL, UNVERAENDERT) for land in LAENDER):
        return ''
    return '; '.join('%s: %s (Stand %s)' % (land.upper(), quelle.get(land, '?'), daten['stand'][land])
                     for land in LAENDER)


def zu_alt(daten, lauf=None):
    """Die Länder, die blieben, obwohl ihre Datei zu alt ist (Runde 59b), als „at,ch“; sonst ''."""
    quelle = lauf or daten['quelle']
    quelle = quelle if isinstance(quelle, dict) else {}
    return ','.join(land for land in LAENDER if quelle.get(land) == 'zu_alt')


def schreiben(daten, pfad):
    with open(pfad, 'w', encoding='utf-8') as d:
        json.dump(daten, d, ensure_ascii=False, indent=2)
        d.write('\n')


def kurz(daten):
    """„DE 2026-11-29 (17050, gwdg), AT …“: die Quelle nur, wenn es nicht Geofabrik war."""
    quelle = daten.get('quelle') if isinstance(daten.get('quelle'), dict) else {}
    return ', '.join('%s %s (%d%s)' % (l.upper(), daten['stand'][l], daten['eintraege'][l],
                                       '' if quelle.get(l, REGEL) == REGEL else ', ' + quelle[l]) for l in LAENDER)


def main():
    if sys.argv[1:2] == ['--schreiben']:
        schreiben(json.loads(os.environ['STAND']), sys.argv[2])
    elif sys.argv[1:2] == ['--kurz']:
        with open(sys.argv[2], encoding='utf-8') as d:
            print(kurz(json.load(d)))
    else:
        ordner = sys.argv[1] if len(sys.argv) > 1 else 'ausgabe'
        lauf = quelle_aus(os.environ.get('ORTE_QUELLEN_DATEI'))
        daten = berechnen(ordner)
        print('stand=' + json.dumps(daten, ensure_ascii=False, separators=(',', ':')))
        print('rueckfall=' + rueckfall(daten, lauf))
        print('zu_alt=' + zu_alt(daten, lauf))


if __name__ == '__main__':
    main()

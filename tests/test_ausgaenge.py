"""Die vier Ausgänge: jede Erkennung einzeln. Stillstand, ausweglose Kreisfahrt und Abbruch an einer Grenze sind verschiedene Befunde."""

import pytest

import ring_kern as K
from conftest import FALSCHE_FOLGE, LANGE_SCHIFFSSEITE, LANGE_SCHIFFSSEITE_2, konfig_folge
from vkl_regeln import baue_regel


@pytest.mark.parametrize("erledigt,offen,zu,faehrt,grenze,soll", [
    (True, False, False, False, False, K.FERTIG),
    (True, True, True, True, True, K.FERTIG),
    (False, False, True, False, False, K.STILLSTAND),
    (False, False, False, False, False, K.STILLSTAND),      # Stillstand braucht keinen Brückennachweis (Ring voll)
    (False, True, True, True, False, K.KREISFAHRT),
    (False, True, False, True, False, K.ABBRUCH),           # kreist, aber ohne Nachweis: kein Befund
    (False, True, True, False, False, K.ABBRUCH),           # alle zu, aber nichts fährt: keine Kreisfahrt
    (False, True, True, True, True, K.ABBRUCH),             # Schrittgrenze: immer Abbruch
    (False, False, True, False, True, K.ABBRUCH),
])
def test_endzustand_von_hand(erledigt, offen, zu, faehrt, grenze, soll):
    assert K.endzustand(erledigt, offen, zu, faehrt, grenze) == soll


def test_vier_ausgaenge_sind_verschiedene_werte():
    assert len({K.FERTIG, K.STILLSTAND, K.KREISFAHRT, K.ABBRUCH}) == 4


def test_stillstand_die_ereignisliste_ist_leer():
    """Container 1 nimmt bei 20 000 den einzigen Platz; Container 0 kommt bei 121 000 und wartet auf der Spur. Danach geschieht nichts."""
    sim = K.Ring(konfig_folge(), FALSCHE_FOLGE, baue_regel("warten"))
    e = sim.laufe()
    assert (e.ausgang, e.grund, e.uebergaben) == (K.STILLSTAND, "leer", 0)
    assert e.ende_ticks == 121000 and e.zu_ticks == 20000
    assert sim.offene_ereignisse == 0 and [x[1] for x in sim.liste] == ["ueberwachung"]
    assert e.runden == 0


def test_kreisfahrt_mit_nachweis_und_bewegung():
    """Dieselbe Instanz mit Weiterfahren: Fahrzeug 0 kreist; das Beobachtungsfenster endet bei 1 080 000 Ticks."""
    sim = K.Ring(konfig_folge(), FALSCHE_FOLGE, baue_regel("weiter"), protokoll=True)
    e = sim.laufe()
    assert (e.ausgang, e.grund, e.uebergaben) == (K.KREISFAHRT, "zeitgrenze", 0)
    assert e.ende_ticks == K.UEBERWACHUNG_TICKS and e.geschlossen == (0,) and sim.offene_ereignisse > 0
    # Von 121 000 an eine Runde (20 Zellen zu 1 000 Ticks) je 20 000 Ticks: Entscheidungen bei 121 000, 141 000, ..., 1 061 000
    assert e.runden == len(range(121000, K.UEBERWACHUNG_TICKS, 20000))
    assert sum(1 for z in e.protokoll if z[1] == "fahrt" and z[0] > 200000) > 800


def test_mit_zwei_plaetzen_laeuft_dieselbe_instanz_durch():
    for voll in ("warten", "weiter"):
        assert K.simuliere(konfig_folge(s=2), FALSCHE_FOLGE, baue_regel(voll)).ausgang == K.FERTIG


def test_abbruch_zeitgrenze_ohne_bewegung():
    """Warten: Die Brücke ist 2 000 000 Ticks beschäftigt, alle warten. Die Grenze greift: kein Stillstand (die Brücke wird wieder bereit)."""
    k = K.Konfig(q=1, b=1, n=2, je_bruecke=2, s=1)
    e = K.simuliere(k, LANGE_SCHIFFSSEITE_2, baue_regel("warten"))
    assert (e.ausgang, e.grund, e.uebergaben) == (K.ABBRUCH, "zeitgrenze", 1)
    assert e.geschlossen == ()


def test_abbruch_obwohl_ein_fahrzeug_ohne_fortschritt_kreist():
    """Weiterfahren, 3 Fahrzeuge: Eines kreist 3 600 s lang um die Brücke, deren Platz der nächste Container hält. Das ist KEINE
    ausweglose Kreisfahrt: Die Brücke ist nicht zu. Mit größerem Fenster läuft dieselbe Instanz zu Ende."""
    k = K.Konfig(q=1, b=1, n=3, je_bruecke=3, s=1)
    sim = K.Ring(k, LANGE_SCHIFFSSEITE, baue_regel("weiter"))
    e = sim.laufe()
    assert (e.ausgang, e.grund) == (K.ABBRUCH, "zeitgrenze")
    assert e.runden > 10 and e.bewegungen_nach_letzter > 500 and sim.faehrt()
    assert e.geschlossen == () and e.zu_ticks is None
    weit = K.Konfig(q=1, b=1, n=3, je_bruecke=3, s=1, fenster_ticks=3_000_000)
    assert K.simuliere(weit, LANGE_SCHIFFSSEITE, baue_regel("weiter")).ausgang == K.FERTIG


def test_abbruch_schrittgrenze_auch_wenn_die_bruecke_schon_zu_ist():
    k = konfig_folge(max_ereignisse=200)
    e = K.simuliere(k, FALSCHE_FOLGE, baue_regel("weiter"))
    assert (e.ausgang, e.grund) == (K.ABBRUCH, "schrittgrenze")
    assert e.geschlossen == (0,)                      # der Nachweis liegt vor, der Ausgang bleibt trotzdem Abbruch
    assert e.ereignisse == 200


def test_abbruch_schrittgrenze_im_laufenden_betrieb():
    import vkl_evaluation as E
    s = E.Settings(n=6)
    from dataclasses import replace
    k = replace(E.konfig(s), max_ereignisse=500)
    e = K.simuliere(k, E.auftraege(s))
    assert (e.ausgang, e.grund) == (K.ABBRUCH, "schrittgrenze")
    assert K.simuliere(E.konfig(s), E.auftraege(s)).ausgang == K.FERTIG


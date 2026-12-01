"""Zweig-Tests: Jede Auswahl ändert auf mindestens einer Instanz das Ergebnis, und jeder Zweig läuft nachweislich (Zähler).
Eine Spalte aus lauter Nullen oder zwei identische Spalten heißen zuerst: toter Zweig."""

from dataclasses import replace

import pytest

import ring_kern as K
import vkl_blockierarten as B
import vkl_constants as C
import vkl_evaluation as E

BASIS = E.Settings(n=12, seed=35)


def ergebnis(s):
    e = E.rechne(s)[1]
    return (e.ausgang, e.uebergaben, e.ende_ticks, tuple(e.abschluesse), e.runden)


@pytest.mark.parametrize("feld,wert", [
    ("voll", "weiter"), ("grenze", 1), ("grenze", 2), ("grenze", 3), ("gruppe", 4), ("gruppe", 8), ("zelle", 10),
    ("zelle", 40), ("betrieb", "loeschen"), ("s", 1), ("s", 3), ("s", 4), ("n", 6), ("n", 24), ("seed", 36),
])
def test_jede_auswahl_aendert_das_ergebnis(feld, wert):
    assert ergebnis(replace(BASIS, **{feld: wert})) != ergebnis(BASIS)


def test_jede_zellenlaenge_liefert_etwas_anderes():
    assert len({ergebnis(replace(BASIS, zelle=z)) for z in C.ZELLENLAENGEN}) == 3


def test_spielraum_2_wirkt_genau_in_den_laeufen_mit_uebergabe_ausser_der_reihe():
    """Bei Zufalls-Seed 35 steht der Hof, bevor g = 2 etwas ändern kann: derselbe Lauf wie mit g = 1. Über 20 Seeds gilt genau: anderer
    Lauf, wenn eine Übergabe außer der Reihe vorkam, sonst derselbe; beides kommt vor."""
    mit_zweig = ohne_zweig = 0
    for seed in [35] + list(range(1000, 1020)):
        s = E.Settings(n=12, seed=seed)
        e2 = E.rechne(replace(s, gruppe=2))[1]
        verschieden = ergebnis(replace(s, gruppe=2)) != ergebnis(s)
        assert verschieden == (e2.zaehler["ausser_der_reihe"] > 0)
        mit_zweig += verschieden
        ohne_zweig += not verschieden
    assert mit_zweig > 0 and ohne_zweig > 0


def test_jedes_paar_von_gruppen_unterscheidet_sich_irgendwo():
    laeufe = {g: [ergebnis(E.Settings(n=12, seed=s, gruppe=g)) for s in range(1000, 1010)] for g in C.GRUPPEN}
    for i, a in enumerate(C.GRUPPEN):
        for b in C.GRUPPEN[i + 1:]:
            assert laeufe[a] != laeufe[b], (a, b)


def test_auftragsgrenze_ueber_der_flotte_ist_wirkungslos_bis_zur_schlussphase():
    """Mit N = 9 und L = 3 arbeiten höchstens 9 Fahrzeuge: Der Unterschied zu „ohne Grenze“ entsteht erst, wenn eine Brücke alles
    vergeben hat und die Vergabe sonst ein viertes Fahrzeug an eine Brücke gäbe. Von 100 Mess-Seeds betrifft das nur Läufe, die ohne
    Grenze zu Ende kommen; mindestens einer davon unterscheidet sich."""
    verschieden = 0
    for seed in C.MESS_SEEDS:
        s = E.Settings(n=9, seed=seed)
        ohne, mit = ergebnis(s), ergebnis(replace(s, grenze=3))
        if ohne[0] == K.FERTIG:
            verschieden += ohne != mit
        else:
            assert ohne == mit
    assert verschieden >= 1


def test_nur_laden_regler_wirken_beim_loeschen_nicht():
    s = E.Settings(n=12, betrieb="loeschen")
    assert E.wirksam(replace(s, grenze=3, gruppe=4)) == s


ZAEHLER_FAELLE = {
    "warten_auf_platz": dict(n=12),
    "weiterfahren": dict(n=12, voll="weiter"),
    "geparkt": dict(n=12, grenze=2),
    "geweckt": dict(n=12, grenze=2),
    "durchfahrt_wartet": dict(n=12),
    "ausfahrt_wartet": dict(n=12),
    "durchfahrt_vor_ausfahrt": dict(n=24, voll="weiter"),
    "nachruecken_auf_platz": dict(n=6),
    "ausser_der_reihe": dict(n=12, gruppe=4),
    "startankunft": dict(n=12),
    "ausgeschieden": dict(n=6),
}


@pytest.mark.parametrize("zaehler", list(ZAEHLER_FAELLE))
def test_jeder_zweig_laeuft(zaehler):
    summe = sum(E.rechne(E.Settings(seed=s, **ZAEHLER_FAELLE[zaehler]))[1].zaehler[zaehler] for s in range(35, 40))
    assert summe > 0, zaehler


def test_alle_zaehler_sind_abgedeckt():
    sim, e, _ = E.rechne(BASIS)
    assert set(e.zaehler) == set(ZAEHLER_FAELLE) | {"auf_flaeche"}        # auf_flaeche: nur mit Attrappen-Regel (test_kern_einheiten)
    assert e.zaehler["auf_flaeche"] == 0


def test_ausser_der_reihe_nur_mit_spielraum():
    for s in range(35, 45):
        assert E.rechne(E.Settings(n=12, seed=s))[1].zaehler["ausser_der_reihe"] == 0


def test_weiterfahren_und_warten_schliessen_sich_aus():
    e = E.rechne(replace(BASIS, voll="weiter"))[1]
    assert e.zaehler["warten_auf_platz"] == 0 and e.zaehler["nachruecken_auf_platz"] == 0 and e.runden == e.zaehler["weiterfahren"] > 0
    e = E.rechne(BASIS)[1]
    assert e.runden == 0 and e.zaehler["weiterfahren"] == 0


def test_stillstand_und_kreisfahrt_spalten_sind_nicht_beide_null():
    """Im Raster hat „auf der Spur warten“ nur Stillstände, „weiterfahren“ nur Kreisfahrten: Beide Spalten sind irgendwo ungleich 0."""
    warten = [E.rechne(E.Settings(n=12, seed=s))[1].ausgang for s in range(1000, 1005)]
    weiter = [E.rechne(E.Settings(n=12, seed=s, voll="weiter"))[1].ausgang for s in range(1000, 1005)]
    assert warten.count(K.STILLSTAND) > 0 and weiter.count(K.KREISFAHRT) > 0
    assert K.KREISFAHRT not in warten and K.STILLSTAND not in weiter


def test_beim_weiterfahren_mit_zu_kurzem_ring_gibt_es_auch_stillstand():
    """„Weiterfahren steht nie“ gilt nur mit weniger Fahrzeugen als Zellen: Ist die Spur voll, rückt niemand mehr."""
    ausgaenge = [E.rechne(E.Settings(n=24, zelle=40, voll="weiter", betrieb="loeschen", seed=s))[1].ausgang for s in range(2000, 2012)]
    assert K.STILLSTAND in ausgaenge
    assert E.rechne(E.Settings(n=24, s=1, zelle=40, voll="weiter", seed=35))[1].ausgang == K.STILLSTAND       # beim Laden


@pytest.mark.parametrize("paar", [("BAS", "BBS"), ("BAS", "RS")])
def test_blockierarten_unterscheiden_sich(paar):
    assert abs(B.durchsatz(paar[0], (2, 2, 2), (0, 0)) - B.durchsatz(paar[1], (2, 2, 2), (0, 0))) > 0.01


def test_rs_ist_keine_tote_variante():
    """RS und BBS liefern denselben Durchsatz; dass RS trotzdem ein eigener Zweig ist, zeigen die Wiederholungen."""
    assert B.durchsatz("RS", (2, 2, 2), (0, 0)) == pytest.approx(B.durchsatz("BBS", (2, 2, 2), (0, 0)), rel=1e-12)
    assert B.wiederholungen_je_auftrag((2, 2, 2), (0, 0)) > 0.5
    _, wdh_rs = B.abgangsrekursion("RS", (2, 2, 2), (0, 0), 3000, 1)
    _, wdh_bbs = B.abgangsrekursion("BBS", (2, 2, 2), (0, 0), 3000, 1)
    assert wdh_rs > 0.5 and wdh_bbs == 0

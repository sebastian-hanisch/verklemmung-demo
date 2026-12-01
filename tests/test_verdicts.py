"""Verdikte als reine Funktionen: Art, Schwellen und jede Zahl im Text, Grammatik bei 0, 1 und mehr."""

import re

import ring_kern as K
import vkl_evaluation as E


def ausgang(a, **kw):
    basis = dict(uebergaben=5, gesamt=300, kern_fahrzeuge=3, kern_brueckennummern=(1,), freie_zellen=20, zellen=34, dahinter=2,
                 geschlossen=(0, 1, 2), letzte_s=548.4, wechsel=6466, rate=None)
    basis.update(kw)
    return E.verdict_ausgang(a, **basis)


def test_laeuft_durch():
    art, text = ausgang(K.FERTIG, uebergaben=300, rate=73.33)
    assert art == "success" and "Alle 300 Container sind übergeben" in text and "73,3 Container je Stunde" in text


def test_stillstand_ueber_eine_und_mehrere_bruecken():
    art, text = ausgang(K.STILLSTAND)
    assert art == "error" and "Wartekreis über eine Brücke" in text and "(B2)" in text
    assert "3 Fahrzeuge und 1 Brücke;" in text and "2 weitere Fahrzeuge warten nur dahinter" in text and "5 von 300 Containern" in text
    _, text = ausgang(K.STILLSTAND, kern_brueckennummern=(0, 2), kern_fahrzeuge=6, dahinter=1)
    assert "ein Kern mit 2 Brücken" in text and "B1 und B3" in text and "1 weiteres Fahrzeug wartet nur dahinter" in text
    _, text = ausgang(K.STILLSTAND, kern_brueckennummern=(0, 1), kern_fahrzeuge=6, einzelkerne=[(3, (0,)), (3, (1,))])
    assert "2 getrennte Kerne" in text and "Kern 1: 3 Fahrzeuge und 1 Brücke (B1)" in text and "Kern 2: 3 Fahrzeuge und 1 Brücke (B2)" in text
    assert "Wartekreis über 2" not in text
    _, text = ausgang(K.STILLSTAND, dahinter=0)
    assert "kein weiteres Fahrzeug wartet nur dahinter" in text


def test_ring_voll():
    art, text = ausgang(K.STILLSTAND, kern_brueckennummern=(), kern_fahrzeuge=20, freie_zellen=0, zellen=18)
    assert art == "error" and "Ring voll" in text and "18 von 18 Spurzellen" in text and "20 Fahrzeuge" in text and "keine Brücke" in text


def test_kreisfahrt_und_abbruch_sind_eigene_befunde():
    art, text = ausgang(K.KREISFAHRT)
    assert art == "warning" and "Ausweglose Kreisfahrt" in text and "B1, B2 und B3" in text and "6 466 Zellenwechsel" in text
    assert "Stillstand" not in text and "0 Übergaben" in text
    art, text = ausgang(K.ABBRUCH)
    assert art == "info" and "Abbruch ohne Befund" in text and "weder ein Stillstand noch eine ausweglose Kreisfahrt" in text


def test_entschieden():
    art, text = E.verdict_entschieden(K.FERTIG, None, None, None, 300, None, 100.0)
    assert art == "success"
    art, text = E.verdict_entschieden(K.STILLSTAND, 290.2, 1, 3, 5, 397.0, 735.3)
    assert art == "warning" and "bei 290 s" in text and "B2" in text and "3 Übergaben; danach folgen noch 2" in text and "397 s" in text
    _, text = E.verdict_entschieden(K.STILLSTAND, 10, 0, 1, 2, None, 99)
    assert "1 Übergabe; danach folgt noch 1." in text
    _, text = E.verdict_entschieden(K.STILLSTAND, 14351, 2, 297, 297, 14374, 14374)
    assert "danach folgt keine mehr" in text
    art, text = E.verdict_entschieden(K.STILLSTAND, None, None, None, 74, 2732.8, 2851.7)
    assert art == "info" and "erste Kern entsteht bei 2 733 s" in text
    assert E.verdict_entschieden(K.ABBRUCH, None, None, None, 1, None, 9)[0] == "info"


def zelle(fertig=0, still=0, kreis=0, abbruch=0):
    return {K.FERTIG: fertig, K.STILLSTAND: still, K.KREISFAHRT: kreis, K.ABBRUCH: abbruch, "laeufe": fertig + still + kreis + abbruch}


def test_flotte_zaehlt_stillstand_und_kreisfahrt_nie_zusammen():
    warten = {(6, 1): zelle(still=100), (6, 2): zelle(95, 5)}
    weiter = {(6, 1): zelle(kreis=100), (6, 2): zelle(82, 0, 18)}
    art, text = E.verdict_flotte(warten, weiter)
    assert art == "info" and "105 Stillstände und 0 Kreisfahrten in 200" in text and "0 Stillstände und 118 Kreisfahrten" in text
    assert "in 0 von 2 Zellen weniger, in 1 gleich viele, in 1 mehr" in text and "Abbrüche ohne Befund: 0" in text


def test_ausnahmen_der_flotte():
    e1 = {"warten": {(9, 4): zelle(97, 3), (12, 4): zelle(100), (9, 1): zelle(0, 100), (12, 1): zelle(0, 100)}}
    assert E.ausnahmen_flotte(e1) == [("warten", 4, 9, 12, 3, 0)]
    text = E.text_ausnahmen_flotte(e1)
    assert "bei 4 Plätzen" in text and "von N = 9 zu N = 12 von 3 auf 0" in text
    assert "in keiner Nachbarzelle" in E.text_ausnahmen_flotte({"warten": {(9, 1): zelle(1, 99), (12, 1): zelle(0, 100)}})


def test_flotte_grammatik_bei_eins():
    _, text = E.verdict_flotte({(6, 2): zelle(99, 1)}, {(6, 2): zelle(99, 0, 1)})
    assert "1 Stillstand und 0 Kreisfahrten" in text and "0 Stillstände und 1 Kreisfahrt in" in text


def test_kern_verdikt():
    z = dict(zelle(2, 98), kern_paare=[[3, 1, 80], [6, 2, 18]], stillstand_ohne_kern=0, uebergaben=(8.0, 1, 158))
    art, text = E.verdict_kern(z, 2)
    assert "98 Stillstände unter 100" in text and "3 Fahrzeuge und 1 Brücke in Kernen (80-mal)" in text and "im Median 8" in text
    assert "2 Plätzen" in text and "0 davon ohne Kern" in text
    assert "keinen Stillstand" in E.verdict_kern(dict(zelle(100), kern_paare=[]), 2)[1]


def test_grenze_verdikt():
    ls = {6: zelle(100), 9: zelle(100)}
    ls1 = {6: zelle(97, 3), 9: zelle(2, 98)}
    art, text = E.verdict_grenze(ls, ls1, 2)
    assert art == "success" and "0 von 200" in text and "N = 6: 3 von 100" in text and "N = 9: 98 von 100" in text
    assert E.verdict_grenze({6: zelle(99, 1)}, ls1, 2)[0] == "warning"


def test_spielraum_verdikt():
    art, text = E.verdict_spielraum({1: zelle(0, 100), 8: zelle(35, 65), 2: zelle(1, 99)})
    assert "g = 1: 100 von 100, g = 2: 99 von 100, g = 8: 65 von 100" in text and "Auch bei g = 8 bleiben" in text
    assert "nicht mit jeder Stufe" not in text
    assert "endete jeder Lauf" in E.verdict_spielraum({1: zelle(0, 100), 8: zelle(100)})[1]
    assert "nicht mit jeder Stufe" in E.verdict_spielraum({1: zelle(5, 95), 2: zelle(0, 100)})[1]


def test_rueckstau_verdikt():
    _, text = E.verdict_rueckstau({"1 Platz": {6: 5.35, 9: 11.4}, "2 Plätze": {6: None, 9: None}}, {"1 Platz": 0, "2 Plätze": 0})
    assert "1 Platz: 5,3 bis 11,4 %" in text or "1 Platz: 5,4 bis 11,4 %" in text
    assert "kein Lauf zu Ende" in text and "blieb kein Lauf stehen" in text
    assert "1 Lauf blieb stehen" in E.verdict_rueckstau({}, {"a": 1})[1]
    assert "3 Läufe blieben stehen" in E.verdict_rueckstau({}, {"a": 3})[1]


def test_ring_kurz_verdikt():
    def z(still, voll, bruecken):
        return {K.STILLSTAND: still, "spur_voll": voll, "kern_bruecken": bruecken, "laeufe": 100}

    _, text = E.verdict_ring_kurz([(40, 17, 18, z(0, 0, [])), (40, 18, 18, z(0, 0, [])), (40, 24, 18, z(92, 92, [(0, 92)]))])
    assert "weniger Fahrzeugen als Zellen: 0 Stillstände" in text and "Ab N = Z: 92 Stillstände, davon 92" in text
    assert "92 ohne Brücke" in text and "genügen allein nicht" in text
    _, text = E.verdict_ring_kurz([(40, 18, 18, z(1, 1, [(0, 1)]))])
    assert "1 Stillstand," in text and "blieb 1 von 100" in text


def test_mini_verdikt():
    basis = dict(regel="warten", grenze=0, zustaende=153, ohne_schritt=2, kaefig=40, erster_kaefig_schritt=2, weg_ohne_schritt=9)
    art, text = E.verdict_mini(**basis)
    assert art == "error" and "153 Zustände" in text and "40 Zuständen" in text and "2 Schritten" in text and "9 Schritte" in text
    art, text = E.verdict_mini(**dict(basis, regel="weiter", ohne_schritt=0))
    assert art == "warning" and "ausweglose Kreisfahrt" in text and "Keiner" in re.sub(r"\*", "", text)
    art, text = E.verdict_mini(**dict(basis, kaefig=0, ohne_schritt=0, erster_kaefig_schritt=None, weg_ohne_schritt=None))
    assert art == "success" and "jedem" in text
    _, text = E.verdict_mini(**dict(basis, ohne_schritt=1, kaefig=1, erster_kaefig_schritt=1, weg_ohne_schritt=1))
    assert "1 Zustand aus" in text and "1 Zustand hat" in text and "1 Schritt erreicht" in text and "1 Schritt." in text


def test_blockierarten_verdikte():
    art, text = E.verdict_blockierarten_a([{"BAS": 16.92, "BBS": 12.0, "RS": 12.0}, {"BAS": 20.11, "BBS": 17.33, "RS": 17.33}])
    assert "13,8 bis 29,1 %" in text and "RS und BBS sind hier gleich" in text
    assert "RS und BBS sind hier gleich" not in E.verdict_blockierarten_a([{"BAS": 2.0, "BBS": 1.0, "RS": 1.5}])[1]
    _, text = E.verdict_blockierarten_b(2, 40, 1.532, 0, 0.337)
    assert "an 2 von 40" in text and "1,53 %" in text and "0 von 40 Punkten, höchstens 0,34 %" in text
    assert E.verdict_ketten_probe(1.12, 9)[0] == "success" and E.verdict_ketten_probe(3.4, 9)[0] == "warning"

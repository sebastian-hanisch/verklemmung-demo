"""Auswertung: Durchsatz, Quantile, Zusammenfassung und Hilfen der Texte an Handfällen."""

import pytest

import ring_kern as K
import vkl_evaluation as E


def test_durchsatz_von_hand():
    """20 Fertigzeiten im Abstand von 10 s: zwischen Rang 2 und Rang 18 liegen 16 Container in 160 s, also 360 je Stunde."""
    c = [3000 * i for i in range(20)]
    assert E.durchsatz_je_stunde(c) == pytest.approx(360.0)
    assert E.durchsatz_je_stunde(c[::-1]) == pytest.approx(360.0)
    assert E.durchsatz_je_stunde([5]) == 0.0 and E.durchsatz_je_stunde([5, 5, 5]) == 0.0


def test_median_quantil_spanne():
    assert E.median([3, 1, 2]) == 2 and E.median([4, 1, 3, 2]) == 2.5
    assert E.quantil(list(range(1, 11)), 0.1) == 2 and E.quantil(list(range(1, 11)), 0.9) == 10
    assert E.spanne([None, None]) is None and E.spanne([5, None, 1]) == (3.0, 1, 5)


def zeile(ausgang, ueb=0, zu=None, kern=(0, 0), **kw):
    basis = dict(ausgang=ausgang, uebergaben=ueb, rate=100.0 if ausgang == K.FERTIG else None, zu_uebergaben=zu,
                 zu_s=None if zu is None else 10.0, letzte_s=15.0, ende_s=40.0, kern_s=25.0 if kern[0] else None, kern_fz=kern[0],
                 kern_bruecken=kern[1], wartende=3, geparkt=0, n=3, s=2, auf_spur=1, zellen=34, max_unterwegs=3,
                 ueber_s_nach_vergabeende=False)
    basis.update(kw)
    return basis


def test_zusammenfassung_zaehlt_stillstand_und_kreisfahrt_getrennt():
    z = E.fasse_zusammen([zeile(K.FERTIG, 300), zeile(K.STILLSTAND, 4, zu=1, kern=(3, 1)), zeile(K.STILLSTAND, 6, zu=2, kern=(4, 2)),
                          zeile(K.KREISFAHRT, 9, zu=7, letzte_s=5.0), zeile(K.ABBRUCH, 2)])
    assert (z[K.FERTIG], z[K.STILLSTAND], z[K.KREISFAHRT], z[K.ABBRUCH], z["laeufe"]) == (1, 2, 1, 1, 5)
    assert E.nicht_fertig(z) == 4 and z["rate"] == 100.0
    assert z["uebergaben"][0] == 5.0 and z["zu_uebergaben"][0] == 2 and z["nach_zu"][0] == 3 and z["ohne_zu"] == 1
    assert z["zeit_nach_zu_s"][0] == 5.0                    # zwei Läufe mit 5 s, einer mit letzter Übergabe vor dem Zufallen: 0
    assert z["kern_paare"] == [[3, 1, 1], [4, 2, 1]] and z["stillstand_ohne_kern"] == 0 and z["alle_warten"] == 2
    assert z["kern_vor_ende_s"] == (15.0, 15.0, 15.0)


def test_zahlen_und_mehrzahl():
    assert E.zahl(1234.56) == "1 234,6" and E.zahl(-0.04) == "0,0" and E.zahl(-0.04, 2) == "-0,04" and E.zahl(2.0, 1, True) == "+2,0"
    assert [E.anzahl(n, "Brücke", "Brücken") for n in (0, 1, 2)] == ["0 Brücken", "1 Brücke", "2 Brücken"]
    assert E.bruecken_liste([0]) == "B1" and E.bruecken_liste([0, 2]) == "B1 und B3" and E.bruecken_liste([0, 1, 2]) == "B1, B2 und B3"
    assert E.verlust_prozent(75.0, 100.0) == 25.0 and E.verlust_prozent(None, 100.0) is None


def test_wirksam_und_vergleichsring():
    s = E.Settings(betrieb="loeschen", grenze=3, gruppe=4)
    assert (E.wirksam(s).grenze, E.wirksam(s).gruppe) == (0, 1)
    f = E.ohne_kapazitaet(E.Settings(n=7))
    assert (f.s, f.spur_begrenzt, f.n) == (K.UNBEGRENZT, False, 7)

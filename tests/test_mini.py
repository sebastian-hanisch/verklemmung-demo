"""Zeitloses Modell (`ring_zustand`) und Mini-Ring: Handschritte, vollständige Suche und die Zahlen der App."""

from collections import deque

import pytest

import ring_zustand as RZ
from vkl_mini import mini_befund, mini_fall, schrittfolge


def test_startzustand_im_mini_ring():
    """2 Fahrzeuge am einzigen Block: Beide sind dort sofort angekommen und warten ohne Platz auf den Blockkran."""
    start = RZ.startzustaende(mini_fall())
    assert len(start) == 1
    fz, uebergeben, vergeben, bereit = start[0]
    assert fz == ((RZ.HOF, 1, 1, 0, 0, 0, RZ.BEDIENUNG), (RZ.HOF, 1, 1, 0, 1, 0, RZ.BEDIENUNG))
    assert (uebergeben, vergeben, bereit) == ((0,), (2,), (False,))


def test_schritte_des_startzustands():
    namen = sorted(n for n, *_ in RZ.nachfolger(mini_fall(), RZ.startzustaende(mini_fall())[0]))
    assert namen == ["bereit", "kran", "kran"]          # zeitlos: der Blockkran darf jedes wartende Fahrzeug zuerst bedienen


def test_ausfahrt_nur_in_freie_zelle_und_ankunft_am_ziel():
    fall = mini_fall()
    z = ((RZ.fahrzeug(RZ.HOF, 1, 0, 0, 0, 0, RZ.AUSFAHRT), RZ.fahrzeug(RZ.SPUR, 3, 0, 0, 1, 0)), (0,), (2,), (False,))
    namen = [(n, alt[4]) for n, alt, *_ in RZ.nachfolger(fall, z) if n != "bereit"]
    assert namen == [("fahrt", 1)]                       # Zelle 3 ist belegt: keine Ausfahrt aus dem Block (Zelle 2)
    am_ziel = ((RZ.fahrzeug(RZ.SPUR, 0, 0, 0, 1, 0), RZ.fahrzeug(RZ.PLATZ, 0, 0, 0, 0, 0, RZ.BEDIENUNG)), (0,), (2,), (False,))
    (schritt,) = [s for s in RZ.nachfolger(fall, am_ziel) if s[0] == "ankunft"]
    assert schritt[2][6] == RZ.WILL
    weiter = mini_fall("weiter")
    (schritt,) = [s for s in RZ.nachfolger(weiter, am_ziel) if s[0] == "ankunft"]
    assert schritt[2][6] == RZ.VORBEI


def test_uebergabe_nur_wenn_bereit_und_aus_der_laufenden_gruppe():
    fall = mini_fall()
    auf_platz = RZ.fahrzeug(RZ.PLATZ, 0, 0, 0, 1, 0, RZ.BEDIENUNG)
    zustand = ((auf_platz,), (0,), (3,), (True,))
    assert [n for n, *_ in RZ.nachfolger(fall, zustand)] == []          # Container 2 ist nicht an der Reihe
    from dataclasses import replace
    assert "uebergabe" in [n for n, *_ in RZ.nachfolger(replace(fall, gruppe=2), zustand)]
    assert [n for n, *_ in RZ.nachfolger(fall, ((auf_platz,), (1,), (3,), (False,)))] == ["bereit"]


def _suche_ohne_graph(fall):
    """Zweiter Weg zur Käfigzählung: für jeden Zustand einzeln vorwärts suchen, ob das Ende erreichbar ist."""
    g = RZ.erkunde(fall)
    ende = {g.zustaende[i] for i in g.ende}
    schlecht = 0
    for start in g.zustaende:
        gesehen, offen, gefunden = {start}, deque([start]), False
        while offen and not gefunden:
            z = offen.popleft()
            if z in ende:
                gefunden = True
                break
            for *_, z2 in RZ.nachfolger(fall, z):
                if z2 not in gesehen:
                    gesehen.add(z2)
                    offen.append(z2)
        schlecht += not gefunden
    return g, schlecht


@pytest.mark.parametrize("regel,grenze", [("warten", 0), ("weiter", 0), ("warten", 1), ("warten", 2), ("weiter", 2)])
def test_kaefig_gegen_vorwaertssuche_je_zustand(regel, grenze):
    g, schlecht = _suche_ohne_graph(mini_fall(regel, grenze))
    assert schlecht == len(g.kaefig)


@pytest.mark.parametrize("regel,grenze,zustaende,tot,kaefig,erster", [
    ("warten", 0, 153, 2, 40, 2), ("warten", 1, 60, 0, 0, None), ("warten", 2, 153, 2, 40, 2), ("weiter", 0, 197, 0, 58, 2),
    ("weiter", 1, 60, 0, 0, None), ("weiter", 2, 197, 0, 58, 2),
])
def test_mini_ring_zahlen(regel, grenze, zustaende, tot, kaefig, erster):
    """L = s = 1: leerer Käfig. L = s + 1 = 2 (wie ohne Grenze: höchstens 2 Fahrzeuge): Käfig nicht leer."""
    b = mini_befund(regel, grenze)
    z = b.zahlen
    assert (z["zustaende"], z["ohne_schritt"], z["kaefig"], z["erster_kaefig_schritt"]) == (zustaende, tot, kaefig, erster)


def test_kuerzester_weg_zum_zustand_ohne_schritt_hat_9_schritte_und_ist_frueh_entschieden():
    b = mini_befund("warten", 0)
    assert b.zahlen["weg_ohne_schritt"] == 9 and len(b.weg) == 10
    marken = [z["Ende noch möglich"] for z in schrittfolge(b)]
    assert marken == ["ja"] * marken.index("nein") + ["nein"] * (len(marken) - marken.index("nein"))      # einmal nein, immer nein
    assert 2 <= marken.index("nein") < 9
    assert not b.graph.nachfolger[b.weg[-1]]
    assert all(b.weg[i + 1] in b.graph.nachfolger[b.weg[i]] for i in range(len(b.weg) - 1))
    # das erste „nein“: Container 2 fährt vor Container 1 in die Spur
    assert "Container 2" in b.texte[marken.index("nein") - 1]


def test_kreisfahrt_im_mini_ring_wiederholt_einen_zustand():
    b = mini_befund("weiter", 0)
    assert b.wiederholt_ab is not None
    letzter, zurueck = b.weg[-1], b.weg[b.wiederholt_ab]
    assert zurueck in b.graph.nachfolger[letzter]
    assert not b.graph.ende_erreichbar[letzter] and not b.graph.ende_erreichbar[zurueck]
    schleife = [b.graph.zustaende[j][0] for j in b.weg[b.wiederholt_ab:]]
    assert len(set(schleife)) > 1                       # im Kreis bewegt sich etwas
    assert b.graph.ohne_schritt == []


def test_mit_l_gleich_s_fuehrt_der_weg_zum_ende():
    b = mini_befund("warten", 1)
    assert b.weg[-1] in b.graph.ende and all(z["Ende noch möglich"] == "ja" for z in schrittfolge(b))


def test_suche_bricht_an_der_grenze_ab():
    assert RZ.erkunde(mini_fall(), grenze=50) is None

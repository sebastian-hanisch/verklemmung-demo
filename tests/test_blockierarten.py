"""Blockierarten: Handformeln, Umkehrbarkeit und die Rekursion der Abgangszeiten als zweiter Weg ohne Zustandsraum."""

import itertools
import random

import numpy as np
import pytest

import vkl_blockierarten as B


@pytest.mark.parametrize("mu1,mu2", [(1.0, 1.0), (0.5, 0.5), (2.0, 0.5), (0.3, 1.7), (1.0, 3.0)])
def test_zwei_stationen_bas_ohne_puffer_von_hand(mu1, mu2):
    """Takt = 1/mu1 + 1/mu2 - 1/(mu1 + mu2)."""
    takt = 1 / mu1 + 1 / mu2 - 1 / (mu1 + mu2)
    assert B.durchsatz("BAS", (1 / mu1, 1 / mu2), (0,)) == pytest.approx(1 / takt, rel=1e-12)


def test_drei_gleiche_stationen_bbs_ohne_puffer_von_hand():
    """Vier erreichbare Zustände, Durchsatz 0,4 mu."""
    for mu in (1.0, 0.5, 3.0):
        assert B.durchsatz("BBS", (1 / mu,) * 3, (0, 0)) == pytest.approx(0.4 * mu, rel=1e-12)
    assert len(B.kette_aufbauen("BBS", (1.0, 1.0, 1.0), (0, 0)).zustaende) == 4


def test_zustandszahl_und_stationaere_gleichung():
    for art in B.ARTEN:
        kette = B.kette_aufbauen(art, (0.5,) * 4, (2, 2, 2))
        pi = B.stationaer(kette)
        assert pi.min() > -1e-12 and pi.sum() == pytest.approx(1)
        fluss = np.zeros(len(pi))
        for von, nach, rate, *_ in kette.kanten:
            if von != nach:
                fluss[von] -= pi[von] * rate
                fluss[nach] += pi[von] * rate
        assert np.abs(fluss).max() < 1e-12


def test_zwei_stationen_bas_mit_b_ist_bbs_mit_b_plus_1():
    zufall = random.Random(1)
    for _ in range(40):
        mittel = (zufall.uniform(0.5, 4), zufall.uniform(0.5, 4))
        b = zufall.randint(0, 4)
        assert B.durchsatz("BAS", mittel, (b,)) == pytest.approx(B.durchsatz("BBS", mittel, (b + 1,)), rel=1e-12)


@pytest.mark.parametrize("art", ["BAS", "BBS"])
def test_umkehrbarkeit(art):
    zufall = random.Random(2)
    for _ in range(40):
        m = zufall.randint(2, 4)
        mittel = tuple(zufall.uniform(0.5, 4) for _ in range(m))
        puffer = tuple(zufall.randint(0, 2) for _ in range(m - 1))
        assert B.durchsatz(art, mittel, puffer) == pytest.approx(B.durchsatz(art, mittel[::-1], puffer[::-1]), rel=1e-10)


def test_rs_gleich_bbs_in_der_reihe_mit_exponentiellen_dauern():
    zufall = random.Random(3)
    for _ in range(60):
        m = zufall.randint(2, 4)
        mittel = tuple(zufall.uniform(0.5, 4) for _ in range(m))
        puffer = tuple(zufall.randint(0, 2) for _ in range(m - 1))
        assert B.durchsatz("RS", mittel, puffer) == pytest.approx(B.durchsatz("BBS", mittel, puffer), rel=1e-10)


def test_rekursion_gegen_kette():
    """Zweiter Weg ohne Zustandsraum: 10 Läufe zu 20 000 Aufträgen, innerhalb von 4 Standardfehlern."""
    zeilen = B.simulationsprobe([((2.0, 2.0, 2.0), (0, 0)), ((2.0, 2.5, 2.0), (1, 0))], laeufe=10, auftraege=20_000)
    assert len(zeilen) == 6
    assert max(z["z"] for z in zeilen) < 4
    assert all(z["wiederholungen"] > 0.3 for z in zeilen if z["art"] == "RS")
    assert all(z["wiederholungen"] == 0 for z in zeilen if z["art"] != "RS")


def test_rekursion_trennt_die_arten():
    """Gegenkontrolle: BAS-Rekursion passt nicht zur BBS-Kette (die Probe ist scharf genug)."""
    werte = [B.abgangsrekursion("BAS", (2.0,) * 3, (0, 0), 20_000, s)[0] for s in range(500, 510)]
    x = np.array(werte)
    se = x.std(ddof=1) / np.sqrt(len(x))
    assert abs(x.mean() - B.durchsatz("BBS", (2.0,) * 3, (0, 0))) > 30 * se


def test_unbekannte_art_und_falsche_laenge():
    with pytest.raises(ValueError):
        B.kette_aufbauen("XYZ", (1, 1), (0,))
    with pytest.raises(ValueError):
        B.kette_aufbauen("BAS", (1, 1, 1), (0,))
    with pytest.raises(ValueError):
        B.abgangsrekursion("XYZ", (1, 1), (0,), 10, 1)


def test_verteilungen_und_gitter():
    assert sorted(B.verteilungen(2, 3)) == sorted(c for c in itertools.product(range(3), repeat=3) if sum(c) == 2)
    punkte = list(B.gitter_b())
    assert len(punkte) == 40 and len({(m, g, n) for m, g, n, _ in punkte}) == 40


def test_beste_verteilung_und_planungsverlust_von_hand():
    tab = {"BAS": {(1, 0): 10.0, (0, 1): 10.0}, "BBS": {(1, 0): 7.0, (0, 1): 8.0}}
    assert sorted(B.beste_verteilungen(tab["BAS"])) == [(0, 1), (1, 0)]
    assert B.planungsverlust(tab, "BAS", "BBS") == (0.0, (0, 1))               # die günstigste der besten
    assert B.planungsverlust(tab, "BBS", "BAS")[0] == 0.0
    tab["BAS"] = {(1, 0): 10.0, (0, 1): 9.0}
    assert B.planungsverlust(tab, "BAS", "BBS") == (12.5, (1, 0))


def test_tabelle_a():
    zeilen = B.tabelle_a()
    assert [z["B"] for z in zeilen] == list(B.VERTEILUNGEN_A)
    assert all(z["BAS"] > z["BBS"] for z in zeilen)
    assert zeilen[1]["BAS"] == pytest.approx(zeilen[2]["BAS"], rel=1e-12)       # Spiegelbilder (Umkehrbarkeit)

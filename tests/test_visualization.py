"""Abbildungen: Anordnung des Wartegraphen, Zustand aus dem Protokoll und Ringbild."""

import math

import pytest

import ring_kern as K
import vkl_evaluation as E
import vkl_visualization as V
import vkl_wartegraph as W
from conftest import MINI_LADEN, konfig_mini


@pytest.mark.parametrize("n", [1, 5, 27, 28, 40])
def test_anordnung_endet_und_trennt_alle_knoten(n):
    """Alle Wartenden zeigen auf denselben Knoten: Früher suchte die Anordnung dafür endlos nach einem freien Winkel."""
    kanten = {W.fahrzeugknoten(i): [W.fahrzeugknoten(1000)] for i in range(n)}
    kern = {W.fahrzeugknoten(1000), W.brueckenknoten(0)}
    kanten[W.fahrzeugknoten(1000)] = [W.brueckenknoten(0)]
    kanten[W.brueckenknoten(0)] = [W.fahrzeugknoten(1000)]
    lage = V.anordnung(kanten, kern, [W.brueckenknoten(0), W.fahrzeugknoten(1000)])
    aussen = [lage[W.fahrzeugknoten(i)] for i in range(n)]
    assert len(lage) == n + 2 and len({(round(x, 6), round(y, 6)) for x, y in aussen}) == n
    assert all(math.hypot(x, y) == pytest.approx(1.9) for x, y in aussen)
    kleinster = min((math.dist(a, b) for i, a in enumerate(aussen) for b in aussen[i + 1:]), default=1.0)
    assert kleinster > min(0.4, 1.9 * 2 * math.pi / n * 0.9)


def test_zustand_aus_dem_protokoll_von_hand():
    """Mini Laden: bei 23 000 Ticks steht das Fahrzeug auf dem Platz der Brücke, bei 20 000 fährt es in Zelle 13."""
    sim = K.Ring(konfig_mini(), MINI_LADEN, protokoll=True)
    e = sim.laufe()
    fz, ueb, zu = V.zustand_bei(e.protokoll, 20000, 1, 1, 1)
    assert fz[0]["ort"] == ("zelle", 14) and fz[0]["auftrag"] == (0, 0) and ueb == [0] and not zu
    fz, ueb, _ = V.zustand_bei(e.protokoll, 23000, 1, 1, 1)
    assert fz[0]["ort"] == ("platz", 0) and fz[0]["status"] == "Übergabe an der Brücke läuft"
    fz, ueb, _ = V.zustand_bei(e.protokoll, e.ende_ticks, 1, 1, 1)
    assert fz[0]["ort"] == ("weg", None) and ueb == [3]


@pytest.mark.parametrize("kw", [dict(n=12, seed=35), dict(n=12, seed=35, grenze=2), dict(n=24, seed=35, betrieb="loeschen", zelle=40),
                                dict(n=24, s=4, voll="weiter", zelle=40)])
def test_zustand_am_ende_stimmt_mit_dem_simulator_ueberein(kw):
    s = E.wirksam(E.Settings(**kw))
    sim, e, _ = E.rechne(s, protokoll=True)
    fz, ueb, zu = V.zustand_bei(e.protokoll, e.ende_ticks, s.n, 3, 4)
    assert ueb == [b.uebergeben for b in sim.bruecken]
    for v, bild in zip(sim.fahrzeuge, fz):
        if v.zustand == "weg":
            assert bild["ort"] == ("weg", None)
        elif v.zustand == "parkt":
            assert bild["ort"][0] == "parkt"
        elif v.zelle is not None:
            assert bild["ort"] == ("zelle", v.zelle)
        elif v.platz is not None:
            assert bild["ort"] == ("platz", v.platz)
        else:
            assert bild["ort"][0] == "daneben"
    if e.zu_ticks is not None:
        assert e.zu_bruecke in zu


def test_pdf_bericht_mit_umlauten_und_sonderzeichen():
    from vkl_pdf_export import bericht, pdf_text

    assert pdf_text("„Brücke“ – **zu** ✕ ≥ 2") == '"Brücke" - zu x >= 2'
    roh = bericht("Verklemmung I – Lauf", [("Warteplätze", 2)], [("Ausgang", "Stillstand")], ["erste Brücke für immer zu bei 290 s"])
    assert roh[:5] == b"%PDF-" and len(roh) > 800


def test_ring_zeichnet_jedes_fahrzeug_einmal():
    a = E.analyse(E.Settings(n=24, s=4, grenze=2))
    k = a.sim.k
    fz, ueb, zu = V.zustand_bei(a.ergebnis.protokoll, 0, 24, k.q, k.b)
    fig = V.build_ring(a.sim.geo, k.q, k.b, k.s, fz, ueb, zu)
    nummern = [t for spur in fig.data if spur.mode == "markers+text" for t in spur.text]
    assert sorted(int(x) for x in nummern) == list(range(1, 25))
    assert fig.layout.legend.yref == "container" and fig.layout.xaxis.fixedrange and fig.layout.yaxis.fixedrange
    assert fig.layout.yaxis.scaleanchor == "x" and fig.layout.xaxis.range is None

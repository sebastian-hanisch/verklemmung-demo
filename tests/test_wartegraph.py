"""Wartegraph und Kern: Handfall, Gegenprobe mit networkx und die Eigenschaften an ganzen Läufen."""

import random

import networkx as nx
import pytest

import ring_kern as K
import vkl_evaluation as E
import vkl_wartegraph as W
from conftest import auftraege
from vkl_regeln import baue_regel

F, B = W.fahrzeugknoten, W.brueckenknoten


def test_zwei_getrennte_kerne_werden_einzeln_gezaehlt():
    # Zwei Kreise ohne Pfeil dazwischen sind zwei Kerne, nicht einer; wer nur dahinter wartet, gehört zu keinem.
    kanten = {F(1): [F(2)], F(2): [F(1)], F(3): [F(4)], F(4): [F(3)], F(5): [F(1)]}
    assert W.kerne(kanten) == [frozenset({F(1), F(2)}), frozenset({F(3), F(4)})]
    assert W.kern(kanten) == {F(1), F(2), F(3), F(4)}
    assert W.kerne({F(1): [F(2)]}) == []


def stau_von_hand():
    """s = 2, nichts übergeben: Die Fahrzeuge mit Container 1 und 2 stehen auf den Plätzen, das mit Container 0 steht in der Zelle der
    Brücke und will einen Platz, ein viertes steht in der Zelle davor. Brücke 0 ist bereit."""
    sim = K.Ring(K.Konfig(q=1, b=1, n=4, je_bruecke=9, s=2), auftraege([[1] * 9], [[1] * 9], [[0] * 9]))
    sim.bruecken[0].bereit = True
    a, b, c, d = sim.fahrzeuge
    for v, k in ((a, 1), (b, 2), (c, 0), (d, 3)):
        v.bruecke, v.container, v.ziel, v.frisch = 0, k, 0, False
    for v in (a, b):
        sim.betrete_zelle(v, 0)
        sim.zellenzeit_endet(v)
    sim.betrete_zelle(c, 0)
    sim.zellenzeit_endet(c)
    sim.betrete_zelle(d, sim.geo.zellen - 1)
    sim.zellenzeit_endet(d)
    return sim, a, b, c, d


def test_wartekanten_von_hand():
    sim, a, b, c, d = stau_von_hand()
    kanten = W.wartekanten(sim)
    assert kanten[B(0)] == [F(c.nr)]                       # die Brücke wartet auf Container 0
    assert sorted(kanten[F(c.nr)]) == [F(a.nr), F(b.nr)]   # auf den Platz: ODER über alle Halter
    assert kanten[F(a.nr)] == kanten[F(b.nr)] == [B(0)]    # auf die Übergabe
    assert kanten[F(d.nr)] == [F(c.nr)]                    # auf die Zelle


def test_kern_drei_fahrzeuge_und_eine_bruecke_der_vierte_nur_dahinter():
    sim, a, b, c, d = stau_von_hand()
    bef = W.befund(sim)
    assert bef.kern == {B(0), F(a.nr), F(b.nr), F(c.nr)}
    assert (bef.kern_fahrzeuge, bef.kern_bruecken, bef.wartende, bef.dahinter) == (3, 1, 4, 1)
    assert sim.bruecke_zu(0)
    assert W.wartet_fest_ab(sim, F(c.nr)) and W.wartet_fest_ab(sim, F(d.nr))
    assert len(W.kurzester_wartekreis(W.wartekanten(sim), bef.kern)) == 3        # B -> F(c) -> F(a) -> B


def test_arbeitende_bruecke_loest_den_kern_auf():
    sim, a, b, c, d = stau_von_hand()
    sim.bruecken[0].bereit = False
    assert W.befund(sim).kern == set() and not W.wartet_fest_ab(sim, F(c.nr))


def test_ein_wartekreis_allein_reicht_bei_zwei_plaetzen_nicht():
    """Kreis 1 -> 2 -> 1, aber 2 wartet auch auf 3 (ODER), und 3 wartet auf niemanden: kein Kern."""
    kanten = {F(1): [F(2)], F(2): [F(1), F(3)]}
    assert W.ein_wartekreis(kanten, {F(1), F(2)}) != []
    assert W.kern(kanten) == set()
    kanten[F(3)] = [F(2)]
    assert W.kern(kanten) == {F(1), F(2), F(3)}


def _kern_mit_networkx(kanten):
    g = nx.DiGraph([(a, b) for a, ziele in kanten.items() for b in ziele])
    dichte = nx.condensation(g)
    aus = set()
    for knoten in dichte.nodes:
        teil = dichte.nodes[knoten]["members"]
        if dichte.out_degree(knoten) == 0 and (len(teil) > 1 or any(g.has_edge(x, x) for x in teil)):
            aus |= teil
    return aus


def test_kern_gegen_die_verdichtung_in_networkx():
    """Der Kern sind die starken Komponenten ohne Ausgang (mit mindestens einer Kante)."""
    zufall = random.Random(5)
    mit_kern = 0
    for _ in range(600):
        n = zufall.randint(2, 9)
        kanten = {}
        for i in range(n):
            ziele = [j for j in range(n) if j != i and zufall.random() < zufall.choice((0.1, 0.25, 0.4))]
            if ziele and zufall.random() < 0.85:
                kanten[F(i)] = [F(j) for j in ziele]
        soll = _kern_mit_networkx(kanten)
        assert W.kern(kanten) == soll
        mit_kern += bool(soll)
        kreis = W.kurzester_wartekreis(kanten, soll)
        for i, k in enumerate(kreis):
            assert kreis[(i + 1) % len(kreis)] in kanten[k]
        assert bool(kreis) == bool(soll)
    assert 50 < mit_kern < 550                      # beide Fälle kommen oft vor


class VollerKern:
    """Prüft nach jedem Ereignis den vollen Kern und die Dauerhaftigkeit beider Nachweise."""

    def __init__(self):
        self.schnell = W.ErsterKern()
        self.erster = None
        self.vorher = set()
        self.zu = {}
        self.ereignisse = 0

    def nach_ereignis(self, sim):
        self.schnell.nach_ereignis(sim)
        k = W.kern(W.wartekanten(sim))
        self.ereignisse += 1
        if k and self.erster is None:
            self.erster = sim.t
        assert self.vorher <= k, "ein Kern ist wieder verschwunden"
        self.vorher = k
        for q in range(sim.k.q):
            if q in self.zu:
                assert sim.bruecke_zu(q) and sim.bruecken[q].uebergeben == self.zu[q], "eine zugefallene Brücke hat sich geöffnet"
            elif sim.bruecke_zu(q):
                self.zu[q] = sim.bruecken[q].uebergeben


@pytest.mark.parametrize("kw", [
    dict(n=6, seed=1000), dict(n=12, seed=35), dict(n=12, seed=35, grenze=3), dict(n=12, seed=35, gruppe=4), dict(n=9, seed=1001, s=1),
    dict(n=12, seed=35, voll="weiter"), dict(n=12, seed=35, grenze=2), dict(n=24, seed=35, betrieb="loeschen", zelle=40),
    dict(n=12, seed=1002, betrieb="loeschen"), dict(n=6, seed=9),
])
def test_voller_kern_nach_jedem_ereignis(kw):
    """Endende Läufe haben nie einen Kern, jeder Stillstand hat einen, und die schnelle Erkennung findet denselben ersten Zeitpunkt."""
    s = E.wirksam(E.Settings(**kw))
    beob = VollerKern()
    sim = K.Ring(E.konfig(s), E.auftraege(s), baue_regel(s.voll, s.grenze), beobachter=beob)
    e = sim.laufe()
    assert beob.erster == beob.schnell.ticks
    assert beob.ereignisse > 100
    if e.ausgang == K.FERTIG:
        assert beob.erster is None and not beob.zu
    if e.ausgang == K.STILLSTAND:
        assert beob.erster is not None and W.befund(sim).kern_fahrzeuge > 0


def _stillstaende(seeds=range(1000, 1012)):
    for kw in (dict(n=12), dict(n=18, s=1), dict(n=12, s=3), dict(n=9), dict(n=24, betrieb="loeschen", zelle=40)):
        for seed in seeds:
            s = E.Settings(seed=seed, **kw)
            sim, e, _ = E.rechne(s)
            if e.ausgang == K.STILLSTAND:
                yield s, sim, W.befund(sim)


def test_kern_mit_bruecke_hat_mindestens_s_plus_1_fahrzeuge_ohne_bruecke_ist_die_spur_voll():
    zahl_mit, zahl_ohne = 0, 0
    for s, sim, bef in _stillstaende():
        assert bef.kern_fahrzeuge > 0
        if bef.kern_bruecken:
            zahl_mit += 1
            assert bef.kern_fahrzeuge >= s.s + 1
        else:
            zahl_ohne += 1
            assert bef.freie_zellen == 0 and s.n >= bef.zellen
    assert zahl_mit > 30 and zahl_ohne > 5


def test_ohne_kern_kann_trotzdem_jemand_fuer_immer_warten():
    """Die Umkehrung gilt nicht: In der ausweglosen Kreisfahrt gibt es keinen Kern, und doch wartet ein Fahrzeug an der zugefallenen
    Brücke für immer. Seine Wartekette endet bei einem Fahrzeug, das fährt (vollständige Suche: das Ende ist unerreichbar)."""
    import ring_zustand as RZ
    import vkl_uebersetzung as U
    from conftest import FALSCHE_FOLGE, konfig_folge

    sim = K.Ring(konfig_folge(), FALSCHE_FOLGE, baue_regel("weiter"), protokoll=True)
    e = sim.laufe()
    assert e.ausgang == K.KREISFAHRT and W.befund(sim).kern == set()
    wartende = [v for v in sim.fahrzeuge if v.wartet == ("uebergabe", 0)]
    assert len(wartende) == 1 and not W.wartet_fest_ab(sim, F(wartende[0].nr))
    probe = U.uebersetze(sim.k, sim.a, e.protokoll, "weiter")
    graph = RZ.erkunde(probe.fall, grenze=60_000, start=[probe.zustand])
    assert not any(graph.ende_erreichbar)

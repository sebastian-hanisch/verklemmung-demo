"""Unabhängige Rechenwege für den zeitlichen Kern.

1. Zeitloses Modell: Jeder Schritt eines Laufs ist dort erlaubt; ein Stillstand hat dort keinen Schritt mehr; auf kleinen Ringen liegt der
   Endzustand einer Kreisfahrt im Käfig (vollständige Suche), und jeder Zustand mit „Brücke für immer zu“ liegt im Käfig.
2. Zweite Umsetzung `referenz/ring_blind.py` (nur nach einer Beschreibung geschrieben, exakte Brüche). Sie deckt Warten auf der Spur,
   Auftragsgrenze und Löschen ab; **nicht** das Weiterfahren, nicht den Spielraum g, nicht die Einordnung der Ausgänge.
"""

import random
from dataclasses import replace
from fractions import Fraction

import pytest

import ring_blind
import ring_kern as K
import ring_zustand as RZ
import vkl_evaluation as E
import vkl_uebersetzung as U
from conftest import auftraege
from vkl_regeln import baue_regel


def lauf_mit_uebersetzung(konfig, a, voll="warten", grenze=0):
    sim = K.Ring(konfig, a, baue_regel(voll, grenze), protokoll=True)
    e = sim.laufe()
    probe = U.uebersetze(konfig, a, e.protokoll, voll, grenze)
    assert probe.fehler is None, probe.fehler
    assert U.zaehler_passen(probe, sim)
    if e.ausgang == K.STILLSTAND:
        assert probe.weitere_schritte == 0
    return sim, e, probe


@pytest.mark.parametrize("kw", [
    dict(n=12, seed=35), dict(n=12, seed=35, grenze=3), dict(n=12, seed=35, grenze=2), dict(n=12, seed=35, voll="weiter"),
    dict(n=12, seed=35, gruppe=4), dict(n=24, seed=35, betrieb="loeschen", zelle=40), dict(n=12, seed=1003, betrieb="loeschen"),
    dict(n=9, seed=9, s=1, zelle=10),
])
def test_ganze_laeufe_sind_im_zeitlosen_modell_erlaubt(kw):
    s = E.wirksam(E.Settings(**kw))
    _, e, probe = lauf_mit_uebersetzung(E.konfig(s), E.auftraege(s), s.voll, s.grenze)
    assert probe.schritte > 300


def test_gefaelschtes_protokoll_wird_abgelehnt():
    """Gegenprobe der Gegenprobe: Ein ausgelassener Schritt oder eine Fahrt in eine belegte Zelle fällt auf."""
    s = E.Settings(n=12, seed=35)
    sim, e, _ = lauf_mit_uebersetzung(E.konfig(s), E.auftraege(s))
    fahrten = [i for i, z in enumerate(e.protokoll) if z[1] == "fahrt"]
    ohne = e.protokoll[:fahrten[40]] + e.protokoll[fahrten[40] + 1:]
    assert U.uebersetze(sim.k, sim.a, ohne).fehler is not None
    falsch = list(e.protokoll)
    i = fahrten[40]
    falsch[i] = (falsch[i][0], "fahrt", falsch[i][2], (falsch[i][3] + 1) % sim.geo.zellen)
    assert U.uebersetze(sim.k, sim.a, falsch).fehler is not None


def test_vergessenes_aufwecken_faellt_im_zeitlosen_modell_auf():
    """Eine Regel, die nie an wartende Fahrzeuge denkt, hinterlässt einen „Stillstand“, in dem das zeitlose Modell noch Schritte kennt."""

    class Vergisst(K.Regel):
        def platz_frei(self, sim, station):
            return True                               # behauptet, den Platz vergeben zu haben, und tut nichts

    gefunden = 0
    for seed in range(1000, 1010):
        s = E.Settings(n=12, seed=seed, grenze=2)
        a = E.auftraege(s)
        sim = K.Ring(E.konfig(s), a, baue_regel("warten", 0), protokoll=True)
        sim.regel = Vergisst()
        e = sim.laufe()
        probe = U.uebersetze(sim.k, a, e.protokoll)
        assert probe.fehler is None
        gefunden += e.ausgang == K.STILLSTAND and probe.weitere_schritte > 0
    assert gefunden > 0


def kleine_instanz(zufall):
    """Kleiner Ring mit Zufallsdauern; Zellenzahl 12 bis 20."""
    q, b = zufall.choice(((1, 1), (1, 2), (2, 1)))
    je = zufall.randint(2, 3)
    n = zufall.randint(2, 3)
    s = zufall.choice((1, 1, 2))
    a = auftraege([[zufall.randint(1000, 40000) for _ in range(je)] for _ in range(q)],
                  [[zufall.randint(1000, 90000) for _ in range(je)] for _ in range(q)],
                  [[zufall.randrange(b) for _ in range(je)] for _ in range(q)],
                  [[zufall.randrange(30) for _ in range(je)] for _ in range(q)])
    return K.Konfig(q=q, b=b, n=n, je_bruecke=je, s=s, zellenlaenge=40), a


class ZuZustaende:
    """Merkt sich für jeden Zeitpunkt, an dem eine Brücke zu ist, die Länge des Protokolls."""

    def __init__(self):
        self.stellen = []

    def nach_ereignis(self, sim):
        if sim.zu_ticks is not None and not self.stellen:
            self.stellen.append(len(sim.protokoll))


def test_kleine_ringe_stillstand_kreisfahrt_und_kaefig():
    """Je Zufallsinstanz: Übersetzung; Endzustand einer Kreisfahrt im Käfig; Zustand ab „Brücke zu“ im Käfig; FERTIG nie mit Käfig."""
    zufall = random.Random(11)
    zahl = {K.FERTIG: 0, K.STILLSTAND: 0, K.KREISFAHRT: 0}
    zu_geprueft = 0
    for _ in range(60):
        konfig, a = kleine_instanz(zufall)
        voll = zufall.choice(("warten", "weiter"))
        beob = ZuZustaende()
        sim = K.Ring(konfig, a, baue_regel(voll), protokoll=True, beobachter=beob)
        e = sim.laufe()
        assert e.ausgang != K.ABBRUCH
        probe = U.uebersetze(konfig, a, e.protokoll, voll)
        assert probe.fehler is None, probe.fehler
        zahl[e.ausgang] += 1
        if e.ausgang == K.STILLSTAND:
            assert probe.weitere_schritte == 0
        if e.ausgang == K.KREISFAHRT:
            g = RZ.erkunde(probe.fall, grenze=60_000, start=[probe.zustand])
            assert g is not None and not any(g.ende_erreichbar), "aus dem Endzustand der Kreisfahrt ist das Ende erreichbar"
            assert not g.ohne_schritt or voll == "weiter"
        if beob.stellen:
            assert e.ausgang != K.FERTIG
            teil = e.protokoll[:beob.stellen[0]]
            zwischen = U.uebersetze(konfig, a, teil, voll)
            assert zwischen.fehler is None
            g = RZ.erkunde(zwischen.fall, grenze=60_000, start=[zwischen.zustand])
            if g is not None:
                zu_geprueft += 1
                assert not g.ende_erreichbar[0], "Brücke 'für immer zu', aber das Ende ist noch erreichbar"
    assert zahl[K.FERTIG] > 5 and zahl[K.STILLSTAND] > 3 and zahl[K.KREISFAHRT] > 3 and zu_geprueft > 8


# ---------------------------------------------------------------------- Zweite Umsetzung


def _blind(s):
    a = E.auftraege(s)

    def brueche(tab):
        return [[Fraction(x, 300) for x in z] for z in tab]

    jobs = dict(ship=brueche(a.schiff), solo=brueche(a.allein), bay=[list(z) for z in a.stellplatz], block=[list(z) for z in a.block],
                hand=[[20] * 100 for _ in range(3)], transfer=[[30] * 100 for _ in range(3)])
    cfg = dict(q=3, b=4, n=s.n, jobs_per_qc=100, mode="load" if s.betrieb == "laden" else "discharge", cell_len=float(s.zelle), speed=6.0,
               qc_spacing=60.0, block_spacing=80.0, apron=150.0, siding=s.s, gantry_per_bay="1.6",
               rule="zulassung" if s.grenze else "warten", L=s.grenze or None)
    return ring_blind.simulate(cfg, jobs)


@pytest.mark.parametrize("kw", [dict(n=12), dict(n=6), dict(n=9, s=3), dict(n=12, grenze=2), dict(n=12, grenze=3), dict(n=12, betrieb="loeschen"),
                                dict(n=24, betrieb="loeschen", zelle=40), dict(n=18, zelle=10)])
def test_zweite_umsetzung(kw):
    """6 Zufalls-Seeds je Zelle: Ende ja/nein in höchstens einem Lauf verschieden, Zahl der Übergaben höchstens in einem Lauf, und der
    Durchsatz beendeter Läufe höchstens 1 % verschieden. Gleiche Zeitpunkte ordnet die zweite Umsetzung nach Eintragsfolge."""
    verschieden_ende = verschieden_zahl = 0
    for seed in range(1000, 1006):
        s = E.Settings(seed=seed, **kw)
        r = _blind(s)
        _, e, _ = E.rechne(s)
        verschieden_ende += (e.ausgang != K.FERTIG) != r["deadlock"]
        verschieden_zahl += e.uebergaben != len(r["completions"])
        if e.ausgang == K.FERTIG and not r["deadlock"]:
            blind = E.durchsatz_je_stunde([round(x * 300) for x in r["completions"]])
            assert E.durchsatz_je_stunde(e.abschluesse) == pytest.approx(blind, rel=0.01)
    assert verschieden_ende <= 1 and verschieden_zahl <= 1


def test_zweite_umsetzung_zeitgleich_im_gezeigten_standardlauf():
    s = E.Settings(n=12, seed=35)
    r = _blind(s)
    _, e, _ = E.rechne(s)
    assert [x / 300 for x in e.abschluesse] == pytest.approx(r["completions"], abs=1e-6)


# ---------------------------------------------------------------------- Vergleichsfälle des Kerns


def test_ohne_engpass_ist_die_grenze_wirkungslos():
    """10^6 Plätze und L = 10^6: bitgleich zum Lauf ohne Grenze mit 10^6 Plätzen."""
    s = E.Settings(n=12, s=K.UNBEGRENZT)
    a = E.auftraege(s)
    ohne = K.simuliere(E.konfig(s), a, baue_regel("warten"), protokoll=True)
    mit = K.simuliere(E.konfig(s), a, baue_regel("warten", 10**6), protokoll=True)
    assert ohne.protokoll == mit.protokoll and ohne.ausgang == K.FERTIG


def test_ein_fahrzeug_mit_und_ohne_kapazitaetsgrenze_gleich():
    """Ein Fahrzeug allein behindert niemanden: Mit und ohne Zellen- und Platzgrenze entstehen dieselben Fertigzeiten."""
    for betrieb in ("laden", "loeschen"):
        s = E.Settings(n=1, betrieb=betrieb)
        assert E.rechne(s)[1].abschluesse == E.rechne(E.ohne_kapazitaet(s))[1].abschluesse


def test_vergleichsring_ohne_kapazitaet_nie_zwei_in_einer_zelle_noetig():
    s = E.ohne_kapazitaet(E.Settings(n=24))
    _, e, _ = E.rechne(s)
    assert e.ausgang == K.FERTIG and e.zaehler["durchfahrt_wartet"] == 0 and e.zaehler["warten_auf_platz"] == 0


def test_kleinste_ringe_gleiche_seeds_gleiche_ergebnisse():
    s = E.Settings(n=12, seed=77)
    assert E.rechne(s)[1].abschluesse == E.rechne(replace(s))[1].abschluesse


# ---------------------------------------------------------------------- Gegenkontrollen zum Nachweis „für immer zu“


def _ein_platz_frei(sim, q):
    br = sim.bruecken[q]
    if br.uebergeben >= sim.k.je_bruecke or br.in_uebergabe is not None:
        return False
    return len(br.wartende) >= max(sim.k.s - 1, 1) and all(k != br.uebergeben for k in br.wartende.values())


def _irgendeiner(sim, q):
    br = sim.bruecken[q]
    if br.uebergeben >= sim.k.je_bruecke or br.in_uebergabe is not None:
        return False
    return len(br.wartende) >= sim.k.s and any(k != br.uebergeben for k in br.wartende.values())


def _alle_halter(sim, q):
    br = sim.bruecken[q]
    if br.uebergeben >= sim.k.je_bruecke or br.in_uebergabe is not None or len(sim.halter[q]) < sim.k.s:
        return False
    return all(br.wartende.get(nr) != br.uebergeben for nr in sim.halter[q])


def _naechster_nicht_da(sim, q):
    br = sim.bruecken[q]
    return (br.uebergeben < sim.k.je_bruecke and br.in_uebergabe is None and br.unterwegs > sim.k.s
            and br.uebergeben not in br.wartende.values() and br.bereit)


@pytest.mark.parametrize("schwach,nummer", [(_naechster_nicht_da, 1), (_ein_platz_frei, 13), (_irgendeiner, 111), (_alle_halter, 479)])
def test_abgeschwaechte_nachweise_scheitern_an_der_kaefigpruefung(schwach, nummer):
    """Jede Abschwächung nennt eine Brücke „zu“, obwohl das Ende noch erreichbar ist; die Nummern sind feste Zufallsinstanzen, die aus
    900 durchsuchten ausgewählt wurden. Der richtige Nachweis wird in test_kleine_ringe und hier geprüft."""
    zufall = random.Random(10_000 + nummer)
    konfig, a = kleine_instanz(zufall)
    voll = zufall.choice(("warten", "weiter"))

    class Erst:
        schwach_ab = richtig_ab = None

        def nach_ereignis(self, sim):
            if self.schwach_ab is None and any(schwach(sim, q) for q in range(sim.k.q)):
                self.schwach_ab = len(sim.protokoll)
            if self.richtig_ab is None and any(sim.bruecke_zu(q) for q in range(sim.k.q)):
                self.richtig_ab = len(sim.protokoll)

    beob = Erst()
    e = K.Ring(konfig, a, baue_regel(voll), protokoll=True, beobachter=beob).laufe()

    def ende_erreichbar(stelle):
        probe = U.uebersetze(konfig, a, e.protokoll[:stelle], voll)
        assert probe.fehler is None
        return RZ.erkunde(probe.fall, grenze=150_000, start=[probe.zustand]).ende_erreichbar[0]

    assert beob.schwach_ab is not None and ende_erreichbar(beob.schwach_ab)
    if beob.richtig_ab is not None:
        assert not ende_erreichbar(beob.richtig_ab)

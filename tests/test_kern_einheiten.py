"""Jede Einheit des Kerns an einer von Hand gerechneten Mini-Instanz."""

import pytest

import ring_kern as K
from conftest import FALSCHE_FOLGE, MINI_LADEN, MINI_LOESCHEN, auftraege, konfig_folge, konfig_mini
from vkl_regeln import MitAuftragsgrenze, Warten, Weiterfahren, baue_regel


@pytest.mark.parametrize("zl,zellen,stationen", [
    (20, 34, (0, 3, 6, 14, 18, 22, 26)),     # 3+3+8+4+4+4+8
    (40, 18, (0, 2, 4, 8, 10, 12, 14)),      # 60/40 = 1,5 -> 2; 150/40 = 3,75 -> 4; 80/40 = 2
    (10, 66, (0, 6, 12, 27, 35, 43, 51)),    # 6+6+15+8+8+8+15
])
def test_ring_geometrie_von_hand(zl, zellen, stationen):
    g = K.ring_geometrie(3, 4, zl)
    assert (g.zellen, g.station_zelle) == (zellen, stationen)


def test_abschnitt_rundet_die_haelfte_zur_geraden_zahl_und_mindestens_eine_zelle():
    assert [K.abschnitt_zellen(m, 20) for m in (50, 70, 150, 5)] == [2, 4, 8, 1]     # 2,5 -> 2; 3,5 -> 4; 7,5 -> 8


def test_zellenzeit_in_ticks():
    assert [K.zellenzeit(z) for z in (10, 20, 40)] == [500, 1000, 2000]
    assert K.zellenzeit(20) / K.TICKS_JE_S == pytest.approx(10 / 3, abs=0)      # exakt darstellbar erst in Ticks
    assert (K.UEBERGABE_TICKS, K.UMSCHLAG_TICKS, K.KRANFAHRT_TICKS, K.UEBERWACHUNG_TICKS) == (6000, 9000, 480, 1_080_000)


def test_ereignis_schluessel_ordnet_nach_zeit_rang_nummer():
    spaeter_rang_0 = K.ereignis_schluessel(11, 0, 1)
    zelle = K.ereignis_schluessel(10, K.R_ZELLE_ENDE, 2)
    uebergabe = K.ereignis_schluessel(10, K.R_UEBERGABE_ENDE, 7)
    assert sorted([spaeter_rang_0, zelle, uebergabe]) == [uebergabe, zelle, spaeter_rang_0]
    assert [K.R_UEBERGABE_ENDE, K.R_BRUECKE_BEREIT, K.R_KRAN_GIBT_FREI, K.R_KRAN_FREI, K.R_ZELLE_ENDE, K.R_PLATZ_NUTZBAR,
            K.R_UEBERWACHUNG] == [0, 1, 2, 3, 4, 5, 9]


def test_zwei_ereignisse_im_selben_tick_laufen_nach_rang_nicht_nach_eintragsfolge():
    sim = K.Ring(konfig_mini(), MINI_LADEN)
    sim.plane(50, K.R_ZELLE_ENDE, "erst eingetragen")
    sim.plane(50, K.R_UEBERGABE_ENDE, "zweitens eingetragen")
    assert [e[1] for e in sorted(sim.liste)] == ["zweitens eingetragen", "erst eingetragen"]


def test_waehle_bruecke():
    wege = {0: 500, 1: 300, 2: 100}
    assert K.waehle_bruecke([0, 1, 2], [1, 0, 0], wege) == 2      # wenigste unterwegs (1 und 2), dann kürzerer Weg
    assert K.waehle_bruecke([0, 1], [0, 0], {0: 100, 1: 100}) == 0     # dann kleinere Nummer
    assert K.waehle_bruecke([0, 1, 2], [0, 1, 1], wege) == 0      # die Zahl unterwegs geht vor dem Weg


def test_durchfahrt_hat_vorfahrt_vor_ausfahrt():
    sim = K.Ring(konfig_mini(n=3), MINI_LADEN)
    a, b, c = sim.fahrzeuge
    sim.betrete_zelle(c, 4)
    sim.betrete_zelle(a, 3)
    sim.zelle_anfordern(b, 4, durchfahrt=False)      # will von neben der Spur hinein
    sim.zelle_anfordern(a, 4, durchfahrt=True)       # kommt aus der Zelle davor, fragt später
    assert (a.wartet, b.wartet) == (("zelle", 4), ("ausfahrt", 4))
    sim.betrete_zelle(c, 5)
    assert sim.zellen[4] == a.nr and b.wartet == ("ausfahrt", 4)
    assert sim.zaehler["durchfahrt_vor_ausfahrt"] == 1
    assert a.zelle == 4 and a.wartet is None


def test_ausfahrten_in_der_reihenfolge_ihres_wunsches():
    sim = K.Ring(konfig_mini(n=3), MINI_LADEN)
    a, b, c = sim.fahrzeuge
    sim.betrete_zelle(c, 4)
    sim.zelle_anfordern(b, 4, durchfahrt=False)
    sim.zelle_anfordern(a, 4, durchfahrt=False)
    sim.betrete_zelle(c, 5)
    assert sim.zellen[4] == b.nr and a.wartet == ("ausfahrt", 4)


def test_platz_nehmen_und_freigeben_mit_einem_platz():
    """s = 1, zwei Ankünfte: Der erste nimmt den Platz, der zweite wartet in der Stationszelle und rückt nach, sobald der erste fährt."""
    sim = K.Ring(K.Konfig(q=1, b=1, n=2, je_bruecke=2, s=1), auftraege([[3000, 3000]], [[3000, 3000]], [[0, 0]]))
    a, b = sim.fahrzeuge
    for v, k in ((a, 1), (b, 1)):
        v.bruecke, v.container, v.ziel, v.frisch = 0, k, 0, False
    sim.betrete_zelle(a, 0)
    sim.zellenzeit_endet(a)
    assert a.platz == 0 and sim.zellen[0] is None and sim.halter[0] == [a.nr]
    sim.betrete_zelle(b, 0)
    sim.zellenzeit_endet(b)
    assert b.wartet == ("platz", 0) and sim.zellen[0] == b.nr and sim.zaehler["warten_auf_platz"] == 1
    a.ziel = 1
    sim.zelle_anfordern(a, 1, durchfahrt=False)
    assert a.zelle == 1 and sim.halter[0] == [b.nr] and b.platz == 0 and sim.zellen[0] is None


def test_platz_wird_erst_nach_der_einfahrt_in_die_naechste_zelle_frei():
    sim = K.Ring(K.Konfig(q=1, b=1, n=2, je_bruecke=2, s=1), auftraege([[3000, 3000]], [[3000, 3000]], [[0, 0]]))
    a, b = sim.fahrzeuge
    a.bruecke, a.container, a.ziel, a.frisch = 0, 1, 0, False
    sim.betrete_zelle(a, 0)
    sim.zellenzeit_endet(a)
    b.frisch = False
    sim.betrete_zelle(b, 1)                         # die Ausfahrzelle ist belegt
    a.ziel = 1
    sim.zelle_anfordern(a, 1, durchfahrt=False)
    assert a.platz == 0 and sim.halter[0] == [a.nr] and a.wartet == ("ausfahrt", 1)


@pytest.mark.parametrize("regel,antwort,runden", [(Warten(), ("platz", 0), 0), (Weiterfahren(), None, 1)])
def test_volle_station_die_zwei_antworten(regel, antwort, runden):
    sim = K.Ring(K.Konfig(q=1, b=1, n=2, je_bruecke=2, s=1), auftraege([[3000, 3000]], [[3000, 3000]], [[0, 0]]), regel)
    a, b = sim.fahrzeuge
    sim.halter[0].append(a.nr)
    b.bruecke, b.container, b.ziel, b.frisch = 0, 1, 0, False
    sim.betrete_zelle(b, 0)
    sim.zellenzeit_endet(b)
    assert b.wartet == antwort and b.runden == runden
    assert b.zelle == (0 if antwort else 1)


def test_auftragsgrenze_parkt_und_weckt():
    """1 Brücke, L = 1, 2 Fahrzeuge: Fahrzeug 2 parkt sofort; nach jeder Übergabe gibt es keinen Geparkten mit zulässigem Auftrag."""

    class Pruefung:
        def __init__(self):
            self.geparkt_gesehen = 0

        def nach_ereignis(self, sim):
            self.geparkt_gesehen = max(self.geparkt_gesehen, len(sim.geparkt))
            if sim.geparkt:
                assert not sim.zulaessige_bruecken() and sim.offene_bruecken()
            assert sim.bruecken[0].unterwegs <= 1

    p = Pruefung()
    sim = K.Ring(konfig_mini(n=2), MINI_LADEN, baue_regel("warten", 1), protokoll=True, beobachter=p)
    e = sim.laufe()
    assert p.geparkt_gesehen == 1 and e.ausgang == K.FERTIG
    assert e.zaehler["geparkt"] >= 1 and e.zaehler["geweckt"] >= 1
    assert [z[3][0] for z in e.protokoll if z[1] == "auftrag"] == ["auftrag", "parkt"]


def test_baue_regel_prueft_die_eingaben():
    assert isinstance(baue_regel("weiter", 2), MitAuftragsgrenze) and isinstance(baue_regel("weiter", 2).grundregel, Weiterfahren)
    with pytest.raises(ValueError):
        baue_regel("anders")
    with pytest.raises(ValueError):
        MitAuftragsgrenze(Warten(), 0)


def test_handler_laden_von_hand():
    """Beladen bei 0 + 20 s + 30 s = 15 000; 8 Zellen bis zur Brücke: Platz bei 23 000; Übergabe bis 29 000; Container fertig bei 59 000.
    Rückfahrt 8 Zellen: Block bei 37 000, Kranfahrt 10 Stellplätze (4 800) + 15 000: beladen bei 56 800; Platz bei 64 800; Übergabe bis
    70 800; fertig 100 800. Dritter Container: Block bei 78 800, beladen 93 800, Platz 101 800, Übergabe bis 107 800, fertig 137 800."""
    sim = K.Ring(konfig_mini(), MINI_LADEN, protokoll=True)
    e = sim.laufe()
    assert e.ausgang == K.FERTIG and e.abschluesse == [59000, 100800, 137800]
    assert e.letzte_uebergabe == 107800 == e.ende_ticks
    assert [(z[0], z[4]) for z in e.protokoll if z[1] == "uebergabe_start"] == [(23000, 0), (64800, 1), (101800, 2)]
    assert [(z[0], z[4], z[5]) for z in e.protokoll if z[1] == "kran_start"] == [(0, 15000, 15000), (37000, 56800, 56800),
                                                                                (78800, 93800, 93800)]


def test_handler_loeschen_von_hand():
    """Fahrzeug am Block: 8 Zellen bis zur Brücke, Platz bei 8 000, Brücke bereit bei 30 000, Übergabe bis 36 000. 8 Zellen zum Block:
    44 000; Kran gibt das Fahrzeug nach 30 s frei (53 000), ist selbst erst 20 s später frei (59 000). Platz an der Brücke bei 61 000,
    Brücke bereit bei 36 000 + 30 000 = 66 000, Übergabe bis 72 000; Block bei 80 000, Kranfahrt 4 800: frei bei 93 800 bzw. 99 800."""
    sim = K.Ring(konfig_mini(betrieb=K.LOESCHEN, je_bruecke=2), MINI_LOESCHEN, protokoll=True)
    e = sim.laufe()
    assert e.ausgang == K.FERTIG and e.abschluesse == [36000, 72000]
    assert [(z[0], z[4], z[5]) for z in e.protokoll if z[1] == "kran_start"] == [(44000, 53000, 59000), (80000, 93800, 99800)]
    assert e.ende_ticks == 99800


def test_startregel_erstes_ziel_am_startblock_ist_angekommen():
    sim = K.Ring(konfig_folge(), FALSCHE_FOLGE, protokoll=True)
    sim.starte()
    assert [v.wartet for v in sim.fahrzeuge] == [None, None]            # beide werden schon bedient
    assert [v.zelle for v in sim.fahrzeuge] == [None, None] and sim.zaehler["startankunft"] == 2
    assert all(len(h) == 0 for h in sim.halter)                          # ohne Warteplatz


def test_regelschnittstelle_alle_haken_werden_gerufen():
    """Attrappen-Regel: schickt das erste Fahrzeug an der Brücke auf die Fläche, holt es nach der ersten Übergabe bzw. bei freiem Platz
    zurück und räumt einmal einen Platz mit Räumzeit (Ereignis mit Rang 5)."""

    class Attrappe(K.Regel):
        raeumt_plaetze = True

        def __init__(self):
            self.gerufen = {k: 0 for k in ("zugang", "darf_vergeben", "nach_uebergabe", "platz_frei", "ankunft_bruecke", "platz_nutzbar")}
            self.geflaecht = self.geraeumt = False

        def zugang(self, sim, v, station):
            self.gerufen["zugang"] += 1
            if station == 0 and not self.geflaecht:
                self.geflaecht = True
                return K.FLAECHE
            return super().zugang(sim, v, station)

        def darf_vergeben(self, sim, bruecke):
            self.gerufen["darf_vergeben"] += 1
            return True

        def nach_uebergabe(self, sim, bruecke):
            self.gerufen["nach_uebergabe"] += 1

        def platz_frei(self, sim, station):
            self.gerufen["platz_frei"] += 1
            return False

        def ankunft_bruecke(self, sim, v, bruecke):
            self.gerufen["ankunft_bruecke"] += 1
            if not self.geraeumt:
                self.geraeumt = True
                if v.wartet == ("uebergabe", 0):                     # wartet noch: Platz räumen
                    sim.raeume_platz(v, 5000)

        def platz_nutzbar(self, sim, station):
            self.gerufen["platz_nutzbar"] += 1
            super().platz_nutzbar(sim, station)
            for nr in list(sim.flaeche[station]):
                if sim.platz_ist_frei(station):
                    sim.von_flaeche(sim.fahrzeuge[nr], station)

    regel = Attrappe()
    sim = K.Ring(konfig_mini(n=2, s=2), MINI_LADEN, regel, protokoll=True)
    e = sim.laufe()
    assert all(v > 0 for v in regel.gerufen.values()), regel.gerufen
    arten = {z[1] for z in e.protokoll}
    assert {"flaeche", "geraeumt", "von_flaeche"} <= arten and e.zaehler["auf_flaeche"] == 1
    assert e.ausgang == K.FERTIG and e.uebergaben == 3
    assert not sim.bruecke_zu(0)                       # Nachweis gilt nicht für Regeln, die Plätze räumen


def test_geraeumter_platz_ist_erst_nach_der_raeumzeit_nutzbar():
    class Raeumer(K.Regel):
        raeumt_plaetze = True

    sim = K.Ring(konfig_mini(), MINI_LADEN, Raeumer())
    v = sim.fahrzeuge[0]
    v.bruecke, v.container, v.ziel, v.frisch = 0, 2, 0, False
    sim.betrete_zelle(v, 0)
    sim.zellenzeit_endet(v)
    sim.raeume_platz(v, 700)
    assert sim.halter[0] == [None] and not sim.platz_ist_frei(0)
    ereignis = max(sim.liste, key=lambda x: x[0][0] if x[1] == "platz_nutzbar" else -1)
    assert ereignis[0][:2] == (700, K.R_PLATZ_NUTZBAR)
    sim._platz_nutzbar(0)
    assert sim.platz_ist_frei(0)


def test_bruecke_zu_von_hand():
    """s = 2, h = 3, g = 1: zu, wenn beide Plätze Fahrzeuge mit Containern ungleich 3 halten, die auf die Übergabe warten."""
    sim = K.Ring(K.Konfig(q=1, b=1, n=3, je_bruecke=9, s=2), auftraege([[1] * 9], [[1] * 9], [[0] * 9]))
    br = sim.bruecken[0]
    br.uebergeben = 3
    br.wartende = {0: 4, 1: 5}
    assert sim.bruecke_zu(0)
    br.wartende = {0: 3, 1: 5}
    assert not sim.bruecke_zu(0)                    # der nächste ist da
    br.wartende = {0: 4}
    assert not sim.bruecke_zu(0)                    # ein Platz frei oder von einem anderen belegt
    br.wartende = {0: 4, 1: 5}
    br.in_uebergabe = 2
    assert not sim.bruecke_zu(0)
    br.in_uebergabe, br.uebergeben = None, 9
    assert not sim.bruecke_zu(0)                    # nichts mehr offen


@pytest.mark.parametrize("g,wartende,zu", [(2, {0: 4, 1: 5}, True), (4, {0: 4, 1: 5}, True), (2, {0: 3, 1: 5}, False),
                                           (4, {0: 3, 1: 5}, True), (8, {0: 4, 1: 5}, False)])
def test_bruecke_zu_mit_spielraum(g, wartende, zu):
    """h = 2: laufende Gruppe bei g = 2 ist {2, 3}, bei g = 4 {0..3}, bei g = 8 {0..7}."""
    sim = K.Ring(K.Konfig(q=1, b=1, n=3, je_bruecke=9, s=2, gruppe=g), auftraege([[1] * 9], [[1] * 9], [[0] * 9]))
    sim.bruecken[0].uebergeben = 2
    sim.bruecken[0].wartende = wartende
    if g == 4 and 3 in wartende.values():
        sim.bruecken[0].erledigt = {0, 1}
        zu = False                                  # Container 3 gehört zur Gruppe {0..3}
    assert sim.bruecke_zu(0) is zu


def test_unbekannte_eingaben():
    with pytest.raises(ValueError):
        K.Ring(konfig_mini(betrieb="schieben"), MINI_LADEN)
    with pytest.raises(ValueError):
        K.Ring(konfig_mini(s=0), MINI_LADEN)

    class Falsch(K.Regel):
        def zugang(self, sim, v, station):
            return "fliegen"

    with pytest.raises(ValueError):
        K.simuliere(konfig_mini(), MINI_LADEN, Falsch())


def test_ohne_fahrzeuge_ist_es_ein_stillstand_ohne_bewegung():
    e = K.simuliere(konfig_mini(n=0), MINI_LADEN)
    assert e.ausgang == K.STILLSTAND and e.uebergaben == 0

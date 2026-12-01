"""Jede Zahl der README (und der App-Texte, soweit sie nicht live gerechnet wird) wird hier nachgeprüft.

Häufigkeiten über 100 Zufalls-Seeds kommen aus `precomputed_sweep.json`; dass diese Datei zum Code passt, prüft tests/test_precomputed.py
(erster Lauf jeder Zelle, zwei ganze Zellen). Wo es auf einzelne Läufe ankommt, wird hier neu gerechnet."""

import json
import re
import subprocess
import sys
from dataclasses import replace

import pytest

import ring_kern as K
import vkl_blockierarten as B
import vkl_constants as C
import vkl_evaluation as E
from conftest import ROOT
from vkl_mini import mini_befund

README = (ROOT / "README.md").read_text(encoding="utf-8")
DATEN = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))
RING = DATEN["ring"]


def zelle(**kw):
    from generate_precomputed import schluessel
    return RING[schluessel(E.Settings(**kw))]


def ohne_ende(z):
    return 100 - z[K.FERTIG]


def im_readme(*stuecke):
    for s in stuecke:
        assert s in README, s


def ladezellen():
    return [z for z in RING.values() if z["einstellung"]["betrieb"] == "laden" and z["einstellung"]["spur_begrenzt"]]


def raster_e1(voll):
    return {(n, s): zelle(n=n, s=s, voll=voll) for n in C.FLOTTEN for s in C.PLATZZAHLEN}


def test_annahmentext_steht_wortgleich_in_der_readme_und_in_der_app():
    assert C.ANNAHMEN_MARKDOWN.strip() in README
    assert "st.markdown(C.ANNAHMEN_MARKDOWN)" in (ROOT / "app.py").read_text(encoding="utf-8")


def test_stillstand_und_kreisfahrt_im_raster():
    w, r = raster_e1("warten"), raster_e1("weiter")
    assert (sum(z[K.STILLSTAND] for z in w.values()), sum(z[K.KREISFAHRT] for z in w.values())) == (1392, 0)
    assert (sum(z[K.STILLSTAND] for z in r.values()), sum(z[K.KREISFAHRT] for z in r.values())) == (0, 1443)
    assert len(w) * 100 == 2000 == len(r) * 100
    assert len(ladezellen()) == 68 and sum(z[K.ABBRUCH] for z in RING.values()) == 0
    assert max(z["einstellung"]["n"] for z in ladezellen()) < K.ring_geometrie(3, 4, 20).zellen == 34
    assert {z["einstellung"]["zelle"] for z in ladezellen()} == {20}
    mehr = sum(ohne_ende(r[k]) > ohne_ende(w[k]) for k in w)
    gleich = sum(ohne_ende(r[k]) == ohne_ende(w[k]) for k in w)
    assert (len(w), mehr, gleich, len(w) - mehr - gleich) == (20, 6, 14, 0)
    im_readme("1 392 Stillstände und 0 Kreisfahrten in 2 000 Läufen", "0 Stillstände und 1 443 Kreisfahrten in 2 000 Läufen",
              "In allen 68 Ladezellen", "Zellen (34)", "In keiner der 20 Zellen bleiben damit weniger Läufe ohne Ende als beim Warten, in 14 gleich viele, in 6 mehr")


def test_jeder_nicht_endende_ladelauf_hatte_eine_zugefallene_bruecke():
    assert sum(ohne_ende(z) for z in ladezellen()) == 4323
    assert sum(z["ohne_zu"] for z in ladezellen()) == 0
    z = zelle(n=9, voll="weiter")
    assert z["zu_uebergaben"][0] == 3 and z["nach_zu"][0] == 101
    im_readme("In allen 4 323 nicht endenden Läufen beim Laden (68 Zellen)", "im Median nach 3 Übergaben zu, und danach folgen im Median noch 101")


def test_mehr_als_s_unterwegs():
    for z in ladezellen():
        if ohne_ende(z):
            assert z["ueber_s"] == ohne_ende(z), z["einstellung"]
            if z["einstellung"]["n"] <= 3 * z["einstellung"]["s"]:
                assert z["ueber_s_nach_vergabeende"] == ohne_ende(z), z["einstellung"]
    im_readme("mehr als s Container gleichzeitig unterwegs", "Mit N höchstens 3 · s geschah das erst, nachdem eine Brücke alle Container vergeben hatte")


def test_plaetze_flotte_und_die_ausnahme_bei_vier_plaetzen():
    assert [ohne_ende(zelle(n=n)) for n in C.FLOTTEN] == [5, 98, 100, 100, 100]
    assert [ohne_ende(zelle(n=12, s=s)) for s in C.PLATZZAHLEN] == [100, 100, 85, 0]
    assert [ohne_ende(zelle(n=n, s=4)) for n in C.FLOTTEN] == [0, 3, 0, 93, 100]
    im_readme("5 / 98 / 100 / 100 / 100 von 100 Läufen", "100 / 100 / 85 / 0", "0 / 3 / 0 / 93 / 100")


def test_anteil_faellt_mit_den_plaetzen_in_jeder_nachbarzelle():
    """H9, zweite Hälfte: mit mehr Plätzen nie mehr Läufe ohne Ende; die erste Hälfte (mit N) ist an genau einer Stelle verletzt."""
    for voll in ("warten", "weiter"):
        r = raster_e1(voll)
        for n in C.FLOTTEN:
            werte = [ohne_ende(r[n, s]) for s in C.PLATZZAHLEN]
            assert werte == sorted(werte, reverse=True), (voll, n)
    verletzt = [(voll, s, a, b) for voll in ("warten", "weiter") for s in C.PLATZZAHLEN for a, b in zip(C.FLOTTEN, C.FLOTTEN[1:])
                if ohne_ende(raster_e1(voll)[b, s]) < ohne_ende(raster_e1(voll)[a, s])]
    assert verletzt == [("warten", 4, 9, 12)]


def test_kern():
    assert sum(z[K.STILLSTAND] for z in RING.values()) == 2973 and sum(z["stillstand_ohne_kern"] for z in RING.values()) == 0
    kleinste = {}
    for z in ladezellen():
        s = z["einstellung"]["s"]
        for fz, bruecken, _ in z["kern_paare"]:
            assert bruecken >= 1 and fz >= s + 1
            kleinste[s] = min(kleinste.get(s, 99), fz)
    assert kleinste == {1: 2, 2: 3, 3: 4, 4: 5}
    haeufig = max(zelle(n=12)["kern_paare"], key=lambda t: t[2])
    assert haeufig == [3, 1, 55]
    assert sum(z["mehrere_kerne"] for z in RING.values()) == 445 and zelle(n=12)["mehrere_kerne"] == 17
    im_readme("Jeder Stillstand aller Experimente (2 973) hat einen Kern", "bestehen 445 aus mehreren getrennten Kernen",
              "In 55 von 100 Läufen ist es genau ein Kern aus 3 Fahrzeugen und 1 Brücke; in 17 Läufen sind es mehrere getrennte Kerne")


def test_wann_der_stillstand_kommt():
    assert zelle(n=12)["uebergaben"] == [4.0, 1, 12]
    spaet = [E.kennzahlen(E.Settings(n=6, seed=s)) for s in C.MESS_SEEDS]
    stehen = [z for z in spaet if z["ausgang"] == K.STILLSTAND]
    assert len(stehen) == 5 and all(z["uebergaben"] >= 280 for z in stehen)
    im_readme("im Median nach 4 Übergaben (10 %: 1, 90 %: 12)", "N = 6: nur in 5 von 100 Läufen, und erst kurz vor Schluss")


def test_auftragsgrenze():
    assert sum(ohne_ende(zelle(n=n, grenze=2)) for n in C.FLOTTEN_DURCHSATZ) == 0 and len(C.FLOTTEN_DURCHSATZ) == 8
    assert [ohne_ende(zelle(n=n, grenze=3)) for n in C.FLOTTEN_DURCHSATZ] == [0, 3, 98, 98, 98, 98, 98, 98]
    im_readme("L = 2: 0 von 800 Läufen ohne Ende (N = 3 bis 24). L = 3: 0 bei N = 3, 3 bei N = 6, je 98 bei N = 9 bis 24")


@pytest.mark.parametrize("grenze,klein", [(2, 6), (3, 9)])
def test_derselbe_lauf_ab_q_mal_l_fahrzeugen(grenze, klein):
    """Über alle 100 Seeds: mit N = 3 · L und mit N = 24 dieselben Übergaben zur selben Zeit; die Fahrzeuge ab Nummer 3 · L bekommen nie
    einen Auftrag. Für die Flotten dazwischen an 6 Seeds."""

    def spur(n, seed, protokoll):
        sim, e, _ = E.rechne(E.Settings(n=n, grenze=grenze, seed=seed), protokoll=protokoll)
        if protokoll:
            auftraege = {z[2] for z in e.protokoll if z[1] in ("auftrag", "aufwecken") and z[3][0] == "auftrag"}
            auftraege |= {z[2] for z in e.protokoll if z[1] == "uebergabe_ende" and z[5][0] == "auftrag"}
            assert max(auftraege) < klein
        return e.ausgang, e.uebergaben, e.letzte_uebergabe, e.abschluesse

    for seed in C.MESS_SEEDS:
        assert spur(klein, seed, False) == spur(24, seed, False), seed
    for seed in C.MESS_SEEDS[:6]:
        soll = spur(klein, seed, True)
        for n in (12, 15, 18, 21):
            assert spur(n, seed, True) == soll


def test_preis_der_grenze():
    raten = [zelle(n=n, grenze=2)["rate"] for n in (6, 9, 12, 15, 18, 21, 24)]
    assert max(raten) - min(raten) < 1e-9 and f"{raten[0]:.1f}" == "73.3"
    verluste = [E.verlust_prozent(zelle(n=n, grenze=2)["rate"], zelle(n=n, s=K.UNBEGRENZT, spur_begrenzt=False)["rate"])
                for n in C.FLOTTEN]
    for soll, ist in zip((0.5, 17.4, 24.1, 29.7, 31.5), verluste):
        assert ist == pytest.approx(soll, abs=0.05)
    im_readme("73,3 Container je Stunde", "0,5 / 17,4 / 24,1 / 29,7 / 31,5 %")


def test_spielraum():
    assert [ohne_ende(zelle(n=12, gruppe=g)) for g in C.GRUPPEN] == [100, 99, 84, 65]
    assert [ohne_ende(zelle(n=9, gruppe=g)) for g in C.GRUPPEN] == [98, 79, 51, 32]
    assert [ohne_ende(zelle(n=18, gruppe=g)) for g in C.GRUPPEN] == [100, 100, 100, 87]
    im_readme("100 / 99 / 84 / 65 von 100 Läufen; N = 9: 98 / 79 / 51 / 32; N = 18: 100 / 100 / 100 / 87")


def test_rueckstau_beim_loeschen():
    def verlust(n, s, zl=20):
        ref = zelle(n=n, s=K.UNBEGRENZT, betrieb="loeschen", zelle=zl, spur_begrenzt=False)
        z = zelle(n=n, s=s, betrieb="loeschen", zelle=zl)
        assert ohne_ende(z) == 0 == ohne_ende(ref)
        return E.verlust_prozent(z["rate"], ref["rate"])

    for s, (lo, hi) in {1: ("5,4", "13,0"), 2: ("1,0", "5,3"), 4: ("0,2", "0,8")}.items():
        werte = [verlust(n, s) for n in C.FLOTTEN]
        assert (E.zahl(min(werte)), E.zahl(max(werte))) == (lo, hi), s
    groesster = max(verlust(n, K.UNBEGRENZT, zl) for zl in C.ZELLENLAENGEN for n in C.FLOTTEN)
    assert E.zahl(groesster, 2) == "0,62"
    im_readme("1 Platz 5,4 bis 13,0 %, 2 Plätze 1,0 bis 5,3 %, 4 Plätze 0,2 bis 0,8 %", "ist der größte Wert 0,62 %")


def test_ring_zu_kurz():
    werte = [zelle(n=n, betrieb="loeschen", zelle=40) for n in (12, 17, 18, 21, 24)]
    assert [z[K.STILLSTAND] for z in werte] == [0, 0, 0, 1, 92]
    for z in werte:
        assert z["spur_voll"] == z[K.STILLSTAND] and dict(z["kern_bruecken"]).get(0, 0) == z[K.STILLSTAND]
    assert zelle(n=24, betrieb="loeschen", zelle=20)[K.STILLSTAND] == 0
    assert [K.ring_geometrie(3, 4, z).zellen for z in C.ZELLENLAENGEN] == [66, 34, 18]
    im_readme("0 / 0 / 0 / 1 / 92 von 100", "Bei 20-m-Zellen und N = 24: 0", "40 m: 18 Zellen")


def test_mini_ring():
    w, r = mini_befund("warten", 0).zahlen, mini_befund("weiter", 0).zahlen
    assert (w["zustaende"], w["kaefig"], w["erster_kaefig_schritt"], w["ohne_schritt"], w["weg_ohne_schritt"]) == (153, 40, 2, 2, 9)
    assert (r["zustaende"], r["kaefig"], r["ohne_schritt"]) == (197, 58, 0)
    for regel in ("warten", "weiter"):
        z = mini_befund(regel, 1).zahlen
        assert (z["zustaende"], z["kaefig"]) == (60, 0)
    assert C.MINI == dict(zellen=4, brueckenzellen=(0,), blockzellen=(2,), plaetze=1, je_bruecke=3, fahrzeuge=2)
    im_readme("153 Zustände; von 40 aus ist das Ende unerreichbar, der früheste nach 2 Schritten; 2 Zustände haben keinen Schritt, der kürzeste Weg dorthin hat 9",
              "197 Zustände, 58 ohne erreichbares Ende, **keiner** ohne Schritt", "60 Zustände, von jedem ist das Ende erreichbar")


def test_blockierarten_a():
    a = {z["B"]: z for z in B.tabelle_a()}
    assert (a[0, 0]["BAS"], a[0, 0]["BBS"], a[0, 0]["RS"]) == pytest.approx((16.92, 12.00, 12.00), abs=0.005)
    assert (a[1, 1]["BAS"], a[1, 1]["BBS"]) == pytest.approx((20.11, 17.33), abs=0.005)
    assert 100 * (a[0, 0]["BAS"] / a[0, 0]["BBS"] - 1) == pytest.approx(41.0, abs=0.05)
    assert 100 * (a[1, 1]["BAS"] / a[1, 1]["BBS"] - 1) == pytest.approx(16.0, abs=0.05)
    im_readme("BAS 16,92, BBS und RS 12,00 Aufträge je Stunde (BAS +41,0 %); Puffer (1, 1): 20,11 gegen 17,33 (+16,0 %)")


def test_blockierarten_b():
    punkte = DATEN["blockierarten_b"]
    treffer = [p for p in punkte if p["verlust_bas_bbs"] >= 1]
    assert len(punkte) == 40 and len(treffer) == 2
    assert sorted((p["stationen"], p["puffer"], p["muster"]) for p in treffer) == [(4, 6, "Engpass hinten"), (4, 6, "Engpass vorn")]
    a, b = treffer
    assert a["verlust_bas_bbs"] == pytest.approx(b["verlust_bas_bbs"], rel=1e-9)
    assert sorted(a["beste"]["BAS"]) == sorted([list(reversed(x)) for x in b["beste"]["BAS"]])      # Spiegelbilder
    assert E.zahl(max(p["verlust_bas_bbs"] for p in punkte), 2) == "1,53"
    assert E.zahl(max(p["verlust_bbs_bas"] for p in punkte), 2) == "0,34" and not [p for p in punkte if p["verlust_bbs_bas"] >= 1]
    assert max(p["verlust_bbs_rs"] for p in punkte) < 1e-9
    assert sum(p["beste"]["BAS"] == p["beste"]["BBS"] for p in punkte) == 35
    assert all(p["beste"]["BBS"] == p["beste"]["RS"] for p in punkte)
    im_readme("an 2 Punkten mindestens 1 % (größter Verlust 1,53 %)", "Die Gegenrichtung höchstens 0,34 %", "An 35 Punkten")


# ---------------------------------------------------------------------- Presets


def _erfuellt(name, seed):
    s = E.wirksam(E.Settings(**dict(C.PRESETS[name], seed=seed)))
    z = E.kennzahlen(s)
    if name == "Der Ring steht":
        return z["ausgang"] == K.STILLSTAND and z["kern_bruecken"] >= 1 and 1 <= z["uebergaben"] <= 11
    if name == "Erst kurz vor Schluss":
        return z["ausgang"] == K.STILLSTAND and z["uebergaben"] >= 280 and z["ueber_s_nach_vergabeende"] is True
    if name == "L = s: läuft durch, nur 6 arbeiten":
        ref = E.kennzahlen(replace(s, n=6, grenze=0))
        return (z["ausgang"] == K.FERTIG and z["max_unterwegs"] <= 2 and ref["ausgang"] == K.FERTIG
                and abs(z["rate"] / ref["rate"] - 1) <= 0.02)
    if name == "Ein Auftrag zu viel":
        return z["ausgang"] == K.STILLSTAND
    if name == "Es fährt noch, nichts geht voran":
        return z["ausgang"] == K.KREISFAHRT and z["bewegungen_nach_letzter"] > 0
    if name == "Ring zu kurz":
        return z["ausgang"] == K.STILLSTAND and z["auf_spur"] == z["zellen"] == 18 and z["kern_bruecken"] == 0
    raise AssertionError(name)


ZAEHLUNG = {"Der Ring steht": 79, "Erst kurz vor Schluss": 5, "L = s: läuft durch, nur 6 arbeiten": 95, "Ein Auftrag zu viel": 98,
            "Es fährt noch, nichts geht voran": 100, "Ring zu kurz": 92}


@pytest.mark.parametrize("name", ["Der Ring steht", "Erst kurz vor Schluss", "L = s: läuft durch, nur 6 arbeiten"])
def test_preset_zaehlung_je_lauf(name):
    assert sum(_erfuellt(name, s) for s in C.MESS_SEEDS) == ZAEHLUNG[name]
    assert re.search(rf"^\| {re.escape(name)} \|.*\| {ZAEHLUNG[name]}( \(.*\))? \|$", README, re.M), name


def test_preset_zaehlung_aus_den_zellen():
    assert zelle(n=12, grenze=3)[K.STILLSTAND] == ZAEHLUNG["Ein Auftrag zu viel"]
    assert zelle(n=12, voll="weiter")[K.KREISFAHRT] == ZAEHLUNG["Es fährt noch, nichts geht voran"]
    z = zelle(n=24, betrieb="loeschen", zelle=40)
    assert z[K.STILLSTAND] == z["spur_voll"] == dict(z["kern_bruecken"])[0] == ZAEHLUNG["Ring zu kurz"]
    for name in ("Ein Auftrag zu viel", "Es fährt noch, nichts geht voran", "Ring zu kurz"):
        assert re.search(rf"^\| {re.escape(name)} \|.*\| {ZAEHLUNG[name]} \|$", README, re.M), name
    assert ohne_ende(zelle(n=6)) == 5                      # die 5 stehenden Vergleichsläufe beim Preset L = s


def test_preset_seeds():
    """Seed 35 für alle; nur „Erst kurz vor Schluss“ erfüllt sein Kriterium damit nicht, dort der kleinste Seed ab 1, der es erfüllt."""
    for name, preset in C.PRESETS.items():
        if name != "Erst kurz vor Schluss":
            assert preset["seed"] == 35 and _erfuellt(name, 35), name
    assert not _erfuellt("Erst kurz vor Schluss", 35)
    assert E.kennzahlen(E.Settings(n=6, seed=35))["ausgang"] == K.FERTIG
    assert C.PRESETS["Erst kurz vor Schluss"]["seed"] == 9 == next(s for s in range(1, 100) if _erfuellt("Erst kurz vor Schluss", s))
    im_readme("gezeigt ist der **ausgesuchte** Seed 9")


# ---------------------------------------------------------------------- README selbst


def test_dateistruktur_nennt_jede_datei():
    for pfad in sorted(ROOT.glob("*.py")) + sorted(ROOT.glob("*.json")) + sorted(ROOT.glob("*.txt")):
        assert f"`{pfad.name}`" in README, pfad.name


def test_testzahl_in_der_readme():
    aus = subprocess.run([sys.executable, "-m", "pytest", "tests", "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", timeout=300, stdin=subprocess.DEVNULL)
    zahl = int(re.search(r"(\d+) tests? collected", aus.stdout).group(1))
    assert f"\n{zahl} Tests. " in README, zahl

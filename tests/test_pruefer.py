"""Der Spurprüfer findet eingeschleuste Verletzungen (und meldet bei echten Läufen nichts)."""

import pytest

import ring_kern as K
import ring_pruefer as P
import vkl_evaluation as E


@pytest.fixture(scope="module")
def lauf():
    s = E.Settings(n=12, seed=35, grenze=3)
    sim, e, _ = E.rechne(s, protokoll=True)
    return s, sim, e


def pruefe(lauf, protokoll, **abweichung):
    s, sim, _ = lauf
    kw = dict(q=3, b=4, je_bruecke=100, s=s.s, zellenlaenge=s.zelle, betrieb=s.betrieb, gruppe=s.gruppe, n=s.n, auftraege=sim.a)
    kw.update(abweichung)
    return P.pruefe(protokoll, **kw)


def test_echter_lauf_ohne_befund(lauf):
    assert pruefe(lauf, lauf[2].protokoll) == []


def _erste(protokoll, art, ab=0):
    return next(i for i, z in enumerate(protokoll) if z[1] == art and i >= ab)


def test_doppelt_belegte_zelle(lauf):
    p = list(lauf[2].protokoll)
    i = _erste(p, "fahrt", 300)
    andere = next(z for z in p[:i][::-1] if z[1] in ("fahrt", "ausfahrt") and z[2] != p[i][2])
    p.insert(i + 1, (p[i][0], "ausfahrt", andere[2], p[i][3]))
    assert any("doppelt belegt" in m or "fährt aus" in m for m in pruefe(lauf, p))


def test_zu_frueh_verlassen(lauf):
    p = list(lauf[2].protokoll)
    i = _erste(p, "fahrt", 100)
    nr = p[i][2]
    davor = next(j for j in range(i - 1, -1, -1) if p[j][1] in ("fahrt", "ausfahrt") and p[j][2] == nr)
    p[davor] = (p[i][0] - 1,) + p[davor][1:]
    assert any("zu früh" in m or "rückwärts" in m for m in pruefe(lauf, p))


def test_zu_viele_auf_den_plaetzen(lauf):
    assert any("Plätze an Station" in m for m in pruefe(lauf, lauf[2].protokoll, s=1))


def test_ladefolge_verletzt(lauf):
    p = list(lauf[2].protokoll)
    i = _erste(p, "uebergabe_start")
    p[i] = p[i][:4] + (p[i][4] + 1,)
    assert any("Ladefolge verletzt" in m for m in pruefe(lauf, p))


def test_falsche_geometrie_faellt_auf(lauf):
    assert pruefe(lauf, lauf[2].protokoll, zellenlaenge=10)


def test_doppelter_blockkran_und_falsche_dauer(lauf):
    p = list(lauf[2].protokoll)
    i = _erste(p, "kran_start", 200)
    t, art, nr, blk, frei_v, frei_k = p[i]
    p[i] = (t, art, nr, blk, frei_v + 1, frei_k + 1)
    assert any("Dauer" in m for m in pruefe(lauf, p))
    p = list(lauf[2].protokoll)
    p.insert(i + 1, p[i])
    assert any("doppelt belegt" in m for m in pruefe(lauf, p))


def test_uebergabe_ohne_platz(lauf):
    p = [z for z in lauf[2].protokoll]
    i = _erste(p, "uebergabe_start")
    nr = p[i][2]
    p = [z for j, z in enumerate(p) if not (j < i and z[1] in ("ankunft_platz", "platz") and z[2] == nr and z[3] < 3)]
    assert any("ohne Warteplatz" in m for m in pruefe(lauf, p))


@pytest.mark.parametrize("kw", [dict(n=12, voll="weiter"), dict(n=24, betrieb="loeschen", zelle=40), dict(n=12, gruppe=8),
                                dict(n=12, betrieb="loeschen", s=1, zelle=10), dict(n=6, seed=9)])
def test_weitere_laeufe_ohne_befund(kw):
    a = E.analyse(E.Settings(**kw))
    assert a.verletzungen == [] and len(a.ergebnis.protokoll) > 100


def test_gruener_pruefer_sagt_nichts_ueber_die_wirkung_einer_regel():
    """Die Gruppe g = 8 sieht für den Prüfer mit g = 8 sauber aus, und der Lauf mit g = 1 auch mit g = 8: Ob eine Regel wirkt, sieht er
    nicht. Dafür gibt es die Zweig-Tests."""
    s = E.Settings(n=12, seed=35)
    sim, e, _ = E.rechne(s, protokoll=True)
    assert P.pruefe(e.protokoll, q=3, b=4, je_bruecke=100, s=2, zellenlaenge=20, betrieb=K.LADEN, gruppe=8, n=12, auftraege=sim.a) == []

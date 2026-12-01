"""Die vorgerechnete Datei: vollständiges Raster, erste Läufe und ausgewählte Zellen neu gerechnet."""

import json
from dataclasses import replace

import pytest

import ring_kern as K
import vkl_blockierarten as B
import vkl_constants as C
import vkl_evaluation as E
from conftest import ROOT
from generate_precomputed import raster

DATEN = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))
RASTER = raster()


def test_raster_vollstaendig_und_meta():
    assert sorted(DATEN["ring"]) == sorted(RASTER)
    assert DATEN["meta"] == {"seeds": [1000, 1099], "laeufe_je_zelle": 100, "zellen": 126, "laeufe": 12600}
    assert C.MESS_SEEDS == tuple(range(1000, 1100))
    for z in DATEN["ring"].values():
        assert z["laeufe"] == 100 == z[K.FERTIG] + z[K.STILLSTAND] + z[K.KREISFAHRT] + z[K.ABBRUCH]


def _gleich(neu, alt):
    """Ganze Zahlen und Texte exakt, Gleitkommazahlen als enges Band (Mittelwerte)."""
    if isinstance(alt, float):
        assert neu == pytest.approx(alt, rel=1e-9)
    elif isinstance(alt, dict):
        assert set(neu) == set(alt)
        for k in alt:
            _gleich(neu[k], alt[k])
    elif isinstance(alt, (list, tuple)):
        assert len(neu) == len(alt)
        for a, b in zip(neu, alt):
            _gleich(a, b)
    else:
        assert neu == alt


@pytest.mark.parametrize("teil", range(4))
def test_erster_lauf_jeder_zelle_neu_gerechnet(teil):
    for name in sorted(RASTER)[teil::4]:
        s = replace(RASTER[name], seed=C.MESS_SEEDS[0])
        neu = E.kennzahlen(s)
        neu["n"], neu["s"] = s.n, s.s
        _gleich(neu, DATEN["ring"][name]["erster_lauf"])


@pytest.mark.parametrize("name", ["laden|n12|s2|warten|L0|z20|g1|spur", "laden|n9|s2|weiter|L0|z20|g1|spur"])
def test_ganze_zelle_neu_gerechnet(name):
    neu = json.loads(json.dumps(E.zelle(RASTER[name])))
    _gleich(neu, DATEN["ring"][name])


def test_blockierarten_b_stichprobe_neu():
    gespeichert = DATEN["blockierarten_b"]
    assert len(gespeichert) == 40
    punkte = list(B.gitter_b())
    for i in (0, 11, 17, 22, 33, 39):
        neu = B.punkt_b(*punkte[i])
        alt = gespeichert[i]
        assert (neu["stationen"], neu["puffer"], neu["muster"], neu["beste"]) == (alt["stationen"], alt["puffer"], alt["muster"], alt["beste"])
        for feld in ("verlust_bas_bbs", "verlust_bbs_bas", "verlust_bbs_rs"):
            assert neu[feld] == pytest.approx(alt[feld], abs=1e-6)

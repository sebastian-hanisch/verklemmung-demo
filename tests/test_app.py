"""AppTest: Standard, jedes Preset mit seinem Kriterium, jeder Regler an Minimum und Maximum, Worst Case, Experimente, Achsentypen."""

import json
import os
from dataclasses import replace

import pytest
from streamlit.testing.v1 import AppTest

import ring_kern as K
import vkl_constants as C
import vkl_evaluation as E
from conftest import ROOT

APP = str(ROOT / "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))


def start(params=None) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    for k, v in (params or {}).items():
        at.query_params[k] = v
    at.run()
    pruefe(at)
    return at


def pruefe(at):
    assert not at.exception, [str(e.value) for e in at.exception]
    assert not any("verletzt eine Annahme" in e.value or "Verletzungen im gezeigten Lauf" in e.value for e in at.error)


def metriken(at):
    return {m.label: m.value for m in at.metric}


def texte(at):
    return [el.value for art in (at.success, at.info, at.warning, at.error) for el in art]


def preset_einstellung(name, **abweichung):
    return E.wirksam(E.Settings(**{**C.PRESETS[name], **abweichung}))


def test_standard():
    at = start()
    m = metriken(at)
    assert m["Ausgang"] == "Stillstand" and m["Übergaben"] == "5 von 300" and m["Letzte Übergabe nach"] == "548 s"
    assert m["Fahrzeuge in Kernen"] == "6" and m["Wartend außerhalb des Kerns"] == "6" and m["Freie Spurzellen am Ende"] == "26 von 34"
    alles = " ".join(texte(at))
    assert "Stillstand: 2 getrennte Kerne" in alles and "Spätestens bei 290 s steht es fest" in alles
    assert "Wartekreis über 2 Brücken" not in alles


# ---------------------------------------------------------------------- Presets mit Kriterium


def kriterium(name, s):
    a = E.analyse(s)
    e, b = a.ergebnis, a.befund
    assert not a.verletzungen
    if name == "Der Ring steht":
        assert e.ausgang == K.STILLSTAND and b.kern_bruecken >= 1 and 1 <= e.uebergaben <= 11
    elif name == "Erst kurz vor Schluss":
        assert e.ausgang == K.STILLSTAND and e.uebergaben >= 280 and e.ueber_s_nach_vergabeende is True
    elif name == "L = s: läuft durch, nur 6 arbeiten":
        assert e.ausgang == K.FERTIG and e.uebergaben == 300 and e.max_unterwegs <= 2
        ref = E.kennzahlen(replace(s, n=6, grenze=0))
        assert ref["ausgang"] == K.FERTIG and abs(a.rate / ref["rate"] - 1) <= 0.02
    elif name == "Ein Auftrag zu viel":
        assert e.ausgang == K.STILLSTAND
    elif name == "Es fährt noch, nichts geht voran":
        uebergaben, wechsel = E.letzte_stunde(a)
        assert e.ausgang == K.KREISFAHRT and uebergaben == 0 and wechsel > 0
        assert any(v.zelle is not None and v.wartet is None for v in a.sim.fahrzeuge)
    elif name == "Ring zu kurz":
        assert e.ausgang == K.STILLSTAND and b.auf_spur == b.zellen == 18 and b.kern_bruecken == 0
    else:
        raise AssertionError(f"Preset ohne Kriterium: {name}")
    return a


ERWARTET = {
    "Der Ring steht": ("Stillstand", "5 von 300", "2 getrennte Kerne"),
    "Erst kurz vor Schluss": ("Stillstand", "297 von 300", "Wartekreis über eine Brücke"),
    "L = s: läuft durch, nur 6 arbeiten": ("läuft durch", "300 von 300", "Läuft durch"),
    "Ein Auftrag zu viel": ("Stillstand", "77 von 300", "Wartekreis über eine Brücke"),
    "Es fährt noch, nichts geht voran": ("ausweglose Kreisfahrt", "45 von 300", "Ausweglose Kreisfahrt"),
    "Ring zu kurz": ("Stillstand", "74 von 300", "Ring voll"),
}


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_mit_kriterium_und_anzeige(name):
    a = kriterium(name, preset_einstellung(name))
    at = start()
    at.sidebar.button(key=f"preset_{name}").click().run()
    pruefe(at)
    m = metriken(at)
    ausgang, uebergaben, verdikt = ERWARTET[name]
    assert (m["Ausgang"], m["Übergaben"]) == (ausgang, uebergaben)
    assert E.AUSGANG_NAMEN[a.ergebnis.ausgang] == ausgang
    assert any(verdikt in t for t in texte(at))


def test_vergleich_mit_q_mal_l_fahrzeugen_wird_angezeigt():
    at = start()
    at.sidebar.button(key="preset_L = s: läuft durch, nur 6 arbeiten").click().run()
    md = [m.value for m in at.markdown]
    assert any("N = 6 Fahrzeugen und ohne Grenze: **läuft durch**" in t and "(+0,0 %)" in t for t in md)
    assert any("Mit L ≤ s kann keine Brücke für immer zufallen" in t for t in md)


# ---------------------------------------------------------------------- Regler an den Rändern

SEITENLEISTE = [("slider", "n_slider", 1, 24), ("slider", "s_slider", 1, 4), ("radio", "betrieb_radio", "laden", "loeschen"),
                ("radio", "voll_radio", "warten", "weiter"), ("selectbox", "grenze_select", 1, 8),
                ("selectbox", "zelle_select", 10, 40), ("selectbox", "gruppe_select", 1, 8), ("number_input", "seed_input", 0, 999999)]


@pytest.mark.parametrize("art,key,lo,hi", SEITENLEISTE, ids=[x[1] for x in SEITENLEISTE])
def test_jeder_regler_an_min_und_max(art, key, lo, hi):
    at = start()
    for wert in (lo, hi):
        getattr(at.sidebar, art)(key=key).set_value(wert).run()
        pruefe(at)


@pytest.mark.parametrize("params", [
    dict(n="1", s="1", zelle="10", g="1", L="1", seed="0"),
    dict(n="24", s="4", zelle="40", g="8", L="8", voll="weiter", seed="999999"),
    dict(n="24", s="4", zelle="40", betrieb="loeschen", voll="weiter"),
    dict(n="1", s="1", betrieb="loeschen"),
    dict(n="24", s="1", zelle="40", voll="weiter"),
])
def test_ecken_der_reglergrenzen(params):
    start(params)


def test_worst_case_am_reglermaximum():
    """Der längste Lauf im Reglerbereich: viele Fahrzeuge kreisen auf dem feinsten Ring."""
    start(dict(n="24", s="4", zelle="10", voll="weiter", g="8", seed="35"))


def test_permalink_begrenzt_und_ignoriert_unfug():
    at = start(dict(n="99", s="0", voll="fliegen", zelle="25", seed="abc"))
    assert at.sidebar.slider(key="n_slider").value == 24 and at.sidebar.slider(key="s_slider").value == 1
    assert at.sidebar.radio(key="voll_radio").value == "warten" and at.sidebar.selectbox(key="zelle_select").value == 20
    assert at.sidebar.number_input(key="seed_input").value == C.DEFAULT_SEED
    assert at.query_params["n"] == ["24"] or at.query_params["n"] == "24"


def test_zufalls_button():
    at = start()
    next(b for b in at.sidebar.button if b.label.startswith("🎲")).click().run()
    pruefe(at)


# ---------------------------------------------------------------------- Bedienelemente im Hauptteil


def test_zeitregler_am_anfang_und_in_der_mitte():
    at = start()
    regler = next(x for x in at.slider if x.label == "Zeitpunkt im Lauf (s)")
    ende = regler.value
    for t in (0, ende // 2, ende):
        next(x for x in at.slider if x.label == "Zeitpunkt im Lauf (s)").set_value(t).run()
        pruefe(at)


def test_abspielen():
    at = start()
    at.button(key="abspielen").click().run()
    pruefe(at)


def test_auswahlen_der_experimente_an_den_raendern():
    """Kleinste und größte Wahl je Auswahlfeld; die kleinste Zelle von Experiment 2 mit 4 Plätzen hat keinen Stillstand."""
    at = start()
    at.selectbox(key="e2_n").set_value(6).run()
    at.selectbox(key="e2_s").set_value(4).run()
    pruefe(at)
    assert any("keinen Stillstand" in t for t in texte(at))
    at.selectbox(key="e2_n").set_value(24)
    at.selectbox(key="e2_s").set_value(1)
    at.selectbox(key="e4_n").set_value(18)
    at.run()
    pruefe(at)
    at.selectbox(key="e4_n").set_value(9).run()
    pruefe(at)


@pytest.mark.parametrize("voll", ["warten", "weiter"])
def test_mini_ring_alle_auswahlen_und_schritte(voll):
    at = start()
    at.radio(key="mini_voll").set_value(voll).run()
    for grenze in (1, 2, 0):
        at.radio(key="mini_grenze").set_value(grenze).run()
        pruefe(at)
    regler = next(x for x in at.slider if x.label == "Schritt im gezeigten Weg")
    regler.set_value(regler.max).run()
    pruefe(at)


def test_gegenprobe_und_kettenprobe():
    at = start()
    at.toggle(key="gegenprobe_schalter").set_value(True).run()
    pruefe(at)
    assert any("im zeitlosen Modell erlaubt" in t.value and "keinen Schritt mehr" in t.value for t in at.success)
    at.button(key="ketten_knopf").click().run()
    pruefe(at)
    assert any("innerhalb von 3 Standardfehlern" in t.value for t in at.success)


def test_gegenprobe_bei_kreisfahrt():
    at = start()
    at.sidebar.button(key="preset_Es fährt noch, nichts geht voran").click().run()
    at.toggle(key="gegenprobe_schalter").set_value(True).run()
    pruefe(at)
    assert any("im zeitlosen Modell erlaubt" in t.value and "möglich" in t.value for t in at.success)


# ---------------------------------------------------------------------- Diagramme


def test_kategorienachsen_und_legenden():
    at = start()
    spezifikationen = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    mit_titel = [s for s in spezifikationen if s["layout"].get("xaxis", {}).get("title", {}).get("text")]
    assert len(mit_titel) == 6                      # Experimente 1 bis 5 und die Blockierarten
    for s in mit_titel:
        assert s["layout"]["xaxis"]["type"] == "category", s["layout"]["xaxis"]["title"]
        assert s["layout"]["legend"]["yref"] == "container" and s["layout"]["legend"]["yanchor"] == "top"
        assert s["layout"]["margin"]["t"] >= 70
        for achse in ("xaxis", "yaxis"):
            assert len(s["layout"][achse]["title"]["text"]) <= 24, s["layout"][achse]["title"]["text"]
    for s in spezifikationen:
        assert s["layout"]["xaxis"]["fixedrange"] and s["layout"]["yaxis"]["fixedrange"]


def test_wartegraph_und_ring_werden_gezeichnet():
    at = start()
    assert len(at.get("plotly_chart")) == 9         # Ring, Wartegraph, E1 bis E5, Mini-Ring, Blockierarten
    assert any("Wartegraph am Ende" in m.value for m in at.markdown)

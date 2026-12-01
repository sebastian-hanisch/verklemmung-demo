"""Presets: vollständig, innerhalb der Reglergrenzen, Standard-Preset gleich Standardeinstellung, verschieden, mit Hilfetext."""

import pytest

import vkl_constants as C
import vkl_presets as P


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_vollstaendig_und_in_den_grenzen(name):
    preset = C.PRESETS[name]
    assert set(preset) == set(P.PRESET_KEYS)
    for key, state_key in P.PRESET_KEYS.items():
        spec, wert = P.SETTING_SPECS[state_key], preset[key]
        assert P.gueltig(spec, wert) == wert, (key, wert)


def test_erstes_preset_ist_die_standardeinstellung():
    erstes = C.PRESETS[next(iter(C.PRESETS))]
    assert {P.PRESET_KEYS[k]: v for k, v in erstes.items()} == {k: s.default for k, s in P.SETTING_SPECS.items()}


def test_presets_sind_verschieden_und_haben_hilfetexte():
    assert len({tuple(sorted(p.items())) for p in C.PRESETS.values()}) == len(C.PRESETS) == 6
    assert set(C.PRESET_HELP) == set(C.PRESETS) and all(C.PRESET_HELP.values())


def test_einpassen_der_adresszeile():
    n = P.SETTING_SPECS["n_slider"]
    assert (P.gueltig(n, "99"), P.gueltig(n, "-3"), P.gueltig(n, "x")) == (24, 1, None)
    z = P.SETTING_SPECS["zelle_select"]
    assert (P.gueltig(z, "40"), P.gueltig(z, "25")) == (40, None)
    assert P.gueltig(P.SETTING_SPECS["voll_radio"], "weiter") == "weiter"


def test_nur_laden_regler_haben_einen_aufbewahrungsschluessel():
    assert set(P.NUR_LADEN) == {"grenze_select", "gruppe_select"}

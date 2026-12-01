"""Ausgeblendete Regler (Auftragsgrenze und Spielraum gibt es nur beim Laden): Nach dem Wiedereinblenden zeigt der Regler den Wert,
mit dem die App rechnet."""

from streamlit.testing.v1 import AppTest

from conftest import ROOT

APP = str(ROOT / "app.py")


def start():
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception
    return at


def beschreibung(at):
    return next(c.value for c in at.caption if "Zufalls-Seed" in c.value and "Auftragsgrenze" in c.value)


def zurueck_zum_laden(at):
    at.sidebar.radio(key="betrieb_radio").set_value("loeschen").run()
    assert not at.exception
    assert not [w for w in at.sidebar.selectbox if w.key in ("grenze_select", "gruppe_select")]
    assert "Auftragsgrenze ohne, Spielraum g = 1" in beschreibung(at)
    at.sidebar.radio(key="betrieb_radio").set_value("laden").run()
    assert not at.exception


def test_werte_bleiben_ueber_das_ausblenden_erhalten():
    at = start()
    at.sidebar.selectbox(key="grenze_select").set_value(3).run()
    at.sidebar.selectbox(key="gruppe_select").set_value(4).run()
    zurueck_zum_laden(at)
    assert at.sidebar.selectbox(key="grenze_select").value == 3 and at.sidebar.selectbox(key="gruppe_select").value == 4
    assert "Auftragsgrenze 3, Spielraum g = 4" in beschreibung(at)


def test_preset_setzt_die_ausgeblendeten_werte_mit():
    at = start()
    at.sidebar.selectbox(key="grenze_select").set_value(5).run()
    at.sidebar.button(key="preset_Ring zu kurz").click().run()
    assert not at.exception
    zurueck_zum_laden(at)
    assert at.sidebar.selectbox(key="grenze_select").value == 0
    assert "Auftragsgrenze ohne, Spielraum g = 1" in beschreibung(at)


def test_preset_mit_grenze_zeigt_den_regler_richtig():
    at = start()
    at.sidebar.button(key="preset_Ein Auftrag zu viel").click().run()
    assert at.sidebar.selectbox(key="grenze_select").value == 3 and "Auftragsgrenze 3" in beschreibung(at)
    at.sidebar.button(key="preset_Der Ring steht").click().run()
    assert at.sidebar.selectbox(key="grenze_select").value == 0 and "Auftragsgrenze ohne" in beschreibung(at)


def test_permalink_mit_ausgeblendetem_wert():
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["betrieb"] = "loeschen"
    at.query_params["L"] = "2"
    at.run()
    assert not at.exception and "Auftragsgrenze ohne" in beschreibung(at)
    at.sidebar.radio(key="betrieb_radio").set_value("laden").run()
    assert at.sidebar.selectbox(key="grenze_select").value in (0, 2)
    wert = at.sidebar.selectbox(key="grenze_select").value
    assert ("Auftragsgrenze ohne" if wert == 0 else "Auftragsgrenze 2") in beschreibung(at)

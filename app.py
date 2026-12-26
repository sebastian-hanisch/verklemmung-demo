"""Verklemmung I – warum das System stehen bleibt - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Ein Umschlaghof mit Einbahnring: Containerbrücken, Fahrzeuge, Blockkräne, knappe Warteplätze. Gezeigt wird, wie der Stillstand entsteht,
was ihn von einer ausweglosen Kreisfahrt unterscheidet und ab wann der Ausgang feststeht. Aufbau nach DEMO-PLAYBOOK.md (§2).

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import json
import math
import time
from dataclasses import replace
from pathlib import Path

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import ring_kern as K
import vkl_blockierarten as B
import vkl_constants as C
import vkl_evaluation as E
import vkl_pdf_export
import vkl_uebersetzung as U
import vkl_visualization as V
import vkl_wartegraph as W
from generate_precomputed import schluessel
from vkl_layout import dunkles_design, kopf_css
from vkl_mini import mini_befund, schrittfolge
from vkl_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    merke_widget,
    randomize_seed,
    seed_widget,
    sidebar_presets,
    sync_query_params,
    wert,
)

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Verklemmung I – Sebastian Hanisch", layout="wide")
zahl, anzahl = E.zahl, E.anzahl


@st.cache_resource(show_spinner=False)       # wird nur gelesen; cache_data würde die Datei bei jedem Zugriff neu entpacken
def _vorgerechnet():
    return json.loads((Path(__file__).resolve().parent / "precomputed_sweep.json").read_text(encoding="utf-8"))


@st.cache_resource(show_spinner=False, max_entries=12)
def _analyse(s):
    return E.analyse(s)


@st.cache_data(show_spinner=False, max_entries=24)
def _vergleich_ohne_grenze(s):
    return E.kennzahlen(s)


@st.cache_resource(show_spinner=False, max_entries=12)
def _gegenprobe(s):
    a = _analyse(s)
    probe = U.uebersetze(a.sim.k, a.sim.a, a.ergebnis.protokoll, a.settings.voll, a.settings.grenze)
    return probe, probe.fehler is None and U.zaehler_passen(probe, a.sim)


@st.cache_resource(show_spinner=False, max_entries=12)
def _mini(regel, grenze):
    return mini_befund(regel, grenze)


@st.cache_data(show_spinner=False)
def _tabelle_a():
    return B.tabelle_a()


@st.cache_data(show_spinner=False)
def _simulationsprobe():
    return B.simulationsprobe([((2.0, 2.0, 2.0), (0, 0)), ((2.0, 2.0, 2.0), (1, 1)), ((2.5, 2.0, 2.0), (2, 0))], laeufe=10, auftraege=20_000)


def zelle(**kw):
    return _vorgerechnet()["ring"][schluessel(E.Settings(**kw))]


def sekunden(ticks):
    return ticks / K.TICKS_JE_S


def dauer_text(s):
    return f"{zahl(s, 0)} s ({zahl(s / 60, 1)} min)"


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in vkl_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("⛔ Verklemmung I – warum das System stehen bleibt")
st.markdown(
    """
Ein Fahrzeug **hält** einen Platz und **wartet** auf den nächsten. Warten Fahrzeuge so aufeinander, dass keines von ihnen je weiterkommen kann, bleiben sie für immer stehen. Diese Demo zeigt
an einem Umschlaghof mit **Einbahnring**, wie dieser **Stillstand** entsteht, was ihn von einer **ausweglosen Kreisfahrt** unterscheidet und dass der
Ausgang schon feststehen kann, während noch Brücken arbeiten. Alle Anlagenwerte sind **Annahmen**.

Weiter unten: der Abschnitt **🚧 Wo die Annahmen enden**, der Ausklapper **⚠️ Annahmen, Grenzen und bekannte Probleme** und die **📐 Mathematische Formulierung**.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/verklemmung-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Ein Fahrzeug hält einen Platz oder ein Stück Fahrspur besetzt und wartet auf das nächste. Eine **Verklemmung** entsteht, wenn Wartende so voneinander abhängen, dass ohne Eingriff keiner von ihnen mehr weiterkommt. Die Demo spielt das an einem angenommenen Umschlaghof mit Einbahnring durch, an dem die Containerbrücken in fester Folge laden.

Dabei trennt sie, wie ein Lauf unfertig bleiben kann. Beim **Stillstand** kann gar nichts mehr geschehen. Bei der **ausweglosen Kreisfahrt** wird noch gefahren, aber es folgt keine Übergabe mehr. Außerdem zeigt die Demo, wer auf wen wartet. Beim Beladen nennt sie zudem ein Zeichen, ab dem spätestens feststeht, dass der Lauf nicht mehr fertig wird: eine Containerbrücke, die für immer zu ist.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/verklemmung-erklaert.html)
        """
    )
# erklaerseite:einfach:end

with st.expander("So funktioniert Verklemmung", expanded=True):
    st.markdown(
        """
1. **Der Ring:** 3 Containerbrücken, 4 Stapelblöcke mit je einem Blockkran, eine Fahrspur in einer Richtung. Die Spur besteht aus Zellen für je ein
   Fahrzeug (kein Überholen). Neben der Spur hat jede Station *s* **Warteplätze**. Beim **Laden** holt ein Fahrzeug einen Container am Block, und die Brücke
   übernimmt in **fester Ladefolge** (Container 1, dann 2, …).
2. **Halten und warten:** Wer seine Station erreicht, braucht einen freien Warteplatz. Wer nicht weiterkann, hält seine Zelle oder seinen Platz fest.
3. **Wartegraph und Kern:** Jeder Wartende zeigt auf die, von denen **einer** ihn weiterbringen könnte. Ein **Kern** ist ein Teil, aus dem kein Pfeil
   hinausführt und in dem jeder jeden erreicht: Darin kann sich nie mehr etwas bewegen. Bei mehreren gleichen Plätzen reicht ein einzelner Wartekreis dafür
   nicht.
4. **Zwei Arten, nicht fertig zu werden:** Beim **Stillstand** ist die Ereignisliste leer, es kann nie wieder etwas geschehen. Bei der **ausweglosen
   Kreisfahrt** fahren Fahrzeuge weiter, aber jede Brücke mit offenen Containern ist nachweislich für immer zu. Beide werden getrennt erkannt und in den
   Tabellen getrennt ausgewiesen; „Läufe ohne Ende“ zählt alle nicht fertigen Läufe zusammen. Beendet nur eine Zeit- oder Schrittgrenze den Lauf, ist das ein **Abbruch ohne Befund**.
5. **Für immer zu** ist eine Brücke beim Laden, wenn alle *s* Plätze an ihr Fahrzeuge halten, die auf die Übergabe warten, und **keines** davon einen
   Container der laufenden Gruppe bringt (bei g = 1: den nächsten). Für g = 1: Ein Platz wird erst nach der Übergabe seines Fahrzeugs frei, und die kommt erst nach der des nächsten Containers, dessen Fahrzeug keinen
   Platz bekommt.
"""
    )
    st.markdown(
        """
| Auswahl | Bedeutung |
|---|---|
| **Laden** | Block zur Brücke; die Brücke übernimmt in fester Ladefolge. |
| **Löschen** | Brücke zum Block; die Brücke gibt dem Fahrzeug, das am längsten wartet, ihren nächsten Container. Keine Reihenfolge der Fahrzeuge. |
| **Volle Station: auf der Spur warten** | Das Fahrzeug bleibt in der Stationszelle, bis ein Platz frei wird; hinter ihm staut es sich. |
| **Volle Station: eine Runde weiterfahren** | Das Fahrzeug fährt weiter und versucht es nach einer Runde wieder. |
| **Auftragsgrenze L je Brücke** | Von jeder Brücke sind höchstens L Container gleichzeitig vergeben; übrige Fahrzeuge parken neben der Spur (nur Laden). |
| **Spielraum in der Ladefolge g** | Die Brücke darf innerhalb von Gruppen zu g Containern in beliebiger Reihenfolge laden (g = 1: feste Folge; nur Laden). |
| **Zellenlänge** | 10, 20 oder 40 m; sie bestimmt die Zahl der Zellen im Ring (66, 34 oder 18). |
"""
    )

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Einstellungen")
    st.markdown("**Flotte und Plätze**")
    n = st.slider("Fahrzeuge N", *bounds("n_slider"), key="n_slider")
    s_plaetze = st.slider("Warteplätze je Station s", *bounds("s_slider"), key="s_slider",
                          help="Plätze neben der Spur, an jeder Brücke und jedem Block.")
    st.markdown("**Betrieb**")
    betrieb = st.radio("Betrieb", list(C.BETRIEB_NAMEN), format_func=C.BETRIEB_NAMEN.get, key="betrieb_radio")
    voll = st.radio("Volle Station", list(C.VOLL_NAMEN), format_func=C.VOLL_NAMEN.get, key="voll_radio")
    if betrieb == "laden":
        seed_widget("grenze_select")
        st.selectbox("Auftragsgrenze L je Brücke", list(C.GRENZEN), format_func=lambda v: "ohne" if v == 0 else str(v), key="grenze_select")
        merke_widget("grenze_select")
        seed_widget("gruppe_select")
        st.selectbox("Spielraum in der Ladefolge g", list(C.GRUPPEN), format_func=str, key="gruppe_select")
        merke_widget("gruppe_select")
    else:
        st.caption("Auftragsgrenze und Spielraum in der Ladefolge gibt es nur beim Laden.")
    st.markdown("**Ring**")
    zellenlaenge = st.selectbox("Zellenlänge", list(C.ZELLENLAENGEN), format_func=lambda v: f"{v} m", key="zelle_select")
    st.markdown("**Lauf**")
    seed = st.number_input("Zufalls-Seed", *bounds("seed_input"), key="seed_input", step=1)
    st.button("🎲 Neue Aufträge generieren", width="stretch", on_click=randomize_seed)

grenze, gruppe = int(wert("grenze_select")), int(wert("gruppe_select"))
sync_query_params({"n_slider": int(n), "s_slider": int(s_plaetze), "betrieb_radio": betrieb, "voll_radio": voll, "grenze_select": grenze,
                   "zelle_select": int(zellenlaenge), "gruppe_select": gruppe, "seed_input": int(seed)})

settings = E.wirksam(E.Settings(n=int(n), s=int(s_plaetze), betrieb=betrieb, voll=voll, grenze=grenze, zelle=int(zellenlaenge),
                                gruppe=gruppe, seed=int(seed)))
kennung = "_".join(str(x) for x in (settings.n, settings.s, settings.betrieb, settings.voll, settings.grenze, settings.zelle,
                                    settings.gruppe, settings.seed))

with st.spinner("Der Lauf wird gerechnet …"):
    a = _analyse(settings)
e, bef, sim = a.ergebnis, a.befund, a.sim
geo = sim.geo
namen = {v.nr: (v.bruecke, v.container) for v in sim.fahrzeuge}
kern_fahrzeuge = {k[1] for k in bef.kern if k[0] == "F"}
kern_bruecken = sorted(k[1] for k in bef.kern if k[0] == "B")
kreis = W.kurzester_wartekreis(bef.kanten, bef.kern)
uebergaben_letzte, wechsel_letzte = E.letzte_stunde(a)

if a.verletzungen:
    st.error("Das Protokoll dieses Laufs verletzt eine Annahme: " + "; ".join(a.verletzungen[:3]) + ". Die Zahlen unten sind nicht verlässlich.")

tab_ring, tab_arten = st.tabs(["🚚 Der Ring", "🧱 Blockierarten"])

with tab_ring:
    # --- Hauptansicht ----------------------------------------------------------------------------------------------------------------------
    st.markdown("## 🔁 Der gezeigte Lauf")
    st.caption(f"{C.BETRIEB_NAMEN[settings.betrieb].split(' (')[0]}, {anzahl(settings.n, 'Fahrzeug', 'Fahrzeuge')}, "
               f"{anzahl(settings.s, 'Warteplatz', 'Warteplätze')} je Station, Ring aus {geo.zellen} Zellen zu {settings.zelle} m, an voller Station "
               f"{C.VOLL_NAMEN[settings.voll]}, Auftragsgrenze {'ohne' if not settings.grenze else settings.grenze}, Spielraum g = {settings.gruppe}, "
               f"Zufalls-Seed {settings.seed}. 3 Brücken zu je 100 Containern.")
    m1, m2, m3 = st.columns(3)
    m1.metric("Ausgang", E.AUSGANG_NAMEN[e.ausgang])
    m2.metric("Übergaben", f"{zahl(e.uebergaben, 0)} von {zahl(e.gesamt, 0)}")
    m3.metric("Letzte Übergabe nach", f"{zahl(sekunden(e.letzte_uebergabe), 0)} s")
    m4, m5, m6 = st.columns(3)
    m4.metric("Fahrzeuge in Kernen" if len(bef.kerne) > 1 else "Fahrzeuge im Kern", zahl(bef.kern_fahrzeuge, 0))
    m5.metric("Wartend außerhalb des Kerns", zahl(bef.dahinter, 0))
    m6.metric("Freie Spurzellen am Ende", f"{bef.freie_zellen} von {bef.zellen}")

    ende_s = math.ceil(sekunden(e.ende_ticks))
    zeitpunkt = st.slider("Zeitpunkt im Lauf (s)", 0, ende_s, ende_s, key=f"zeit_{kennung}")
    spielen = st.button("▶ Abspielen (200 s Modellzeit)", key="abspielen")
    bild = st.empty()
    unter_bild = st.empty()

    def zeige(t_s, schluessel_bild):
        ticks = e.ende_ticks if t_s >= ende_s else int(t_s * K.TICKS_JE_S)
        fz, uebergeben, zu = V.zustand_bei(e.protokoll, ticks, settings.n, sim.k.q, sim.k.b)
        am_ende = ticks >= e.ende_ticks
        fig = V.build_ring(geo, sim.k.q, sim.k.b, settings.s, fz, uebergeben, zu, kern_fahrzeuge if am_ende else (),
                           titel=f"t = {zahl(t_s, 0)} s")
        bild.plotly_chart(fig, width="stretch", key=schluessel_bild)
        weg = sum(v["ort"][0] == "weg" for v in fz)
        unter_bild.caption(f"Fahrtrichtung im Uhrzeigersinn. Zahl im Kreis: Fahrzeugnummer, Farbe: Brücke seines Auftrags (mit dem Zeiger darauf: Container "
                           f"und Ziel). Ausgeschieden und nicht gezeichnet: {weg}. Innen neben dem Ring: Fahrzeuge ohne Warteplatz neben der Spur."
                           + (" Violett umrandet: Fahrzeuge im Kern." if am_ende and kern_fahrzeuge else ""))

    if spielen:
        anfang = zeitpunkt if zeitpunkt < ende_s else max(0, ende_s - 200)
        for bildnr in range(41):
            zeige(min(ende_s, anfang + 5 * bildnr), f"ring_bild_{bildnr}")
            time.sleep(0.15)
    else:
        zeige(zeitpunkt, "ring_chart")

    marken = []
    if e.zu_ticks is not None:
        marken.append(f"erste Brücke für immer zu (B{e.zu_bruecke + 1}) bei {zahl(sekunden(e.zu_ticks), 0)} s")
    if a.kern_ticks is not None:
        marken.append(f"erster Kern bei {zahl(sekunden(a.kern_ticks), 0)} s")
    marken.append(f"letzte Übergabe bei {zahl(sekunden(e.letzte_uebergabe), 0)} s")
    marken.append(f"Ende der Rechnung bei {zahl(sekunden(e.ende_ticks), 0)} s")
    st.caption("Zeitpunkte dieses Laufs: " + "; ".join(marken) + ".")

    pdf = vkl_pdf_export.bericht(
        "Verklemmung I - gezeigter Lauf",
        [("Betrieb", C.BETRIEB_NAMEN[settings.betrieb]), ("Fahrzeuge", settings.n), ("Warteplätze je Station", settings.s),
         ("Volle Station", C.VOLL_NAMEN[settings.voll]), ("Auftragsgrenze L", settings.grenze or "ohne"), ("Spielraum g", settings.gruppe),
         ("Zellenlänge", f"{settings.zelle} m"), ("Zufalls-Seed", settings.seed)],
        [("Ausgang", E.AUSGANG_NAMEN[e.ausgang]), ("Übergaben", f"{e.uebergaben} von {e.gesamt}"),
         ("Letzte Übergabe nach", f"{zahl(sekunden(e.letzte_uebergabe), 0)} s"), ("Fahrzeuge im Kern", bef.kern_fahrzeuge),
         ("Brücken im Kern", bef.kern_bruecken), ("Wartend außerhalb des Kerns", bef.dahinter),
         ("Freie Spurzellen", f"{bef.freie_zellen} von {bef.zellen}")],
        marken)
    st.download_button("📄 Bericht als PDF", data=pdf, file_name="verklemmung_lauf.pdf", mime="application/pdf", key="pdf_knopf")

    if bef.kanten:
        st.markdown("### Wartegraph am Ende der Rechnung")
        st.caption("Pfeil: „wartet auf“. Quadrate: Brücken, Kreise: Fahrzeuge mit ihrem Auftrag. Kräftig: der Kern; blass: wer nur dahinter wartet"
                   + ((". Dick: der kürzeste Wartekreis (in einem der Kerne)." if len(bef.kerne) > 1 else ". Dick: der kürzeste Wartekreis im Kern.") if kreis else ".")
                   + (f" Hier sind es {len(bef.kerne)} getrennte Kerne." if len(bef.kerne) > 1 else ""))
        st.plotly_chart(V.build_wartegraph(bef.kanten, bef.kern, kreis, namen), width="stretch", key="wartegraph_chart")
        if not bef.kern:
            st.caption("Hier gibt es keinen Kern: Die Wartebeziehungen enden bei Fahrzeugen, die fahren.")

    # --- Kernfrage ---------------------------------------------------------------------------------------------------------------------------
    st.markdown("## ❓ Warum steht es – und ab wann steht das fest?")
    art, text = E.verdict_ausgang(e.ausgang, uebergaben=e.uebergaben, gesamt=e.gesamt, rate=a.rate, kern_fahrzeuge=bef.kern_fahrzeuge,
                                  kern_brueckennummern=kern_bruecken, freie_zellen=bef.freie_zellen, zellen=bef.zellen, dahinter=bef.dahinter,
                                  geschlossen=e.geschlossen, letzte_s=sekunden(e.letzte_uebergabe), wechsel=wechsel_letzte,
                                  einzelkerne=[(sum(k[0] == "F" for k in menge), tuple(sorted(k[1] for k in menge if k[0] == "B"))) for menge in bef.kerne])
    getattr(st, art)(text)
    art, text = E.verdict_entschieden(e.ausgang, None if e.zu_ticks is None else sekunden(e.zu_ticks), e.zu_bruecke, e.uebergaben_bei_zu,
                                      e.uebergaben, None if a.kern_ticks is None else sekunden(a.kern_ticks), sekunden(e.ende_ticks))
    getattr(st, art)(text)
    if settings.grenze:
        arbeitend = min(settings.n, sim.k.q * settings.grenze)
        st.markdown(f"**Auftragsgrenze L = {settings.grenze}:** Höchstens 3 · {settings.grenze} = {3 * settings.grenze} Fahrzeuge haben gleichzeitig einen "
                    f"Auftrag (hier höchstens {arbeitend}). " + (
                        "Mit L ≤ s kann keine Brücke für immer zufallen: Dafür müssten s Fahrzeuge mit späteren Containern auf den Plätzen stehen und der "
                        "nächste Container zusätzlich unterwegs sein, also s + 1 Container einer Brücke." if settings.grenze <= settings.s else
                        "Mit L > s (und mehr als s Fahrzeugen) ist das möglich."))
        if settings.n > 3 * settings.grenze:
            klein = _vergleich_ohne_grenze(replace(settings, n=3 * settings.grenze, grenze=0))
            teil = f"Zum Vergleich derselbe Zufalls-Seed mit N = {3 * settings.grenze} Fahrzeugen und ohne Grenze: **{E.AUSGANG_NAMEN[klein['ausgang']]}**"
            if klein["rate"] and a.rate:
                teil += (f", {zahl(klein['rate'])} Container je Stunde gegen {zahl(a.rate)} im gezeigten Lauf "
                         f"({zahl(100 * (a.rate / klein['rate'] - 1), 1, True)} %)")
            st.markdown(teil + ".")

    if e.ausgang != K.FERTIG:
        wartende = [v for v in sim.fahrzeuge if W.ziele_fahrzeug(sim, v)]
        haelt = sum(v.zelle is not None or v.platz is not None for v in wartende)
        if kreis:
            kreistext = " → ".join(V.knotenname(namen, k) for k in kreis + [kreis[0]])
            vier = f"Ja, etwa mit {anzahl(len(kreis), 'Knoten', 'Knoten')}: {kreistext}"
        elif e.ausgang == K.KREISFAHRT:
            vier = "Nein: Im Wartegraph gibt es keinen Kreis. Die Fahrzeuge, die gebraucht würden, fahren im Kreis um den Ring."
        else:
            vier = "Am Ende dieses Laufs gibt es keinen Wartekreis."
        st.markdown("**Die vier Bedingungen nach Coffman, Elphick und Shoshani am gezeigten Lauf** (jede ist für eine Verklemmung notwendig):")
        st.markdown(f"""
| Bedingung | Am Ende dieses Laufs |
|---|---|
| Gegenseitiger Ausschluss | Durch das Modell: eine Zelle für ein Fahrzeug, je Station höchstens {settings.s} {'Fahrzeug' if settings.s == 1 else 'Fahrzeuge'} auf Plätzen. |
| Halten und Warten | {haelt} von {len(wartende)} wartenden Fahrzeugen halten dabei eine Zelle oder einen Platz. |
| Keine Verdrängung | Durch das Modell: Niemand wird von seiner Zelle oder seinem Platz genommen. |
| Wartekreis | {vier} |
""")
        if settings.s > 1:
            st.markdown(f"Bei {settings.s} Plätzen je Station **reicht ein Wartekreis allein nicht**: Ein Fahrzeug außerhalb des Kreises, das denselben "
                        "Platz belegt, könnte ihn noch freigeben. Maßgeblich ist der **Kern**.")

    st.markdown("---")

    # --- Experiment 1 --------------------------------------------------------------------------------------------------------------------------
    meta = _vorgerechnet()["meta"]
    vorkopf = (f"Vorgerechnet über dieselben {meta['laeufe_je_zelle']} Zufalls-Seeds ({meta['seeds'][0]} bis {meta['seeds'][1]}) je Zelle; "
               "Zahlen sind Läufe.")
    st.subheader("🔬 Experiment 1: Flotte und Warteplätze – Stillstand und Kreisfahrt getrennt")
    st.caption(vorkopf + " Laden, 20-m-Zellen, ohne Auftragsgrenze, g = 1. Die Einstellungen der Seitenleiste ändern diese Experimente nicht.")
    e1 = {voll_k: {(nn, ss): zelle(n=nn, s=ss, voll=voll_k) for nn in C.FLOTTEN for ss in C.PLATZZAHLEN} for voll_k in C.VOLL_NAMEN}
    spalten = st.columns(2)
    for spalte, voll_k in zip(spalten, C.VOLL_NAMEN):
        with spalte:
            st.markdown(f"**Volle Station: {C.VOLL_NAMEN[voll_k]}** (Stillstand / Kreisfahrt / Abbruch)")
            st.dataframe([{"N": str(nn), **{f"s = {ss}": f"{e1[voll_k][nn, ss][K.STILLSTAND]} / {e1[voll_k][nn, ss][K.KREISFAHRT]} / "
                                                          f"{e1[voll_k][nn, ss][K.ABBRUCH]}" for ss in C.PLATZZAHLEN}} for nn in C.FLOTTEN],
                         hide_index=True, width="stretch")
    reihen = []
    for voll_k, strich, kurz in (("warten", "solid", "Warten"), ("weiter", "dot", "Weiterfahren")):
        for i, ss in enumerate(C.PLATZZAHLEN):
            reihen.append((f"{kurz}, s = {ss}", [str(nn) for nn in C.FLOTTEN], [E.nicht_fertig(e1[voll_k][nn, ss]) for nn in C.FLOTTEN],
                           V.FARBEN_VARIANTEN[i], strich))
    st.plotly_chart(V.build_ohne_ende(reihen, "Fahrzeuge N", "ohne Ende (von 100)"), width="stretch", key="e1_chart")
    art, text = E.verdict_flotte(e1["warten"], e1["weiter"])
    getattr(st, art)(text)
    st.markdown(E.text_ausnahmen_flotte(e1))

    # --- Experiment 2 --------------------------------------------------------------------------------------------------------------------------
    st.subheader("🔬 Experiment 2: Woraus der Stillstand besteht und wann er kommt")
    st.caption(vorkopf + " Laden, auf der Spur warten, 20-m-Zellen.")
    c1, c2 = st.columns(2)
    e2n = c1.selectbox("Flotte in Experiment 2", list(C.FLOTTEN), index=C.FLOTTEN.index(12), key="e2_n")
    e2s = c2.selectbox("Warteplätze in Experiment 2", list(C.PLATZZAHLEN), index=1, key="e2_s")
    z2 = zelle(n=e2n, s=e2s)
    if z2[K.STILLSTAND]:
        st.plotly_chart(V.build_kern(z2["kern_paare"], ""), width="stretch", key="e2_chart")
    art, text = E.verdict_kern(z2, e2s)
    getattr(st, art)(text)
    if E.nicht_fertig(z2):
        def spanne_text(sp, stellen=0, einheit=""):
            return "–" if sp is None else f"{zahl(sp[0], stellen)}{einheit} (10 %: {zahl(sp[1], stellen)}, 90 %: {zahl(sp[2], stellen)})"

        st.dataframe([
            {"Größe (über die Läufe ohne Ende)": "Übergaben, bis die erste Brücke für immer zu ist", "Median (10 % und 90 %)": spanne_text(z2["zu_uebergaben"])},
            {"Größe (über die Läufe ohne Ende)": "Übergaben, die danach noch folgen", "Median (10 % und 90 %)": spanne_text(z2["nach_zu"])},
            {"Größe (über die Läufe ohne Ende)": "Zeit nach dem Zufallen, in der noch übergeben wird", "Median (10 % und 90 %)": spanne_text(z2["zeit_nach_zu_s"], 0, " s")},
            {"Größe (über die Läufe ohne Ende)": "Zeit vom ersten Kern bis zum Ende aller Ereignisse", "Median (10 % und 90 %)": spanne_text(z2["kern_vor_ende_s"], 0, " s")},
        ], hide_index=True, width="stretch")
        st.markdown(f"In {z2['ueber_s']} von {E.nicht_fertig(z2)} Läufen ohne Ende waren an einer Brücke mehr als s = {e2s} Container gleichzeitig "
                    f"unterwegs; in {z2['ueber_s_nach_vergabeende']} davon erstmals, nachdem eine Brücke schon alle Container vergeben hatte. Ohne eine "
                    f"zugefallene Brücke: {anzahl(z2['ohne_zu'], 'Lauf', 'Läufe')}.")

    # --- Experiment 3 --------------------------------------------------------------------------------------------------------------------------
    st.subheader("🔬 Experiment 3: Auftragsgrenze L = s gegen L = s + 1 – und was L = s kostet")
    st.caption(vorkopf + " Laden, 2 Plätze, auf der Spur warten, 20-m-Zellen. Vergleichsring ohne Kapazitätsgrenze: keine Zellenbelegung, beliebig "
               "viele Plätze, sonst gleich.")
    flotten = C.FLOTTEN_DURCHSATZ
    z_l2 = {nn: zelle(n=nn, grenze=2) for nn in flotten}
    z_l3 = {nn: zelle(n=nn, grenze=3) for nn in flotten}
    z_0 = {nn: zelle(n=nn) for nn in flotten}
    z_frei = {nn: zelle(n=nn, s=K.UNBEGRENZT, spur_begrenzt=False) for nn in flotten}
    st.plotly_chart(V.build_durchsatz([
        ("ohne Kapazitätsgrenze", flotten, [z_frei[nn]["rate"] for nn in flotten], V.FARBEN_VARIANTEN[0], "dash"),
        ("L = 2", flotten, [z_l2[nn]["rate"] for nn in flotten], V.FARBEN_VARIANTEN[2], "solid")]), width="stretch", key="e3_chart")
    st.dataframe([{
        "N": str(nn), "ohne Grenze: ohne Ende": E.nicht_fertig(z_0[nn]), "L = 2: ohne Ende": E.nicht_fertig(z_l2[nn]),
        "L = 3: ohne Ende": E.nicht_fertig(z_l3[nn]), "L = 2: Fahrzeuge mit Auftrag höchstens": min(nn, 6),
        "L = 2: Container je Stunde": zahl(z_l2[nn]["rate"]), "ohne Kapazitätsgrenze": zahl(z_frei[nn]["rate"]),
        "Verlust mit L = 2": f"{zahl(E.verlust_prozent(z_l2[nn]['rate'], z_frei[nn]['rate']))} %"} for nn in flotten],
        hide_index=True, width="stretch")
    art, text = E.verdict_grenze(z_l2, z_l3, 2)
    getattr(st, art)(text)
    st.markdown("Mit L = 2 arbeiten ab N = 6 immer dieselben 6 Fahrzeuge; die übrigen parken. In den geprüften Läufen ist es **Zug um Zug derselbe Lauf** "
                "(gleiche Fertigzeiten), nur mit geparkten Fahrzeugen daneben. Ebenso ab N = 9 mit L = 3. Die gleichen Zahlen ab dieser Flotte sind deshalb "
                "**kein** mehrfacher Beleg. Dass bei L = s keine Brücke zufallen kann, ist Abzählen; gemessen sind Häufigkeit und Preis.")

    # --- Experiment 4 --------------------------------------------------------------------------------------------------------------------------
    st.subheader("🔬 Experiment 4: Spielraum in der Ladefolge")
    st.caption(vorkopf + " Laden, 2 Plätze, auf der Spur warten, 20-m-Zellen, ohne Auftragsgrenze.")
    e4 = {nn: {g: zelle(n=nn, gruppe=g) for g in C.GRUPPEN} for nn in (9, 12, 18)}
    st.plotly_chart(V.build_ohne_ende([(f"N = {nn}", [str(g) for g in C.GRUPPEN], [E.nicht_fertig(e4[nn][g]) for g in C.GRUPPEN],
                                        V.FARBEN_VARIANTEN[i], "solid") for i, nn in enumerate(e4)],
                                      "Spielraum g", "ohne Ende (von 100)"), width="stretch", key="e4_chart")
    e4n = st.selectbox("Flotte für das Verdikt in Experiment 4", list(e4), index=1, key="e4_n")
    art, text = E.verdict_spielraum(e4[e4n])
    getattr(st, art)(text)

    # --- Experiment 5 --------------------------------------------------------------------------------------------------------------------------
    st.subheader("🔬 Experiment 5: Rückstau beim Löschen – und der Ring, der zu kurz ist")
    st.caption(vorkopf + " Löschen (keine Ladefolge), auf der Spur warten. Verlust an Durchsatz gegen den Vergleichsring ohne Kapazitätsgrenze mit "
               "derselben Zellenlänge, aus den Mittelwerten der Läufe, die zu Ende kamen.")
    varianten = [("1 Platz", dict(s=1)), ("2 Plätze", dict(s=2)), ("4 Plätze", dict(s=4)), ("unbegrenzt viele Plätze", dict(s=K.UNBEGRENZT))]
    ref = {zl: {nn: zelle(n=nn, s=K.UNBEGRENZT, betrieb="loeschen", zelle=zl, spur_begrenzt=False) for nn in C.FLOTTEN} for zl in C.ZELLENLAENGEN}
    verluste, stillstaende = {}, {}
    for name, kw in varianten:
        zs = {nn: zelle(n=nn, betrieb="loeschen", **kw) for nn in C.FLOTTEN}
        verluste[name] = {nn: E.verlust_prozent(zs[nn]["rate"], ref[20][nn]["rate"]) for nn in C.FLOTTEN}
        stillstaende[name] = sum(E.nicht_fertig(zs[nn]) for nn in C.FLOTTEN)
    st.plotly_chart(V.build_verlust([(name, list(C.FLOTTEN), [verluste[name][nn] for nn in C.FLOTTEN]) for name, _ in varianten]),
                    width="stretch", key="e5_chart")
    art, text = E.verdict_rueckstau(verluste, stillstaende)
    getattr(st, art)(text)
    unbegrenzt = [E.verlust_prozent(zelle(n=nn, s=K.UNBEGRENZT, betrieb="loeschen", zelle=zl)["rate"], ref[zl][nn]["rate"])
                  for zl in C.ZELLENLAENGEN for nn in C.FLOTTEN]
    st.markdown(f"Mit unbegrenzt vielen Plätzen, aber weiterhin einem Fahrzeug je Zelle, ist der größte Verlust bei 10, 20 und 40 m und allen fünf "
                f"Flotten **{zahl(max(unbegrenzt), 2)} %**. Gemessen ist der Rückstau nur beim Löschen: Beim Laden käme die Ladefolge hinzu.")
    st.markdown("**Ring zu kurz** (2 Plätze): Bei 40-m-Zellen hat der Ring nur 18 Zellen.")
    kurz = [(zl, nn, K.ring_geometrie(3, 4, zl).zellen, zelle(n=nn, betrieb="loeschen", zelle=zl)) for zl, nn in C.RING_KURZ]
    st.dataframe([{"Zellen": f"{zellen_k} ({zl} m)", "N": nn, "Stillstände (von 100)": z[K.STILLSTAND], "davon Spur voll": z["spur_voll"],
                   "davon ohne Brücke im Kern": dict(z["kern_bruecken"]).get(0, 0)} for zl, nn, zellen_k, z in kurz],
                 hide_index=True, width="stretch")
    art, text = E.verdict_ring_kurz(kurz)
    getattr(st, art)(text)
    st.caption("Ein Stillstand mit voller Spur braucht mindestens so viele Fahrzeuge wie Zellen; das ist Abzählen. Beim Löschen braucht er außerdem einen Kern, "
               "der rund um den Ring reicht; beim Laden nicht: Dort kann ein kleiner Kern an einer Brücke den vollen Ring aufstauen.")

    # --- Experiment 6 --------------------------------------------------------------------------------------------------------------------------
    st.subheader("🔬 Experiment 6: Entschieden, bevor man es sieht")
    st.markdown("**Am Ring** (Laden, 20-m-Zellen, 2 Plätze, ohne Auftragsgrenze; Mediane über die Läufe ohne Ende): Ab dem Moment, in dem eine Brücke "
                "für immer zu ist, steht fest, dass der Lauf nie fertig wird. Andere Brücken können danach noch arbeiten.")
    tab6 = []
    for voll_k in C.VOLL_NAMEN:
        for nn in C.FLOTTEN:
            z = e1[voll_k][nn, 2]
            if not E.nicht_fertig(z):
                continue
            tab6.append({"Volle Station": C.VOLL_NAMEN[voll_k], "N": nn, "Läufe ohne Ende": E.nicht_fertig(z),
                         "Übergaben bis zum Zufallen": zahl(z["zu_uebergaben"][0], 1), "Übergaben danach": zahl(z["nach_zu"][0], 1),
                         "Zeit mit Übergaben danach": f"{zahl(z['zeit_nach_zu_s'][0] / 60, 1)} min"})
    st.dataframe(tab6, hide_index=True, width="stretch")
    st.markdown("**Im Mini-Ring, vollständig durchsucht:** 4 Zellen, 1 Brücke, 1 Block, 1 Warteplatz je Station, 2 Fahrzeuge, 3 Container. Das Modell ist "
                "**zeitlos**: In jedem Zustand darf jeder mögliche Schritt als nächster geschehen, auch beim Blockkran. „Ende noch möglich: nein“ heißt: "
                "Unter keiner Folge von Schritten werden noch alle Container übergeben.")
    c1, c2 = st.columns(2)
    mini_voll = c1.radio("Volle Station im Mini-Ring", list(C.VOLL_NAMEN), format_func=C.VOLL_NAMEN.get, key="mini_voll", horizontal=True)
    mini_grenze = c2.radio("Auftragsgrenze im Mini-Ring", [0, 1, 2], format_func={0: "ohne", 1: "L = 1 (= s)", 2: "L = 2 (= s + 1)"}.get,
                           key="mini_grenze", horizontal=True)
    mb = _mini(mini_voll, mini_grenze)
    art, text = E.verdict_mini(**mb.zahlen)
    getattr(st, art)(text)
    st.markdown(f"**{mb.weg_titel}**")
    anzahl_schritte = len(mb.weg) - 1
    schritt = st.slider("Schritt im gezeigten Weg", 0, anzahl_schritte, 0, key=f"mini_schritt_{mini_voll}_{mini_grenze}")
    links, rechts = st.columns([3, 2])
    zustand_k = mb.graph.zustaende[mb.weg[schritt]]
    links.plotly_chart(V.build_mini(mb.fall, zustand_k, mb.graph.ende_erreichbar[mb.weg[schritt]]), width="stretch", key="mini_chart")
    with rechts:
        st.markdown(f"**Schritt {schritt} von {anzahl_schritte}:** " + ("Startzustand." if schritt == 0 else mb.texte[schritt - 1]))
        st.dataframe(schrittfolge(mb), hide_index=True, width="stretch", height=300)
    if mb.wiederholt_ab is not None:
        st.markdown(f"Nach Schritt {anzahl_schritte} liegt wieder **derselbe Zustand wie nach Schritt {mb.wiederholt_ab}** vor: Von hier an kann es "
                    "beliebig oft im Kreis weitergehen.")

    # --- Wie wir das erreichen -----------------------------------------------------------------------------------------------------------------
    with st.expander("🔧 Wie wir das erreichen"):
        tab_modell, tab_probe = st.tabs(["Ereignisliste und Erkennung", "✅ Gegenprobe"])
        with tab_modell:
            st.markdown(
                """
**Ereignisliste** in ganzen Ticks zu 1/300 s; so sind auch 10/3 s je 20-m-Zelle exakt. Zufall: SplitMix64 mit je einem Strom für Schiffsseite, Blockkran,
Stellplatz und Block je Brücke; die k-te Zahl gehört zum Container k. Ein Zufalls-Seed liefert also bei jeder Flotte und jeder Regel dieselben Aufträge.
Logarithmus, Exponentialfunktion und Kosinus sind aus Grundrechenarten gebaut.

**Erkennung der Ausgänge**, jede für sich:
* **Stillstand:** Außer der Überwachung ist die Ereignisliste leer, und nicht alles ist erledigt.
* **Ausweglose Kreisfahrt:** Beim Ende der Beobachtung (3 600 s ohne Übergabe) stehen noch Ereignisse an, Fahrzeuge fahren, **und** jede Brücke mit offenen
  Containern ist für immer zu. Die 3 600 s sind nur das Beobachtungsfenster; das Urteil kommt aus dem Nachweis an den Brücken.
* **Abbruch ohne Befund:** Eine Zeit- oder Schrittgrenze greift, ohne dass einer der Nachweise vorliegt.
"""
            )
        with tab_probe:
            st.markdown("**Spurprüfer:** liest nur Protokoll, Aufträge und Anlagenwerte und prüft Zellen, Plätze, Ladefolge, Mindestfahrzeiten und Blockkräne.")
            if a.verletzungen:
                st.error(f"{len(a.verletzungen)} Verletzungen im gezeigten Lauf.")
            else:
                st.success(f"Keine Verletzung in {zahl(len(e.protokoll), 0)} Protokolleinträgen des gezeigten Laufs.")
            st.markdown("**Zweiter Rechenweg:** Jeder Schritt des gezeigten Laufs wird im zeitlosen Modell nachvollzogen, das keinen Code des "
                        "zeitlichen Kerns benutzt. Bei einem Stillstand darf es dort am Ende keinen Schritt mehr geben.")
            if st.toggle("Gegenprobe für den gezeigten Lauf rechnen", key="gegenprobe_schalter"):
                with st.spinner("Der Lauf wird im zeitlosen Modell nachvollzogen …"):
                    probe, zaehler_ok = _gegenprobe(settings)
                if probe.fehler or not zaehler_ok:
                    st.error(probe.fehler or "Die Zähler der Brücken stimmen am Ende nicht überein.")
                elif e.ausgang == K.STILLSTAND and probe.weitere_schritte:
                    st.error(f"Stillstand im zeitlichen Lauf, aber {probe.weitere_schritte} mögliche Schritte im zeitlosen Modell.")
                else:
                    schluss = ("Am Ende gibt es dort keinen Schritt mehr, wie beim Stillstand zu erwarten." if e.ausgang == K.STILLSTAND else
                               f"Am Ende sind dort {anzahl(probe.weitere_schritte, 'Schritt', 'Schritte')} möglich.")
                    st.success(f"Alle {anzahl(probe.schritte, 'Schritt ist', 'Schritte sind')} im zeitlosen Modell erlaubt; die Zähler stimmen. {schluss}")
            st.caption("Beide Rechenwege stammen aus derselben Quelle; ein gemeinsamer Denkfehler in den Annahmen fiele so nicht auf. In den Tests steht "
                       "zusätzlich eine zweite Umsetzung, die nur nach einer Beschreibung geschrieben wurde; sie deckt das Warten auf der Spur, die "
                       "Auftragsgrenze und das Löschen ab, nicht das Weiterfahren und nicht den Spielraum g.")

with tab_arten:
    st.markdown("## 🧱 Blockierarten: dieselben Plätze, ein anderer Durchsatz")
    st.caption("Eine eigene kleine Reihe, **nicht** der Ring: Stationen hintereinander mit Pufferplätzen dazwischen, vor der ersten Station immer "
               "Aufträge, **exponentielle** Dauern mit Mittel 2 min. Exakt als Markov-Kette gerechnet. Die Einstellungen der Seitenleiste gelten hier "
               "nicht.")
    st.markdown(
        """
| Blockierart | Regel, wenn der Folgeknoten voll ist | Wo liegt der wartende Auftrag? |
|---|---|---|
| **BAS** (blocking after service) | Der fertige Auftrag bleibt liegen und hält seine Station an. | auf dem Platz der blockierten Station, die ihn so lange nicht räumt |
| **BBS** (blocking before service) | Die Station beginnt erst, wenn im Folgeknoten (Puffer und Stationsplatz) etwas frei ist. Hier darf der Platz der Folgestation als Zielplatz zählen. | auf dem Platz der wartenden Station, unbearbeitet |
| **RS** (repetitive service) | Die Station arbeitet immer; ist das Ziel am Ende voll, wird mit neuer Dauer noch einmal gearbeitet. | in Bearbeitung |

In jeder Art gibt es **gleich viele Plätze**: je Station einen und dazu die Puffer.
"""
    )
    za = _tabelle_a()
    st.markdown("### A: drei Stationen, je 2 min")
    st.plotly_chart(V.build_blockierarten(za), width="stretch", key="arten_chart")
    st.dataframe([{"Puffer (B1, B2)": f"({z['B'][0]}, {z['B'][1]})", "BAS": zahl(z["BAS"], 2), "BBS": zahl(z["BBS"], 2), "RS": zahl(z["RS"], 2),
                   "BAS über BBS": f"+{zahl(100 * (z['BAS'] / z['BBS'] - 1))} %"} for z in za], hide_index=True, width="stretch")
    art, text = E.verdict_blockierarten_a(za)
    getattr(st, art)(text)
    st.markdown("Dass BAS bei gleich vielen Plätzen mehr durchsetzt, hängt mit der Zählweise zusammen: BAS benutzt den Platz der blockierten "
                "Station wie einen zusätzlichen Zwischenplatz. Bei zwei Stationen ist BAS mit B Pufferplätzen dasselbe wie BBS mit B + 1 und "
                "erklärt den Unterschied dort vollständig; bei drei Stationen ist der Anteil nicht gemessen.")
    st.markdown("### B: Ändert die Blockierart die beste Pufferverteilung?")
    punkte = _vorgerechnet()["blockierarten_b"]
    st.caption(f"{len(punkte)} Punkte: 3 und 4 Stationen, 2 bis 6 Pufferplätze, vier Lastmuster (ausgeglichen oder eine Station mit 2,5 statt 2 min). Je "
               "Punkt alle Verteilungen exakt. Verlust: Die nach der einen Art beste Verteilung wird unter der anderen eingesetzt (die günstigste der besten).")
    hin = [p for p in punkte if p["verlust_bas_bbs"] >= 1]
    her = [p for p in punkte if p["verlust_bbs_bas"] >= 1]
    art, text = E.verdict_blockierarten_b(len(hin), len(punkte), max(p["verlust_bas_bbs"] for p in punkte), len(her),
                                          max(p["verlust_bbs_bas"] for p in punkte))
    getattr(st, art)(text)
    anders = [p for p in punkte if p["beste"]["BAS"] != p["beste"]["BBS"]]

    def verteilung_text(liste):
        return " oder ".join("(" + ", ".join(str(x) for x in b) + ")" for b in liste)

    st.dataframe([{"Stationen": p["stationen"], "Pufferplätze": p["puffer"], "Muster": p["muster"], "beste unter BAS": verteilung_text(p["beste"]["BAS"]),
                   "beste unter BBS": verteilung_text(p["beste"]["BBS"]), "nach BAS geplant, BBS gebaut": f"{zahl(p['verlust_bas_bbs'], 2)} %",
                   "nach BBS geplant, BAS gebaut": f"{zahl(p['verlust_bbs_bas'], 2)} %"} for p in anders], hide_index=True, width="stretch")
    st.markdown(f"An {len(punkte) - len(anders)} von {len(punkte)} Punkten sind unter BAS und BBS dieselben Verteilungen die besten; gezeigt sind die "
                "übrigen. Die beiden Punkte mit mindestens 1 % („Engpass vorn“ und „Engpass hinten“) sind Spiegelbilder, also **ein** Fund. In diesem Gitter "
                "verliert unter BAS höchstens den Wert aus der Spalte „nach BBS geplant, BAS gebaut“, wer nach BBS verteilt.")
    st.markdown(f"**RS und BBS** sind in dieser Reihe bei exponentiellen Dauern exakt gleich: Eine Wiederholung ist wegen der Gedächtnislosigkeit nur ein "
                f"Warten (Selbstübergang der Kette). Bei 3 Stationen ohne Puffer führt RS dabei {zahl(B.wiederholungen_je_auftrag((2.0, 2.0, 2.0), (0, 0)), 2)} "
                "Wiederholungen je Auftrag aus. Für andere Verteilungen ist die Gleichheit nicht gesichert (die Begründung braucht die Gedächtnislosigkeit); sie sind hier nicht gemessen.")
    if st.button("🧪 Gegenprobe: Simulation ohne Kette rechnen (einige Sekunden)", key="ketten_knopf"):
        st.session_state["ketten_probe"] = True
    if st.session_state.get("ketten_probe"):
        with st.spinner("Rekursion der Abgangszeiten: 10 Läufe zu 20 000 Aufträgen je Fall und Art …"):
            probe_k = _simulationsprobe()
        st.dataframe([{"Dauern (min)": str(z["mittel"]), "Puffer": str(z["puffer"]), "Art": z["art"], "exakt je Stunde": zahl(60 * z["exakt"], 3),
                       "Simulation je Stunde": zahl(60 * z["sim"], 3), "Abstand in Standardfehlern": zahl(z["z"], 2),
                       "Wiederholungen je Auftrag": zahl(z["wiederholungen"], 2)} for z in probe_k], hide_index=True, width="stretch")
        art, text = E.verdict_ketten_probe(max(z["z"] for z in probe_k), len(probe_k))
        getattr(st, art)(text)

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    """
| Annahme | Was außerhalb gilt |
|---|---|
| Eine einzige Fahrspur in einer Richtung, ohne Überholen, und gewartet wird **auf** der Spur | Kreuzungen, zweite Spuren oder Warteflächen sind nicht modelliert. Aus der Demo folgt **nicht**, dass ein Terminal so verklemmt. |
| Ein voller Ring rückt **nicht** gleichzeitig weiter | An dieser Festlegung hängt der gezeigte Stillstand ohne Brücke im Kern. Ein Ring, in dem alle auf einmal nachrücken, wäre ein anderes Modell. |
| Jeder Warteplatz ist einzeln anfahrbar und verlassbar | Eine Warteschlange vor der Brücke, in der man nicht vorbeikommt, ist nicht abgebildet. |
| Ein Container je Fahrzeug, kein Doppelspiel, keine Ausfälle, niemand wird umgesetzt | Eingriffe in den Betrieb kommen nicht vor. |
| Ein Ring, 3 Brücken, 4 Blöcke, gesättigte Verladung eines Schiffs, ein Satz angenommener Zeiten | Häufigkeiten und Durchsätze gelten für dieses Raster; über andere Anlagen sagen sie nichts. |

**Wie es weitergeht:** Diese Demo zeigt, wie das System stehen bleibt. Was den Stillstand sicher verhindert, unter welchen Bedingungen und zu welchem
Preis, und wie man ihn erkennt und auflöst, ist die Frage von „Verklemmung II“.
"""
)

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(C.ANNAHMEN_MARKDOWN)

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/verklemmung-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind der Ring, die Aufträge und die Regeln aus den Annahmen, gesucht ist, wie der Lauf endet. Der Block ist eine Skizze und kein Optimierungsmodell. $K$ (Kern) und $k$ (Containernummer) sind verschiedene Zeichen, ebenso $Q$ (Erzeuger) und $q$ (Brücke). Die letzte Formel gehört nicht zum Ring, sondern zum Reiter Blockierarten.

| Symbol | Bedeutung |
|---|---|
| $V$, $x$, $y$ | Knoten des Wartegraphen (alle Fahrzeuge und Brücken) und einzelne davon |
| $W(x)$ | Ziele des Knotens $x$: wer ihn weiterbringen kann (es genügt einer); leer, wenn er auf nichts wartet, das stehen bleiben kann |
| $R(x)$ | alles, was von $x$ über mindestens einen Pfeil erreichbar ist |
| $K$ | alle Knoten, die in einem Kern liegen |
| $s$ | Warteplätze je Station |
| $q$, $h_q$ | Nummer einer Brücke und Zahl der Übergaben an ihr |
| $k$ | Containernummer (ab 0) |
| $P_q$ | Containernummern der Fahrzeuge, die an Brücke $q$ auf einem Platz auf die Übergabe warten |
| $g$ | Spielraum in der Ladefolge |
| $L$ | Auftragsgrenze je Brücke |
| $\pi$, $\pi_z$, $z$ | stationäre Verteilung der Markov-Kette, Wahrscheinlichkeit des Zustands $z$ |
| $Q$ | Erzeuger der Markov-Kette |
| $M$, $\mu_M$, $X$ | Nummer der letzten Station, ihre Bedienrate und der Durchsatz |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/verklemmung-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        r"""
**Kern.**
"""
    )
    st.markdown(r"$$K = \{\, x \in V : x \in R(x) \;\text{ und }\; x \in R(y) \text{ für alle } y \in R(x) \,\}$$")
    st.markdown(r"""
Jeder Knoten im Kern kommt nur weiter, wenn **eines** seiner Ziele weiterkommt, und aus einem Kern führt kein Pfeil hinaus. Es kommt auch kein neuer Helfer
dazu: Eine Brücke liegt nur im Kern, wenn ein bei ihr Wartender auf sie zeigt. Beim Laden bringt er einen späteren Container, und wegen der Vergabe in
Nummernfolge ist dann die ganze laufende Gruppe schon vergeben; beim Löschen hat eine Brücke mit einem Wartenden keine Pfeile. Also bewegt sich in einem Kern
nie wieder jemand (elementare Herleitung, KI-gestützt erstellt, nicht fachlich begutachtet). **Die Umkehrung gilt
nicht:** Ohne Kern führt zwar von jedem Wartenden ein Weg zu einem Knoten ohne Pfeil, aber das sichert nicht, dass er je weiterkommt. In der ausweglosen
Kreisfahrt wartet ein Fahrzeug an einer zugefallenen Brücke für immer, während andere fahren.

**Brücke für immer zu** (Laden, keine Regel nimmt Fahrzeuge von Plätzen):
""")
    st.markdown(r"$$|P_q| = s \quad\text{und}\quad \lfloor k / g \rfloor \neq \lfloor h_q / g \rfloor \;\text{ für alle } k \in P_q$$")
    st.markdown(r"""
Die $s$ Fahrzeuge verlassen ihre Plätze erst nach ihrer Übergabe. Diese setzt voraus, dass zuerst ein Container der laufenden Gruppe
$\lfloor h_q / g \rfloor$ übergeben wird, und dessen Fahrzeug bekommt keinen Platz.

**Warum L ≤ s kein Zufallen zulässt:** Dazu müssten $s$ Container auf den Plätzen sein und mindestens ein Container der laufenden Gruppe noch ausstehen.
Die Vergabe in Nummernfolge hat ihn dann schon vergeben, weil spätere vergeben sind. Also wären mindestens $s + 1$ Container dieser Brücke unterwegs.

**Ausgänge.** Stillstand: keine Ereignisse außer der Überwachung und nicht alles erledigt. Ausweglose Kreisfahrt: Es gibt Ereignisse und Bewegung, und jede
Brücke mit offenen Containern ist zu. Dann folgt keine Übergabe mehr.

**Blockierarten.** Stationäre Verteilung $\pi$ der Markov-Kette mit Erzeuger $Q$; Durchsatz ist die Rate, mit der Aufträge die letzte Station verlassen:
""")
    st.markdown(r"$$\pi Q = 0, \qquad \sum_z \pi_z = 1, \qquad X = \sum_{z:\ \text{Station } M \text{ arbeitet}} \pi_z\, \mu_M$$")
    st.markdown(
        """
**Literatur:** Arpaci-Dusseau, R. H. und Arpaci-Dusseau, A. C.: *Operating Systems: Three Easy Pieces*, Kapitel
[Common Concurrency Problems](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-bugs.pdf) (daraus die vier Bedingungen). Coffman, E. G., Elphick, M. J.,
Shoshani, A. (1971): System Deadlocks. *ACM Computing Surveys* 3(2), zitiert nach diesem Kapitel.
"""
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html)."
)

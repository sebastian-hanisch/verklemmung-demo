"""Mini-Ring für „entschieden, bevor man es sieht“: vollständige Suche im zeitlosen Modell und ein Weg zum Durchschreiten."""

from dataclasses import dataclass

import ring_zustand as RZ
import vkl_constants as C


def mini_fall(regel="warten", grenze=0):
    return RZ.Fall(regel=regel, grenze=grenze, blockplan=None, **C.MINI)


@dataclass
class MiniBefund:
    fall: RZ.Fall
    graph: RZ.Graph
    zahlen: dict              # Argumente für verdict_mini
    weg: list                 # Zustandsnummern
    wiederholt_ab: int | None # Der Zustand nach dem letzten Schritt ist der nach diesem Schritt
    weg_titel: str
    texte: list               # Beschreibung je Schritt


def _wer(v):
    return "das Fahrzeug ohne Auftrag" if v[4] < 0 else f"das Fahrzeug mit Container {v[4] + 1}"


def schritt_text(fall, alt_zustand, neu_zustand):
    """Der Schritt zwischen zwei benachbarten Zuständen in Worten."""
    for name, alt, neu, z2 in RZ.nachfolger(fall, alt_zustand):
        if z2 != neu_zustand:
            continue
        if name == "bereit":
            return "Die Brücke ist wieder bereit."
        if name == "fahrt":
            return f"{_wer(alt).capitalize()[:1] + _wer(alt)[1:]} rückt von Zelle {alt[1]} in Zelle {neu[1]}."
        if name == "ausfahrt":
            return f"{_wer(alt)[:1].upper() + _wer(alt)[1:]} fährt von neben der Spur in Zelle {neu[1]} ein."
        if name == "ankunft":
            if neu[0] == RZ.PLATZ:
                return f"{_wer(alt)[:1].upper() + _wer(alt)[1:]} nimmt an seinem Ziel den Warteplatz."
            if neu[6] == RZ.WILL:
                return f"Der Platz am Ziel ist belegt: {_wer(alt)} wartet auf der Spur."
            return f"Der Platz am Ziel ist belegt: {_wer(alt)} fährt eine Runde weiter."
        if name == "platz":
            return f"{_wer(alt)[:1].upper() + _wer(alt)[1:]} rückt auf den frei gewordenen Platz."
        if name == "kran":
            return f"Der Blockkran belädt {_wer(alt)}."
        if name == "uebergabe":
            return f"Die Brücke übernimmt Container {alt[4] + 1}."
        if name == "aufwecken":
            return "Ein geparktes Fahrzeug bekommt einen Auftrag oder verlässt das System."
    raise ValueError("die Zustände sind nicht benachbart")


def mini_befund(regel="warten", grenze=0):
    fall = mini_fall(regel, grenze)
    g = RZ.erkunde(fall, C.MINI_ZUSTANDSGRENZE)
    if g is None:
        raise RuntimeError("Mini-Ring größer als die Zustandsgrenze")
    tot, kaefig = g.ohne_schritt, g.kaefig
    erster = len(g.weg_zu(kaefig[0])) - 1 if kaefig else None
    weg_tot = len(g.weg_zu(tot[0])) - 1 if tot else None
    wiederholt = None
    if tot:
        weg = g.weg_zu(tot[0])
        titel = "Der kürzeste Weg zu einem Zustand ohne Schritt:"
    elif kaefig:
        weg, wiederholt = RZ.weg_in_den_kreis(g)
        if wiederholt is not None:
            weg = weg[:-1]
        titel = "Ein Weg in den Käfig und darin weiter, bis sich ein Zustand wiederholt:"
    else:
        weg = g.weg_zu(g.ende[0])
        titel = "Der kürzeste Weg zum Ende:"
    texte = [schritt_text(fall, g.zustaende[a], g.zustaende[b]) for a, b in zip(weg, weg[1:])]
    if wiederholt is not None:
        # der letzte Schritt führt zurück auf einen schon gezeigten Zustand
        weg_zurueck = next(j for j in g.nachfolger[weg[-1]] if j in weg)
        wiederholt = weg.index(weg_zurueck)
    zahlen = dict(regel=regel, grenze=grenze, zustaende=len(g.zustaende), ohne_schritt=len(tot), kaefig=len(kaefig),
                  erster_kaefig_schritt=erster, weg_ohne_schritt=weg_tot)
    return MiniBefund(fall, g, zahlen, weg, wiederholt, titel, texte)


def schrittfolge(befund):
    """Tabelle des Wegs: je Schritt, ob das Ende noch möglich ist."""
    zeilen = [{"Schritt": 0, "Ende noch möglich": "ja" if befund.graph.ende_erreichbar[befund.weg[0]] else "nein", "Was geschieht": "Start"}]
    for i, text in enumerate(befund.texte, start=1):
        zeilen.append({"Schritt": i, "Ende noch möglich": "ja" if befund.graph.ende_erreichbar[befund.weg[i]] else "nein",
                       "Was geschieht": text})
    return zeilen

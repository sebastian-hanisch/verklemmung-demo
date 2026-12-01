"""Auswertung: ein Lauf als Datensatz, Zusammenfassung vieler Läufe, Verdikte als reine Funktionen."""

from collections import Counter
from dataclasses import dataclass, replace

import ring_kern as K
import ring_pruefer as P
import vkl_constants as C
import vkl_wartegraph as W
from vkl_regeln import baue_regel
from vkl_zufall import ziehe_auftraege

AUSGANG_NAMEN = {K.FERTIG: "läuft durch", K.STILLSTAND: "Stillstand", K.KREISFAHRT: "ausweglose Kreisfahrt",
                 K.ABBRUCH: "Abbruch ohne Befund"}


@dataclass(frozen=True)
class Settings:
    n: int = C.DEFAULT_N
    s: int = C.DEFAULT_S
    betrieb: str = "laden"
    voll: str = "warten"
    grenze: int = 0
    zelle: int = C.DEFAULT_ZELLE
    gruppe: int = 1
    seed: int = C.DEFAULT_SEED
    spur_begrenzt: bool = True        # False nur für die Vergleichsringe ohne Kapazitätsgrenze


def wirksam(s: Settings) -> Settings:
    """Auftragsgrenze und Spielraum gibt es nur beim Laden."""
    return replace(s, grenze=0, gruppe=1) if s.betrieb == "loeschen" else s


def ohne_kapazitaet(s: Settings) -> Settings:
    """Vergleichsring: keine Zellenbelegung, beliebig viele Plätze, sonst gleich."""
    return replace(s, s=K.UNBEGRENZT, spur_begrenzt=False, voll="warten", grenze=0)


def konfig(s: Settings) -> K.Konfig:
    s = wirksam(s)
    return K.Konfig(q=C.BRUECKEN, b=C.BLOECKE, je_bruecke=C.JE_BRUECKE, n=s.n, betrieb=s.betrieb, s=s.s, zellenlaenge=s.zelle,
                    gruppe=s.gruppe, spur_begrenzt=s.spur_begrenzt)


def auftraege(s: Settings) -> K.Auftraege:
    return ziehe_auftraege(s.seed, C.BRUECKEN, C.JE_BRUECKE, C.BLOECKE)


def rechne(s: Settings, protokoll=False):
    """Ein Lauf mit Beobachter für den ersten Kern. Gibt (Simulator, Ergebnis, Beobachter) zurück."""
    s = wirksam(s)
    beobachter = W.ErsterKern()
    sim = K.Ring(konfig(s), auftraege(s), baue_regel(s.voll, s.grenze), protokoll=protokoll, beobachter=beobachter)
    ergebnis = sim.laufe()
    return sim, ergebnis, beobachter


def durchsatz_je_stunde(abschluesse) -> float:
    """Container je Stunde zwischen 10 % und 90 % der fertigen Container (sortierte Fertigzeiten in Ticks)."""
    c = sorted(abschluesse)
    lo, hi = len(c) // 10, len(c) * 9 // 10
    if hi <= lo or c[hi] == c[lo]:
        return 0.0
    return (hi - lo) * 3600 * K.TICKS_JE_S / (c[hi] - c[lo])


def kennzahlen(s: Settings) -> dict:
    """Ein Lauf als flacher Datensatz (für die vorgerechneten Raster)."""
    sim, e, beob = rechne(s)
    b = W.befund(sim)
    return {
        "seed": s.seed, "ausgang": e.ausgang, "grund": e.grund, "uebergaben": e.uebergaben,
        "rate": durchsatz_je_stunde(e.abschluesse) if e.ausgang == K.FERTIG else None,
        "ende_s": e.ende_ticks / K.TICKS_JE_S, "letzte_s": e.letzte_uebergabe / K.TICKS_JE_S,
        "zu_uebergaben": e.uebergaben_bei_zu, "zu_s": None if e.zu_ticks is None else e.zu_ticks / K.TICKS_JE_S,
        "kern_s": None if beob.ticks is None else beob.ticks / K.TICKS_JE_S, "kern_uebergaben": beob.uebergaben,
        "kern_fz": b.kern_fahrzeuge, "kern_bruecken": b.kern_bruecken, "kerne": len(b.kerne), "wartende": b.wartende, "dahinter": b.dahinter,
        "auf_spur": b.auf_spur, "zellen": b.zellen, "geparkt": b.geparkt, "max_unterwegs": e.max_unterwegs,
        "ueber_s_nach_vergabeende": e.ueber_s_nach_vergabeende, "runden": e.runden,
        "bewegungen_nach_letzter": e.bewegungen_nach_letzter,
    }


def quantil(werte, p):
    """Nächster-Rang-Quantil einer nicht leeren Liste."""
    x = sorted(werte)
    return x[min(len(x) - 1, int(p * len(x)))]


def median(werte):
    x = sorted(werte)
    m = len(x) // 2
    return x[m] if len(x) % 2 else (x[m - 1] + x[m]) / 2


def spanne(werte):
    """(Median, 10-%-Wert, 90-%-Wert) oder None."""
    werte = [w for w in werte if w is not None]
    return None if not werte else (median(werte), quantil(werte, 0.1), quantil(werte, 0.9))


def fasse_zusammen(zeilen) -> dict:
    """Zählungen und Spannen einer Zelle des Rasters. Stillstand und Kreisfahrt werden getrennt gezählt."""
    ausgaenge = Counter(z["ausgang"] for z in zeilen)
    fertig = [z for z in zeilen if z["ausgang"] == K.FERTIG]
    still = [z for z in zeilen if z["ausgang"] == K.STILLSTAND]
    nicht = [z for z in zeilen if z["ausgang"] != K.FERTIG]
    return {
        "laeufe": len(zeilen),
        K.FERTIG: ausgaenge[K.FERTIG], K.STILLSTAND: ausgaenge[K.STILLSTAND], K.KREISFAHRT: ausgaenge[K.KREISFAHRT],
        K.ABBRUCH: ausgaenge[K.ABBRUCH],
        "rate": sum(z["rate"] for z in fertig) / len(fertig) if fertig else None,
        "uebergaben": spanne([z["uebergaben"] for z in nicht]),
        "zu_uebergaben": spanne([z["zu_uebergaben"] for z in nicht]),
        "nach_zu": spanne([None if z["zu_uebergaben"] is None else z["uebergaben"] - z["zu_uebergaben"] for z in nicht]),
        # Zeit nach dem Zufallen, in der noch übergeben wird (0, wenn die letzte Übergabe davor lag)
        "zeit_nach_zu_s": spanne([None if z["zu_s"] is None else max(0.0, z["letzte_s"] - z["zu_s"]) for z in nicht]),
        "ohne_zu": sum(z["zu_uebergaben"] is None for z in nicht),
        "kern_vor_ende_s": spanne([None if z["kern_s"] is None else z["ende_s"] - z["kern_s"] for z in still]),
        "kern_fz": sorted(Counter(z["kern_fz"] for z in still).items()),
        "kern_bruecken": sorted(Counter(z["kern_bruecken"] for z in still).items()),
        "kern_paare": sorted([f, b, a] for (f, b), a in Counter((z["kern_fz"], z["kern_bruecken"]) for z in still).items()),
        "stillstand_ohne_kern": sum(z["kern_fz"] == 0 for z in still),
        "mehrere_kerne": sum(z.get("kerne", 1) > 1 for z in still),
        "alle_warten": sum(z["wartende"] + z["geparkt"] == z["n"] for z in still) if still and "n" in still[0] else None,
        "spur_voll": sum(z["auf_spur"] == z["zellen"] for z in still),
        "ueber_s": sum(z["max_unterwegs"] > z["s"] for z in nicht) if nicht and "s" in nicht[0] else None,
        "ueber_s_nach_vergabeende": sum(bool(z["ueber_s_nach_vergabeende"]) for z in nicht),
        "max_unterwegs": max(z["max_unterwegs"] for z in zeilen),
        "geparkt_median": median([z["geparkt"] for z in still]) if still else None,
    }


def zelle(s: Settings, seeds=C.MESS_SEEDS) -> dict:
    """Eine Rasterzelle über feste Zufalls-Seeds."""
    zeilen = []
    for seed in seeds:
        z = kennzahlen(replace(s, seed=seed))
        z["n"], z["s"] = s.n, s.s
        zeilen.append(z)
    erg = fasse_zusammen(zeilen)
    erg["erster_lauf"] = zeilen[0]
    erg["einstellung"] = {k: getattr(s, k) for k in ("n", "s", "betrieb", "voll", "grenze", "zelle", "gruppe", "spur_begrenzt")}
    return erg


def nicht_fertig(z) -> int:
    return z["laeufe"] - z[K.FERTIG]


# ---------------------------------------------------------------------- Der gezeigte Lauf


@dataclass
class Analyse:
    settings: Settings
    sim: object
    ergebnis: K.Ergebnis
    befund: W.Befund
    kern_ticks: int | None
    kern_uebergaben: int | None
    verletzungen: list
    rate: float | None


def analyse(s: Settings) -> Analyse:
    s = wirksam(s)
    sim, e, beob = rechne(s, protokoll=True)
    k = sim.k
    verletzungen = P.pruefe(e.protokoll, q=k.q, b=k.b, je_bruecke=k.je_bruecke, s=k.s, zellenlaenge=k.zellenlaenge, betrieb=k.betrieb,
                            gruppe=k.gruppe, n=k.n, auftraege=sim.a, spur_begrenzt=k.spur_begrenzt)
    return Analyse(s, sim, e, W.befund(sim), beob.ticks, beob.uebergaben, verletzungen,
                   durchsatz_je_stunde(e.abschluesse) if e.ausgang == K.FERTIG else None)


def letzte_stunde(a: Analyse):
    """(Übergaben, Zellenwechsel) in den letzten 3 600 s des Laufs."""
    ab = a.ergebnis.ende_ticks - a.sim.k.fenster_ticks
    uebergaben = sum(1 for z in a.ergebnis.protokoll if z[1] == "uebergabe_ende" and z[0] > ab)
    wechsel = sum(1 for z in a.ergebnis.protokoll if z[1] in ("fahrt", "ausfahrt") and z[0] > ab)
    return uebergaben, wechsel


# ---------------------------------------------------------------------- Texte


def zahl(x, stellen=1, vorzeichen=False) -> str:
    """Deutsche Schreibweise mit Dezimalkomma und Leerzeichen zwischen den Tausendern; nie „-0“."""
    if round(x, stellen) == 0:
        x = 0.0
    text = f"{x:+,.{stellen}f}" if vorzeichen else f"{x:,.{stellen}f}"
    return text.replace(",", " ").replace(".", ",")


def anzahl(n, einzahl, mehrzahl) -> str:
    """„1 Übergabe“, „0 Übergaben“, „7 Übergaben“."""
    return f"{zahl(n, 0)} {einzahl if n == 1 else mehrzahl}"


def dauer(sekunden) -> str:
    return f"{zahl(sekunden, 0)} s"


def bruecken_liste(nummern) -> str:
    namen = [f"B{q + 1}" for q in nummern]
    return namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " und " + namen[-1]


def verdict_ausgang(ausgang, *, uebergaben, gesamt, rate=None, kern_fahrzeuge=0, kern_brueckennummern=(), freie_zellen=0, zellen=0,
                    dahinter=0, geschlossen=(), letzte_s=0.0, wechsel=0, einzelkerne=()):
    """Das Verdikt der Kernfrage zum gezeigten Lauf."""
    stand = f"{zahl(uebergaben, 0)} von {anzahl(gesamt, 'Container', 'Containern')} übergeben"
    if ausgang == K.FERTIG:
        text = f"**Läuft durch.** Alle {anzahl(gesamt, 'Container ist', 'Container sind')} übergeben"
        if rate:
            text += f", im Mittelteil des Laufs {zahl(rate)} Container je Stunde"
        return "success", text + ". Zu keinem Zeitpunkt ist ein Kern entstanden."
    if ausgang == K.STILLSTAND:
        if not kern_brueckennummern:
            return "error", (f"**Stillstand: Ring voll.** {stand}. {zahl(zellen - freie_zellen, 0)} von {zellen} Spurzellen sind belegt, "
                             f"im Kern stehen {anzahl(kern_fahrzeuge, 'Fahrzeug', 'Fahrzeuge')} und **keine Brücke**. "
                             "Jedes wartet auf eine Zelle oder einen Platz, den nur ein anderes Fahrzeug des Kerns freigeben kann.")
        if len(einzelkerne) > 1:
            je = "; ".join(f"Kern {i}: {anzahl(f, 'Fahrzeug', 'Fahrzeuge')} und "
                           + (f"{anzahl(len(b), 'Brücke', 'Brücken')} ({bruecken_liste(b)})" if b else "keine Brücke")
                           for i, (f, b) in enumerate(einzelkerne, start=1))
            text = (f"**Stillstand: {len(einzelkerne)} getrennte Kerne.** {stand}, die letzte Übergabe bei {dauer(letzte_s)}. {je}. Kein Pfeil führt "
                    "von einem Kern in einen anderen")
        else:
            kopf = ("Wartekreis über eine Brücke" if len(kern_brueckennummern) == 1 else f"ein Kern mit {len(kern_brueckennummern)} Brücken")
            text = (f"**Stillstand: {kopf}** ({bruecken_liste(kern_brueckennummern)}). {stand}, die letzte Übergabe bei "
                    f"{dauer(letzte_s)}. Im Kern stehen {anzahl(kern_fahrzeuge, 'Fahrzeug', 'Fahrzeuge')} und "
                    f"{anzahl(len(kern_brueckennummern), 'Brücke', 'Brücken')}")
        if dahinter == 0:
            text += "; kein weiteres Fahrzeug wartet nur dahinter."
        else:
            text += f"; {anzahl(dahinter, 'weiteres Fahrzeug wartet', 'weitere Fahrzeuge warten')} nur dahinter."
        return "error", text + " Die Ereignisliste ist leer: Es kann nie wieder etwas geschehen."
    if ausgang == K.KREISFAHRT:
        return "warning", (f"**Ausweglose Kreisfahrt.** {stand}. Jede Brücke mit offenen Containern ({bruecken_liste(geschlossen)}) ist "
                           f"für immer zu. Trotzdem fahren Fahrzeuge weiter: In den letzten 3 600 s gab es 0 Übergaben und "
                           f"{anzahl(wechsel, 'Zellenwechsel', 'Zellenwechsel')}. An keiner Brücke kann je wieder eine Übergabe folgen. Die Rechnung "
                           "bricht nach diesem Fenster ab; das Urteil kommt aus dem Nachweis an den Brücken, nicht aus der Zeitgrenze.")
    return "info", (f"**Abbruch ohne Befund.** {stand}. Eine Zeit- oder Schrittgrenze hat den Lauf beendet; weder ein Stillstand noch "
                    "eine ausweglose Kreisfahrt ist nachgewiesen. Dieser Ausgang wird für sich gezählt.")


def verdict_entschieden(ausgang, zu_s, zu_bruecke, uebergaben_bei_zu, uebergaben, kern_s, ende_s):
    """Ab wann stand fest, dass der Lauf nicht fertig wird? (nur Nachweise am gezeigten Lauf)"""
    if ausgang == K.FERTIG:
        return "success", "Keine Brücke war je für immer zu, und es gab nie einen Kern."
    if zu_s is None:
        if kern_s is None:
            return "info", "Für diesen Lauf gibt es weder eine für immer geschlossene Brücke noch einen Kern."
        return "info", (f"Ohne geschlossene Brücke: Der erste Kern entsteht bei {dauer(kern_s)}; von da an kann der Lauf nicht mehr fertig "
                        f"werden. Das Ende der Ereignisse liegt bei {dauer(ende_s)}.")
    danach = uebergaben - uebergaben_bei_zu
    text = (f"**Spätestens bei {dauer(zu_s)} steht es fest:** Ab da ist Brücke B{zu_bruecke + 1} für immer zu, der Lauf kann nicht mehr fertig werden. "
            f"Bis dahin gab es {anzahl(uebergaben_bei_zu, 'Übergabe', 'Übergaben')}; danach ")
    text += "folgt keine mehr." if danach == 0 else f"{'folgt noch' if danach == 1 else 'folgen noch'} {zahl(danach, 0)}."
    if kern_s is not None:
        text += f" Der erste Kern entsteht bei {dauer(kern_s)}"
        text += f", die letzten Ereignisse enden bei {dauer(ende_s)}."
    return "warning", text


def verdict_flotte(zellen_warten, zellen_weiter):
    """E1: Zellen {(n, s): Zusammenfassung} für beide Regeln. Stillstand und Kreisfahrt getrennt."""

    def summe(d, k):
        return sum(z[k] for z in d.values())

    laeufe_w, laeufe_r = summe(zellen_warten, "laeufe"), summe(zellen_weiter, "laeufe")
    def ausgaenge(zellen):
        return (f"{anzahl(summe(zellen, K.STILLSTAND), 'Stillstand', 'Stillstände')} und "
                f"{anzahl(summe(zellen, K.KREISFAHRT), 'Kreisfahrt', 'Kreisfahrten')}")

    text = (f"**Auf der Spur warten:** {ausgaenge(zellen_warten)} in {zahl(laeufe_w, 0)} Läufen. **Weiterfahren:** "
            f"{ausgaenge(zellen_weiter)} in {zahl(laeufe_r, 0)} Läufen. "
            f"Abbrüche ohne Befund: {zahl(summe(zellen_warten, K.ABBRUCH) + summe(zellen_weiter, K.ABBRUCH), 0)}.")
    schlechter = [k for k in zellen_warten if nicht_fertig(zellen_weiter[k]) > nicht_fertig(zellen_warten[k])]
    besser = [k for k in zellen_warten if nicht_fertig(zellen_weiter[k]) < nicht_fertig(zellen_warten[k])]
    gleich = len(zellen_warten) - len(schlechter) - len(besser)
    text += (f" Läufe ohne Ende mit Weiterfahren gegen Warten: in {len(besser)} von {len(zellen_warten)} Zellen weniger, in {gleich} gleich "
             f"viele, in {len(schlechter)} mehr.")
    return "info", text


def ausnahmen_flotte(e1):
    """Stellen, an denen mit mehr Fahrzeugen (gleiche Plätze, gleiche Regel) weniger Läufe ohne Ende bleiben: (Regel, s, N klein, N groß, x, y)."""
    aus = []
    for voll, zellen in e1.items():
        for s in sorted({k[1] for k in zellen}):
            flotten = sorted(k[0] for k in zellen if k[1] == s)
            for a, b in zip(flotten, flotten[1:]):
                x, y = nicht_fertig(zellen[a, s]), nicht_fertig(zellen[b, s])
                if y < x:
                    aus.append((voll, s, a, b, x, y))
    return aus


def text_ausnahmen_flotte(e1):
    aus = ausnahmen_flotte(e1)
    if not aus:
        return "Mit mehr Fahrzeugen bleiben hier in keiner Nachbarzelle weniger Läufe ohne Ende."
    teile = [f"bei {anzahl(s, 'Platz', 'Plätzen')} und „{C.VOLL_NAMEN[voll]}“ von N = {a} zu N = {b} von {x} auf {y}"
             for voll, s, a, b, x, y in aus]
    return "**Mehr Fahrzeuge heißt nicht überall mehr Läufe ohne Ende:** Der Anteil sinkt " + "; ".join(teile) + " (von je 100 Läufen)."


def verdict_kern(z, s):
    """E2: woraus der Stillstand besteht und wann er kommt (eine Zelle, Warten, Laden)."""
    if z[K.STILLSTAND] == 0:
        return "info", f"In dieser Zelle gibt es unter {z['laeufe']} Läufen keinen Stillstand."
    kleinster = min(f for f, _, _ in z["kern_paare"])
    haeufig = max(z["kern_paare"], key=lambda t: t[2])
    med, p10, p90 = z["uebergaben"]
    mehrere = z.get("mehrere_kerne", 0)
    getrennt = (f" In {anzahl(mehrere, 'Lauf', 'Läufen')} sind es mehrere getrennte Kerne; Verdikt und Diagramm zählen sie je Lauf zusammen."
                if mehrere else "")
    text = (f"{anzahl(z[K.STILLSTAND], 'Stillstand', 'Stillstände')} unter {z['laeufe']} Läufen; "
            f"{zahl(z['stillstand_ohne_kern'], 0)} davon ohne Kern.{getrennt} Häufigste Summe je Lauf: "
            f"{anzahl(haeufig[0], 'Fahrzeug', 'Fahrzeuge')} und {anzahl(haeufig[1], 'Brücke', 'Brücken')} in Kernen ({haeufig[2]}-mal), die "
            f"kleinste hat {anzahl(kleinster, 'Fahrzeug', 'Fahrzeuge')} "
            f"bei {anzahl(s, 'Platz', 'Plätzen')} je Station. Übergaben bis zum Stillstand: im Median {zahl(med, 0)} "
            f"(10 %: {zahl(p10, 0)}, 90 %: {zahl(p90, 0)}).")
    return "info", text


def verdict_grenze(zellen_ls, zellen_ls1, s):
    """E3: Auftragsgrenze L = s gegen L = s + 1, {n: Zusammenfassung}."""
    steht_ls = sum(nicht_fertig(z) for z in zellen_ls.values())
    laeufe_ls = sum(z["laeufe"] for z in zellen_ls.values())
    text = (f"**L = s = {s}:** {zahl(steht_ls, 0)} von {zahl(laeufe_ls, 0)} Läufen ohne Ende. "
            f"**L = {s + 1}:** je Flotte " + ", ".join(f"N = {n}: {nicht_fertig(z)} von {z['laeufe']}" for n, z in sorted(zellen_ls1.items())) + ".")
    return ("success" if steht_ls == 0 else "warning"), text


def verdict_spielraum(zellen):
    """E4: Spielraum in der Ladefolge, {g: Zusammenfassung}."""
    werte = [(g, nicht_fertig(z), z["laeufe"]) for g, z in sorted(zellen.items())]
    faellt = all(a[1] >= b[1] for a, b in zip(werte, werte[1:]))
    text = "Läufe ohne Ende: " + ", ".join(f"g = {g}: {x} von {n}" for g, x, n in werte) + "."
    if werte[-1][1] == 0:
        text += f" Bei g = {werte[-1][0]} endete jeder Lauf."
    else:
        text += f" Auch bei g = {werte[-1][0]} bleiben Läufe ohne Ende."
    if not faellt:
        text += " Der Anteil fällt hier nicht mit jeder Stufe."
    return "info", text


def verlust_prozent(rate, referenz):
    return None if rate is None or not referenz else 100.0 * (1.0 - rate / referenz)


def verdict_rueckstau(verluste, stillstaende):
    """E5: {Variante: {n: Verlust in Prozent oder None}} und Zahl der Stillstände je Variante."""
    teile = []
    for name, je_n in verluste.items():
        werte = [v for v in je_n.values() if v is not None]
        if werte:
            teile.append(f"{name}: {zahl(min(werte))} bis {zahl(max(werte))} %")
        else:
            teile.append(f"{name}: kein Lauf zu Ende")
    summe = sum(stillstaende.values())
    return "info", ("Verlust an Durchsatz gegen den Ring ohne Kapazitätsgrenze, je Variante über die Flotten: " + "; ".join(teile) + ". "
                    + ("In diesem Vergleich (die Varianten im Diagramm) blieb kein Lauf stehen." if summe == 0 else
                       f"{anzahl(summe, 'Lauf blieb', 'Läufe blieben')} stehen und zählen nicht in den Durchsatz."))


def verdict_ring_kurz(zeilen):
    """Ring zu kurz: Liste (Zellenlänge, N, Zellen, Zusammenfassung)."""
    unter = [z for _, n, zellen, z in zeilen if n < zellen]
    ab_z = [(zl, n, zellen, z) for zl, n, zellen, z in zeilen if n >= zellen]
    stehen_unter = sum(z[K.STILLSTAND] for z in unter)
    voll = sum(z["spur_voll"] for *_, z in ab_z)
    steht = sum(z[K.STILLSTAND] for *_, z in ab_z)
    ohne_bruecke = sum(dict(z["kern_bruecken"]).get(0, 0) for *_, z in ab_z)
    text = (f"Mit weniger Fahrzeugen als Zellen: {anzahl(stehen_unter, 'Stillstand', 'Stillstände')}. Ab N = Z: "
            f"{anzahl(steht, 'Stillstand', 'Stillstände')}, davon {zahl(voll, 0)} mit voll belegter Spur und {zahl(ohne_bruecke, 0)} ohne Brücke im Kern.")
    gleich = [(zl, n, z) for zl, n, zellen, z in ab_z if n == zellen]
    for zl, n, z in gleich:
        if z[K.STILLSTAND] == 0:
            text += f" Bei N = Z = {n} ({zl} m) blieb keiner von {z['laeufe']} Läufen stehen: So viele Fahrzeuge wie Zellen genügen allein nicht."
        else:
            text += f" Bei N = Z = {n} ({zl} m) {'blieb' if z[K.STILLSTAND] == 1 else 'blieben'} {z[K.STILLSTAND]} von {z['laeufe']} Läufen stehen."
    return "info", text


def verdict_mini(*, regel, grenze, zustaende, ohne_schritt, kaefig, erster_kaefig_schritt, weg_ohne_schritt):
    """E6: Befund der vollständigen Suche im Mini-Ring."""
    kopf = f"Vollständig durchsucht: {anzahl(zustaende, 'Zustand', 'Zustände')}. "
    if kaefig == 0:
        return "success", kopf + "Von **jedem** erreichbaren Zustand aus ist das Ende noch erreichbar."
    text = kopf + (f"Von {anzahl(kaefig, 'Zustand', 'Zuständen')} aus ist das Ende **nicht mehr** erreichbar; der früheste ist nach "
                   f"{anzahl(erster_kaefig_schritt, 'Schritt', 'Schritten')} erreicht. ")
    if ohne_schritt == 0:
        return "warning", text + ("**Keiner** dieser Zustände ist ohne Schritt: Es geht immer weiter, nur nie mehr bis zum Ende "
                                  "(ausweglose Kreisfahrt).")
    return "error", text + (f"{anzahl(ohne_schritt, 'Zustand hat', 'Zustände haben')} gar keinen Schritt mehr; der kürzeste Weg dorthin hat "
                            f"{anzahl(weg_ohne_schritt, 'Schritt', 'Schritte')}.")


def verdict_blockierarten_a(zeilen):
    """Zeilen mit B, BAS, BBS, RS (Aufträge je Stunde)."""
    unterschiede = [abs(z["BAS"] - z["BBS"]) / max(z["BAS"], z["BBS"]) * 100 for z in zeilen]
    gleich = all(abs(z["BBS"] - z["RS"]) < 1e-9 for z in zeilen)
    text = (f"Dieselben Plätze, je nach Blockierart ein anderer Durchsatz: Zwischen BAS und BBS liegen über die {len(zeilen)} "
            f"Pufferverteilungen {zahl(min(unterschiede))} bis {zahl(max(unterschiede))} % (bezogen auf den größeren Wert).")
    if gleich:
        text += " RS und BBS sind hier gleich; das gilt für exponentielle Dauern in einer Reihe."
    return "info", text


def verdict_blockierarten_b(treffer, punkte, groesster, gegen_treffer, gegen_groesster, schwelle=1.0):
    """B: Ändert die Blockierart die beste Pufferverteilung?"""
    text = (f"Nach BAS geplant, BBS gebaut: an {treffer} von {punkte} Punkten mindestens {zahl(schwelle, 0)} % Verlust; der größte "
            f"Verlust ist {zahl(groesster, 2)} %. Die Gegenrichtung (nach BBS geplant, BAS gebaut): {gegen_treffer} von {punkte} Punkten, höchstens "
            f"{zahl(gegen_groesster, 2)} %.")
    return "info", text


def verdict_ketten_probe(groesster_z, vergleiche):
    """Unabhängige Simulation gegen die exakte Kette: größter Abstand in Standardfehlern."""
    if groesster_z <= 3:
        return "success", (f"Alle {vergleiche} Vergleiche liegen innerhalb von 3 Standardfehlern (größter Abstand "
                           f"{zahl(groesster_z, 2)}).")
    return "warning", f"Größter Abstand {zahl(groesster_z, 2)} Standardfehler in {vergleiche} Vergleichen: größer als 3."

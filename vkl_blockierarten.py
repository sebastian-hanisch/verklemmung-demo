"""Blockierarten an einer eigenen kleinen Reihe (nicht der Ring): exakte Markov-Kette und eine unabhängige Rekursion.

Reihe aus M Stationen mit je einem Platz zur Bearbeitung, dazwischen B_i Pufferplätze, gesättigte Quelle vor Station 1, exponentielle
Dauern. In jeder Art gibt es gleich viele Plätze: M Stationsplätze plus die Summe der B_i.

BAS (blocking after service): Ein fertiger Auftrag ohne Platz im Folgeknoten bleibt liegen und hält seine Station an.
BBS (blocking before service, Platz der blockierten Station belegbar): Eine Station beginnt nur, wenn im Folgeknoten (Puffer und
Stationsplatz) etwas frei ist; der Platz der Folgestation zählt dabei als Zielplatz.
RS (repetitive service): Es wird immer gearbeitet; ist das Ziel am Ende voll, beginnt die Bearbeitung mit neuer Dauer noch einmal.
"""

from dataclasses import dataclass

import numpy as np

from vkl_zufall import KETTE_DAUER, KETTE_WIEDERHOLUNG, gleichverteilt, standard_exponential, strom_zustand

ARTEN = ("BAS", "BBS", "RS")
MITTEL_MIN, ENGPASS_MIN = 2.0, 2.5
VERTEILUNGEN_A = ((0, 0), (1, 0), (0, 1), (2, 0), (0, 2), (1, 1))
MUSTER_B = {"ausgeglichen": None, "Engpass vorn": 0, "Engpass an Station 2": 1, "Engpass hinten": -1}
STATIONEN_B, PUFFER_B = (3, 4), (2, 3, 4, 5, 6)


# ---------------------------------------------------------------------- Zustände und Übergänge
# Zustand (inhalt, blockiert): inhalt[j] = Aufträge im Knoten der Station j+2 (Puffer plus Stationsplatz, bei BAS samt eines dort
# blockierten Auftrags), blockiert[i] = 1, wenn Station i+1 einen fertigen Auftrag hält (nur BAS, Stationen 1..M-1).


def ziel_hat_platz(inhalt, puffer, i):
    """Hat der Folgeknoten der Station i (ab 0 gezählt, nicht die letzte) noch Platz?"""
    return inhalt[i] < puffer[i] + 1


def station_arbeitet(art, zustand, puffer, i, m):
    """Hat Station i einen Auftrag, an dem sie gerade arbeitet?"""
    inhalt, blockiert = zustand
    if i > 0 and inhalt[i - 1] == 0:
        return False                                   # leer
    if i == m - 1:
        return True
    if art == "BAS":
        return not blockiert[i]
    if art == "BBS":
        return ziel_hat_platz(inhalt, puffer, i)
    return True                                        # RS


def ruecke_nach(inhalt, blockiert, i):
    """BAS: Station i hat gerade einen Auftrag abgegeben; blockierte Vorgänger rücken der Reihe nach nach."""
    j = i - 1
    while j >= 0 and blockiert[j]:
        inhalt[j] += 1
        if j > 0:
            inhalt[j - 1] -= 1
        blockiert[j] = 0
        j -= 1


def abschluss(art, zustand, puffer, i, m):
    """Station i wird fertig: (Folgezustand, Abgang am Ende der Reihe, Wiederholung)."""
    inhalt, blockiert = list(zustand[0]), list(zustand[1])
    if i == m - 1:
        inhalt[i - 1] -= 1
        if art == "BAS":
            ruecke_nach(inhalt, blockiert, i)
        return (tuple(inhalt), tuple(blockiert)), True, False
    if ziel_hat_platz(inhalt, puffer, i):
        if i > 0:
            inhalt[i - 1] -= 1
        inhalt[i] += 1
        if art == "BAS":
            ruecke_nach(inhalt, blockiert, i)
        return (tuple(inhalt), tuple(blockiert)), False, False
    if art == "BAS":
        blockiert[i] = 1
        return (tuple(inhalt), tuple(blockiert)), False, False
    if art == "RS":
        return zustand, False, True                    # neue Dauer, gleicher Zustand
    raise RuntimeError("bei BBS arbeitet eine Station ohne Zielplatz nicht")


@dataclass(frozen=True)
class Kette:
    zustaende: tuple
    kanten: tuple            # (von, nach, Rate, Abgang, Wiederholung)


def kette_aufbauen(art, raten, puffer) -> Kette:
    """Alle vom leeren System aus erreichbaren Zustände mit ihren Übergängen."""
    if art not in ARTEN:
        raise ValueError(f"unbekannte Blockierart: {art}")
    m = len(raten)
    if len(puffer) != m - 1 or m < 2:
        raise ValueError("mindestens zwei Stationen und je Zwischenraum ein Puffer")
    leer = ((0,) * (m - 1), (0,) * (m - 1))
    nummer, liste, kanten = {leer: 0}, [leer], []
    i = 0
    while i < len(liste):
        z = liste[i]
        for station in range(m):
            if station_arbeitet(art, z, puffer, station, m):
                ziel, abgang, wdh = abschluss(art, z, puffer, station, m)
                if ziel not in nummer:
                    nummer[ziel] = len(liste)
                    liste.append(ziel)
                kanten.append((i, nummer[ziel], raten[station], abgang, wdh))
        i += 1
    return Kette(tuple(liste), tuple(kanten))


def stationaer(kette) -> np.ndarray:
    """Stationäre Verteilung: pi Q = 0, Summe 1."""
    n = len(kette.zustaende)
    q = np.zeros((n, n))
    for von, nach, rate, _, _ in kette.kanten:
        if von != nach:
            q[von, nach] += rate
            q[von, von] -= rate
    a = q.T.copy()
    a[-1, :] = 1.0
    rechts = np.zeros(n)
    rechts[-1] = 1.0
    return np.linalg.solve(a, rechts)


def durchsatz(art, mittel, puffer):
    """Abgänge der letzten Station je Zeiteinheit (exakt, bis auf Gleitkommarundung)."""
    kette = kette_aufbauen(art, [1.0 / t for t in mittel], tuple(puffer))
    pi = stationaer(kette)
    return float(sum(pi[von] * rate for von, _, rate, abgang, _ in kette.kanten if abgang))


def wiederholungen_je_auftrag(mittel, puffer):
    """RS: erwartete Zahl der Wiederholungen je fertigem Auftrag."""
    kette = kette_aufbauen("RS", [1.0 / t for t in mittel], tuple(puffer))
    pi = stationaer(kette)
    wdh = sum(pi[von] * rate for von, _, rate, _, w in kette.kanten if w)
    ab = sum(pi[von] * rate for von, _, rate, abgang, _ in kette.kanten if abgang)
    return float(wdh / ab)


# ---------------------------------------------------------------------- Zweiter Weg: Rekursion der Abgangszeiten


def abgangsrekursion(art, mittel, puffer, auftraege, seed, vorlauf=0.1):
    """Ohne Zustandsraum: D[i][k] = Zeit, zu der Auftrag k den Knoten der Station i verlässt.

    Auftrag k darf in den Knoten i+1 (B_i + 1 Plätze) erst, wenn Auftrag k - B_i - 1 ihn verlassen hat. Gleicher Seed heißt gleiche
    erste Dauer je Auftrag und Station. Gibt (Durchsatz nach dem Vorlauf, Wiederholungen je Auftrag) zurück."""
    if art not in ARTEN:
        raise ValueError(f"unbekannte Blockierart: {art}")
    m = len(mittel)
    dauern = [(standard_exponential(gleichverteilt(strom_zustand(seed, KETTE_DAUER, i), auftraege)) * mittel[i]).tolist() for i in range(m)]
    extra = [[] for _ in range(m)]
    block = [0] * m

    def neue_dauer(i):
        if not extra[i]:
            anfang = block[i] * 20_000
            werte = standard_exponential(gleichverteilt(strom_zustand(seed, KETTE_WIEDERHOLUNG, i), anfang + 20_000)[anfang:])
            extra[i] = (werte[::-1] * mittel[i]).tolist()
            block[i] += 1
        return extra[i].pop()

    d = [[0.0] * auftraege for _ in range(m)]
    wiederholungen = 0
    for k in range(auftraege):
        for i in range(m):
            ankunft = d[i - 1][k] if i > 0 else 0.0
            vorher = d[i][k - 1] if k > 0 else 0.0
            frei_ab = max(ankunft, vorher)
            platz = 0.0
            if i < m - 1 and k - puffer[i] - 1 >= 0:
                platz = d[i + 1][k - puffer[i] - 1]
            dauer = dauern[i][k]
            if art == "BAS":
                t = max(frei_ab + dauer, platz)
            elif art == "BBS":
                t = max(frei_ab, platz) + dauer
            else:
                t = frei_ab + dauer
                while t < platz:
                    t += neue_dauer(i)
                    wiederholungen += 1
            d[i][k] = t
    w = int(auftraege * vorlauf)
    return (auftraege - 1 - w) / (d[m - 1][auftraege - 1] - d[m - 1][w]), wiederholungen / auftraege


def simulationsprobe(faelle, laeufe=10, auftraege=20_000, seed=500):
    """Je Fall (mittel, puffer) und Art: exakt gegen Mittel der Rekursion; z = Abstand in Standardfehlern."""
    zeilen = []
    for mittel, puffer in faelle:
        for art in ARTEN:
            werte = [abgangsrekursion(art, mittel, puffer, auftraege, seed + lauf) for lauf in range(laeufe)]
            x = np.array([w[0] for w in werte])
            exakt = durchsatz(art, mittel, puffer)
            se = float(x.std(ddof=1) / np.sqrt(laeufe))
            zeilen.append({"mittel": tuple(mittel), "puffer": tuple(puffer), "art": art, "exakt": exakt, "sim": float(x.mean()),
                           "se": se, "z": abs(float(x.mean()) - exakt) / se, "wiederholungen": float(np.mean([w[1] for w in werte]))})
    return zeilen


# ---------------------------------------------------------------------- Die beiden Tabellen


def verteilungen(gesamt, plaetze):
    """Alle Aufteilungen von `gesamt` Pufferplätzen auf `plaetze` Zwischenräume."""
    if plaetze == 1:
        yield (gesamt,)
        return
    for erst in range(gesamt + 1):
        for rest in verteilungen(gesamt - erst, plaetze - 1):
            yield (erst,) + rest


def tabelle_a():
    """3 Stationen je 2 min: Aufträge je Stunde je Pufferverteilung und Blockierart."""
    return [{"B": b, **{art: 60.0 * durchsatz(art, (MITTEL_MIN,) * 3, b) for art in ARTEN}} for b in VERTEILUNGEN_A]


def gitter_b():
    """40 Punkte: Stationen, Pufferplätze, Lage des Engpasses."""
    for m in STATIONEN_B:
        for gesamt in PUFFER_B:
            for name, stelle in MUSTER_B.items():
                mittel = [MITTEL_MIN] * m
                if stelle is not None:
                    mittel[stelle] = ENGPASS_MIN
                yield m, gesamt, name, tuple(mittel)


def beste_verteilungen(werte):
    """Alle Verteilungen, die bis auf 1e-9 (relativ) den größten Durchsatz erreichen."""
    groesster = max(werte.values())
    return [b for b, v in werte.items() if v >= groesster * (1 - 1e-9)]


def planungsverlust(tabellen, geplant, gebaut):
    """Verlust in Prozent, wenn die beste Verteilung nach `geplant` unter `gebaut` eingesetzt wird (die günstigste der besten)."""
    groesster = max(tabellen[gebaut].values())
    kandidaten = beste_verteilungen(tabellen[geplant])
    verluste = {b: 100.0 * (groesster - tabellen[gebaut][b]) / groesster for b in kandidaten}
    b = min(sorted(verluste), key=verluste.get)
    return max(verluste[b], 0.0), b


def punkt_b(m, gesamt, name, mittel):
    tab = {art: {b: 60.0 * durchsatz(art, mittel, b) for b in verteilungen(gesamt, m - 1)} for art in ARTEN}
    hin, b_hin = planungsverlust(tab, "BAS", "BBS")
    zurueck, b_zurueck = planungsverlust(tab, "BBS", "BAS")
    rs, _ = planungsverlust(tab, "BBS", "RS")
    return {"stationen": m, "puffer": gesamt, "muster": name,
            "beste": {art: [list(b) for b in beste_verteilungen(tab[art])] for art in ARTEN},
            "durchsatz": {art: max(tab[art].values()) for art in ARTEN},
            "verlust_bas_bbs": hin, "verlust_bbs_bas": zurueck, "verlust_bbs_rs": rs,
            "gebaut_bas_bbs": list(b_hin), "gebaut_bbs_bas": list(b_zurueck)}


def tabelle_b():
    return [punkt_b(*p) for p in gitter_b()]

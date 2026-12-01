"""Gegenprobe: Jeder Schritt eines zeitlichen Laufs muss im zeitlosen Modell (`ring_zustand`) erlaubt sein.

Aus dem Protokoll wird Eintrag für Eintrag der Zustand des zeitlosen Modells fortgeschrieben. Für jeden Eintrag muss es dort einen
Schritt gleichen Namens für dasselbe Fahrzeug geben, der zum protokollierten Ergebnis führt. Am Ende eines Stillstands darf das
zeitlose Modell **keinen** Schritt mehr kennen: So fiele ein vergessenes Aufwecken im zeitlichen Kern auf."""

from dataclasses import dataclass

import ring_zustand as RZ
from ring_pruefer import _stationszellen

OHNE_SCHRITT = ("uebergabe_start", "kran_start", "kran_frei", "bruecke_zu", "kern_entsteht", "auftrag")


@dataclass
class Probe:
    fehler: str | None           # erste Abweichung, sonst None
    schritte: int                # nachvollzogene Schritte
    zustand: tuple | None        # Endzustand des zeitlosen Modells
    fall: RZ.Fall
    weitere_schritte: int | None # Zahl möglicher Schritte im Endzustand


def fall_aus(konfig, auftraege, voll, grenze):
    stationen, zellen = _stationszellen(konfig.q, konfig.b, konfig.zellenlaenge)
    return RZ.Fall(zellen=zellen, brueckenzellen=tuple(stationen[:konfig.q]), blockzellen=tuple(stationen[konfig.q:]),
                   plaetze=konfig.s, je_bruecke=konfig.je_bruecke, fahrzeuge=konfig.n, regel=voll, grenze=grenze,
                   gruppe=konfig.gruppe, betrieb=konfig.betrieb, blockplan=auftraege.block)


def _nach_auftrag(fall, lage, ort, entscheidung, frisch=False):
    """Fahrzeugtupel, das nach einer protokollierten Entscheidung an Station `ort` entstehen muss."""
    if entscheidung[0] == "parkt":
        return RZ.fahrzeug(RZ.PARKT, ort)
    if entscheidung[0] == "weg":
        return RZ.WEG_FAHRZEUG
    _, q, k, blk = entscheidung
    if fall.betrieb == "laden":
        ziel = fall.q + blk
        phase = RZ.BEDIENUNG if (frisch and ziel == ort) else RZ.AUSFAHRT
        return RZ.fahrzeug(lage, ort, ziel, q, k, blk, phase)
    return RZ.fahrzeug(lage, ort, q, q, -1, -1, RZ.AUSFAHRT)


def uebersetze(konfig, auftraege, protokoll, voll="warten", grenze=0):
    """Das Protokoll im zeitlosen Modell nachvollziehen. Nur für die Regeln dieser Demo (warten, weiter, Auftragsgrenze)."""
    fall = fall_aus(konfig, auftraege, voll, grenze)
    fz = {}
    vergeben = (0,) * fall.q
    null = (0,) * fall.q
    start = [e for e in protokoll if e[1] == "auftrag"]
    if [e[2] for e in start] != list(range(fall.fahrzeuge)):
        return Probe("Startvergabe nicht der Nummer nach", 0, None, fall, None)
    for i, eintrag in enumerate(start):
        ort = fall.q + i % fall.b
        moeglich = RZ.auftraege(fall, ort, True, null, vergeben)
        soll = _nach_auftrag(fall, RZ.HOF, ort, eintrag[3], frisch=True)
        passend = [(v, a) for v, a in moeglich if v == soll]
        if not passend:
            return Probe(f"Startvergabe {eintrag[3]} für Fahrzeug {i} im zeitlosen Modell nicht möglich", 0, None, fall, None)
        fz[i], vergeben = passend[0]
    zustand = (tuple(sorted(fz.values())), null, vergeben, (False,) * fall.q)
    schritte = 0

    for eintrag in protokoll:
        art, daten = eintrag[1], eintrag[2:]
        if art in OHNE_SCHRITT:
            continue
        soll = None
        if art == "bereit":
            name, alt = "bereit", daten[0]
        else:
            nr = daten[0]
            alt = fz[nr]
            if art in ("fahrt", "ausfahrt"):
                name = art
                soll = (RZ.SPUR, daten[1]) + alt[2:6] + (RZ.OFFEN,)
            elif art in ("ankunft_platz", "platz"):
                name = "ankunft" if art == "ankunft_platz" else "platz"
                soll = (RZ.PLATZ, daten[1]) + alt[2:6] + (RZ.BEDIENUNG,)
            elif art in ("ankunft_will", "ankunft_vorbei"):
                name = "ankunft"
                soll = alt[:6] + (RZ.WILL if art == "ankunft_will" else RZ.VORBEI,)
            elif art == "uebergabe_ende":
                name = "uebergabe"
                _, q, k, entscheidung = daten
                if entscheidung[0] == "block":
                    soll = RZ.fahrzeug(RZ.PLATZ, q, fall.q + entscheidung[1], q, k, entscheidung[1], RZ.AUSFAHRT)
                else:
                    soll = _nach_auftrag(fall, RZ.PLATZ, q, entscheidung)
            elif art == "kran":
                name = "kran"
                _, blk, entscheidung = daten
                if entscheidung is None:
                    soll = alt[:2] + (alt[3], alt[3], alt[4], alt[5], RZ.AUSFAHRT)
                else:
                    soll = _nach_auftrag(fall, alt[0], alt[1], entscheidung)
            elif art == "aufwecken":
                name = "aufwecken"
                entscheidung = daten[1]
                frisch = alt[1] >= fall.q
                soll = _nach_auftrag(fall, RZ.HOF, alt[1], entscheidung, frisch=frisch)
            else:
                return Probe(f"Eintrag ohne Entsprechung: {art}", schritte, zustand, fall, None)
        treffer = None
        for n2, alt2, neu2, z2 in RZ.nachfolger(fall, zustand):
            if n2 == name and alt2 == alt and (name == "bereit" or neu2 == soll):
                treffer = z2
                break
        if treffer is None:
            return Probe(f"Schritt {art} {daten} bei t={eintrag[0]} ist im zeitlosen Modell nicht erlaubt", schritte, zustand, fall, None)
        zustand = treffer
        if art != "bereit":
            fz[daten[0]] = soll
        schritte += 1
    return Probe(None, schritte, zustand, fall, sum(1 for _ in RZ.nachfolger(fall, zustand)))


def zaehler_passen(probe, sim):
    """Stimmen die Zähler der Brücken am Ende in beiden Modellen überein?"""
    _, uebergeben, vergeben, _ = probe.zustand
    return (list(uebergeben) == [br.uebergeben for br in sim.bruecken]
            and list(vergeben) == [br.vergeben for br in sim.bruecken])

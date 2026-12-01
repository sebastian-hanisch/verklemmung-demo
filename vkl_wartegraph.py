"""Wartegraph: wer wartet auf wen, und welcher Teil davon kann sich nie mehr lösen.

Knoten: ("F", nr) Fahrzeug, ("B", q) Brücke. Jede Wartebeziehung ist ein ODER: Das wartende Fahrzeug (oder die Brücke) kommt weiter,
sobald **eines** seiner Ziele weiterkommt. Auf einen Platz wartet es auf alle Fahrzeuge, die einen Platz dieser Station halten; auf eine
Zelle auf das Fahrzeug darin; auf die Übergabe auf die Brücke. Eine bereite, freie Brücke ohne passendes Fahrzeug wartet auf die
Fahrzeuge, die einen passenden Container bringen könnten. Wer fährt, bedient wird oder auf den arbeitenden Blockkran wartet, hat keine
Kante.

**Kern** (englisch knot: Knoten, von denen aus alles Erreichbare zurückführt): Aus einem Kern führt kein Pfeil hinaus; bei reinem
ODER-Warten kann sich darin nie wieder etwas bewegen. Ein einzelner Wartekreis reicht dafür nicht, sobald es mehrere Plätze je Station
gibt. Die Umkehrung gilt **nicht**: Ohne Kern führt zwar von jedem Wartenden ein Weg zu jemandem, der nicht wartet, aber das sichert
nicht, dass er je weiterkommt (ausweglose Kreisfahrt).
"""

from dataclasses import dataclass

from ring_kern import LADEN


def fahrzeugknoten(nr):
    return ("F", nr)


def brueckenknoten(q):
    return ("B", q)


def ziele_fahrzeug(sim, v):
    """Worauf wartet das Fahrzeug? Leere Liste: Es wartet auf nichts, was stehen bleiben kann."""
    if v.wartet is None:
        return []
    art = v.wartet[0]
    if art == "platz":
        return [fahrzeugknoten(nr) for nr in sim.halter[v.wartet[1]] if nr is not None]
    if art in ("zelle", "ausfahrt"):
        return [fahrzeugknoten(sim.zellen[v.wartet[1]])]
    if art == "uebergabe":
        return [brueckenknoten(v.wartet[1])]
    return []                      # "kran": der Blockkran arbeitet; "parkt" und "flaeche": hält nichts, niemand wartet darauf


def ziele_bruecke(sim, q):
    """Eine bereite, freie Brücke ohne passendes Fahrzeug wartet auf die, die ihr einen passenden Container bringen können."""
    br = sim.bruecken[q]
    if not br.bereit or br.in_uebergabe is not None or br.uebergeben >= sim.k.je_bruecke:
        return []
    if sim.k.betrieb == LADEN:
        gruppe = set(sim.laufende_gruppe(q))
        if any(k in gruppe for k in br.wartende.values()):
            return []
        return [fahrzeugknoten(v.nr) for v in sim.fahrzeuge if v.bruecke == q and v.container in gruppe]
    if br.wartende:
        return []
    return [fahrzeugknoten(v.nr) for v in sim.fahrzeuge if v.bruecke == q and v.container < 0]


def ziele(sim, knoten):
    return ziele_fahrzeug(sim, sim.fahrzeuge[knoten[1]]) if knoten[0] == "F" else ziele_bruecke(sim, knoten[1])


def wartekanten(sim):
    """Alle Wartebeziehungen im jetzigen Zustand: Knoten -> Liste der Ziele (nur Knoten mit mindestens einem Ziel)."""
    kanten = {}
    for v in sim.fahrzeuge:
        z = ziele_fahrzeug(sim, v)
        if z:
            kanten[fahrzeugknoten(v.nr)] = z
    for q in range(sim.k.q):
        z = ziele_bruecke(sim, q)
        if z:
            kanten[brueckenknoten(q)] = z
    return kanten


def erreichbar(kanten, start):
    """Knoten, die von `start` über mindestens eine Kante erreichbar sind."""
    gesehen, stapel = set(), [start]
    while stapel:
        for w in kanten.get(stapel.pop(), []):
            if w not in gesehen:
                gesehen.add(w)
                stapel.append(w)
    return gesehen


def kern(kanten):
    """Alle Knoten in Kernen: Der Knoten ist von sich aus erreichbar, und jeder erreichbare Knoten führt zu ihm zurück."""
    weite = {n: erreichbar(kanten, n) for n in kanten}
    return {n for n, r in weite.items() if n in r and all(n in weite.get(m, ()) for m in r)}


def kerne(kanten):
    """Die einzelnen Kerne: je eine Menge, in der jeder jeden erreicht und aus der kein Pfeil hinausführt. Mehrere Kerne sind voneinander
    getrennt. In einem Kern ist alles von einem Knoten aus Erreichbare genau dieser Kern."""
    return sorted({frozenset(erreichbar(kanten, n)) for n in kern(kanten)}, key=sorted)


def wartet_fest_ab(sim, start):
    """Schnelle Prüfung ab einem neu wartenden Knoten: True, wenn von ihm aus kein Knoten ohne Wartebeziehung erreichbar ist.
    Dann enthält das Erreichbare einen Kern (ein endlicher Graph ohne Senke hat eine geschlossene starke Komponente)."""
    erste = ziele(sim, start)
    if not erste:
        return False
    gesehen, stapel = {start}, list(erste)
    while stapel:
        k = stapel.pop()
        if k in gesehen:
            continue
        gesehen.add(k)
        z = ziele(sim, k)
        if not z:
            return False
        stapel.extend(z)
    return True


class ErsterKern:
    """Beobachter für `ring_kern.Ring`: merkt sich, wann zum ersten Mal ein Kern entsteht."""

    def __init__(self):
        self.ticks = None
        self.uebergaben = None

    def nach_ereignis(self, sim):
        if self.ticks is not None:
            return
        for knoten in sim.neu_wartend:
            if wartet_fest_ab(sim, knoten):
                self.ticks = sim.t
                self.uebergaben = sum(br.uebergeben for br in sim.bruecken)
                sim.log("kern_entsteht", knoten)
                return


@dataclass
class Befund:
    """Der Wartegraph am Ende eines Laufs, ausgezählt."""

    kanten: dict
    kern: set
    kern_fahrzeuge: int
    kern_bruecken: int
    wartende: int                  # Fahrzeuge mit Wartebeziehung
    dahinter: int                  # davon nicht im Kern
    geparkt: int
    auf_spur: int
    zellen: int
    freie_zellen: int
    kerne: tuple = ()              # die einzelnen Kerne, je eine Menge von Knoten


def befund(sim):
    kanten = wartekanten(sim)
    k = kern(kanten)
    wartende = [n for n in kanten if n[0] == "F"]
    auf_spur = sum(v.zelle is not None for v in sim.fahrzeuge)
    return Befund(kanten=kanten, kern=k, kern_fahrzeuge=sum(n[0] == "F" for n in k), kern_bruecken=sum(n[0] == "B" for n in k),
                  wartende=len(wartende), dahinter=sum(n not in k for n in wartende), geparkt=len(sim.geparkt), auf_spur=auf_spur,
                  zellen=sim.geo.zellen, freie_zellen=sim.geo.zellen - auf_spur, kerne=tuple(kerne(kanten)))


def ein_wartekreis(kanten, menge, start=None):
    """Ein Kreis innerhalb der Knotenmenge (zum Zeigen), als Liste in Wartefolge; [] ohne Kreis."""
    if not menge:
        return []
    knoten = start if start is not None else sorted(menge)[0]
    weg, stelle = [], {}
    while knoten not in stelle:
        stelle[knoten] = len(weg)
        weg.append(knoten)
        naechste = [z for z in kanten.get(knoten, []) if z in menge]
        if not naechste:
            return []
        knoten = sorted(naechste)[0]
    return weg[stelle[knoten]:]


def kurzester_wartekreis(kanten, menge):
    """Der kürzeste Kreis innerhalb der Knotenmenge (Breitensuche von jedem Knoten aus)."""
    bester = []
    for start in sorted(menge):
        vor = {}
        schlange = [start]
        gefunden = False
        for k in schlange:
            for z in sorted(kanten.get(k, [])):
                if z == start:
                    weg = [k]
                    while weg[-1] != start:
                        weg.append(vor[weg[-1]])
                    weg.reverse()
                    if not bester or len(weg) < len(bester):
                        bester = weg
                    gefunden = True
                    break
                if z in menge and z not in vor and z != start:
                    vor[z] = k
                    schlange.append(z)
            if gefunden:
                break
    return bester

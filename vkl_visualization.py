"""Plotly-Abbildungen: Ring mit Fahrzeugen, Wartegraph, Mini-Ring und die Diagramme der Experimente (alle Achsen gesperrt).

Der Zustand des Rings zu einem Zeitpunkt wird aus dem Protokoll des Laufs wiederhergestellt, ohne neu zu rechnen."""

import math

import plotly.graph_objects as go

import ring_zustand as RZ
import vkl_constants as C

FARBEN_VARIANTEN = ("#4c78a8", "#f58518", "#54a24b", "#b279a2", "#e45756", "#72b7b2")


# ---------------------------------------------------------------------- Zustand zu einem Zeitpunkt


def zustand_bei(protokoll, ticks, n, q, b):
    """Fahrzeuge und Brücken zum Zeitpunkt `ticks` (alle Einträge bis einschließlich dieses Zeitpunkts).

    Fahrzeug: ort = ("zelle", c) | ("platz", station) | ("daneben", station) | ("parkt", station) | ("weg", None),
    auftrag = (Brücke, Container) oder None, status = Kurztext."""
    fz = [{"ort": ("daneben", q + i % b), "auftrag": None, "status": "ohne Auftrag", "station": q + i % b, "ziel": None} for i in range(n)]
    uebergeben = [0] * q
    zu = set()

    def entscheidung_anwenden(v, e, loeschen_block=None):
        if e is None:
            return
        if e[0] == "auftrag":
            _, bruecke, k, blk = e
            v["auftrag"] = (bruecke, k if k >= 0 else None)
            v["ziel"] = q + blk if blk >= 0 else bruecke
            v["status"] = "neuer Auftrag"
        elif e[0] == "parkt":
            v["auftrag"], v["ort"], v["status"] = None, ("parkt", v["station"]), "parkt ohne zulässigen Auftrag"
        elif e[0] == "weg":
            v["auftrag"], v["ort"], v["status"] = None, ("weg", None), "ausgeschieden"

    for eintrag in protokoll:
        t, art, daten = eintrag[0], eintrag[1], eintrag[2:]
        if t > ticks:
            break
        if art == "bruecke_zu":
            zu.add(daten[0])
            continue
        if art in ("bereit", "kran_frei", "kern_entsteht"):
            continue
        nr = daten[0]
        v = fz[nr]
        if art in ("auftrag", "aufwecken"):
            if art == "aufwecken":
                v["ort"] = ("daneben", v["station"])
            entscheidung_anwenden(v, daten[1])
        elif art in ("fahrt", "ausfahrt"):
            v["ort"], v["status"] = ("zelle", daten[1]), "fährt"
        elif art in ("ankunft_platz", "platz", "von_flaeche"):
            v["ort"], v["station"], v["status"] = ("platz", daten[1]), daten[1], "auf einem Warteplatz"
        elif art == "ankunft_will":
            v["status"] = "wartet auf der Spur auf einen Platz"
        elif art == "ankunft_vorbei":
            v["status"] = "fährt eine Runde weiter"
        elif art == "uebergabe_start":
            v["status"] = "Übergabe an der Brücke läuft"
            v["auftrag"] = (daten[1], daten[2])
        elif art == "uebergabe_ende":
            uebergeben[daten[1]] += 1
            e = daten[3]
            if e[0] == "block":
                v["ziel"], v["status"] = q + e[1], "unterwegs zum Block"
            else:
                entscheidung_anwenden(v, e)
        elif art == "kran_start":
            v["status"] = "wird vom Blockkran bedient"
        elif art == "kran":
            if daten[2] is None:
                v["ziel"], v["status"] = v["auftrag"][0], "beladen"
            else:
                entscheidung_anwenden(v, daten[2])
    return fz, uebergeben, zu


# ---------------------------------------------------------------------- Ring


def stationsname(station, q):
    return f"B{station + 1}" if station < q else f"Block {station - q + 1}"


def containername(auftrag):
    if auftrag is None:
        return "kein Auftrag"
    q, k = auftrag
    return f"Container B{q + 1}-{k + 1}" if k is not None else f"Auftrag an B{q + 1}, Container noch offen"


def winkel(zelle, zellen):
    """Zelle 0 oben, Fahrtrichtung im Uhrzeigersinn."""
    return math.pi / 2 - 2 * math.pi * zelle / zellen


def punkt(radius, a):
    return radius * math.cos(a), radius * math.sin(a)


def platz_lage(stationszelle, zellen, i):
    """Warteplatz i einer Station: außen neben der Stationszelle, übereinander."""
    return punkt(1.17 + 0.14 * i, winkel(stationszelle, zellen))


def build_ring(geo, q, b, s, fz, uebergeben, zu, kern_fahrzeuge=(), titel=""):
    """Der Ring: Spurzellen, Warteplätze, Fahrzeuge in der Farbe der Brücke ihres Auftrags; Kernfahrzeuge violett umrandet."""
    zellen = geo.zellen
    fig = go.Figure()
    kreis = [punkt(1.0, 2 * math.pi * i / 200) for i in range(201)]
    fig.add_trace(go.Scatter(x=[p[0] for p in kreis], y=[p[1] for p in kreis], mode="lines", line=dict(color="rgba(128,128,128,0.25)", width=1),
                             hoverinfo="skip", showlegend=False))
    pts = [punkt(1.0, winkel(c, zellen)) for c in range(zellen)]
    fig.add_trace(go.Scatter(x=[p[0] for p in pts], y=[p[1] for p in pts], mode="markers",
                             marker=dict(symbol="square-open", size=9 if zellen > 40 else 13, color=C.COLOR_ZELLE),
                             hovertext=[f"Spurzelle {c}" for c in range(zellen)], hoverinfo="text", name="Spurzelle", showlegend=False))
    plaetze = [platz_lage(geo.station_zelle[st], zellen, i) for st in range(q + b) for i in range(min(s, 4))]
    fig.add_trace(go.Scatter(x=[p[0] for p in plaetze], y=[p[1] for p in plaetze], mode="markers",
                             marker=dict(symbol="circle-open", size=19, color=C.COLOR_PLATZ), hoverinfo="skip", name="Warteplatz"))
    for st in range(q + b):
        a = winkel(geo.station_zelle[st], zellen)
        x, y = punkt(1.22 + 0.14 * min(s, 4) + 0.06, a)
        text = f"<b>{stationsname(st, q)}</b>"
        farbe = None
        if st < q:
            farbe = C.COLOR_BRUECKE[st % 3]
            text += f"<br>{uebergeben[st]} übergeben"
            if st in zu:
                text += "<br><b>für immer zu ✕</b>"
        # Zusätzlich in Pixeln nach außen: Die Schrift behält auf schmalen Schirmen ihre Größe, der Ring nicht; sonst lag die
        # dreizeilige Beschriftung dort über den Fahrzeugen an den Warteplätzen.
        hoehe = 7 * text.count("<br>") + 6
        fig.add_annotation(x=x, y=y, text=text, showarrow=False, font=dict(size=11, color=farbe) if farbe else dict(size=11),
                           xshift=round(28 * math.cos(a)), yshift=round(hoehe * math.sin(a)))
    belegt = {st: 0 for st in range(q + b)}
    daneben = {st: 0 for st in range(q + b)}
    gruppen = {}
    for nr, v in enumerate(fz):
        art, wo = v["ort"]
        if art == "weg":
            continue
        if art == "zelle":
            x, y = punkt(1.0, winkel(wo, zellen))
        elif art == "platz":
            x, y = platz_lage(geo.station_zelle[wo], zellen, belegt[wo])
            belegt[wo] += 1
        else:
            i = daneben[wo]
            daneben[wo] += 1
            a = winkel(geo.station_zelle[wo], zellen) + 0.11 * ((i % 3) - 1)
            x, y = punkt(0.83 - 0.13 * (i // 3), a)
        gruppe = v["auftrag"][0] if v["auftrag"] else -1
        schluessel = (gruppe, art == "parkt")
        text = f"Fahrzeug F{nr + 1}<br>{containername(v['auftrag'])}<br>{v['status']}"
        if v["auftrag"] and v["ziel"] is not None:
            text += f"<br>Ziel: {stationsname(v['ziel'], q)}"
        gruppen.setdefault(schluessel, []).append((x, y, str(nr + 1), text, nr in kern_fahrzeuge))
    for (gruppe, parkt), werte in sorted(gruppen.items()):
        farbe = C.COLOR_OHNE if gruppe < 0 else C.COLOR_BRUECKE[gruppe % 3]
        name = ("geparkt" if parkt else "ohne Auftrag") if gruppe < 0 else f"Auftrag B{gruppe + 1}"
        fig.add_trace(go.Scatter(
            x=[w[0] for w in werte], y=[w[1] for w in werte], mode="markers+text", text=[w[2] for w in werte],
            textfont=dict(color="white", size=10), textposition="middle center",
            marker=dict(size=18, color=farbe, line=dict(width=[3.5 if w[4] else 1 for w in werte],
                                                       color=[C.COLOR_KERN if w[4] else "white" for w in werte])),
            hovertext=[w[3] for w in werte], hoverinfo="text", name=name))
    if titel:
        fig.add_annotation(x=0, y=0.08, text=titel, showarrow=False, font=dict(size=13))
    rand = 1.65 + 0.14 * min(s, 4)
    fig.add_trace(go.Scatter(x=[-rand, rand], y=[-rand, rand], mode="markers", marker=dict(opacity=0), hoverinfo="skip", showlegend=False))
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x")
    fig.update_layout(height=600, margin=dict(l=5, r=5, t=70, b=5),
                      legend=dict(orientation="h", yref="container", y=1.0, yanchor="top", x=0))
    return fig


# ---------------------------------------------------------------------- Wartegraph


def knotenname(sim_daten, knoten):
    """`sim_daten`: {Fahrzeugnummer: (Brücke, Container)}."""
    if knoten[0] == "B":
        return f"B{knoten[1] + 1}"
    q, k = sim_daten.get(knoten[1], (-1, -1))
    if q < 0:
        return f"F{knoten[1] + 1}"
    return f"F{knoten[1] + 1} (B{q + 1}-{k + 1})" if k >= 0 else f"F{knoten[1] + 1} (B{q + 1})"


def anordnung(kanten, kern, kreis):
    """Lage der Knoten: der Kern auf dem inneren Kreis (zuerst der gezeigte Wartekreis), die übrigen außen bei ihrem Ziel."""
    innen = list(kreis) + sorted(k for k in kern if k not in kreis)
    lage = {}
    for i, k in enumerate(innen):
        lage[k] = punkt(1.0, math.pi / 2 - 2 * math.pi * i / max(len(innen), 1))
    alle = set(kanten) | {z for liste in kanten.values() for z in liste}
    aussen = sorted(k for k in alle if k not in lage)
    wunsch = []
    for i, k in enumerate(aussen):
        ziel = next((z for z in kanten.get(k, []) if z in lage), None)
        a = 2 * math.pi * i / len(aussen) if ziel is None else math.atan2(lage[ziel][1], lage[ziel][0])
        wunsch.append((a % (2 * math.pi), k))
    # Außen: in der Reihenfolge der Wunschwinkel, mit Mindestabstand; wird es zu eng, gleichmäßig über den ganzen Kreis.
    wunsch.sort()
    abstand = min(0.23, 2 * math.pi / max(len(wunsch), 1))
    winkel_neu, letzter = [], None
    for a, _ in wunsch:
        a = a if letzter is None else max(a, letzter + abstand)
        winkel_neu.append(a)
        letzter = a
    if winkel_neu and winkel_neu[-1] - winkel_neu[0] > 2 * math.pi - abstand + 1e-9:
        winkel_neu = [winkel_neu[0] + 2 * math.pi * i / len(wunsch) for i in range(len(wunsch))]
    for (_, k), a in zip(wunsch, winkel_neu):
        lage[k] = punkt(1.9, a)
    return lage


def build_wartegraph(kanten, kern, kreis, namen):
    """Wartegraph: Pfeil „wartet auf“. Kern kräftig, Rückstau blass; der gezeigte Wartekreis dick."""
    lage = anordnung(kanten, kern, kreis)
    fig = go.Figure()
    anmerkungen = []                # gesammelt setzen: einzeln hinzugefügt kostet jede Anmerkung mehr Zeit als die vorige
    kreiskanten = {(kreis[i], kreis[(i + 1) % len(kreis)]) for i in range(len(kreis))}
    for von, ziele in sorted(kanten.items()):
        for nach in ziele:
            im_kern = von in kern
            dick = (von, nach) in kreiskanten
            (x0, y0), (x1, y1) = lage[von], lage[nach]
            laenge = math.hypot(x1 - x0, y1 - y0) or 1.0
            kurz = min(0.16 / laenge, 0.4)
            anmerkungen.append(dict(x=x1 - (x1 - x0) * kurz, y=y1 - (y1 - y0) * kurz, ax=x0 + (x1 - x0) * kurz, ay=y0 + (y1 - y0) * kurz,
                                    xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=2, arrowsize=1.1,
                                    arrowwidth=3 if dick else (1.6 if im_kern else 1),
                                    arrowcolor=C.COLOR_KERN if im_kern else "rgba(140,140,140,0.5)", text=""))
    for im_kern, name, farbe, opazitaet in ((True, "im Kern", C.COLOR_KERN, 1.0), (False, "wartet nur dahinter", C.COLOR_OHNE, 0.55)):
        knoten = [k for k in lage if (k in kern) == im_kern]
        if not knoten:
            continue
        fig.add_trace(go.Scatter(
            x=[lage[k][0] for k in knoten], y=[lage[k][1] for k in knoten], mode="markers", name=name, opacity=opazitaet,
            showlegend=False,
            marker=dict(size=[24 if k[0] == "B" else 18 for k in knoten], symbol=["square" if k[0] == "B" else "circle" for k in knoten],
                        color=[C.COLOR_BRUECKE[k[1] % 3] if k[0] == "B" else farbe for k in knoten],
                        line=dict(width=3 if im_kern else 1, color=C.COLOR_KERN if im_kern else "white")),
            hovertext=[knotenname(namen, k) for k in knoten], hoverinfo="text"))
        # Eigener Legendeneintrag: Sonst nimmt Plotly Form und Farbe des ersten Knotens (eine Brücke in ihrer Brückenfarbe).
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers", name=name, opacity=opazitaet, hoverinfo="skip",
            marker=dict(size=14, symbol="circle", color=farbe, line=dict(width=3 if im_kern else 1, color=C.COLOR_KERN if im_kern else farbe))))
    for k, (x, y) in lage.items():
        anmerkungen.append(dict(x=x, y=y, text=f"<b>{knotenname(namen, k).split(' ')[0]}</b>", showarrow=False, yshift=19,
                                font=dict(size=11, color="#222222"), bgcolor="rgba(255,255,255,0.85)", opacity=1.0 if k in kern else 0.7))
    fig.update_layout(annotations=anmerkungen)
    fig.add_trace(go.Scatter(x=[-2.25, 2.25], y=[-2.25, 2.25], mode="markers", marker=dict(opacity=0), hoverinfo="skip", showlegend=False))
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x")
    fig.update_layout(height=520, margin=dict(l=5, r=5, t=60, b=5),
                      legend=dict(orientation="h", yref="container", y=1.0, yanchor="top", x=0))
    return fig


# ---------------------------------------------------------------------- Mini-Ring


def build_mini(fall, zustand, ende_moeglich):
    """Der Mini-Ring des zeitlosen Modells: 4 Zellen im Quadrat, Fahrzeuge mit der Nummer ihres Containers."""
    ecken = [(0.0, 1.0), (1.0, 0.0), (0.0, -1.0), (-1.0, 0.0)]
    lage_zelle = [ecken[int(4 * c / fall.zellen) % 4] for c in range(fall.zellen)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[p[0] for p in ecken] + [ecken[0][0]], y=[p[1] for p in ecken] + [ecken[0][1]], mode="lines",
                             line=dict(color="rgba(128,128,128,0.4)"), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=[p[0] for p in lage_zelle], y=[p[1] for p in lage_zelle], mode="markers",
                             marker=dict(symbol="square-open", size=34, color=C.COLOR_PLATZ), hovertext=[f"Zelle {c}" for c in range(fall.zellen)],
                             hoverinfo="text", showlegend=False))
    stationen = {0: ("Brücke", fall.brueckenzellen[0]), 1: ("Block", fall.blockzellen[0])}
    for st, (name, zelle) in stationen.items():
        x, y = lage_zelle[zelle]
        fig.add_trace(go.Scatter(x=[x * 1.55], y=[y * 1.55], mode="markers", marker=dict(symbol="circle-open", size=36, color=C.COLOR_PLATZ),
                                 hovertext=f"Warteplatz {name}", hoverinfo="text", showlegend=False))
        fig.add_annotation(x=x * 2.05, y=y * 2.05, text=f"<b>{name}</b>" + (f"<br>{zustand[1][0]} übergeben" if st == 0 else ""),
                           showarrow=False)
        fig.add_annotation(x=x * 1.55, y=y * 1.55, text="Platz", showarrow=False, yshift=-26, font=dict(size=10))
    daneben = {0: 0, 1: 0}
    xs, ys, texte, hover = [], [], [], []
    for v in zustand[0]:
        lage, ort, ziel, bruecke, k, blk, phase = v
        if lage == RZ.WEG:
            continue
        if lage == RZ.SPUR:
            x, y = lage_zelle[ort]
        else:
            zelle = stationen[ort][1]
            bx, by = lage_zelle[zelle]
            if lage == RZ.PLATZ:
                x, y = bx * 1.55, by * 1.55
            else:
                versatz = daneben[ort]
                daneben[ort] += 1
                x, y = bx * 1.55 + (0.5 if by else 0) * (1 if versatz == 0 else -1), by * 1.55 + (0.5 if bx else 0) * (1 if versatz == 0 else -1)
        xs.append(x)
        ys.append(y)
        texte.append(f"C{k + 1}" if k >= 0 else "–")
        hover.append(f"Fahrzeug mit Container {k + 1}" if k >= 0 else "Fahrzeug ohne Auftrag")
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=texte, textfont=dict(color="white", size=12), textposition="middle center",
                             marker=dict(size=30, color=C.COLOR_BRUECKE[0]), hovertext=hover, hoverinfo="text", showlegend=False))
    fig.add_annotation(x=0, y=0, showarrow=False, font=dict(size=14, color=C.COLOR_FERTIG if ende_moeglich else C.COLOR_STILLSTAND),
                       text="<b>Ende noch möglich:<br>" + ("ja" if ende_moeglich else "nein") + "</b>")
    fig.add_trace(go.Scatter(x=[-2.5, 2.5], y=[-2.4, 2.4], mode="markers", marker=dict(opacity=0), hoverinfo="skip", showlegend=False))
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x")
    fig.update_layout(height=420, margin=dict(l=5, r=5, t=10, b=5))
    return fig


# ---------------------------------------------------------------------- Diagramme der Experimente


def _achsen(fig, x_titel, y_titel, kategorien=True):
    fig.update_xaxes(title_text=x_titel, fixedrange=True)
    if kategorien:
        fig.update_xaxes(type="category")
    fig.update_yaxes(title_text=y_titel, fixedrange=True)
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=90, b=10),
                      legend=dict(orientation="h", yref="container", y=1.0, yanchor="top", x=0))
    return fig


def build_ohne_ende(reihen, x_titel, y_titel, y_max=105):
    """Linien „Läufe ohne Ende“: [(Name, x-Beschriftungen, Werte, Farbe, Strich)]."""
    fig = go.Figure()
    for name, x, y, farbe, strich in reihen:
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines+markers", name=name, line=dict(color=farbe, dash=strich)))
    fig = _achsen(fig, x_titel, y_titel)
    fig.update_yaxes(range=[-3, y_max])
    return fig


def build_kern(paare, zellentext):
    """Verteilung der Kerngröße, getrennt nach Zahl der Brücken im Kern: [(Fahrzeuge, Brücken, Anzahl)]."""
    groessen = sorted({f for f, _, _ in paare})
    fig = go.Figure()
    for i, bruecken in enumerate(sorted({b for _, b, _ in paare})):
        je = {f: a for f, b, a in paare if b == bruecken}
        fig.add_trace(go.Bar(x=[str(f) for f in groessen], y=[je.get(f, 0) for f in groessen],
                             name=f"{bruecken} {'Brücke' if bruecken == 1 else 'Brücken'} in Kernen",
                             marker_color=FARBEN_VARIANTEN[i % len(FARBEN_VARIANTEN)]))
    fig.update_layout(barmode="stack")
    fig = _achsen(fig, "Fahrzeuge in Kernen", "Stillstände")
    fig.update_xaxes(categoryorder="array", categoryarray=[str(f) for f in groessen])
    return fig


def build_durchsatz(reihen):
    """Durchsatz über die Flotte: [(Name, Flotten, Werte oder None, Farbe, Strich)]."""
    fig = go.Figure()
    for name, x, y, farbe, strich in reihen:
        fig.add_trace(go.Scatter(x=[str(v) for v in x], y=y, mode="lines+markers", name=name, line=dict(color=farbe, dash=strich),
                                 connectgaps=False))
    fig = _achsen(fig, "Fahrzeuge N", "Container je Stunde")
    fig.update_yaxes(rangemode="tozero")
    return fig


def build_verlust(reihen):
    fig = go.Figure()
    for i, (name, x, y) in enumerate(reihen):
        fig.add_trace(go.Scatter(x=[str(v) for v in x], y=y, mode="lines+markers", name=name,
                                 line=dict(color=FARBEN_VARIANTEN[i % len(FARBEN_VARIANTEN)]), connectgaps=False))
    return _achsen(fig, "Fahrzeuge N", "Verlust in %")


def build_blockierarten(zeilen):
    fig = go.Figure()
    x = [f"({z['B'][0]}, {z['B'][1]})" for z in zeilen]
    for i, art in enumerate(("BAS", "BBS", "RS")):
        fig.add_trace(go.Bar(x=x, y=[z[art] for z in zeilen], name=art, marker_color=FARBEN_VARIANTEN[i]))
    fig.update_layout(barmode="group")
    return _achsen(fig, "Puffer (B1, B2)", "Aufträge je Stunde")

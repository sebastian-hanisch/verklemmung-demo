"""Konstanten: Regler-Grenzen, feste Annahmen, Messraster, Farben und Presets."""

N_MIN, N_MAX, DEFAULT_N = 1, 24, 12
S_MIN, S_MAX, DEFAULT_S = 1, 4, 2
BETRIEB_NAMEN = {"laden": "Laden (Block zur Brücke, feste Ladefolge)", "loeschen": "Löschen (Brücke zum Block, keine Reihenfolge)"}
VOLL_NAMEN = {"warten": "auf der Spur warten", "weiter": "eine Runde weiterfahren"}
GRENZEN = (0, 1, 2, 3, 4, 5, 6, 7, 8)          # Auftragsgrenze L je Brücke, 0 = aus (nur Laden)
ZELLENLAENGEN = (10, 20, 40)
DEFAULT_ZELLE = 20
GRUPPEN = (1, 2, 4, 8)                          # Spielraum in der Ladefolge (nur Laden)
SEED_MAX, DEFAULT_SEED = 999999, 35
BRUECKEN, BLOECKE, JE_BRUECKE = 3, 4, 100

# Messraster der vorgerechneten Experimente. Die 100 Zufalls-Seeds standen vor der ersten Messung fest.
MESS_SEEDS = tuple(range(1000, 1100))
FLOTTEN = (6, 9, 12, 18, 24)
PLATZZAHLEN = (1, 2, 3, 4)
FLOTTEN_DURCHSATZ = (3, 6, 9, 12, 15, 18, 21, 24)
RING_KURZ = ((40, 12), (40, 17), (40, 18), (40, 21), (40, 24), (20, 24))      # (Zellenlänge, Fahrzeuge) beim Löschen, 2 Plätze

# Mini-Ring für „entschieden, bevor man es sieht“ (zeitloses Modell)
MINI = dict(zellen=4, brueckenzellen=(0,), blockzellen=(2,), plaetze=1, je_bruecke=3, fahrzeuge=2)
MINI_ZUSTANDSGRENZE = 20_000

COLOR_BRUECKE = ("#4c78a8", "#e45756", "#54a24b")      # Fahrzeugfarbe nach der Brücke seines Auftrags
COLOR_OHNE = "#9d9d9d"
COLOR_KERN = "#b279a2"
COLOR_ZELLE = "rgba(128,128,128,0.45)"
COLOR_PLATZ = "rgba(128,128,128,0.85)"
COLOR_STILLSTAND, COLOR_KREIS, COLOR_FERTIG, COLOR_ABBRUCH = "#e45756", "#f58518", "#54a24b", "#9d9d9d"

_BASIS = {"n": DEFAULT_N, "s": DEFAULT_S, "betrieb": "laden", "voll": "warten", "grenze": 0, "zelle": DEFAULT_ZELLE, "gruppe": 1,
          "seed": DEFAULT_SEED}


def _preset(**abweichung):
    return {**_BASIS, **abweichung}


PRESETS = {
    "Der Ring steht": _preset(),
    # Ausgesucht: Bei Zufalls-Seed 35 läuft diese Einstellung durch; 9 ist der kleinste Seed ab 1, der das Kriterium erfüllt.
    "Erst kurz vor Schluss": _preset(n=6, seed=9),
    "L = s: läuft durch, nur 6 arbeiten": _preset(grenze=2),
    "Ein Auftrag zu viel": _preset(grenze=3),
    "Es fährt noch, nichts geht voran": _preset(voll="weiter"),
    "Ring zu kurz": _preset(betrieb="loeschen", zelle=40, n=24),
}
PRESET_HELP = {
    "Der Ring steht": "Laden, 12 Fahrzeuge, 2 Warteplätze je Station, an voller Station wird auf der Spur gewartet.",
    "Erst kurz vor Schluss": "6 Fahrzeuge. Ausgesuchter Zufalls-Seed: Von 100 festen Zufalls-Seeds enden nur wenige im Stillstand, und erst kurz vor Schluss.",
    "L = s: läuft durch, nur 6 arbeiten": "12 Fahrzeuge, aber je Brücke höchstens 2 Container gleichzeitig unterwegs (Auftragsgrenze L = s).",
    "Ein Auftrag zu viel": "Wie das Preset darüber, aber L = 3: je Brücke ein Container mehr gleichzeitig unterwegs, als eine Station Warteplätze hat.",
    "Es fährt noch, nichts geht voran": "An einer vollen Station fährt das Fahrzeug eine Runde weiter, statt auf der Spur zu warten.",
    "Ring zu kurz": "Löschen, 40-m-Zellen (18 Zellen), 24 Fahrzeuge: Hier gibt es keine Ladefolge.",
}

# Derselbe Text steht in der App und in der README (tests/test_claims.py vergleicht beide).
ANNAHMEN_MARKDOWN = """
**Annahmen** (alle Anlagenwerte sind angenommen, an keinem Betrieb gemessen):
* 3 Containerbrücken zu je 100 Containern, 4 Stapelblöcke mit je einem Blockkran, N Fahrzeuge. Abstände: Brücken 60 m, Blöcke 80 m, dazwischen zwei
  Verbindungen zu 150 m; Fahrt 6 m/s. Zellen je Abschnitt: Meter durch Zellenlänge, auf ganze Zellen gerundet (genau die Hälfte zur geraden), mindestens 1.
* Brücke: Schiffsseite 80 s (lognormal, Variationskoeffizient 0,25), Übergabe 20 s. Blockkran: 1,6 s je Stellplatzabstand (30 Stellplätze), 60 s allein
  (lognormal, 0,25), 30 s Übergabe. Beim Laden wird der Blockkran mit der Übergabe frei, beim Löschen 60 s später (die Zeit allein).
* **Vergabe:** Ein freies Fahrzeug nimmt den nächsten Container der Brücke mit den wenigsten Containern unterwegs, dann dem kürzeren Weg, dann der
  kleineren Nummer. Jeder Block ist gleich oft Ziel oder Quelle. Ohne weiteren Auftrag verlässt das Fahrzeug das System.
* **Ladefolge:** Die Brücke übernimmt beim Laden in Nummernfolge, mit Spielraum g beliebig innerhalb der Gruppe. Beim Löschen bekommt das am längsten
  wartende Fahrzeug den nächsten Container.
* **Spur:** Eine Zelle wird nur betreten, wenn sie frei ist; **ein voller Ring rückt nicht gleichzeitig weiter.** Vorfahrt: Durchfahrt vor Ausfahrt. Ein
  Warteplatz wird erst frei, wenn das Fahrzeug in die nächste Spurzelle eingefahren ist.
* **Start:** Fahrzeug i steht neben der Spur an Block i modulo 4, ohne Platz und Zelle; liegt sein erstes Ziel dort, ist es angekommen. Anfangs können
  deshalb mehr als s Fahrzeuge an einem Block stehen.
* **Zeit und Vorrang:** ganze Ticks zu 1/300 s; Lognormalwerte auf Ticks gerundet. Ereignisse in der Reihenfolge (Zeit, Rang, laufende Nummer): Ende der
  Übergabe an der Brücke 0, Brücke bereit 1, Blockkran gibt das Fahrzeug frei 2, Blockkran frei 3, Zellenzeit endet 4, geräumter Platz nutzbar 5 (in
  dieser Demo nicht benutzt), Überwachung 9. Was ein Ereignis unmittelbar auslöst, geschieht in demselben Ereignis.
* **Durchsatz:** Container je Stunde zwischen 10 % und 90 % der Fertigzeiten (Laden: Ende der Übergabe plus Schiffsseite; Löschen: Ende der Übergabe).

**Grenzen:**
* Die vorgerechneten Häufigkeiten gelten für 100 feste Zufalls-Seeds je Zelle und für dieses Raster.
* Der Nachweis „für immer zu“ ist hinreichend, nicht notwendig: Dass der Lauf nicht mehr fertig werden kann, kann schon früher feststehen. Der frühestmögliche
  Zeitpunkt ist nur im Mini-Ring durch vollständige Suche bestimmt.
* Das zeitlose Modell des Mini-Rings erlaubt jede Reihenfolge, auch beim Blockkran. „Ende noch möglich: ja“ heißt dort nicht, dass es unter den Dauern und
  Vorfahrten des zeitlichen Laufs erreicht wird; „nein“ gilt auch für sie, soweit jeder Schritt des zeitlichen Laufs im zeitlosen Modell erlaubt ist; das ist an geprüften Läufen nachgeprüft, nicht allgemein gezeigt.
* Die Blockierarten sind nur für exponentielle Dauern in einer Reihe und für den Durchsatz bei immer vorhandenen Aufträgen gerechnet. Von BBS gibt es mehrere
  Arten ([Ramesh und Manoharan 2025](https://ojs.srce.hr/crorr/article/view/32466)); gezeigt ist die Fassung, in der der Platz der Folgestation als Zielplatz zählt.

**Bekannte Probleme und Unsicherheiten:**
* Einzelne Läufe streuen stark darin, nach wie vielen Übergaben sie stehen bleiben.
* Der Preset „Erst kurz vor Schluss“ zeigt einen **ausgesuchten** Zufalls-Seed: Bei dieser Einstellung ist der Stillstand selten.
* Ob die Erkennung der ausweglosen Kreisfahrt jede Kreisfahrt erfasst, ist nicht bewiesen. Ein Lauf, in dem Fahrzeuge endlos fahren, ohne dass jede offene
  Brücke zu ist, würde als „Abbruch ohne Befund“ gezählt.
"""

# Verklemmung I – warum das System stehen bleibt – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-verklemmung-demo.streamlit.app/)**

Eine Demo der Linie „Ereignisdiskrete Simulation“ in der „Konzepte“-Reihe für die Website „Sebastian Hanisch – Operations Research und Machine Learning“.
Die Wurzel der Linie, „Die Ereignisuhr“, kennt nur Tätigkeiten, die beginnen können. Hier kann eine Tätigkeit nicht beginnen, weil ein Platz fehlt, und hält
dabei selbst einen belegt. Vehikel ist ein Umschlaghof mit Einbahnring: 3 Containerbrücken, 4 Stapelblöcke mit Blockkränen, N Fahrzeuge, je Station s
Warteplätze neben der Spur, 100 Container je Brücke. Alle Anlagenwerte sind Annahmen, an keinem Betrieb gemessen.

## Warum dieses Problem

**Warum bleibt das System stehen, und ab wann steht das fest?** „Es steht“ kann zweierlei heißen: Entweder ist die Ereignisliste leer, oder es fährt noch
etwas, aber es wird nie wieder eine Übergabe geben. Die Demo trennt beides, zeigt beim Stillstand den Wartekreis dahinter und einen Zeitpunkt, ab dem nachweislich feststeht, dass der Lauf nicht mehr fertig
werden kann.

## Modell

Der Annahmentext steht wortgleich in der App (Ausklapper „⚠️ Annahmen, Grenzen und bekannte Probleme“).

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

## Methodik

- **Zeitlauf** (`ring_kern.py`): Ereignisliste in ganzen Ticks, eine Funktion je Regel. Was an voller Station und bei der Vergabe geschieht, entscheidet eine
  Regelschnittstelle (`vkl_regeln.py`: warten, weiterfahren, Auftragsgrenze).
- **Vier Ausgänge, getrennt erkannt:** *läuft durch*; *Stillstand* (außer der Überwachung keine Ereignisse); *ausweglose Kreisfahrt* (Fahrzeuge fahren, aber jede
  Brücke mit offenen Containern ist nachweislich für immer zu); *Abbruch ohne Befund* (eine Zeit- oder Schrittgrenze greift ohne Nachweis; eine Schrittgrenze
  zählt immer als Abbruch).
- **Brücke für immer zu** (nur Laden): Alle s Plätze halten Fahrzeuge, die auf die Übergabe warten, und keines bringt einen Container der laufenden Gruppe.
- **Wartegraph und Kern** (`vkl_wartegraph.py`): Jede Wartebeziehung ist ein ODER; der Kern sind die Knoten, von denen aus alles Erreichbare zurückführt.
- **Zeitloses Modell** (`ring_zustand.py`): ohne Uhr, jeder mögliche Schritt darf als nächster geschehen; ohne Code aus dem Zeitlauf. Dient als zweiter
  Rechenweg und für die vollständige Suche im Mini-Ring.
- **Blockierarten** (`vkl_blockierarten.py`, eigener Reiter): Stationen in einer Reihe mit exponentiellen Dauern, exakte Markov-Kette für BAS, BBS und RS.

## Befunde (gemessen, keine Behauptungen)

Alle Ring-Zahlen: 100 feste Zufalls-Seeds (1000 bis 1099) je Zelle; wo nichts anderes steht, Laden, 20-m-Zellen, ohne Auftragsgrenze, g = 1.

| Frage | Befund |
|---|---|
| Stillstand oder Kreisfahrt? | Im Raster mit N = 6, 9, 12, 18, 24 und s = 1 bis 4: **auf der Spur warten** 1 392 Stillstände und 0 Kreisfahrten in 2 000 Läufen; **weiterfahren** 0 Stillstände und 1 443 Kreisfahrten in 2 000 Läufen. In allen 68 Ladezellen aller Experimente: 0 Abbrüche ohne Befund. Überall war N kleiner als die Zahl der Zellen (34). |
| Weiterfahren statt Warten: öfter ein Ende? | In keiner der 20 Zellen bleiben damit weniger Läufe ohne Ende als beim Warten, in 14 gleich viele, in 6 mehr. |
| Ab wann steht es fest? | In allen 4 323 nicht endenden Läufen beim Laden (68 Zellen) war vorher eine Brücke für immer zugefallen. Oft arbeiten danach andere Brücken noch weiter, nicht immer; besonders ausgeprägt beim Weiterfahren mit N = 9, s = 2: Dort fällt die erste Brücke im Median nach 3 Übergaben zu, und danach folgen im Median noch 101. |
| Plätze und Flotte (Warten) | s = 2: ohne Ende bei N = 6 / 9 / 12 / 18 / 24 in 5 / 98 / 100 / 100 / 100 von 100 Läufen. N = 12: bei s = 1 / 2 / 3 / 4 in 100 / 100 / 85 / 0. |
| Wächst der Anteil der Läufe ohne Ende überall mit N? | **Nein.** Mit mehr Plätzen steigt er in keiner Zelle, mit mehr Fahrzeugen sinkt er aber an einer Stelle: Bei s = 4 (Warten) sind es bei N = 6 / 9 / 12 / 18 / 24 0 / 3 / 0 / 93 / 100 Läufe ohne Ende. |
| Woraus besteht der Stillstand? | Jeder Stillstand aller Experimente (2 973) hat einen Kern. Mit Brücke im Kern hat er beim Laden mindestens s + 1 Fahrzeuge, bei s = 1 bis 4 kommt genau s + 1 vor. Von diesen 2 973 Stillständen bestehen 445 aus mehreren getrennten Kernen. N = 12, s = 2: In 55 von 100 Läufen ist es genau ein Kern aus 3 Fahrzeugen und 1 Brücke; in 17 Läufen sind es mehrere getrennte Kerne (Diagramm und Summen zählen sie je Lauf zusammen). Bei mehreren Plätzen je Station reicht ein Wartekreis allein nicht: Maßgeblich ist der Kern. |
| Wann kommt er? | N = 12, s = 2: im Median nach 4 Übergaben (10 %: 1, 90 %: 12). N = 6: nur in 5 von 100 Läufen, und erst kurz vor Schluss. |
| Wie kommt es dazu? | In jedem nicht endenden Ladelauf waren an einer Brücke vorher mehr als s Container gleichzeitig unterwegs. Mit N höchstens 3 · s geschah das erst, nachdem eine Brücke alle Container vergeben hatte. |
| L = s gegen L = s + 1 (s = 2) | L = 2: 0 von 800 Läufen ohne Ende (N = 3 bis 24). L = 3: 0 bei N = 3, 3 bei N = 6, je 98 bei N = 9 bis 24. **Das sind keine sechs unabhängigen Belege:** Mit L = 3 ist der Lauf ab N = 9, mit L = 2 ab N = 6 Zug um Zug derselbe (höchstens 3 · L Fahrzeuge haben einen Auftrag). Dass bei L = s keine Brücke zufallen kann, ist Abzählen; gemessen sind Häufigkeit und Preis. |
| Was kostet L = 2? | Ab N = 6 liefern alle Flotten 73,3 Container je Stunde (Mittel). Gegen den Ring ohne Kapazitätsgrenze sind das bei N = 6 / 9 / 12 / 18 / 24 0,5 / 17,4 / 24,1 / 29,7 / 31,5 % weniger. |
| Spielraum in der Ladefolge | N = 12, s = 2, g = 1 / 2 / 4 / 8: ohne Ende in 100 / 99 / 84 / 65 von 100 Läufen; N = 9: 98 / 79 / 51 / 32; N = 18: 100 / 100 / 100 / 87. Mehr Spielraum senkt den Anteil also nicht bei jeder Stufe. |
| Rückstau beim Löschen (kein Stillstand in diesem Experiment) | Verlust gegen den Ring ohne Kapazitätsgrenze, 20-m-Zellen, über N = 6, 9, 12, 18, 24: 1 Platz 5,4 bis 13,0 %, 2 Plätze 1,0 bis 5,3 %, 4 Plätze 0,2 bis 0,8 %. Mit unbegrenzt vielen Plätzen bei 10, 20 und 40 m ist der größte Wert 0,62 %. |
| Ring zu kurz (Löschen, 2 Plätze, 40 m: 18 Zellen) | Stillstände bei N = 12 / 17 / 18 / 21 / 24: 0 / 0 / 0 / 1 / 92 von 100; alle mit voll belegter Spur und ohne Brücke im Kern. Bei 20-m-Zellen und N = 24: 0. So viele Fahrzeuge wie Zellen genügen allein nicht. |
| Entschieden, bevor man es sieht (Mini-Ring, zeitlos) | 4 Zellen, 1 Brücke, 1 Block, 1 Platz, 2 Fahrzeuge, 3 Container, Warten: 153 Zustände; von 40 aus ist das Ende unerreichbar, der früheste nach 2 Schritten; 2 Zustände haben keinen Schritt, der kürzeste Weg dorthin hat 9. Weiterfahren: 197 Zustände, 58 ohne erreichbares Ende, **keiner** ohne Schritt (ausweglose Kreisfahrt). Mit L = 1 (= s) bei beidem: 60 Zustände, von jedem ist das Ende erreichbar. |
| Blockierarten (3 Stationen je 2 min) | Ohne Puffer BAS 16,92, BBS und RS 12,00 Aufträge je Stunde (BAS +41,0 %); Puffer (1, 1): 20,11 gegen 17,33 (+16,0 %). RS = BBS gilt hier exakt, gerechnet für exponentielle Dauern in einer Reihe; für andere Verteilungen ist das nicht gesichert und nicht gemessen. |
| Ändert die Blockierart die Pufferwahl? | Kaum: In 40 Gitterpunkten kostet „nach BAS geplant, BBS gebaut“ an 2 Punkten mindestens 1 % (größter Verlust 1,53 %), und die beiden sind Spiegelbilder, also ein Fund. Die Gegenrichtung höchstens 0,34 %. An 35 Punkten sind dieselben Verteilungen die besten. |

## Presets

Die Kriterien gelten für den gezeigten Zufalls-Seed. Gezeigt wird Zufalls-Seed 35, der Standardwert; nur „Erst kurz vor Schluss“ erfüllt sein Kriterium damit
nicht. Dort läuft der Lauf mit Seed 35 durch; gezeigt ist der **ausgesuchte** Seed 9, der kleinste ab 1, der das Kriterium erfüllt. Diese Auswahlregel wurde
festgelegt, nachdem ein erster Probelauf mit Seed 35 schon zu sehen war; die Kriterien blieben unverändert.

| Preset | Einstellung | Kriterium (gezeigter Lauf) | erfüllt von 100 Zufalls-Seeds (1000 bis 1099) |
|---|---|---|---|
| Der Ring steht | Laden, N = 12, s = 2, warten | Stillstand, Brücke im Kern, 1 bis 11 Übergaben | 79 |
| Erst kurz vor Schluss | N = 6 | Stillstand nach mindestens 280 Übergaben; mehr als s unterwegs erst nach Vergabeende einer Brücke | 5 |
| L = s: läuft durch, nur 6 arbeiten | N = 12, L = 2 | alle 300 Übergaben, nie mehr als 2 je Brücke unterwegs, Durchsatz höchstens 2 % anders als mit N = 6 ohne Grenze | 95 (in den übrigen 5 bleibt der Vergleichslauf stehen) |
| Ein Auftrag zu viel | N = 12, L = 3 | Stillstand | 98 |
| Es fährt noch, nichts geht voran | N = 12, weiterfahren | ausweglose Kreisfahrt; in der letzten Stunde 0 Übergaben, Fahrzeuge in Bewegung | 100 |
| Ring zu kurz | Löschen, 40 m, N = 24, s = 2 | Stillstand, alle 18 Zellen belegt, keine Brücke im Kern | 92 |

## Ehrliche Grenzen

- Eine einzige Fahrspur, auf der auch gewartet wird: Aus der Demo folgt nicht,
  dass ein Terminal so verklemmt.
- Ein voller Ring rückt nicht gleichzeitig weiter. An dieser Festlegung hängt der gezeigte Stillstand ohne Brücke im Kern.
- „Weiterfahren steht nie“ ist keine allgemeine Aussage: Mit mehr Fahrzeugen als Zellen gibt es auch beim Weiterfahren
  Stillstände (gezeigt mit 24 Fahrzeugen auf 18 Zellen: beim Löschen und in einem Ladelauf). So viele Fahrzeuge wie Zellen genügen dafür nicht von selbst.
- Dass „jede offene Brücke zu“ jede ausweglose Kreisfahrt erfasst, ist nicht bewiesen. Im Raster endete kein Lauf als Abbruch ohne Befund.
- Die Häufigkeiten gelten für dieses Raster und diese angenommenen Zeiten.
- Was den Stillstand sicher verhindert und was das kostet, behandelt diese Demo nicht („Verklemmung II“).

## Verifikation

- **Einheiten:** jede Regel an einer von Hand gerechneten Mini-Instanz (Geometrie, Vorrangregel, Vergabe, Zellen und Plätze, Auftragsgrenze, Laden und Löschen
  Tick für Tick, Regelschnittstelle mit Attrappen-Regel).
- **Ausgänge:** Stillstand, ausweglose Kreisfahrt und Abbruch je einzeln, auch der Fall „ein Fahrzeug kreist 3 600 s ohne Fortschritt, aber keine Brücke ist
  zu“ (Abbruch; mit längerem Fenster läuft er durch).
- **Zeitloses Modell als zweiter Weg:** Jeder Schritt der geprüften Läufe ist dort erlaubt, ein Stillstand hat dort keinen Schritt mehr; auf kleinen
  Zufallsringen liegt der Endzustand jeder geprüften Kreisfahrt und jeder geprüfte Zustand mit zugefallener Brücke so, dass das Ende unerreichbar ist
  (vollständige Suche). Vier abgeschwächte Fassungen des Nachweises „zu“ scheitern an dieser Prüfung
  (je an einer dafür ausgesuchten Instanz).
- **Zweite Umsetzung** (`tests/referenz/ring_blind.py`, nur nach einer Beschreibung geschrieben, exakte Brüche): 8 Zellen mit je 6 Zufalls-Seeds, Ende ja/nein
  und Zahl der Übergaben in höchstens einem Lauf je Zelle verschieden, Durchsatz höchstens 1 %. Sie deckt Warten auf der Spur, Auftragsgrenze und Löschen ab,
  **nicht** das Weiterfahren, nicht den Spielraum g und nicht die Einordnung der Ausgänge.
- **Wartegraph:** Kern gegen die Verdichtung starker Komponenten in `networkx`; an 10 ganzen Läufen nach jedem Ereignis geprüft: Kein Kern verschwindet wieder, endende
  Läufe haben keinen, jeder Stillstand hat einen, und keine zugefallene Brücke öffnet sich wieder. Ohne Kern kann trotzdem ein Fahrzeug für immer warten (eigener
  Test an einer Kreisfahrt).
- **Spurprüfer** (`ring_pruefer.py`): liest nur das Protokoll; eingeschleuste Verletzungen findet er. Er sieht nicht, ob eine Regel wirkt; dafür stehen die
  Zweig-Tests (jede Auswahl ändert auf mindestens einer Instanz das Ergebnis, jeder Zweig läuft).
- **Blockierarten:** Zweistationen-Formel, 3 Stationen ohne Puffer (BBS: 0,4 μ), Umkehrbarkeit, Rekursion der Abgangszeiten ohne Zustandsraum.
- **Oberfläche:** jedes Preset mit seinem Kriterium, jeder Regler an Minimum und Maximum, Ecken der Reglergrenzen, ein Lauf mit allen Reglern am Maximum, ausgeblendete Regler, Layout, Footer.
- **Nicht unabhängig:** Zeitlauf, zeitloses Modell und Spurprüfer stammen aus derselben Quelle; ein gemeinsamer Denkfehler in den Annahmen fiele so nicht auf.
  Die vorgerechnete Datei wird nicht vollständig neu gerechnet (erster Lauf jeder Zelle, zwei ganze Zellen, 6 Punkte der Tabelle B).

## Dateistruktur

| Datei | Zweck |
|---|---|
| `.github/workflows/tests.yml` | CI: Push, Pull Request, wöchentlicher Canary |
| `.gitignore` | venv, Caches, Streamlit-Secrets |
| `.streamlit/config.toml` | Streamlit-Einstellungen (keine Nutzungsstatistik) |
| `app.py` | Streamlit-App |
| `generate_precomputed.py` | rechnet die Experimente und Tabelle B vor |
| `modul_frisch.py` | lädt geänderte Hilfsmodule neu |
| `precomputed_sweep.json` | vorgerechnete Zellen (126 Zellen zu 100 Läufen, 40 Punkte der Tabelle B) |
| `requirements-dev.txt` | Laufzeit plus pytest und networkx (Gegenprobe) |
| `requirements.txt` | Laufzeit-Bibliotheken |
| `ring_kern.py` | Zeitlauf: Geometrie, Ticks, Ereignisliste, Handler, Regelschnittstelle, Ausgänge |
| `ring_pruefer.py` | Spurprüfer auf dem Protokoll |
| `ring_zustand.py` | zeitloses Modell mit vollständiger Suche |
| `vkl_blockierarten.py` | Markov-Kette und Rekursion für BAS, BBS, RS |
| `vkl_constants.py` | Regler, Messraster, Presets, Annahmentext |
| `vkl_evaluation.py` | Kennzahlen, Zusammenfassung, Verdikte |
| `vkl_layout.py` | fester Kopf |
| `vkl_mini.py` | Mini-Ring: Suche und gezeigter Weg |
| `vkl_pdf_export.py` | PDF-Bericht zum gezeigten Lauf |
| `vkl_presets.py` | Permalink, Presets, ausgeblendete Regler |
| `vkl_regeln.py` | warten, weiterfahren, Auftragsgrenze |
| `vkl_rng.py` | SplitMix64 (unveränderte Vorlage) |
| `vkl_uebersetzung.py` | Zeitlauf Schritt für Schritt im zeitlosen Modell |
| `vkl_visualization.py` | Plotly-Abbildungen |
| `vkl_wartegraph.py` | Wartegraph und Kern |
| `vkl_zufall.py` | Aufträge: ein Strom je Zweck und Brücke |
| `tests/` | Tests und die zweite Umsetzung unter `tests/referenz/` |

## Bewusst nicht umgesetzt

Regeln, die den Stillstand allgemein verhindern, vermeiden, erkennen oder auflösen, samt Preisen und Beweis (Thema von „Verklemmung II“); die Regelschnittstelle dafür
ist angelegt. Mehrere Spuren, Kreuzungen, gleichzeitiges Weiterrücken eines vollen Rings, Doppelspiele und Ausfälle. Blockierarten mit anderen als
exponentiellen Dauern.

**Literatur:** Arpaci-Dusseau, R. H. und Arpaci-Dusseau, A. C.: *Operating Systems: Three Easy Pieces*, Kapitel
[Common Concurrency Problems](https://pages.cs.wisc.edu/~remzi/OSTEP/threads-bugs.pdf) (daraus die vier Bedingungen). Coffman, E. G., Elphick, M. J.,
Shoshani, A. (1971): System Deadlocks. *ACM Computing Surveys* 3(2), zitiert nach diesem Kapitel.

## Lokal ausführen

Gerechnet und getestet mit Python 3.14; die CI prüft mit Python 3.12.

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Die vorgerechnete Datei neu erzeugen: `python generate_precomputed.py --prozesse 3`.

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

351 Tests. Gebaut mit Streamlit, Plotly, NumPy und fpdf2.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html).

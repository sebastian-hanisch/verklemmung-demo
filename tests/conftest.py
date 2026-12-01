"""Gemeinsame Helfer und die Mini-Instanzen, an denen jede Einheit von Hand nachgerechnet ist (DEMO-PLAYBOOK §1b)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent / "referenz"))

import ring_kern as K  # noqa: E402


def auftraege(schiff, allein, block, stellplatz=None):
    """Aufträge aus Listen je Brücke (Zeiten in Ticks)."""
    stellplatz = stellplatz or [[0] * len(z) for z in schiff]

    def tupel(tab):
        return tuple(tuple(z) for z in tab)

    return K.Auftraege(schiff=tupel(schiff), allein=tupel(allein), stellplatz=tupel(stellplatz), block=tupel(block))


# Mini Laden: 1 Brücke, 1 Block, 1 Fahrzeug, 3 Container, 20-m-Zellen.
# Ring: 8 Zellen Brücke -> Block, 8 Zellen zurück (150 m / 20 m = 7,5, zur geraden Zahl 8). Zelle 1 000 Ticks.
MINI_LADEN = auftraege(schiff=[[30000] * 3], allein=[[6000] * 3], block=[[0] * 3], stellplatz=[[0, 10, 10]])

# Mini Löschen: wie oben mit 2 Containern.
MINI_LOESCHEN = auftraege(schiff=[[30000] * 2], allein=[[6000] * 2], block=[[0] * 2], stellplatz=[[0, 10]])


def konfig_mini(**kw):
    basis = dict(q=1, b=1, n=1, je_bruecke=3, s=1)
    basis.update(kw)
    return K.Konfig(**basis)


# Falsche Reihenfolge: 1 Brücke, 2 Blöcke, 2 Container, 2 Fahrzeuge. Container 0 kommt von Block 1 (lange Kranzeit), Container 1 von Block 2.
# Ring: Brücke Zelle 0, Block 1 Zelle 8, Block 2 Zelle 12, 20 Zellen. Fahrzeug 1 ist bei 12 000 beladen, fährt 8 Zellen und nimmt bei 20 000
# den Platz. Fahrzeug 0 ist erst bei 109 000 beladen und kommt bei 121 000 an.
FALSCHE_FOLGE = auftraege(schiff=[[3000, 3000]], allein=[[100000, 3000]], block=[[0, 1]])


def konfig_folge(**kw):
    basis = dict(q=1, b=2, n=2, je_bruecke=2, s=1)
    basis.update(kw)
    return K.Konfig(**basis)


# Richtige Reihenfolge, aber die Brücke braucht nach der ersten Übergabe 2 000 000 Ticks (länger als die 1 080 000 des Fensters).
# 1 Brücke, 1 Block (16 Zellen): Der Blockkran lädt die Fahrzeuge der Nummer nach (fertig bei 12 000, 24 000, 36 000), sie kommen 8 000
# Ticks später an. Container 0 wird bis 26 000 übergeben; Container 1 nimmt bei 32 000 den Platz und wartet auf die Brücke.
LANGE_SCHIFFSSEITE = auftraege(schiff=[[2_000_000, 3000, 3000]], allein=[[3000] * 3], block=[[0] * 3])
LANGE_SCHIFFSSEITE_2 = auftraege(schiff=[[2_000_000, 3000]], allein=[[3000] * 2], block=[[0] * 2])

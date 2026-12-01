"""Rechnet die Experimente 1 bis 5 und die Tabelle B der Blockierarten vor und schreibt `precomputed_sweep.json`.

Aufruf: python -X utf8 generate_precomputed.py [--prozesse 3]

Alle Ring-Zellen laufen über dieselben 100 Zufalls-Seeds (`vkl_constants.MESS_SEEDS`). Jede Zelle enthält ihren ersten Lauf
vollständig, damit ein Test ihn nachrechnen kann."""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ring_kern as K
import vkl_blockierarten as B
import vkl_constants as C
import vkl_evaluation as E

ZIEL = Path(__file__).resolve().parent / "precomputed_sweep.json"


def schluessel(s: E.Settings) -> str:
    return (f"{s.betrieb}|n{s.n}|s{'u' if s.s >= K.UNBEGRENZT else s.s}|{s.voll}|L{s.grenze}|z{s.zelle}|g{s.gruppe}"
            f"|{'spur' if s.spur_begrenzt else 'frei'}")


def raster():
    """Alle Rasterzellen der fünf Experimente (ohne Dubletten)."""
    zellen = {}

    def dazu(**kw):
        s = E.Settings(**kw)
        zellen[schluessel(s)] = s

    # E1: Flotte × Plätze, beide Regeln an voller Station
    for voll in ("warten", "weiter"):
        for n in C.FLOTTEN:
            for s in C.PLATZZAHLEN:
                dazu(n=n, s=s, voll=voll)
    # E3: Auftragsgrenze L = s und L = s + 1, dazu die Reihen über die Flotte
    for n in C.FLOTTEN_DURCHSATZ:
        for grenze in (0, 2, 3):
            dazu(n=n, grenze=grenze)
        dazu(n=n, s=K.UNBEGRENZT, spur_begrenzt=False)
    # E4: Spielraum in der Ladefolge
    for n in (9, 12, 18):
        for g in C.GRUPPEN:
            dazu(n=n, gruppe=g)
    # E5: Rückstau beim Löschen
    for n in C.FLOTTEN:
        for s in (1, 2, 4):
            dazu(n=n, s=s, betrieb="loeschen")
        for z in C.ZELLENLAENGEN:
            dazu(n=n, s=K.UNBEGRENZT, betrieb="loeschen", zelle=z)
            dazu(n=n, s=K.UNBEGRENZT, betrieb="loeschen", zelle=z, spur_begrenzt=False)
    for zl, n in C.RING_KURZ:
        dazu(n=n, betrieb="loeschen", zelle=zl)
    return zellen


def _zelle(item):
    name, s = item
    return name, E.zelle(s)


def _punkt(p):
    return B.punkt_b(*p)


def rechne(prozesse=3):
    zellen = raster()
    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        ring = dict(pool.map(_zelle, zellen.items()))
        dauer_ring = time.perf_counter() - start
        punkte = list(pool.map(_punkt, list(B.gitter_b())))
    return {"meta": {"seeds": [C.MESS_SEEDS[0], C.MESS_SEEDS[-1]], "laeufe_je_zelle": len(C.MESS_SEEDS), "zellen": len(ring),
                     "laeufe": len(ring) * len(C.MESS_SEEDS)},
            "ring": dict(sorted(ring.items())), "blockierarten_b": punkte}, dauer_ring


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--prozesse", type=int, default=3)
    args = p.parse_args()
    t = time.perf_counter()
    daten, dauer_ring = rechne(args.prozesse)
    ZIEL.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"{daten['meta']['zellen']} Zellen, {daten['meta']['laeufe']} Läufe in {dauer_ring:.0f} s; insgesamt "
          f"{time.perf_counter() - t:.0f} s; {ZIEL.stat().st_size} Byte")

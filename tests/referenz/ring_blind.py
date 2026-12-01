"""Ereignisdiskreter Simulator: Containerterminal auf einem Einbahnring.

Zweite, unabhängige Umsetzung, ausschließlich nach SPEC_RING.md geschrieben.
Nur Standardbibliothek. Entscheidungen zu offenen Punkten stehen in
UNKLARHEITEN.md (beide Dateien liegen nicht in diesem Repository); die Kürzel [U..] im Quelltext verweisen auf die Liste.

Schnittstelle: simulate(cfg, jobs) -> dict(completions=list, deadlock=bool, laps=int)
"""

import heapq
from collections import deque
from fractions import Fraction

RULES = ("warten", "fenster", "fenster_vorbei", "zulassung", "flaeche")
STALL_LIMIT = 3600  # Sekunden ohne fertige Übergabe an irgendeiner Brücke


def _exact(value):
    """Zahl exakt als Bruch ihrer Dezimaldarstellung [U1]."""
    return Fraction(str(value))


class Station:
    def __init__(self, kind, index, cell):
        self.kind = kind            # "qc" oder "block"
        self.index = index
        self.cell = cell
        self.used = 0               # belegte Warteplätze
        self.track_wait = deque()   # warten in der Stationszelle auf einen Platz
        self.exit_wait = deque()    # warten auf die Ausfahrt in die Zelle dahinter


class Crane(Station):
    """Containerbrücke."""

    def __init__(self, index, cell):
        super().__init__("qc", index, cell)
        self.ready = False
        self.done = 0               # fertig übergebene Container
        self.assigned = 0           # vergebene Container
        self.under_way = 0          # vergeben, noch nicht übergeben
        self.waiting = []           # warten auf die Übergabe, in Ankunftsfolge
        self.staging = []           # Bereitstellfläche (nur "flaeche")


class Block(Station):
    """Stapelblock mit Blockkran."""

    def __init__(self, index, cell):
        super().__init__("block", index, cell)
        self.queue = deque()
        self.busy = False
        self.bay = 0


class Vehicle:
    def __init__(self, number, home):
        self.number = number
        self.location = home        # Station, an der (neben der Spur) es steht
        self.target = None
        self.qc = None
        self.k = None
        self.cell = None            # Spurzelle oder None
        self.state = "idle"
        self.slot = None            # Station, an der es einen Platz belegt
        self.first_job = True       # steht noch am Startblock ohne ersten Auftrag


class Ring:
    def __init__(self, cfg, jobs):
        self.q = int(cfg["q"])
        self.b = int(cfg["b"])
        self.n = int(cfg["n"])
        self.per_qc = int(cfg["jobs_per_qc"])
        self.mode = cfg["mode"]
        self.rule = cfg["rule"]
        if self.mode not in ("load", "discharge"):
            raise ValueError("unbekannte Betriebsart: %r" % (self.mode,))
        if self.rule not in RULES:
            raise ValueError("unbekannte Regel: %r" % (self.rule,))
        if self.mode == "discharge" and self.rule != "warten":
            raise ValueError("Regel %r gibt es nur beim Laden" % (self.rule,))
        self.loading = self.mode == "load"
        self.siding = int(cfg["siding"])
        self.limit = cfg["L"] if self.rule == "zulassung" else None
        self.tau = _exact(cfg["cell_len"]) / _exact(cfg["speed"])
        self.gantry = _exact(cfg["gantry_per_bay"])

        def cells_for(meters):
            return max(1, round(meters / cfg["cell_len"]))  # [U2]

        qc_step = cells_for(cfg["qc_spacing"])
        apron = cells_for(cfg["apron"])
        block_step = cells_for(cfg["block_spacing"])
        first_block = (self.q - 1) * qc_step + apron
        self.size = first_block + (self.b - 1) * block_step + apron
        self.cranes = [Crane(i, i * qc_step) for i in range(self.q)]
        self.blocks = [Block(j, first_block + j * block_step)
                       for j in range(self.b)]
        self.station_at = {s.cell: s for s in self.cranes + self.blocks}
        self.cells = [None] * self.size

        def table(name):
            return [[_exact(jobs[name][c][k]) for k in range(self.per_qc)]
                    for c in range(self.q)]

        self.ship = table("ship")
        self.solo = table("solo")
        self.hand = table("hand")
        self.transfer = table("transfer")
        self.bay = table("bay")
        self.block_of = [[int(jobs["block"][c][k]) for k in range(self.per_qc)]
                         for c in range(self.q)]

        self.vehicles = [Vehicle(i, self.blocks[i % self.b])
                         for i in range(self.n)]
        self.parked = []
        self.completions = []
        self.laps = 0
        self.now = Fraction(0)
        self.last_handover = Fraction(0)
        self.events = []
        self.sequence = 0

    # ---------------------------------------------------------------- Ablauf

    def schedule(self, delay, action, *args):
        self.sequence += 1
        heapq.heappush(self.events,
                       (self.now + delay, self.sequence, action, args))

    def run(self):
        # Zuerst die Bereit-Zeitpunkte der Brücken, dann die Vergabe.
        for crane in self.cranes:
            if self.per_qc > 0:
                first = Fraction(0) if self.loading else self.ship[crane.index][0]
                self.schedule(first, self.on_crane_ready, crane)
        for vehicle in self.vehicles:
            self.schedule(Fraction(0), self.assign, vehicle)
        while self.events:
            if self.events[0][0] > self.last_handover + STALL_LIMIT:  # [U3]
                break
            time, _, action, args = heapq.heappop(self.events)
            self.now = time
            action(*args)
            self.after_event()
        total = self.q * self.per_qc
        return dict(
            completions=[float(t) for t in sorted(self.completions)],  # [U4]
            deadlock=len(self.completions) < total,
            laps=self.laps,
        )

    def after_event(self):
        """Haken für Prüfungen; tut im Normalbetrieb nichts."""

    # ------------------------------------------------------------------ Spur

    def enter_cell(self, vehicle, cell):
        assert self.cells[cell] is None
        self.cells[cell] = vehicle
        vehicle.cell = cell
        vehicle.state = "driving"
        self.schedule(self.tau, self.on_cell_time_over, vehicle)

    def on_cell_time_over(self, vehicle):
        station = self.station_at.get(vehicle.cell)  # [U5]
        if station is not None and station is vehicle.target:
            self.at_target(vehicle, station)
        else:
            self.advance(vehicle)

    def advance(self, vehicle):
        """In die nächste Zelle rücken oder in der eigenen darauf warten."""
        old = vehicle.cell
        new = (old + 1) % self.size
        if self.cells[new] is None:
            self.cells[old] = None
            self.enter_cell(vehicle, new)
            self.cell_freed(old)
        else:
            vehicle.state = "blocked"

    def cell_freed(self, cell):
        """Freie Zelle sofort weitergeben: Durchfahrt vor Ausfahrt."""
        while True:
            behind = (cell - 1) % self.size
            follower = self.cells[behind]
            if follower is not None and follower.state == "blocked":
                self.cells[behind] = None
                self.enter_cell(follower, cell)
                cell = behind
                continue
            station = self.station_at.get(behind)
            if station is not None and station.exit_wait:
                self.pull_out(station.exit_wait.popleft(), cell)
            return

    def pull_out(self, vehicle, cell):
        """Ausfahrt: erst einfahren, dann den Platz freigeben."""
        self.enter_cell(vehicle, cell)
        self.release_slot(vehicle)

    def depart(self, vehicle):
        """Fahrzeug neben der Spur will zu vehicle.target ausfahren."""
        station = vehicle.location
        cell = (station.cell + 1) % self.size
        if self.cells[cell] is None:
            self.pull_out(vehicle, cell)
        else:
            vehicle.state = "exit_wait"
            station.exit_wait.append(vehicle)

    # --------------------------------------------------------------- Plätze

    def in_turn(self, crane, vehicle):
        return vehicle.k < crane.done + self.siding

    def at_target(self, vehicle, station):
        free = station.used < self.siding
        windowed = (station.kind == "qc"
                    and self.rule in ("fenster", "fenster_vorbei", "flaeche"))
        late_enough = not windowed or self.in_turn(station, vehicle)
        if self.rule == "flaeche" and station.kind == "qc":
            if late_enough and free:
                self.take_slot(vehicle, station)
            else:
                self.to_staging(vehicle, station)
        elif not late_enough:
            self.drive_on(vehicle)
        elif free:
            self.take_slot(vehicle, station)
        elif self.rule == "fenster_vorbei":
            self.drive_on(vehicle)
        else:
            vehicle.state = "slot_wait"
            station.track_wait.append(vehicle)

    def drive_on(self, vehicle):
        self.laps += 1
        self.advance(vehicle)

    def to_staging(self, vehicle, crane):
        cell = vehicle.cell
        self.cells[cell] = None
        vehicle.cell = None
        vehicle.location = crane
        vehicle.state = "staged"
        crane.staging.append(vehicle)
        self.cell_freed(cell)

    def take_slot(self, vehicle, station):
        """Platz nehmen (von der Spur aus): Zelle wird sofort frei [U6]."""
        assert station.used < self.siding
        station.used += 1
        vehicle.slot = station
        cell = vehicle.cell
        self.cells[cell] = None
        vehicle.cell = None
        vehicle.location = station
        vehicle.state = "at_station"
        self.cell_freed(cell)
        self.arrive(vehicle, station)

    def release_slot(self, vehicle):
        station = vehicle.slot
        if station is None:
            return
        vehicle.slot = None
        station.used -= 1
        if station.track_wait:
            self.take_slot(station.track_wait.popleft(), station)
        elif self.rule == "flaeche" and station.kind == "qc":
            self.move_up(station)

    def move_up(self, crane):
        """Von der Bereitstellfläche auf freie Plätze nachrücken."""
        while crane.used < self.siding:
            candidates = [v for v in crane.staging if self.in_turn(crane, v)]
            if not candidates:
                return
            vehicle = min(candidates, key=lambda v: v.k)
            crane.staging.remove(vehicle)
            crane.used += 1
            vehicle.slot = crane
            vehicle.state = "at_station"
            self.arrive(vehicle, crane)

    def arrive(self, vehicle, station):
        if station.kind == "qc":
            station.waiting.append(vehicle)
            self.try_handover(station)
        else:
            station.queue.append(vehicle)
            self.try_service(station)

    # -------------------------------------------------------------- Vergabe

    def containers_left(self):
        return any(c.assigned < self.per_qc for c in self.cranes)

    def choose_crane(self, vehicle):
        best = None
        best_key = None
        for crane in self.cranes:
            if crane.assigned >= self.per_qc:
                continue
            if self.limit is not None and crane.under_way >= self.limit:
                continue
            forward = (crane.cell - vehicle.location.cell) % self.size  # [U7]
            key = (crane.under_way, forward * self.tau, crane.index)
            if best_key is None or key < best_key:
                best, best_key = crane, key
        return best

    def assign(self, vehicle):
        """Dem freien Fahrzeug einen Auftrag geben, es parken oder entlassen."""
        crane = self.choose_crane(vehicle)
        if crane is None:
            if self.containers_left():      # nur bei "zulassung" möglich
                vehicle.state = "parked"
                self.parked.append(vehicle)
            else:
                vehicle.state = "gone"
            vehicle.target = None
            self.release_slot(vehicle)
            return
        vehicle.qc = crane.index
        vehicle.k = crane.assigned
        crane.assigned += 1
        crane.under_way += 1
        if self.loading:
            vehicle.target = self.blocks[self.block_of[vehicle.qc][vehicle.k]]
        else:
            vehicle.target = crane
        first = vehicle.first_job
        vehicle.first_job = False
        if first and vehicle.target is vehicle.location:    # [U8]
            vehicle.state = "at_station"
            self.arrive(vehicle, vehicle.target)
        else:
            self.depart(vehicle)

    def serve_parked(self, waiting_list):
        for vehicle in waiting_list:
            if not self.containers_left():
                self.parked.remove(vehicle)
                vehicle.state = "gone"
            elif self.choose_crane(vehicle) is not None:
                self.parked.remove(vehicle)
                self.assign(vehicle)

    # -------------------------------------------------------------- Brücken

    def on_crane_ready(self, crane):
        crane.ready = True
        self.try_handover(crane)

    def try_handover(self, crane):
        if not crane.ready or crane.done >= self.per_qc:
            return
        if self.loading:
            vehicle = next((v for v in crane.waiting if v.k == crane.done),
                           None)
        else:
            vehicle = crane.waiting[0] if crane.waiting else None
        if vehicle is None:
            return
        crane.waiting.remove(vehicle)
        crane.ready = False
        number = crane.done
        if not self.loading:
            vehicle.k = number      # es bekommt den nächsten Container [U9]
        vehicle.state = "handover"
        self.schedule(self.hand[crane.index][number],
                      self.on_handover_over, crane, vehicle)

    def on_handover_over(self, crane, vehicle):
        number = crane.done
        crane.done += 1
        crane.under_way -= 1
        self.last_handover = self.now
        vehicle.state = "finished"
        if self.loading:
            ship = self.ship[crane.index][number]
            self.completions.append(self.now + ship)
            self.schedule(ship, self.on_crane_ready, crane)
            if self.rule == "flaeche":
                self.move_up(crane)
            already_parked = list(self.parked)
            self.assign(vehicle)
            if self.rule == "zulassung":
                self.serve_parked(already_parked)
        else:
            self.completions.append(self.now)
            if crane.done < self.per_qc:
                self.schedule(self.ship[crane.index][crane.done],
                              self.on_crane_ready, crane)
            vehicle.target = self.blocks[self.block_of[crane.index][number]]
            self.depart(vehicle)

    # ------------------------------------------------------------ Blockkran

    def try_service(self, block):
        if block.busy or not block.queue:
            return
        vehicle = block.queue.popleft()
        block.busy = True
        c, k = vehicle.qc, vehicle.k
        duration = abs(self.bay[c][k] - block.bay) * self.gantry
        block.bay = self.bay[c][k]
        duration += self.transfer[c][k]
        if self.loading:
            duration += self.solo[c][k]
        vehicle.state = "service"
        self.schedule(duration, self.on_service_over, block, vehicle,
                      self.solo[c][k])

    def on_service_over(self, block, vehicle, solo):
        vehicle.state = "finished"
        if self.loading:
            vehicle.target = self.cranes[vehicle.qc]
            self.depart(vehicle)
            self.on_block_free(block)
        else:
            self.assign(vehicle)                    # [U10]
            self.schedule(solo, self.on_block_free, block)

    def on_block_free(self, block):
        block.busy = False
        self.try_service(block)


def simulate(cfg, jobs):
    return Ring(cfg, jobs).run()

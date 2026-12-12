import threading
import time
from collections import deque


class Simulation:
    def __init__(self):
        self._lock = threading.RLock()
        self._worker_stop = threading.Event()
        self._worker = None
        self._build(5, 2, 2, 1.0)

    def _build(self, capacity, producers, consumers, speed):
        self.capacity = capacity
        self.producer_count = producers
        self.consumer_count = consumers
        self.speed = speed
        self.buffer = deque()
        self.empty = threading.Semaphore(capacity)
        self.full = threading.Semaphore(0)
        self.mutex = threading.Semaphore(1)
        self.running = False
        self.total_produced = 0
        self.total_consumed = 0
        self.total_operations = 0
        self.sequence = 0
        self.next_actor = 0
        self.producer_states = ["Idle"] * producers
        self.consumer_states = ["Idle"] * consumers
        self.events = [{"time": self._clock(), "text": "Simulation ready."}]

    @staticmethod
    def _clock():
        return time.strftime("%H:%M:%S")

    def start_worker(self):
        with self._lock:
            if self._worker and self._worker.is_alive():
                return
            self._worker_stop.clear()
            self._worker = threading.Thread(target=self._run, daemon=True)
            self._worker.start()

    def _run(self):
        while not self._worker_stop.is_set():
            with self._lock:
                running = self.running
                delay = max(0.12, 1.25 - self.speed * 0.18)
            if running:
                self._perform_next()
            time.sleep(delay)

    def play(self):
        with self._lock:
            self.running = True
            self._event("Simulation started.")

    def pause(self):
        with self._lock:
            self.running = False
            self._set_waiting_states()
            self._event("Simulation paused.")

    def step(self):
        with self._lock:
            self.running = False
        return self._perform_next()

    def reset(self):
        with self._lock:
            capacity, producers, consumers, speed = self.capacity, self.producer_count, self.consumer_count, self.speed
            self._build(capacity, producers, consumers, speed)

    def configure(self, data):
        with self._lock:
            def integer(name, minimum, maximum):
                current_name = {"producers": "producer_count", "consumers": "consumer_count"}.get(name, name)
                value = int(data.get(name, getattr(self, current_name)))
                if not minimum <= value <= maximum:
                    raise ValueError(f"{name} must be between {minimum} and {maximum}.")
                return value

            capacity = integer("capacity", 1, 12)
            producers = integer("producers", 1, 5)
            consumers = integer("consumers", 1, 5)
            speed = float(data.get("speed", self.speed))
            if not 0.5 <= speed <= 5:
                raise ValueError("speed must be between 0.5 and 5.")
            if capacity < len(self.buffer):
                return {"ok": False, "message": f"Capacity cannot be smaller than current occupancy ({len(self.buffer)})."}
            self._build(capacity, producers, consumers, speed)
            self._event(f"Configuration applied: buffer {capacity}, {producers} producers, {consumers} consumers.")
            return {"ok": True, "message": "Configuration applied and simulation reset."}

    def apply_command(self, command):
        action = command["action"]
        if action == "play":
            self.play(); return {"ok": True, "message": "Backend confirmed: simulation started."}
        if action == "pause":
            self.pause(); return {"ok": True, "message": "Backend confirmed: simulation paused."}
        if action == "reset":
            self.reset(); return {"ok": True, "message": "Backend confirmed: simulation reset."}
        if action == "step":
            return self.step()
        if action == "config":
            return self.configure(command["values"])
        return {"ok": False, "message": "I could not map that command to a supported action."}

    def _perform_next(self):
        with self._lock:
            total = self.producer_count + self.consumer_count
            actor = self.next_actor % total
            self.next_actor += 1
            if actor < self.producer_count:
                return self._produce(actor)
            return self._consume(actor - self.producer_count)

    def _produce(self, index):
        self.producer_states[index] = "Waiting"
        if not self.empty.acquire(blocking=False):
            self.producer_states[index] = "Blocked"
            self._event(f"P{index + 1} blocked: empty = 0 (buffer full).")
            self._set_other_states()
            return {"ok": True, "message": f"P{index + 1} is waiting because the buffer is full."}
        self.producer_states[index] = "Running"
        self.mutex.acquire()
        try:
            self.sequence += 1
            item = f"I{self.sequence:02d}"
            self.buffer.append(item)
            self.total_produced += 1
            self.total_operations += 1
            self._event(f"P{index + 1} produced {item} in slot {len(self.buffer)}.")
        finally:
            self.mutex.release()
            self.full.release()
        self.producer_states[index] = "Idle"
        self._set_other_states()
        return {"ok": True, "message": f"P{index + 1} produced an item."}

    def _consume(self, index):
        self.consumer_states[index] = "Waiting"
        if not self.full.acquire(blocking=False):
            self.consumer_states[index] = "Blocked"
            self._event(f"C{index + 1} blocked: full = 0 (buffer empty).")
            self._set_other_states()
            return {"ok": True, "message": f"C{index + 1} is waiting because the buffer is empty."}
        self.consumer_states[index] = "Running"
        self.mutex.acquire()
        try:
            item = self.buffer.popleft()
            self.total_consumed += 1
            self.total_operations += 1
            self._event(f"C{index + 1} consumed {item} from slot 1.")
        finally:
            self.mutex.release()
            self.empty.release()
        self.consumer_states[index] = "Idle"
        self._set_other_states()
        return {"ok": True, "message": f"C{index + 1} consumed {item}."}

    def _set_waiting_states(self):
        self.producer_states = ["Idle" if s != "Blocked" else s for s in self.producer_states]
        self.consumer_states = ["Idle" if s != "Blocked" else s for s in self.consumer_states]

    def _set_other_states(self):
        if len(self.buffer) >= self.capacity:
            self.producer_states = ["Blocked" if s == "Waiting" else s for s in self.producer_states]
        if not self.buffer:
            self.consumer_states = ["Blocked" if s == "Waiting" else s for s in self.consumer_states]

    def _event(self, text):
        self.events.insert(0, {"time": self._clock(), "text": text})
        self.events = self.events[:8]

    def snapshot(self):
        with self._lock:
            return {
                "running": self.running,
                "capacity": self.capacity,
                "speed": self.speed,
                "buffer": list(self.buffer),
                "producers": [{"id": f"P{i + 1}", "state": s} for i, s in enumerate(self.producer_states)],
                "consumers": [{"id": f"C{i + 1}", "state": s} for i, s in enumerate(self.consumer_states)],
                "semaphores": {"empty": self.empty._value, "full": self.full._value, "mutex": self.mutex._value},
                "stats": {"produced": self.total_produced, "consumed": self.total_consumed, "occupancy": len(self.buffer), "operations": self.total_operations},
                "events": list(self.events),
            }

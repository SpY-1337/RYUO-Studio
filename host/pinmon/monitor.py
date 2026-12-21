"""Diagnostic current sharing and monotonic freshness state."""
import copy
import math
import os
import threading
import time
import uuid


class ImbalanceTracker:
    def __init__(self, minimum_mean_a=1.0, deviation_pct=20.0, spread_a=0.5,
                 persist_s=3.0, clear_s=5.0):
        self.minimum_mean_a = minimum_mean_a
        self.deviation_pct = deviation_pct
        self.spread_a = spread_a
        self.persist_s = persist_s
        self.clear_s = clear_s
        self.reset()

    def reset(self):
        self._active = False
        self.invalidate()

    def invalidate(self):
        self._abnormal_since = None
        self._normal_since = None
        self._last_observation = None

    def update(self, pins, now):
        unavailable = {"state": "UNAVAILABLE", "meanA": None, "spreadA": None,
                       "maxDeviationPct": None, "worstPin": None}
        if not isinstance(pins, list) or len(pins) != 6:
            self.invalidate()
            return unavailable
        try:
            ordered = sorted(pins, key=lambda p: p["pin"])
            values = [p["currentA"] for p in ordered]
            valid = ([p["pin"] for p in ordered] == [1, 2, 3, 4, 5, 6]
                     and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                             and math.isfinite(v) and v >= 0 for v in values))
        except (KeyError, TypeError):
            valid = False
        if not valid:
            self.invalidate()
            return unavailable
        if self._last_observation is not None and (now < self._last_observation or now - self._last_observation > 3):
            self.invalidate()
        self._last_observation = now
        mean = sum(values) / 6
        spread = max(values) - min(values)
        worst = max(range(6), key=lambda i: abs(values[i] - mean))
        result = {"meanA": mean, "spreadA": spread, "worstPin": worst + 1,
                  "maxDeviationPct": None}
        if mean < self.minimum_mean_a:
            self.invalidate()
            return {**result, "state": "LOW_LOAD"}
        deviation = abs(values[worst] - mean) / mean * 100
        result["maxDeviationPct"] = deviation
        if deviation >= self.deviation_pct and spread >= self.spread_a:
            self._normal_since = None
            if self._abnormal_since is None:
                self._abnormal_since = now
            if now - self._abnormal_since >= self.persist_s:
                self._active = True
            state = "IMBALANCE" if self._active else "DEVIATION_PENDING"
        else:
            self._abnormal_since = None
            if self._active:
                if self._normal_since is None:
                    self._normal_since = now
                if now - self._normal_since >= self.clear_s:
                    self._active = False
            state = "RECOVERING" if self._active else "BALANCED"
        return {**result, "state": state}


class SnapshotStore:
    def __init__(self, clock=time.monotonic, identity=None):
        self._clock = clock
        self._lock = threading.Lock()
        self._data = None
        self._received = None
        self._error = None
        self._sequence = 0
        self._identity = identity or {"collectorPid": os.getpid(), "sessionId": str(uuid.uuid4())}

    def publish(self, data):
        with self._lock:
            self._data = copy.deepcopy(data)
            now = self._clock()
            self._received = min(now, self._data.pop("_capturedMonotonic", now))
            self._error = None
            self._sequence += 1

    def fail(self, message):
        with self._lock:
            self._error = str(message)

    def snapshot(self):
        with self._lock:
            if self._data is None:
                return {**self._identity, "schemaVersion": 1, "sequence": 0, "status": "WAITING",
                        "pinSourceOk": False, "pins": [], "gpu": {}, "sourceAgeMs": None,
                        "capturedAtMs": None, "imbalance": {"state": "UNAVAILABLE"},
                        "errors": [self._error] if self._error else []}
            result = copy.deepcopy(self._data)
            age = max(0, round((self._clock() - self._received) * 1000))
            stale = age > 3000
            result.update({"schemaVersion": 1, "sequence": self._sequence,
                           "status": "STALE" if stale else "SOURCE_ERROR" if self._error else "LIVE",
                           "sourceAgeMs": age, "pinSourceOk": not stale and self._error is None})
            result.update(self._identity)
            if stale or self._error:
                result["imbalance"] = {"state": "STALE" if stale else "UNAVAILABLE"}
            result.setdefault("errors", [])
            if self._error:
                result["errors"].append(self._error)
            return result

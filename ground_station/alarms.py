"""Threshold-based alarm logic for the telemetry ground station.

The monitor is debounced: a condition must hold (or stop holding) for
several consecutive packets before an alarm is raised (or cleared), so
sensor noise does not make alarms flicker.
"""
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    battery_warning_pct: float = 20.0
    battery_critical_pct: float = 10.0
    altitude_max_m: float = 140.0
    altitude_min_m: float = 95.0
    speed_max_ms: float = 24.5


@dataclass(frozen=True)
class AlarmEvent:
    time: float
    name: str
    severity: str  # "WARNING" or "CRITICAL"
    state: str     # "RAISED" or "CLEARED"
    message: str

    def format(self):
        clock = time.strftime("%H:%M:%S", time.localtime(self.time))
        return f"[{clock}] {self.severity} {self.name} {self.state}: {self.message}"


class AlarmMonitor:
    def __init__(self, thresholds=None, debounce=3):
        self.thresholds = thresholds or Thresholds()
        self.debounce = debounce
        self.active = {}      # alarm name -> the RAISED event
        self._pending = {}    # alarm name -> consecutive packets disagreeing with state

    def _transition(self, name, severity, condition, message, now, debounce):
        """Return an AlarmEvent if the alarm changes state, else None."""
        if condition == (name in self.active):
            self._pending[name] = 0
            return None
        self._pending[name] = self._pending.get(name, 0) + 1
        if self._pending[name] < debounce:
            return None
        self._pending[name] = 0
        state = "RAISED" if condition else "CLEARED"
        event = AlarmEvent(now, name, severity, state, message)
        if condition:
            self.active[name] = event
        else:
            del self.active[name]
        return event

    def update(self, packet, now=None):
        """Check one telemetry packet, return the list of new alarm events."""
        now = time.time() if now is None else now
        t = self.thresholds
        batt, alt, speed = packet["battery_pct"], packet["altitude_m"], packet["speed_ms"]
        rules = (
            ("CRITICAL_BATTERY", "CRITICAL", batt < t.battery_critical_pct,
             f"Battery {batt:.1f}% (limit {t.battery_critical_pct:.0f}%)"),
            ("LOW_BATTERY", "WARNING", batt < t.battery_warning_pct,
             f"Battery {batt:.1f}% (limit {t.battery_warning_pct:.0f}%)"),
            ("HIGH_ALTITUDE", "WARNING", alt > t.altitude_max_m,
             f"Altitude {alt:.1f} m (limit {t.altitude_max_m:.0f} m)"),
            ("LOW_ALTITUDE", "WARNING", alt < t.altitude_min_m,
             f"Altitude {alt:.1f} m (limit {t.altitude_min_m:.0f} m)"),
            ("OVERSPEED", "WARNING", speed > t.speed_max_ms,
             f"Speed {speed:.1f} m/s (limit {t.speed_max_ms:.1f} m/s)"),
        )
        events = []
        for name, severity, condition, message in rules:
            event = self._transition(name, severity, condition, message, now, self.debounce)
            if event:
                events.append(event)
        return events

    def set_link(self, link_ok, now=None):
        """Report link state. Link loss is raised immediately (no debounce)."""
        now = time.time() if now is None else now
        event = self._transition("LINK_LOST", "CRITICAL", not link_ok,
                                 "No telemetry received", now, 1)
        return [event] if event else []

"""Shared test helpers."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ground_station"))


def make_packet(seq=1, **overrides):
    packet = {
        "seq": seq, "timestamp": 1000.0, "altitude_m": 120.0, "speed_ms": 22.0,
        "accel_ms2": 0.1, "battery_pct": 90.0, "lat": 40.9, "lon": 29.2,
        "heading_deg": 90.0,
    }
    packet.update(overrides)
    return packet

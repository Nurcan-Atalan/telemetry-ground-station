"""CSV logging of telemetry packets and alarm events."""
import csv
import time
from pathlib import Path

PACKET_FIELDS = [
    "recv_time", "latency_ms", "seq", "timestamp", "altitude_m", "speed_ms",
    "accel_ms2", "battery_pct", "lat", "lon", "heading_deg",
]
ALARM_FIELDS = ["time", "severity", "name", "state", "message"]
DEFAULT_LOG_DIR = Path(__file__).resolve().parent.parent / "logs"


class TelemetryLogger:
    """Writes two CSV files per session: telemetry_*.csv and alarms_*.csv."""

    def __init__(self, log_dir=None, flush_every=20):
        self.log_dir = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
        self.log_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.telemetry_path = self.log_dir / f"telemetry_{stamp}.csv"
        self.alarms_path = self.log_dir / f"alarms_{stamp}.csv"
        self._flush_every = flush_every
        self._count = 0
        self._closed = False

        self._tfile = open(self.telemetry_path, "w", newline="", encoding="utf-8")
        self._twriter = csv.DictWriter(self._tfile, fieldnames=PACKET_FIELDS, extrasaction="ignore")
        self._twriter.writeheader()
        self._afile = open(self.alarms_path, "w", newline="", encoding="utf-8")
        self._awriter = csv.DictWriter(self._afile, fieldnames=ALARM_FIELDS)
        self._awriter.writeheader()

    def log_packet(self, packet, recv_time, latency_ms):
        row = dict(packet)
        row["recv_time"] = recv_time
        row["latency_ms"] = round(latency_ms, 3)
        self._twriter.writerow(row)
        self._count += 1
        if self._count % self._flush_every == 0:
            self._tfile.flush()

    def log_alarm(self, event):
        self._awriter.writerow({
            "time": event.time, "severity": event.severity, "name": event.name,
            "state": event.state, "message": event.message,
        })
        self._afile.flush()

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._tfile.close()
        self._afile.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

"""Ground station: receives telemetry over UDP, validates packets, tracks
link quality (packet loss, latency), raises alarms and logs everything.

This file holds the shared logic (LinkStats, GroundStation) and a
console version of the ground station. For the live charts run
dashboard.py instead (both listen on the same UDP port).
"""
import json
import socket
import time
from collections import deque

from alarms import AlarmMonitor
from data_logger import TelemetryLogger

HOST, PORT = "127.0.0.1", 5005
HISTORY_SIZE = 600  # last 60 seconds at 10 Hz
LINK_TIMEOUT_S = 1.0
RESTART_SEQ_JUMP = 50  # a seq drop larger than this means the simulator restarted

REQUIRED_FIELDS = {
    "seq", "timestamp", "altitude_m", "speed_ms", "accel_ms2",
    "battery_pct", "lat", "lon", "heading_deg",
}


class LinkStats:
    """Tracks packet loss (from sequence gaps) and latency."""

    def __init__(self):
        self.received = 0
        self.lost = 0
        self.last_seq = None
        self.latencies_ms = deque(maxlen=100)

    def update(self, packet, recv_time=None):
        """Register a packet. Returns its latency in ms, or None if ignored."""
        seq = packet["seq"]
        if self.last_seq is not None and seq <= self.last_seq:
            if self.last_seq - seq <= RESTART_SEQ_JUMP:
                return None  # duplicate or slightly out-of-order packet
            self.last_seq = None  # big jump back: sender restarted, start over
        if self.last_seq is not None:
            self.lost += seq - self.last_seq - 1
        self.last_seq = seq
        self.received += 1
        recv_time = time.time() if recv_time is None else recv_time
        latency_ms = max(0.0, (recv_time - packet["timestamp"]) * 1000)
        self.latencies_ms.append(latency_ms)
        return latency_ms

    @property
    def loss_pct(self):
        total = self.received + self.lost
        return 100 * self.lost / total if total else 0.0

    @property
    def avg_latency_ms(self):
        if not self.latencies_ms:
            return 0.0
        return sum(self.latencies_ms) / len(self.latencies_ms)


def parse_packet(raw):
    """Return a packet dict, or None if it is invalid."""
    try:
        packet = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(packet, dict) or not REQUIRED_FIELDS.issubset(packet):
        return None
    for field in REQUIRED_FIELDS:
        value = packet[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
    return packet


class GroundStation:
    """Ties together parsing, link statistics, alarms and logging."""

    def __init__(self, logger=None, alarms=None):
        self.stats = LinkStats()
        self.alarms = alarms or AlarmMonitor()
        self.logger = logger
        self.history = deque(maxlen=HISTORY_SIZE)
        self.invalid = 0
        self.last_rx = None

    def _log_events(self, events):
        if self.logger:
            for event in events:
                self.logger.log_alarm(event)

    def link_ok(self, now=None):
        now = time.time() if now is None else now
        return self.last_rx is not None and now - self.last_rx < LINK_TIMEOUT_S

    def check_link(self, now=None):
        """Raise/clear the link-lost alarm. Call regularly, also while idle."""
        if self.last_rx is None:
            return []  # never connected yet, nothing to lose
        events = self.alarms.set_link(self.link_ok(now), now)
        self._log_events(events)
        return events

    def ingest(self, raw, recv_time):
        """Process one raw UDP datagram. Returns (packet or None, alarm events)."""
        packet = parse_packet(raw)
        if packet is None:
            self.invalid += 1
            return None, []
        latency_ms = self.stats.update(packet, recv_time)
        if latency_ms is None:
            return None, []
        self.history.append(packet)
        self.last_rx = recv_time
        if self.logger:
            self.logger.log_packet(packet, recv_time, latency_ms)
        events = self.alarms.update(packet, recv_time)
        self._log_events(events)
        events += self.check_link(recv_time)  # clears LINK_LOST after recovery
        return packet, events

    def status_line(self, packet):
        return (
            f"#{packet['seq']:>5} | alt {packet['altitude_m']:>7.2f} m | "
            f"speed {packet['speed_ms']:>5.2f} m/s | "
            f"batt {packet['battery_pct']:>5.1f}% | "
            f"loss {self.stats.loss_pct:>4.1f}% | "
            f"latency {self.stats.avg_latency_ms:>5.2f} ms | "
            f"invalid {self.invalid}"
        )


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind((HOST, PORT))
    except OSError:
        print(f"Port {PORT} is already in use. Stop any other receiver "
              "(ground_station.py, dashboard.py, receiver_test.py) and try again.")
        return
    sock.settimeout(LINK_TIMEOUT_S)

    with TelemetryLogger() as logger:
        station = GroundStation(logger=logger)
        last_report = 0.0
        print(f"Ground station listening on {HOST}:{PORT} (Ctrl+C to stop)")
        print(f"Logging to {logger.log_dir}")
        try:
            while True:
                try:
                    raw, _ = sock.recvfrom(4096)
                except socket.timeout:
                    events = station.check_link()
                    for event in events:
                        print(event.format())
                    if station.last_rx is None:
                        print("Waiting for data...")
                    continue

                packet, events = station.ingest(raw, time.time())
                for event in events:
                    print(event.format())
                if packet and time.time() - last_report >= 1.0:
                    last_report = time.time()
                    print(station.status_line(packet))
        except KeyboardInterrupt:
            print("\nGround station stopped.")
            print(f"Received: {station.stats.received}, lost: {station.stats.lost}, "
                  f"invalid: {station.invalid}")
            print(f"Logs saved in: {logger.log_dir}")
        finally:
            sock.close()


if __name__ == "__main__":
    main()

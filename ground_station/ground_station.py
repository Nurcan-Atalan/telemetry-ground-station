"""Ground station: receives telemetry over UDP, validates packets and
tracks link quality (packet loss and latency)."""
import json
import socket
import time
from collections import deque

HOST, PORT = "127.0.0.1", 5005
HISTORY_SIZE = 600  # last 60 seconds at 10 Hz
LINK_TIMEOUT_S = 1.0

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

    def update(self, packet):
        seq = packet["seq"]
        if self.last_seq is not None:
            if seq <= self.last_seq:
                return  # duplicate or out-of-order packet, ignore
            self.lost += seq - self.last_seq - 1
        self.last_seq = seq
        self.received += 1
        self.latencies_ms.append((time.time() - packet["timestamp"]) * 1000)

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
    return packet


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    sock.settimeout(LINK_TIMEOUT_S)

    stats = LinkStats()
    history = deque(maxlen=HISTORY_SIZE)  # for the dashboard in week 3
    invalid = 0
    last_report = time.time()
    print(f"Ground station listening on {HOST}:{PORT} (Ctrl+C to stop)")

    try:
        while True:
            try:
                raw, _ = sock.recvfrom(4096)
            except socket.timeout:
                print("WARNING: no data received, link lost?")
                continue

            packet = parse_packet(raw)
            if packet is None:
                invalid += 1
                continue

            stats.update(packet)
            history.append(packet)

            if time.time() - last_report >= 1.0:
                last_report = time.time()
                print(
                    f"#{packet['seq']:>5} | alt {packet['altitude_m']:>7.2f} m | "
                    f"speed {packet['speed_ms']:>5.2f} m/s | "
                    f"batt {packet['battery_pct']:>5.1f}% | "
                    f"loss {stats.loss_pct:>4.1f}% | "
                    f"latency {stats.avg_latency_ms:>5.2f} ms | "
                    f"invalid {invalid}"
                )
    except KeyboardInterrupt:
        print("\nGround station stopped.")
        print(f"Received: {stats.received}, lost: {stats.lost}, invalid: {invalid}")
    finally:
        sock.close()


if __name__ == "__main__":
    main()

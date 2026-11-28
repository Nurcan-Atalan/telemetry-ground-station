"""Replay a recorded telemetry log over UDP.

Reads a telemetry_*.csv file written by the ground station and sends the
packets again with their original timing, so a recorded flight can be
watched again in the dashboard.

Examples:
    python simulator/replay.py logs/telemetry_20261128_201500.csv
    python simulator/replay.py logs/telemetry_20261128_201500.csv --speed 4
"""
import argparse
import csv
import json
import socket
import time

HOST, PORT = "127.0.0.1", 5005
INT_FIELDS = {"seq"}
FLOAT_FIELDS = ("timestamp", "altitude_m", "speed_ms", "accel_ms2",
                "battery_pct", "lat", "lon", "heading_deg")


def load_log(path):
    """Return a list of (receive_time, packet) read from a telemetry CSV."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            packet = {"seq": int(row["seq"])}
            for field in FLOAT_FIELDS:
                packet[field] = float(row[field])
            rows.append((float(row["recv_time"]), packet))
    return rows


def replay(path, speed=1.0, host=HOST, port=PORT):
    rows = load_log(path)
    if not rows:
        print("The log file contains no packets.")
        return 0
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    print(f"Replaying {len(rows)} packets from {path} at {speed}x speed (Ctrl+C to stop)")
    try:
        previous = rows[0][0]
        for recv_time, packet in rows:
            delay = max(0.0, (recv_time - previous) / speed)
            time.sleep(delay)
            previous = recv_time
            packet = dict(packet, timestamp=time.time())  # fresh timestamp for latency
            sock.sendto(json.dumps(packet).encode("utf-8"), (host, port))
    except KeyboardInterrupt:
        print("\nReplay stopped.")
    finally:
        sock.close()
    print("Replay finished.")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description="Replay a recorded telemetry log")
    parser.add_argument("log_file", help="path to a telemetry_*.csv file")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="playback speed multiplier (default: %(default)s)")
    args = parser.parse_args()
    replay(args.log_file, speed=args.speed)


if __name__ == "__main__":
    main()

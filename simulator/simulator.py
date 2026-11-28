"""UAV telemetry simulator.

Generates realistic-looking sensor data (altitude, speed, acceleration,
battery, GPS, heading) and sends it as JSON packets over UDP.

Examples:
    python simulator/simulator.py
    python simulator/simulator.py --battery-drain 1.0   # drains fast, triggers battery alarms
    python simulator/simulator.py --drop 0.2            # 20% packet loss
"""
import argparse
import json
import math
import random
import socket
import time

HOST, PORT = "127.0.0.1", 5005
RATE_HZ = 10  # packets per second
DROP_PROB = 0.05  # probability that a packet is not sent (simulates a bad link)
BATTERY_DRAIN = 0.05  # percent per second


class UAVSimulator:
    def __init__(self, battery_drain=BATTERY_DRAIN):
        self.t = 0.0
        self.seq = 0
        self.battery = 100.0          # percent
        self.battery_drain = battery_drain
        self.lat, self.lon = 40.90, 29.20  # arbitrary start point
        self.heading = 90.0           # degrees

    def step(self, dt):
        """Advance the simulation by dt seconds and return one packet."""
        self.t += dt
        self.seq += 1

        altitude = 120 + 30 * math.sin(self.t / 20) + random.gauss(0, 0.5)
        speed = 22 + 3 * math.sin(self.t / 10) + random.gauss(0, 0.3)
        accel = 0.3 * math.cos(self.t / 10) + random.gauss(0, 0.2)

        # slow turning + position update (flat-earth approximation)
        self.heading = (self.heading + 2 * math.sin(self.t / 15) * dt) % 360
        h = math.radians(self.heading)
        self.lat += speed * dt * math.cos(h) / 111_320
        self.lon += speed * dt * math.sin(h) / (111_320 * math.cos(math.radians(self.lat)))

        self.battery = max(0.0, self.battery - self.battery_drain * dt)

        return {
            "seq": self.seq,
            "timestamp": time.time(),
            "altitude_m": round(altitude, 2),
            "speed_ms": round(speed, 2),
            "accel_ms2": round(accel, 3),
            "battery_pct": round(self.battery, 2),
            "lat": round(self.lat, 6),
            "lon": round(self.lon, 6),
            "heading_deg": round(self.heading, 1),
        }


def main():
    parser = argparse.ArgumentParser(description="UAV telemetry simulator")
    parser.add_argument("--drop", type=float, default=DROP_PROB,
                        help="packet drop probability, 0 to 1 (default: %(default)s)")
    parser.add_argument("--battery-drain", type=float, default=BATTERY_DRAIN,
                        help="battery drain in percent per second (default: %(default)s)")
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sim = UAVSimulator(battery_drain=args.battery_drain)
    dt = 1 / RATE_HZ
    print(f"Sending telemetry to {HOST}:{PORT} at {RATE_HZ} Hz, "
          f"drop={args.drop}, battery drain={args.battery_drain}%/s (Ctrl+C to stop)")

    try:
        while True:
            packet = sim.step(dt)
            if random.random() >= args.drop:
                sock.sendto(json.dumps(packet).encode("utf-8"), (HOST, PORT))
            if packet["seq"] % RATE_HZ == 0:
                print(packet)
            time.sleep(dt)
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
    finally:
        sock.close()


if __name__ == "__main__":
    main()

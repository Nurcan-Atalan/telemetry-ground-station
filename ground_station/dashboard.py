"""Live telemetry dashboard.

Receives UDP telemetry (same stream as ground_station.py) and plots
altitude, speed, battery and the GPS track in real time, together with
link statistics (packet loss, latency, link status).

Run it INSTEAD of ground_station.py (both listen on the same port).
"""
import socket
import time
from collections import deque

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from ground_station import (
    HISTORY_SIZE, HOST, LINK_TIMEOUT_S, PORT, LinkStats, parse_packet,
)

REFRESH_MS = 100


def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    sock.setblocking(False)

    stats = LinkStats()
    state = {"t0": None, "last_rx": None, "invalid": 0}
    t = deque(maxlen=HISTORY_SIZE)
    alt = deque(maxlen=HISTORY_SIZE)
    speed = deque(maxlen=HISTORY_SIZE)
    batt = deque(maxlen=HISTORY_SIZE)
    lat = deque(maxlen=HISTORY_SIZE)
    lon = deque(maxlen=HISTORY_SIZE)

    # ---- figure layout ----
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    ax_alt, ax_speed, ax_batt, ax_map = axes.flat
    status = fig.suptitle("Waiting for data...", fontsize=12)

    (line_alt,) = ax_alt.plot([], [], color="tab:blue")
    (line_speed,) = ax_speed.plot([], [], color="tab:orange")
    (line_batt,) = ax_batt.plot([], [], color="tab:green")
    (line_map,) = ax_map.plot([], [], color="tab:purple")
    (dot_map,) = ax_map.plot([], [], "o", color="red")

    for ax, title, ylabel in (
        (ax_alt, "Altitude", "m"),
        (ax_speed, "Speed", "m/s"),
        (ax_batt, "Battery", "%"),
    ):
        ax.set_title(title)
        ax.set_xlabel("time (s)")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
    ax_batt.set_ylim(0, 105)
    ax_map.set_title("GPS track")
    ax_map.set_xlabel("longitude")
    ax_map.set_ylabel("latitude")
    ax_map.grid(True, alpha=0.3)
    ax_map.ticklabel_format(useOffset=False, style="plain")
    fig.tight_layout(rect=[0, 0, 1, 0.94])

    # ---- data handling ----
    def receive():
        """Read every packet waiting on the socket without blocking."""
        while True:
            try:
                raw, _ = sock.recvfrom(4096)
            except BlockingIOError:
                return
            packet = parse_packet(raw)
            if packet is None:
                state["invalid"] += 1
                continue
            stats.update(packet)
            if state["t0"] is None:
                state["t0"] = packet["timestamp"]
            t.append(packet["timestamp"] - state["t0"])
            alt.append(packet["altitude_m"])
            speed.append(packet["speed_ms"])
            batt.append(packet["battery_pct"])
            lat.append(packet["lat"])
            lon.append(packet["lon"])
            state["last_rx"] = time.time()

    def update(_frame):
        receive()
        link_ok = (
            state["last_rx"] is not None
            and time.time() - state["last_rx"] < LINK_TIMEOUT_S
        )
        if not t:
            return
        status.set_text(
            f"Link: {'OK' if link_ok else 'LOST'}  |  loss {stats.loss_pct:.1f}%  |  "
            f"latency {stats.avg_latency_ms:.2f} ms  |  invalid {state['invalid']}"
        )
        status.set_color("green" if link_ok else "red")

        times = list(t)
        line_alt.set_data(times, list(alt))
        line_speed.set_data(times, list(speed))
        line_batt.set_data(times, list(batt))
        line_map.set_data(list(lon), list(lat))
        dot_map.set_data([lon[-1]], [lat[-1]])

        x_min, x_max = times[0], max(times[-1], times[0] + 10)
        for ax in (ax_alt, ax_speed, ax_batt):
            ax.set_xlim(x_min, x_max)
        for ax in (ax_alt, ax_speed, ax_map):
            ax.relim()
            ax.autoscale_view(scalex=ax is ax_map)

    anim = FuncAnimation(fig, update, interval=REFRESH_MS, cache_frame_data=False)
    try:
        plt.show()
    finally:
        sock.close()
    return anim


if __name__ == "__main__":
    main()

"""Live telemetry dashboard.

Receives the UDP telemetry stream and shows altitude, speed, battery, the
GPS track, link statistics and alarms in real time. Everything is also
logged to CSV files in the logs/ folder.

Run it INSTEAD of ground_station.py (both listen on the same port).
"""
import queue
import socket
import threading
import time
from collections import deque

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from data_logger import TelemetryLogger
from ground_station import HOST, PORT, GroundStation

REFRESH_MS = 100
RECENT_EVENTS = 6


class UdpReceiver(threading.Thread):
    """Reads UDP packets in the background and timestamps them on arrival.

    Timestamping here (not when the chart redraws) keeps the latency
    measurement independent of the GUI refresh rate.
    """

    def __init__(self, host, port):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, port))
        self.sock.settimeout(0.2)
        self.queue = queue.Queue()
        self._stop_event = threading.Event()

    def run(self):
        while not self._stop_event.is_set():
            try:
                raw, _ = self.sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            self.queue.put((raw, time.time()))

    def stop(self):
        self._stop_event.set()
        self.join(timeout=1.0)
        self.sock.close()


def build_dashboard(station, packets):
    """Create the figure. Returns (figure, update function).

    `packets` is a queue.Queue of (raw_bytes, receive_time) tuples.
    """
    thr = station.alarms.thresholds
    recent = deque(maxlen=RECENT_EVENTS)
    state = {"t0": None}

    fig = plt.figure(figsize=(12.5, 7.5))
    grid = fig.add_gridspec(2, 3)
    ax_alt = fig.add_subplot(grid[0, 0])
    ax_speed = fig.add_subplot(grid[0, 1])
    ax_batt = fig.add_subplot(grid[0, 2])
    ax_map = fig.add_subplot(grid[1, 0])
    ax_alarm = fig.add_subplot(grid[1, 1:])
    status = fig.suptitle("Waiting for data...", fontsize=12)

    (line_alt,) = ax_alt.plot([], [], color="tab:blue")
    (line_speed,) = ax_speed.plot([], [], color="tab:orange")
    (line_batt,) = ax_batt.plot([], [], color="tab:green")
    (line_map,) = ax_map.plot([], [], color="tab:purple")
    (dot_map,) = ax_map.plot([], [], "o", color="red")

    limit_style = dict(color="red", linestyle="--", alpha=0.5, linewidth=1)
    ax_alt.axhline(thr.altitude_max_m, **limit_style)
    ax_alt.axhline(thr.altitude_min_m, **limit_style)
    ax_speed.axhline(thr.speed_max_ms, **limit_style)
    ax_batt.axhline(thr.battery_warning_pct, **limit_style)
    ax_batt.axhline(thr.battery_critical_pct, **limit_style)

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
    ax_map.locator_params(axis="x", nbins=4)

    ax_alarm.axis("off")
    ax_alarm.set_title("Alarms")
    text_style = dict(va="top", ha="left", family="monospace", fontsize=9,
                      transform=ax_alarm.transAxes)
    active_text = ax_alarm.text(0.0, 0.98, "", **text_style)
    events_text = ax_alarm.text(0.0, 0.52, "", color="dimgray", **text_style)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.91, bottom=0.09, hspace=0.4, wspace=0.3)

    def update(_frame):
        new_events = []
        while True:
            try:
                raw, recv_time = packets.get_nowait()
            except queue.Empty:
                break
            packet, events = station.ingest(raw, recv_time)
            new_events.extend(events)
            if packet is not None and state["t0"] is None:
                state["t0"] = packet["timestamp"]
        new_events.extend(station.check_link())
        for event in new_events:
            line = event.format()
            recent.append(line)
            print(line)

        # alarm panel
        active = list(station.alarms.active.values())
        if active:
            active_text.set_text("ACTIVE ALARMS\n" + "\n".join(
                f"  ! {a.name}: {a.message}" for a in active))
            critical = any(a.severity == "CRITICAL" for a in active)
            active_text.set_color("tab:red" if critical else "darkorange")
        else:
            active_text.set_text("ACTIVE ALARMS\n  none")
            active_text.set_color("tab:green")
        events_text.set_text("RECENT EVENTS\n" + (
            "\n".join(f"  {line}" for line in recent) if recent else "  none"))

        if not station.history:
            return
        history = list(station.history)
        t0 = state["t0"]
        times = [p["timestamp"] - t0 for p in history]
        lons = [p["lon"] for p in history]
        lats = [p["lat"] for p in history]
        line_alt.set_data(times, [p["altitude_m"] for p in history])
        line_speed.set_data(times, [p["speed_ms"] for p in history])
        line_batt.set_data(times, [p["battery_pct"] for p in history])
        line_map.set_data(lons, lats)
        dot_map.set_data([lons[-1]], [lats[-1]])

        x_min, x_max = times[0], max(times[-1], times[0] + 10)
        for ax in (ax_alt, ax_speed, ax_batt):
            ax.set_xlim(x_min, x_max)
        for ax in (ax_alt, ax_speed, ax_map):
            ax.relim()
            ax.autoscale_view(scalex=ax is ax_map)

        link_ok = station.link_ok()
        status.set_text(
            f"Link: {'OK' if link_ok else 'LOST'}  |  packets {station.stats.received}  |  "
            f"loss {station.stats.loss_pct:.1f}%  |  "
            f"latency {station.stats.avg_latency_ms:.2f} ms  |  invalid {station.invalid}"
        )
        status.set_color("green" if link_ok else "red")

    return fig, update


def main():
    try:
        receiver = UdpReceiver(HOST, PORT)
    except OSError:
        print(f"Port {PORT} is already in use. Stop any other receiver "
              "(ground_station.py, dashboard.py, receiver_test.py) and try again.")
        return

    logger = TelemetryLogger()
    station = GroundStation(logger=logger)
    receiver.start()
    fig, update = build_dashboard(station, receiver.queue)
    anim = FuncAnimation(fig, update, interval=REFRESH_MS, cache_frame_data=False)
    print(f"Dashboard listening on {HOST}:{PORT}. Logging to {logger.log_dir}")
    try:
        plt.show()
    finally:
        receiver.stop()
        logger.close()
        print(f"Logs saved in: {logger.log_dir}")
    return anim


if __name__ == "__main__":
    main()

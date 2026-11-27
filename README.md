# UAV Telemetry Ground Station (Simulated)

A Python-based telemetry system that simulates UAV sensor data, streams it over UDP and visualizes it on a live ground station dashboard. Built as a software-only learning project for embedded and autonomous systems.

![Live dashboard](docs/dashboard.png)

## Architecture

Simulator → UDP (JSON packets) → Ground Station / Live Dashboard

## Features

- Simulated sensors: altitude, speed, acceleration, battery, GPS position, heading
- Realistic noise and slow-changing flight dynamics
- UDP streaming at 10 Hz with configurable packet drop for link testing
- Ground station with packet validation, packet loss and latency tracking, and link-lost detection
- Live dashboard (matplotlib): altitude, speed, battery, GPS track and link status

## Getting Started

Requires Python 3. Install the dashboard dependency with `pip install matplotlib`.

Open two terminals in the project folder:

1. `python ground_station/dashboard.py` (or `python ground_station/ground_station.py` for the console-only version)
2. `python simulator/simulator.py`

Only one receiver can run at a time, because both listen on UDP port 5005.

## Known Limitations

- Latency is measured on a single machine and can include dashboard refresh delay, so it is not a true network latency.

## Roadmap

- [x] Telemetry simulator
- [x] Ground station with packet loss and latency tracking
- [x] Live dashboard with real-time charts
- [ ] Threshold-based alarms and data logging
- [ ] Replay mode

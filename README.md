# UAV Telemetry Ground Station (Simulated)

A Python-based telemetry system that simulates UAV sensor data and streams it over UDP to a ground station. Built as a software-only learning project for embedded and autonomous systems.

## Architecture

Simulator → UDP (JSON packets) → Ground Station

## Features

- Simulated sensors: altitude, speed, acceleration, battery, GPS position, heading
- Realistic noise and slow-changing flight dynamics
- UDP streaming at 10 Hz
- Minimal receiver for verifying the data stream

## Getting Started

Requires Python 3. No external libraries needed.

Open two terminals in the project folder:

1. `python ground_station/ground_station.py`
2. `python simulator/simulator.py`

## Roadmap

- [x] Telemetry simulator
- [x] Ground station with packet loss and latency tracking
- [ ] Live dashboard with real-time charts
- [ ] Threshold-based alarms and data logging
- [ ] Replay mode

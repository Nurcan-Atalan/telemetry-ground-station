# UAV Telemetry Ground Station (Simulated)

A Python telemetry system that simulates UAV sensor data, streams it over UDP and monitors it on a live ground station dashboard with alarms and data logging. Built as a software-only learning project for embedded and autonomous systems.

![Live dashboard](docs/dashboard.png)

## Architecture

```
Simulator --UDP (JSON packets, 10 Hz)--> Ground Station / Live Dashboard --> CSV logs
                                                   |
                                          Alarm monitor, link statistics
```

## Features

- **Simulator:** altitude, speed, acceleration, battery, GPS position and heading with realistic noise; configurable packet drop and battery drain for testing
- **Link monitoring:** packet validation, packet loss from sequence gaps, latency measured on arrival, link-lost detection, automatic recovery when the simulator restarts
- **Live dashboard (matplotlib):** altitude, speed, battery, GPS track, link status and an alarm panel with the configured limits drawn on the charts
- **Threshold alarms:** low and critical battery, high and low altitude, overspeed, link lost. Alarms are debounced (a condition must hold for 3 consecutive packets), so sensor noise does not cause flickering
- **Data logging:** every session writes `logs/telemetry_*.csv` and `logs/alarms_*.csv`
- **Replay mode:** play a recorded log back through the dashboard, at any speed
- **Unit tests:** link statistics, packet parsing, alarm logic and logging (26 tests, standard library only)

## Getting Started

Requires Python 3. Install the dashboard dependency with `pip install matplotlib`.

Open two terminals in the project folder:

1. `python ground_station/dashboard.py` (or `python ground_station/ground_station.py` for the console-only version)
2. `python simulator/simulator.py`

Only one receiver can run at a time, because both listen on UDP port 5005.

Useful simulator options:

| Command | Effect |
| --- | --- |
| `python simulator/simulator.py --battery-drain 1.0` | Battery drains quickly, so the battery alarms trigger within about a minute |
| `python simulator/simulator.py --drop 0.2` | 20% of the packets are not sent (tests the packet loss tracking) |

## Alarms

| Alarm | Severity | Condition |
| --- | --- | --- |
| `LOW_BATTERY` | WARNING | battery below 20% |
| `CRITICAL_BATTERY` | CRITICAL | battery below 10% |
| `HIGH_ALTITUDE` / `LOW_ALTITUDE` | WARNING | altitude above 140 m / below 95 m |
| `OVERSPEED` | WARNING | speed above 24.5 m/s |
| `LINK_LOST` | CRITICAL | no packet for 1 second |

Limits are defined in `Thresholds` in `ground_station/alarms.py`.

## Replay

Stop the simulator, then replay a recorded session while the dashboard is running:

```
python simulator/replay.py logs/telemetry_YYYYMMDD_HHMMSS.csv --speed 2
```

## Tests

```
python -m unittest discover -s tests -v
```

## Project Structure

```
simulator/        simulator.py (data source), replay.py (log playback)
ground_station/   dashboard.py (live charts), ground_station.py (console + shared logic),
                  alarms.py (alarm rules), data_logger.py (CSV logging), receiver_test.py (minimal receiver)
tests/            unit tests
```

## Known Limitations

- Simulator and ground station run on one machine, so the measured latency is local (a fraction of a millisecond) and says nothing about a real radio link
- UDP gives no delivery guarantee. Lost packets are detected, not recovered

## Roadmap

- [x] Telemetry simulator
- [x] Ground station with packet loss and latency tracking
- [x] Live dashboard with real-time charts
- [x] Threshold-based alarms and data logging
- [x] Replay mode
- [ ] Real hardware input (STM32 / ESP32 sending real sensor data)

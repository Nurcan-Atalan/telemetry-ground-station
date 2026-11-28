import unittest

from helpers import make_packet
from alarms import AlarmMonitor, Thresholds


def feed(monitor, count, **overrides):
    events = []
    for i in range(count):
        events += monitor.update(make_packet(i + 1, **overrides), now=1000.0 + i)
    return events


class AlarmMonitorTests(unittest.TestCase):
    def test_no_alarm_for_normal_values(self):
        self.assertEqual(feed(AlarmMonitor(), 10), [])

    def test_alarm_needs_consecutive_packets_to_raise(self):
        monitor = AlarmMonitor(debounce=3)
        self.assertEqual(feed(monitor, 2, speed_ms=30.0), [])  # only 2 bad packets
        events = feed(monitor, 1, speed_ms=30.0)
        self.assertEqual([(e.name, e.state) for e in events], [("OVERSPEED", "RAISED")])
        self.assertIn("OVERSPEED", monitor.active)

    def test_single_noisy_packet_does_not_raise_alarm(self):
        monitor = AlarmMonitor(debounce=3)
        feed(monitor, 1, speed_ms=30.0)
        feed(monitor, 5, speed_ms=22.0)
        self.assertEqual(monitor.active, {})

    def test_alarm_is_cleared_after_values_return_to_normal(self):
        monitor = AlarmMonitor(debounce=3)
        feed(monitor, 3, altitude_m=150.0)
        events = feed(monitor, 3, altitude_m=120.0)
        self.assertEqual([(e.name, e.state) for e in events], [("HIGH_ALTITUDE", "CLEARED")])
        self.assertEqual(monitor.active, {})

    def test_alarm_is_raised_only_once_while_condition_persists(self):
        monitor = AlarmMonitor(debounce=3)
        events = feed(monitor, 20, altitude_m=150.0)
        self.assertEqual(len(events), 1)

    def test_low_altitude(self):
        events = feed(AlarmMonitor(), 3, altitude_m=80.0)
        self.assertEqual([e.name for e in events], ["LOW_ALTITUDE"])

    def test_battery_warning_and_critical_levels(self):
        monitor = AlarmMonitor()
        warning = feed(monitor, 3, battery_pct=15.0)
        self.assertEqual([(e.name, e.severity) for e in warning], [("LOW_BATTERY", "WARNING")])
        critical = feed(monitor, 3, battery_pct=5.0)
        self.assertEqual([(e.name, e.severity) for e in critical], [("CRITICAL_BATTERY", "CRITICAL")])

    def test_custom_thresholds(self):
        monitor = AlarmMonitor(Thresholds(speed_max_ms=10.0))
        events = feed(monitor, 3, speed_ms=12.0)
        self.assertEqual([e.name for e in events], ["OVERSPEED"])

    def test_link_lost_is_immediate_and_clears(self):
        monitor = AlarmMonitor()
        raised = monitor.set_link(False, now=1000.0)
        self.assertEqual([(e.name, e.state) for e in raised], [("LINK_LOST", "RAISED")])
        self.assertEqual(monitor.set_link(False, now=1001.0), [])  # not raised twice
        cleared = monitor.set_link(True, now=1002.0)
        self.assertEqual([(e.name, e.state) for e in cleared], [("LINK_LOST", "CLEARED")])

    def test_event_format_contains_name_and_state(self):
        event = feed(AlarmMonitor(), 3, speed_ms=30.0)[0]
        text = event.format()
        self.assertIn("OVERSPEED", text)
        self.assertIn("RAISED", text)


if __name__ == "__main__":
    unittest.main()

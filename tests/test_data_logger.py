import csv
import tempfile
import unittest
from pathlib import Path

from helpers import make_packet
from alarms import AlarmEvent
from data_logger import ALARM_FIELDS, PACKET_FIELDS, TelemetryLogger


class TelemetryLoggerTests(unittest.TestCase):
    def test_packets_and_alarms_are_written_to_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            with TelemetryLogger(log_dir=tmp) as logger:
                logger.log_packet(make_packet(1), recv_time=1000.5, latency_ms=0.5)
                logger.log_packet(make_packet(2), recv_time=1000.6, latency_ms=0.4)
                logger.log_alarm(AlarmEvent(1000.6, "OVERSPEED", "WARNING", "RAISED", "Speed 30 m/s"))

            with open(logger.telemetry_path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(list(rows[0].keys()), PACKET_FIELDS)
            self.assertEqual([r["seq"] for r in rows], ["1", "2"])
            self.assertEqual(rows[0]["latency_ms"], "0.5")

            with open(logger.alarms_path, newline="", encoding="utf-8") as f:
                alarms = list(csv.DictReader(f))
            self.assertEqual(list(alarms[0].keys()), ALARM_FIELDS)
            self.assertEqual(alarms[0]["name"], "OVERSPEED")

    def test_creates_missing_log_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "logs"
            with TelemetryLogger(log_dir=target) as logger:
                pass
            self.assertTrue(logger.telemetry_path.exists())

    def test_close_can_be_called_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            logger = TelemetryLogger(log_dir=tmp)
            logger.close()
            logger.close()


if __name__ == "__main__":
    unittest.main()

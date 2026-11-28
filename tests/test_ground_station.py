import json
import unittest

from helpers import make_packet
from ground_station import GroundStation, LinkStats, parse_packet


class LinkStatsTests(unittest.TestCase):
    def test_no_loss_when_sequence_is_continuous(self):
        stats = LinkStats()
        for seq in range(1, 11):
            stats.update(make_packet(seq), recv_time=1000.0)
        self.assertEqual(stats.received, 10)
        self.assertEqual(stats.lost, 0)
        self.assertEqual(stats.loss_pct, 0.0)

    def test_sequence_gaps_count_as_lost_packets(self):
        stats = LinkStats()
        for seq in (1, 2, 5, 6, 10):  # missing 3, 4, 7, 8, 9
            stats.update(make_packet(seq), recv_time=1000.0)
        self.assertEqual(stats.received, 5)
        self.assertEqual(stats.lost, 5)
        self.assertAlmostEqual(stats.loss_pct, 50.0)

    def test_duplicate_and_out_of_order_packets_are_ignored(self):
        stats = LinkStats()
        stats.update(make_packet(5), recv_time=1000.0)
        self.assertIsNone(stats.update(make_packet(5), recv_time=1000.0))
        self.assertIsNone(stats.update(make_packet(4), recv_time=1000.0))
        self.assertEqual(stats.received, 1)

    def test_simulator_restart_resets_sequence_tracking(self):
        stats = LinkStats()
        stats.update(make_packet(500), recv_time=1000.0)
        stats.update(make_packet(1), recv_time=1000.0)  # sender restarted
        stats.update(make_packet(2), recv_time=1000.0)
        self.assertEqual(stats.received, 3)
        self.assertEqual(stats.lost, 0)

    def test_latency_is_receive_time_minus_timestamp(self):
        stats = LinkStats()
        latency = stats.update(make_packet(1, timestamp=1000.000), recv_time=1000.025)
        self.assertAlmostEqual(latency, 25.0, places=3)
        self.assertAlmostEqual(stats.avg_latency_ms, 25.0, places=3)


class ParsePacketTests(unittest.TestCase):
    def test_valid_packet(self):
        raw = json.dumps(make_packet(3)).encode("utf-8")
        self.assertEqual(parse_packet(raw)["seq"], 3)

    def test_invalid_json(self):
        self.assertIsNone(parse_packet(b"not json"))
        self.assertIsNone(parse_packet(b"\xff\xfe"))

    def test_missing_field(self):
        packet = make_packet(1)
        del packet["battery_pct"]
        self.assertIsNone(parse_packet(json.dumps(packet).encode("utf-8")))

    def test_non_numeric_field(self):
        packet = make_packet(1, altitude_m="high")
        self.assertIsNone(parse_packet(json.dumps(packet).encode("utf-8")))

    def test_json_that_is_not_an_object(self):
        self.assertIsNone(parse_packet(b"[1, 2, 3]"))


class GroundStationTests(unittest.TestCase):
    def test_ingest_counts_invalid_packets(self):
        station = GroundStation()
        packet, events = station.ingest(b"garbage", 1000.0)
        self.assertIsNone(packet)
        self.assertEqual(station.invalid, 1)

    def test_ingest_stores_valid_packets(self):
        station = GroundStation()
        raw = json.dumps(make_packet(1, timestamp=1000.0)).encode("utf-8")
        packet, _ = station.ingest(raw, 1000.01)
        self.assertEqual(packet["seq"], 1)
        self.assertEqual(len(station.history), 1)
        self.assertTrue(station.link_ok(now=1000.5))
        self.assertFalse(station.link_ok(now=1005.0))

    def test_link_lost_alarm_and_recovery(self):
        station = GroundStation()
        station.ingest(json.dumps(make_packet(1)).encode("utf-8"), 1000.0)
        lost = station.check_link(now=1005.0)
        self.assertEqual([e.name for e in lost], ["LINK_LOST"])
        _, events = station.ingest(json.dumps(make_packet(2)).encode("utf-8"), 1006.0)
        self.assertEqual([(e.name, e.state) for e in events], [("LINK_LOST", "CLEARED")])


if __name__ == "__main__":
    unittest.main()

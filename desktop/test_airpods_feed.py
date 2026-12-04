import struct
import threading
import unittest
from unittest.mock import Mock, patch

from airpods_feed import (
    AirPodsFeed, PRIMARY_BUD, SENSOR_FRAME, decode_samples, discover_airpods, stream_request,
)
from motion import Sample


def motion_packet(timestamp_ns=1_234_000, service=16):
    block = bytearray(58)
    block[0] = 1
    struct.pack_into("<Q", block, 1, timestamp_ns)
    struct.pack_into("<3h", block, 26, 10, -20, 0)
    struct.pack_into("<3h", block, 38, 0, 0, 20)
    struct.pack_into("<3h", block, 44, 0, 0, -1000)
    report = bytes((0x08, service, 0x1A, len(block))) + block
    message = bytes((0x08, 0xF5, 0x0F, 0x10, 3, 0x3A, len(report))) + report
    return SENSOR_FRAME + struct.pack("<H", len(message)) + message


class AirPodsFeedTests(unittest.TestCase):
    def test_decodes_motion_report_in_head_mouse_units(self):
        self.assertEqual(decode_samples(motion_packet()), [
            Sample(1234, (0.0, 0.0, -.98), (1.22, -2.44, 0.0)),
        ])
        self.assertEqual(decode_samples(motion_packet((2**32 + 1234) * 1000))[0].timestamp, 1234)

    def test_ignores_truncated_and_unrelated_packets(self):
        self.assertEqual(decode_samples(motion_packet()[:-1]), [])
        self.assertEqual(decode_samples(motion_packet(service=84)), [])
        self.assertEqual(decode_samples(PRIMARY_BUD + b"\x01"), [])

    def test_requests_sample_interval(self):
        self.assertEqual(stream_request(16, 10000, 66), bytes.fromhex(
            "040004001700000010000f000842420b081010021a050110270000"))

    def test_discards_duplicate_samples_and_stops_before_axis_change(self):
        feed = AirPodsFeed.__new__(AirPodsFeed)
        feed.stopped = threading.Event()
        feed.publish = Mock()
        link = Mock()
        link.recv.side_effect = [
            PRIMARY_BUD + b"\x01", motion_packet(), motion_packet(),
            PRIMARY_BUD + b"\x02", motion_packet(2_000_000),
        ]
        with self.assertRaisesRegex(OSError, "Calibrate again"):
            feed.receive(link)
        feed.publish.assert_called_once()

    @patch("airpods_feed.bluetoothctl")
    def test_discovery_uses_hardware_id_for_renamed_pair(self, command):
        command.side_effect = [
            "Device 11:22:33:44:55:66 Travel headphones\nDevice AA:BB:CC:DD:EE:FF Speaker",
            "Modalias: bluetooth:v004Cp2024d0001",
            "Name: Speaker",
        ]
        devices = discover_airpods()
        self.assertEqual([(device.address, name) for device, name in devices],
                         [("11:22:33:44:55:66", "Travel headphones")])

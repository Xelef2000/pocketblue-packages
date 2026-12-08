from dataclasses import replace
import unittest
from touch_auxiliary import AuxiliaryUpdate
from touch_packet import TouchPacket
from touch_panel_stream import PanelStream


def packet(region, cycle, heat):
    return TouchPacket(region, 0, heat,
        (AuxiliaryUpdate('header', (0, cycle, 0)),), ())


class PanelStreamTests(unittest.TestCase):
    def test_interleaved_cycles_auxiliary_reset_and_repeated_pair(self):
        stream = PanelStream(dimension=2, row_count=2, stride=4)
        first = packet(0, 65535, bytes([1])*4)
        second = packet(1, 65535, bytes([2])*4)
        self.assertIsNone(stream.push(first))
        result = stream.push(second)
        self.assertEqual(result[0], 0)
        self.assertEqual(result[1].heat, bytes([1,1,0,0])*2+bytes([2,2,0,0])*2)
        self.assertEqual(stream.last_paired_cycle, 65535)
        # A new cycle waits; cycle zero is valid after rollover.
        self.assertIsNone(stream.push(packet(0, 0, bytes([3])*4)))
        self.assertIsNotNone(stream.push(packet(1, 0, bytes([4])*4)))
        self.assertEqual(stream.last_paired_cycle, 0)
        self.assertIsNotNone(stream.push(packet(1, 0, bytes([4])*4)))
        self.assertEqual(stream.pair_count, 3)
        # Auxiliary-only packets invalidate that panel's current heat flag.
        self.assertIsNone(stream.push(packet(0, 0, None)))
        self.assertIsNone(stream.push(packet(1, 0, bytes([4])*4)))
        self.assertEqual(stream.panels[0].heat_available, 0)

    def test_metadata_retention_and_rejected_packet_is_atomic(self):
        stream = PanelStream(dimension=1, row_count=1, stride=2)
        first = packet(0, 1, b'a')
        updates = first.auxiliary+(AuxiliaryUpdate('frequency_noise', (0, (7, 3))), AuxiliaryUpdate('noise_pen', (1, 2)))
        stream.push(replace(first, auxiliary=updates))
        result = stream.push(packet(1, 1, b'b'))
        self.assertEqual(result[1].noise[:2], (7, 3))
        self.assertEqual(result[1].status, (2, 1))
        before = stream.panels
        with self.assertRaises(ValueError):
            stream.push(replace(first, heat=b'bad'))
        self.assertEqual(stream.panels, before)
        self.assertEqual(stream.packet_count, 2)
        stream.push(packet(0, 2, None))
        self.assertEqual(stream.panels[0].noise[:2], (7, 3))
        self.assertEqual(stream.panels[0].noise_present, 0)
        self.assertEqual(stream.panels[0].status_present, 0)

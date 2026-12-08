from dataclasses import replace
import unittest
from touch_auxiliary import AuxiliaryUpdate
from touch_packet import TouchPacket
from touch_detector_input import DetectorPacketInputs


class DetectorInputTests(unittest.TestCase):
    def test_scan_window_retention_and_selected_panel(self):
        stream = DetectorPacketInputs(panel_geometry=dict(dimension=1, row_count=1, left_or_top=1))
        def packet(region, cycle, windows):
            return TouchPacket(region, 0, bytes([10+region]),
                (AuxiliaryUpdate('header', (0, cycle, 0)),
                 AuxiliaryUpdate('scan', (0, windows))), ())
        self.assertIsNone(stream.push(packet(0, 1, (7, 8))))
        frame = stream.push(packet(1, 1, (3, 4)))
        self.assertEqual((frame.region, frame.sequence, frame.packet_index), (1, 1, 2))
        self.assertEqual(frame.rows[:3], bytes([3, 4, 0]))
        self.assertEqual(len(frame.heat), 3*288)
        self.assertEqual(frame.heat[2*288:], bytes(288))
        stream.push(packet(0, 2, (9,)))
        frame = stream.push(packet(1, 2, (5,)))
        self.assertEqual(frame.rows[:3], bytes([5, 4, 0]))
        self.assertEqual(stream.windows[0][:2], bytes([9, 8]))
        before = (stream.panels.panels, tuple(stream.windows), stream.panels.packet_count)
        with self.assertRaises(ValueError):
            stream.push(replace(packet(1, 3, (6,)), heat=b'bad'))
        self.assertEqual((stream.panels.panels, tuple(stream.windows), stream.panels.packet_count), before)

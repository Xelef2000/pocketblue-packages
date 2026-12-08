import struct
import unittest
from touch_packet import decode_record,decode_auxiliary_stream,decode_touch_packet,AuxiliaryParseError


class TouchPacketTests(unittest.TestCase):
    def test_packet_and_section_bounds(self):
        auxiliary=struct.pack('<BBHBBHI',0,0,8,0,2,9,123)+bytes([255,0,0,0])
        heat=struct.pack('<IHBBII',646,0x100,1,8,0,630)+bytes(range(210))*3
        section=struct.pack('<IHB',len(auxiliary)+7,0xff00,0)+auxiliary
        frame=struct.pack('<BHI3s',8,77,len(heat)+len(section)+7,bytes(3))+heat+section
        packet=decode_touch_packet(frame)
        self.assertEqual((packet.region,packet.scan_time,len(packet.heat)),(0,77,630))
        self.assertEqual(packet.auxiliary[0].values,(2,9,123));self.assertEqual(packet.skipped_sections,(255,))
        for bad in (auxiliary[:3],auxiliary[:11],bytes([0,0,0,0])):
            with self.assertRaises(AuxiliaryParseError):decode_auxiliary_stream(bad)
        with self.assertRaises(AuxiliaryParseError) as error:decode_auxiliary_stream(bytes([255,0,0,0])*101)
        self.assertEqual(error.exception.code,0x80000015)
        with self.assertRaises(AuxiliaryParseError):decode_auxiliary_stream(bytes([88,0,0,0]))
        telemetry=decode_auxiliary_stream(bytes([86,0,3,0,10,20,30]))[0][0]
        self.assertEqual((telemetry.kind,telemetry.values),('telemetry_opaque',(bytes([10,20,30]),)))

    def test_variable_noise_and_blob_records(self):
        noise=bytes([4,0,8,0,1,7,0,0])+struct.pack('<HH',1234,999)
        self.assertEqual(decode_record(noise).values,(7,(1234,)))
        with self.assertRaises(ValueError):decode_record(noise[:9])
        blob=struct.pack('<2f4B4BHBB',1.,2.,3,4,5,6,7,8,9,10,123,11,0)
        update=decode_record(bytes([18,0,24,0,1,0,0,0])+blob)
        value=update.values[0][0]
        self.assertEqual((value.x,value.y,value.bounds,value.classification,value.age,value.area),(1.,2.,(3,4,5,6),7,123,11))
        with self.assertRaises(ValueError):decode_record(bytes([18,0,24,0,1,0,0,0])+blob[:-1])

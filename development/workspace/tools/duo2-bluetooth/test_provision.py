import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('provision', Path(__file__).with_name('provision-address.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class FakeSocket:
    def __init__(self, events): self.events, self.sent = list(events), []
    def sendall(self, payload): self.sent.append(payload)
    def settimeout(self, _timeout): pass
    def recv(self, _size): return self.events.pop(0)

def event(code, index, payload):
    return struct.pack('<HHH', code, index, len(payload)) + payload

class Tests(unittest.TestCase):
    def test_record_validation(self):
        self.assertEqual(p.parse_record(b'\x01\x01\x06\x55\x44\x33\x22\x11\x02'), b'\x02\x11\x22\x33\x44\x55')
        for record in (b'', b'\x01\x01\x06' + bytes(6), b'\x01\x01\x06' + b'\xff'*6,
                       b'\x01\x01\x06\x55\x44\x33\x22\x11\x01', b'\x02\x01\x06' + bytes(6)):
            with self.subTest(record=record), self.assertRaises(ValueError): p.parse_record(record)
    def test_no_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'data').write_bytes(b'\x01\x01\x06\x02\x11\x22\x33\x44\x55')
            (root/'link').symlink_to(root/'data')
            with self.assertRaises(OSError): p.read_record(root/'link')
    def test_management_reply_filters_unrelated_events(self):
        sock=FakeSocket([event(0x16,0,b''), event(1,0,struct.pack('<HB',p.CONFIG_INFO,0)+b'data')])
        self.assertEqual(p.request(sock,p.CONFIG_INFO,0),b'data')
        self.assertEqual(sock.sent,[struct.pack('<HHH',p.CONFIG_INFO,0,0)])
    def test_failure_and_truncated_replies(self):
        for frame in (b'bad', event(1,0,struct.pack('<HB',p.SET_PUBLIC,3)),
                      event(2,0,struct.pack('<HB',p.SET_PUBLIC,3))):
            with self.subTest(frame=frame), self.assertRaises((ValueError,RuntimeError)):
                p.request(FakeSocket([frame]),p.SET_PUBLIC,0,b'123456')
        with self.assertRaises(ValueError): p.unconfigured_indexes(b'\x02\x00\x00\x00')
        self.assertEqual(p.unconfigured_indexes(b'\x01\x00\x02\x00'),[2])
    def test_provision_is_gated_and_uses_wire_order(self):
        def reply(op, idx, value): return event(1,idx,struct.pack('<HB',op,0)+value)
        items=struct.pack('<HH',1,2)
        info=struct.pack('<HII',29,p.PUBLIC,p.PUBLIC)
        address=b'\x02\x11\x22\x33\x44\x55'
        replies=[reply(p.UNCONFIGURED,p.NONE,items),reply(p.CONFIG_INFO,2,info)]
        check=FakeSocket(replies)
        self.assertIn('no changes',p.provision(check,2,address,False))
        self.assertEqual(len(check.sent),2)
        apply=FakeSocket(replies+[reply(p.SET_PUBLIC,2,b'')])
        p.provision(apply,2,address,True)
        self.assertEqual(apply.sent[-1],struct.pack('<HHH',p.SET_PUBLIC,2,6)+address[::-1])
        bad=FakeSocket([replies[0],reply(p.CONFIG_INFO,2,struct.pack('<HII',29,p.PUBLIC,3))])
        with self.assertRaises(ValueError): p.provision(bad,2,address,True)
        self.assertEqual(len(bad.sent),2)
    def test_configured_and_not_yet_ready(self):
        def reply(op, idx, value): return event(1,idx,struct.pack('<HB',op,0)+value)
        empty=struct.pack('<H',0)
        one=struct.pack('<HH',1,2)
        configured=FakeSocket([reply(p.UNCONFIGURED,p.NONE,empty),reply(p.CONFIGURED,p.NONE,one)])
        self.assertIn('already configured',p.provision(configured,2,b'123456',True))
        pending=FakeSocket([reply(p.UNCONFIGURED,p.NONE,empty),reply(p.CONFIGURED,p.NONE,empty)])
        with self.assertRaisesRegex(RuntimeError,'not ready'): p.provision(pending,2,b'123456',True)

if __name__ == '__main__': unittest.main()

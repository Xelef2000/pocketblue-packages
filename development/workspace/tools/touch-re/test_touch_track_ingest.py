import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
class TrackIngestOracleTests(unittest.TestCase):
    def test_prefix_memory_and_live_continuation(self):
        from stock_runtime import StockRuntime
        from reference_touch_track_ingest_hook import install_reference_touch_track_ingest
        from unicorn import UC_HOOK_CODE, arm64_const as arm
        runtimes = [StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)]
        for r in runtimes:
            obj, report, frame, small, shape = [r.alloc(n) for n in (0x210, 80, 64, 32, 16)]
            r.uc.hook_add(UC_HOOK_CODE, lambda uc,*args: uc.emu_stop(), begin=0x5c75cc, end=0x5c75cc)
        stats = install_reference_touch_track_ingest(runtimes[1])
        rng = random.Random(2026110835)
        for case in range(8000):
            a = runtimes[0]
            a.uc.mem_write(obj, rng.randbytes(a.heap-obj))
            a.write(obj+0xd4, '<I', rng.choice([0, 1, 2, 3, 4, 0xffffffff, 0x80000000]))
            a.write(frame, '<B', rng.choice([0, 1, 2, 255]))
            a.write(report+0x30, '<B', rng.choice([0, 1, 1, 2, 255]))
            a.write(report+0x22, '<H', rng.choice([0, 1, 254, 255, 256, 65535]))
            a.write(obj+0x10a, '<B', rng.choice([0, 1, 253, 254, 255]))
            a.write(shape, '<f', rng.choice([-1., 0., .1, .5, 1., 2.]))
            a.write(shape+4, '<B', rng.choice([0, 1, 2]))
            for ptr,count in ((obj+0x50,2),(obj+0x1d8,4),(report,2)):
                a.write(ptr, '<'+str(count)+'f', *[rng.choice([0., -0., rng.uniform(-100,100)]) for _ in range(count)])
            before = bytes(a.uc.mem_read(obj,a.heap-obj))
            live = []
            for r in runtimes:
                r.uc.mem_write(obj,before)
                r.write(0xd2e3c8,'<Q',small)
                r.write(0xd2e408,'<Q',shape)
                r.call(0x5c73e0,obj,report,frame,stop_at=0x5c75cc)
                names = ['X19','X20','X21','X22','X8','X9','S8','S10','S11','NZCV']
                live.append([r.uc.reg_read(getattr(arm,'UC_ARM64_REG_'+name)) for name in names])
            self.assertEqual(live[0],live[1],case)
            self.assertEqual(bytes(runtimes[0].uc.mem_read(obj,a.heap-obj)),
                             bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),case)
        self.assertEqual(set(stats['shape_paths']),{'unchanged','direct','smooth'})
        self.assertEqual(set(stats['small_paths']),{'reset','increment','saturated'})

import os
import random
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class TrackingEventsTests(unittest.TestCase):
    def test_whole_event_helpers(self):
        from stock_runtime import StockRuntime
        from reference_touch_tracking_events_hook import install_reference_touch_tracking_events
        from unicorn import UC_HOOK_CODE,arm64_const as arm
        runtimes=[StockRuntime(os.environ['DUO2_STOCK_LIBRARY']) for _ in range(2)];traces=[[],[]];previous=[0]
        for r,trace in zip(runtimes,traces):
            obj,frame,inputs=[r.alloc(n) for n in (0x3000,0xb900,32)]
            def callback(uc,address,size,unused,r=r,trace=trace):
                trace.append((address,uc.reg_read(arm.UC_ARM64_REG_X0)))
                r.write(obj+0x2e68,'<H',previous[0])
                uc.reg_write(arm.UC_ARM64_REG_PC,uc.reg_read(arm.UC_ARM64_REG_LR))
            for address in (0xc2a020,0xc2a030):r.uc.hook_add(UC_HOOK_CODE,callback,begin=address,end=address)
        stats=install_reference_touch_tracking_events(runtimes[1]);rng=random.Random(2026110897);a=runtimes[0]
        for case in range(6000):
            current=rng.choice([0,1,2,9,10,65534,65535]);previous[0]=rng.choice([0,1,2,9,10,65534,65535])
            for address in (0x5c189c,0x5c1918):
                before=rng.randbytes(a.heap-obj)
                for r,trace in zip(runtimes,traces):
                    trace.clear();r.uc.mem_write(obj,before)
                    r.write(obj+0x2eb0,'<I',previous[0] if case%3 else 0xffffffff)
                    r.write(frame+0xb6a8,'<H',current);r.write(frame+0xb6b1,'<B',case%3)
                    r.write(frame+0xb75d,'<B',case%2);r.write(frame+0xaf80,'<B',(case//2)%2);r.write(frame+0xaf84,'<B',(case//4)%2)
                    r.call(address,obj,current if address==0x5c189c else frame,inputs)
                self.assertEqual(traces[0],traces[1],(case,address))
                self.assertEqual(bytes(a.uc.mem_read(obj,a.heap-obj)),bytes(runtimes[1].uc.mem_read(obj,a.heap-obj)),(case,address))
        for key,value in stats.items():self.assertGreater(value,0,key)

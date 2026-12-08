import os,random,unittest
@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'),'private oracle not supplied')
class ManagerPersistenceTests(unittest.TestCase):
    def test_complete_memory_and_storage(self):
        from stock_runtime import StockRuntime
        from reference_pen_manager_persistence_hook import run_persistence
        r=StockRuntime(os.environ['DUO2_STOCK_LIBRARY']);rng=random.Random(2026110992)
        obj,history,stats,outer,values,storage,vtable=[r.alloc(n) for n in (0x3510,0x170,0x100,24,0x800,8,32)]
        writes=[];status=0
        def write(this,key,pointer,size,option,*unused):
            writes.append((this,key,bytes(r.uc.mem_read(pointer,size)),option));return status
        r.callbacks['research_storage_write']=write
        r.write(storage,'<Q',vtable);r.write(vtable+24,'<Q',r._external_address('research_storage_write'))
        spans=[(obj,0x3510),(history,0x170),(stats,0x100),(values,0x800)]
        for case in range(6000):
            for p,n in spans:r.uc.mem_write(p,rng.randbytes(n))
            r.write(obj+0x34F8,'<Q',history);r.write(obj+0x3490,'<Q',stats);r.write(obj+0x34D8,'<Q',storage)
            r.write(stats+0x10,'<Q',outer);r.write(outer,'<3Q',values,values+0x800,values+0x800);r.write(stats+0x50,'<I',256)
            count=rng.getrandbits(32);cycle=rng.getrandbits(32)
            r.write(history+0x3C,'<I',count);r.write(history+0x46,'<B',rng.randrange(9))
            r.write(obj+0x3500,'<2I',rng.choice([count,(count-1)&0xFFFFFFFF,rng.getrandbits(32)]),(cycle-rng.choice([0,1000,1001,5000,0xFFFFFFFF]))&0xFFFFFFFF)
            status=rng.choice([0,1,0x40000002])
            before=[bytes(r.uc.mem_read(p,n)) for p,n in spans];writes.clear()
            run_persistence(r,obj,cycle)
            expected=[bytes(r.uc.mem_read(p,n)) for p,n in spans];expected_writes=list(writes)
            for (p,n),data in zip(spans,before):r.uc.mem_write(p,data)
            writes.clear();r.call(0x362D9C,obj,cycle)
            self.assertEqual(writes,expected_writes,case)
            for index,((p,n),data) in enumerate(zip(spans,expected)):
                actual=bytes(r.uc.mem_read(p,n));self.assertEqual(actual,data,(case,index,[(hex(i),a,b) for i,(a,b) in enumerate(zip(actual,data)) if a!=b][:12]))

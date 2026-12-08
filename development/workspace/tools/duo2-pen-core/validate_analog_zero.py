"""Complete analog zero-flow and model comparisons with explicit history state."""
import random,struct,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'touch-re'))
import validate_manager_report as harness
from validation_memory import Memory

def word(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def cases():
 sys.modules.setdefault('unicorn',types.SimpleNamespace(UC_HOOK_CODE=0,arm64_const=types.SimpleNamespace()))
 import reference_pen_analog_zero_calculators_hook as calc
 from reference_pen_analog_zero_signals_hook import run_zero_signals,run_zero_borders
 from reference_pen_analog_zero_flow_hook import make_analog_zero_flow
 rng=random.Random(20261223)
 for i in range(12000):
  profile=bytearray().join(struct.pack('<f',rng.uniform(-0.05,0.05)) for _ in range(0x165c//4));struct.pack_into('<f',profile,0x2e0,rng.choice([0.0,1e20]));struct.pack_into('<f',profile,0x137c,rng.uniform(0.5,2.0))
  state=bytearray(rng.randbytes(0xb8));source=bytearray(0xb8);out=bytearray(rng.randbytes(24));last=rng.randrange(2**32);cycle=(last+rng.randrange(15))&0xffffffff;history=[rng.uniform(-2,2) for _ in range(4)];gain=rng.uniform(0,2);enabled=rng.choice([0,1,255]);voltage=rng.choice([0.0,1.0,2.0]);valid=bool(rng.randrange(2));offsets=[rng.randrange(-4,5) for _ in range(2)];signals=[rng.uniform(0.1,100) if i%7 else 0.0 for _ in range(36)];values=signals[:14]
  struct.pack_into('<Q',state,0,0x400000);struct.pack_into('<2H',state,0x10,rng.randrange(35),rng.randrange(35));struct.pack_into('<36f',state,0x14,*signals);state[0xac]=rng.randrange(2)
  struct.pack_into('<36I',source,0,*[rng.randrange(10000) for _ in range(36)])
  source[0x90:0x94]=bytes(rng.randrange(35) for _ in range(4));source[0x94]=rng.randrange(4);source[0x95]=rng.randrange(2);source[0x9c]=rng.randrange(2);source[0x9d]=rng.randrange(65);source[0x9e]=rng.randrange(2);struct.pack_into('<f',source,0x98,voltage);struct.pack_into('<I',source,0xb4,cycle)
  config=bytearray(0x7040);config[:len(profile)]=profile;count=rng.randrange(2);struct.pack_into('<I',config,0,count);table=[rng.choice([0,65535]) for _ in range(62)];struct.pack_into('<62H',config,0x6fc0,*table);profile=config[:0x165c];vendor=0 if source[0x9d]<62 and table[source[0x9d]]==0 and count else None
  db=bytearray(0x170)
  for level in range(3):struct.pack_into('<f',db,0x148+level*8,gain)
  history_mem=bytearray(struct.pack('<4f',*history));rt=Memory({0x100000:state,0x200000:source,0x400000:config,0x500000:bytearray(struct.pack('<36f',*signals)),0x500100:bytearray(struct.pack('<2i',*offsets)),0x600000:db,0x700000:bytearray(struct.pack('<I',last)),0x700010:history_mem,0x700100:bytearray([enabled]),0x900000:out},{0xc2e238:(0x600000,),0xc2e978:(0x700000,),0xc2e980:(0x700010,)})
  def alloc(n):rt.regions[0x800000]=bytearray(n);return 0x800000
  rt.alloc=alloc
  q=dict(op=['flow','prepare','borders','voltage','distance','proximity'][i%6],state=state.hex(),source=source.hex(),profile=profile.hex(),out=out.hex(),gain=word(gain),enabled=enabled,vendor=vendor,output_token=0x900000,last=last,history=list(struct.unpack('<4I',history_mem)))
  if i%6==0:
   make_analog_zero_flow(rt)(0x100000,0x200000,0x900000);expected=dict(ok=dict(state=state.hex(),out=out.hex(),last=rt.read(0x700000,'<I')[0],history=list(struct.unpack('<4I',history_mem)),error=None))
  elif i%6 in (1,2):
   result=None
   if i%6==1:result=bool(run_zero_signals(rt,0x697408,[0x100000,0x200000,0,0x700100]))
   else:run_zero_borders(rt,0x100000,0x200000,0,0x700100)
   expected=dict(ok=dict(state=state.hex(),enabled=rt.read(0x700100,'<B')[0],result=result))
  elif i%6==3:
   q.update(signals=list(struct.unpack('<36I',rt.regions[0x500000])),offsets=offsets,weights=list(struct.unpack_from('<182I',profile,8)))
   expected=dict(ok=word(calc.voltage(rt,0x500000,0x500100,0x400008)))
  elif i%6==4:
   q.update(signals=list(struct.unpack('<36I',rt.regions[0x500000])),offsets=offsets,config=profile[0x2e0:0x1384].hex(),voltage=word(voltage),valid=valid,cycle=cycle)
   result=calc.distance(rt,0x500000,0x500100,0x4002e0,struct.unpack('<f',struct.pack('<f',voltage))[0],int(valid),cycle,0x900004)
   expected=dict(ok=dict(value=rt.read(0x900004,'<I')[0] if result else None,last=rt.read(0x700000,'<I')[0],history=list(struct.unpack('<4I',history_mem))))
  else:
   q.update(values=[word(v) for v in values],config=profile[0x2e8:0x1384].hex())
   expected=dict(ok=word(calc.proximity(rt,[struct.unpack('<f',struct.pack('<f',v))[0] for v in values],0x4002e8)))
  yield q,expected
if __name__=='__main__':harness.cases=cases;harness.main()

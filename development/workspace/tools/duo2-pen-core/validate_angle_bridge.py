"""Exercise actual demand-driven clock IPC, checking reads and retained state."""
import argparse,json,subprocess
from collections import Counter
from pathlib import Path
from angle_bridge import replacements
from validate_angles import cases
from pen_interpolation_state import InterpolationState

def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False);counts=Counter();checked=0;clock_paths=Counter()
    worker=subprocess.Popen([str(a.binary.resolve()),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def ask(child,q):child.stdin.write(json.dumps(q)+'\n');child.stdin.flush();return json.loads(child.stdout.readline())
    cls=dict(replacements(ask,worker,None,counts))[InterpolationState]
    try:
        with (a.output/'queries.jsonl').open('w') as queries,(a.output/'results.jsonl').open('w') as results:
            for q,expected in cases():
                if q['op']!='mode' or len(q['times'])!=2:continue
                s=cls(*q['state']);v=q['args'];reads=[]
                def clock():
                    value=q['times'][len(reads)];reads.append(value);return value
                try:r=dict(ok=s.update(valid=v[0],pair=v[1],category=v[2],report_state=v[3],prior_category=v[4],noisy_mode=v[5],report_mode=v[6],hold=v[7],clock=clock))
                except ValueError:r=dict(error=True)
                actual=dict(ok=dict(state=[s.mode,s.previous_mode,s.timestamp_ns],clock_calls=len(reads),result=r))
                queries.write(json.dumps(q)+'\n');results.write(json.dumps(actual)+'\n')
                assert actual==expected,(checked,actual,expected)
                clock_paths[len(reads)]+=1;checked+=1
                if checked==2000:break
        assert set(clock_paths)=={0,1,2}
        summary=dict(exact_cases=checked,clock_paths=clock_paths,rust_calls=counts);(a.output/'verification.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
    finally:
        worker.stdin.close();worker.stdout.close();worker.wait(timeout=10)
if __name__=='__main__':main()

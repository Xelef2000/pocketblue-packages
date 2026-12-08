#!/usr/bin/env python3
"""Compare deterministic Hungarian traversal, duals and all workspace arrays."""
import hashlib,json,pathlib,random,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_assignment_solver import solve_assignment

def main():
    binary,output=sys.argv[1:];rng=random.Random(20261110)
    queries=[]
    for index in range(1200):
        n=index%49
        queries.append([[rng.randrange(1001) if index%3==0 else rng.choice((0,0,1,100,1000)) for _ in range(n)] for _ in range(n)])
    expected=[solve_assignment(q) for q in queries]
    payload=''.join(json.dumps(q)+'\n' for q in queries)
    run=subprocess.run([binary],input=payload,text=True,capture_output=True,check=True)
    actual=[json.loads(line) for line in run.stdout.splitlines()]
    assert actual==expected
    output=pathlib.Path(output);output.mkdir(exist_ok=False);(output/'queries.jsonl').write_text(payload)
    result=dict(cases=len(expected),exact=True,stdout_sha256=hashlib.sha256(run.stdout.encode()).hexdigest())
    (output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()

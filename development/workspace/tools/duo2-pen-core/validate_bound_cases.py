"""Check saved native pipeline calls using a verified calibration bundle."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('binary');p.add_argument('bundle');p.add_argument('cases',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
rows=[json.loads(l) for l in a.cases.open()];text=''.join(json.dumps(r['query'])+'\n' for r in rows);(a.output/'queries.jsonl').write_text(text)
r=subprocess.run([a.binary,a.bundle],input=text,text=True,capture_output=True,check=True);(a.output/'results.jsonl').write_text(r.stdout);results=[json.loads(l) for l in r.stdout.splitlines()];assert len(results)==len(rows)
diff=[]
for n,(row,actual) in enumerate(zip(rows,results)):
 if row['expected']!=actual:diff.append({'index':n,'error':actual.get('error',actual.get('ok',{}).get('error')),'fields':[k for k,v in row['expected'].get('ok',{}).items() if actual.get('ok',{}).get(k)!=v]})
report={'cases':len(rows),'exact':len(rows)-len(diff),'differences':diff};(a.output/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report)[:4000]);raise SystemExit(bool(diff))

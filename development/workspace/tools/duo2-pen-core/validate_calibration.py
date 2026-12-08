"""Compare native calibration binding with independently captured stage inputs."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('binary');p.add_argument('bundle');p.add_argument('cases',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(exist_ok=False)
queries=[];expected=[]
for line in a.cases.open():
 q=json.loads(line)['query']['process_query'];i=q['initialize']
 e={k:i[k] for k in ['enabled','tables','counts','regions']};e['config']=i['cfg']
 for k in ['contact','hover_thresholds','magnitude_modes','border_defaults','legacy_threshold','legacy_mappings']:e[k]=q[k]
 e['power_coefficients']=q['power']['coefficients']
 # Region observations may be inherited from an unused stage in this corpus.
 queries.append(q);expected.append(e)
text=''.join(json.dumps(q)+'\n' for q in queries);(a.output/'queries.jsonl').write_text(text)
r=subprocess.run([a.binary,a.bundle],input=text,text=True,capture_output=True,check=True)
(a.output/'results.jsonl').write_text(r.stdout);results=[json.loads(x) for x in r.stdout.splitlines()]
assert len(results)==len(expected)
differences=[]
for n,(e,r) in enumerate(zip(expected,results)):
 actual=r.get('ok',{})
 diff=[k for k,v in e.items() if actual.get(k)!=v]
 if diff:differences.append({'index':n,'fields':diff,'error':r.get('error')})
report={'cases':len(results),'exact':len(results)-len(differences),'differences':differences}
(a.output/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report)[:4000])
raise SystemExit(bool(differences))

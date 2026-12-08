"""Reuse the unseeded pre-input template for independent persistent replay runs."""
import argparse,concurrent.futures,hashlib,json,subprocess,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(exist_ok=False)
root=Path('artifacts/touch-re-work');captures=Path('artifacts/input-android-roundtrip-20261018');template=root/'pen-startup-data-fixture-20261110-01.zip'
items=[('speed-pause','20261103'),('geometry-tilt','20261103'),('mixed-power','20261030'),('slow-fast','20261030'),('perimeter','20261027'),('tip-geometry','20261103')]
def run(item):
 name,date=item;capture=captures/f'duo2-stock-pen-{name}-{date}-01.jsonl';fixture=a.output/f'{name}-fixture.zip'
 with zipfile.ZipFile(template)as src,zipfile.ZipFile(fixture,'x',compression=zipfile.ZIP_DEFLATED)as dst:
  manifest=json.loads(src.read('manifest.json'));assert not manifest.get('position_seed') and not manifest.get('captured_voltage_seed') and not manifest.get('voltage_snapshot')
  manifest['capture_sha256']=hashlib.sha256(capture.read_bytes()).hexdigest();manifest['template_fixture_sha256']=hashlib.sha256(template.read_bytes()).hexdigest()
  for entry in src.namelist():dst.writestr(entry,json.dumps(manifest)if entry=='manifest.json'else src.read(entry))
 reference=a.output/f'{name}-reference.json';descriptor=captures/'android-d6-report-descriptor.bin'
 with (a.output/f'{name}.log').open('w')as log:
  subprocess.run(['python','-I','-S',str(root/'duo2-pen-data-replay-20261109-01.pyz'),str(fixture),str(descriptor),str(capture),str(reference),'--limit','50000'],stdout=log,stderr=subprocess.STDOUT,check=True)
  subprocess.run(['python','tools/duo2-pen-core/validate_native_replay.py','tools/duo2-pen-core/target/release/native-replay-check',str(root/'pen-rust-startup-calibration-20261110-01'),str(descriptor),str(capture),str(a.output/name),'--limit','50000','--reference',str(reference)],stdout=log,stderr=subprocess.STDOUT,check=True)
 result=json.loads((a.output/name/'verification.json').read_text());print(json.dumps({'name':name,**result}),flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(run,items))
(a.output/'verification.json').write_text(json.dumps(dict(zip([x[0]for x in items],results)),indent=2)+'\n')

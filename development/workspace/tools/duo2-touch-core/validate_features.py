#!/usr/bin/env python3
"""Offline feature parity including every component and float bit pattern."""
import dataclasses,hashlib,json,pathlib,struct,subprocess,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_segmentation import SegmentationProfile,segment_heat
from touch_owned_features import FeatureProfile,extract_features
from touch_detection_store import encode_detection_blob
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel,classify_features

def bits(value):return struct.unpack('<I',struct.pack('<f',value))[0]
def canonical(batch):
    blobs=[]
    for b in batch.blobs:
        v=dataclasses.asdict(b)
        for key in ('position','shape'):v[key]=[bits(x) for x in v[key]]
        for key in ('radius','halo_sum','halo'):v[key]=bits(v[key])
        v['component']['moments']=[bits(x) for x in b.component.moments]
        blobs.append(v)
    return json.loads(json.dumps(dict(status=batch.status,boundary_error=batch.boundary_error,roots=list(batch.roots),active_count=batch.active_count,vectors=batch.vectors,blobs=blobs)))
def main():
    binary,profile_path,source,output=sys.argv[1:]
    profile=json.loads(pathlib.Path(profile_path).read_text())['profile']
    sp=SegmentationProfile(**profile['segmentation']);fp=FeatureProfile(**profile['features'])
    cp=dict(profile['classifier']);cp['models']=tuple(QuadraticModel(**m) for m in cp['models']);cp['thumbs']=tuple(ThumbModel(**m) for m in cp['thumbs']);cp=ClassifierProfile(**cp)
    queries=[];expected=[]
    for index,line in enumerate(pathlib.Path(source).read_text().splitlines()):
        q=json.loads(line)
        p=dataclasses.replace(sp,**{k:q[k] for k in ('blob_limit','pair_capacity','pixel_limit') if k in q})
        for context in (0,1):
            q=dict(q,palm=context,pen=[15.,21.] if context and index%2 else None,classify=True,high_noise=index%2,bias=0.25 if index%3 else 0.,virtual_region=[1,0.,30.,0.,42.] if index%5 else None)
            scan=segment_heat(bytes(q['heat']),width=q['width'],height=q['height'],noise=q['noise'],profile=p)
            if scan.status:r=dict(segmentation_status=scan.status)
            else:
                features=extract_features(scan.scan,width=q['width'],height=q['height'],profile=fp,palm_active=q['palm'],pen_position=q['pen'])
                r=canonical(features)
                c=classify_features(features,signals=sp.signals,profile=cp,height=q['height'],high_noise=q['high_noise'],palm_active=q['palm'],bias=q['bias'],virtual_region=q['virtual_region'])
                scores={b.index:b.scores for b in c.blobs}
                r['encoded']=[encode_detection_blob(b,scores.get(i,(0.,)*4)).hex() for i,b in enumerate(features.blobs)]
                r['classification']=dict(blobs=[dict(index=b.index,scores=[bits(v) for v in b.scores],path=list(b.path)) for b in c.blobs],occupied_rows=list(c.occupied_rows),occupied=c.occupied)
            queries.append(q);expected.append(r)
    payload=''.join(json.dumps(q,separators=(',',':'))+'\n' for q in queries)
    run=subprocess.run([binary,profile_path],input=payload,text=True,capture_output=True,check=True)
    actual=[json.loads(line) for line in run.stdout.splitlines()]
    assert len(actual)==len(expected)
    output=pathlib.Path(output);output.mkdir(exist_ok=False)
    for index,(a,e) in enumerate(zip(actual,expected)):
        if a!=e:
            (output/'failure.json').write_text(json.dumps(dict(index=index,query=queries[index],actual=a,expected=e),indent=2))
            raise AssertionError(f'case {index} differs: {output}/failure.json')
    (output/'queries.jsonl').write_text(payload)
    result=dict(cases=len(expected),exact=True,stdout_sha256=hashlib.sha256(run.stdout.encode()).hexdigest())
    (output/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()

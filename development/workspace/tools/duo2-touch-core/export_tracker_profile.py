#!/usr/bin/env python3
"""Offline research profile export for Rust differential harnesses, not live init."""
import dataclasses,json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'touch-re'))
from touch_tracker_profile_codec import decode
def encode(value):
    if isinstance(value, bytes):
        return list(value)
    raise TypeError(type(value).__name__)

source,output=sys.argv[1:]
profile=json.loads(pathlib.Path(source).read_text(),object_hook=decode)['profile']
with pathlib.Path(output).open('x') as out:
    json.dump(dict(format='duo2-rust-tracker-research-v1',profile=dataclasses.asdict(profile)),out,default=encode)

"""Recheck captured per-call reference cases through a native JSONL checker."""
import argparse,json
from pathlib import Path
import validate_manager_report as harness

def main():
 p=argparse.ArgumentParser();p.add_argument('cases',type=Path);p.add_argument('binary',type=Path);p.add_argument('output',type=Path);p.add_argument('--models',type=Path);a=p.parse_args()
 def cases():
  with a.cases.open() as f:
   for line in f:
    row=json.loads(line);yield row['query'],row['expected']
 import sys
 harness.cases=cases;sys.argv=[sys.argv[0],str(a.binary),str(a.output),*(['--models',str(a.models)] if a.models else [])];harness.main()
if __name__=='__main__':main()

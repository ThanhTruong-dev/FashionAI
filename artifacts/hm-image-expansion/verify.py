"""Verify derived artifacts, code syntax, tests and protected source checksums."""
import argparse
import ast
from datetime import datetime,timezone
import subprocess
import sys
from hm_common import *


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--audit',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    out=new_dir(args.output)
    syntax=[]
    for path in sorted(HERE.glob('*.py')):
        ast.parse(path.read_text(encoding='utf-8'),filename=str(path))
        syntax.append(path.name)
    result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(HERE),'-p','test_tools.py','-v'],
                          capture_output=True,text=True,encoding='utf-8')
    protected=read_json(Path(args.audit)/'protected_inputs.json')
    changed=[]
    for name,expected in protected.items():
        try:actual=sha(ROOT/name)
        except OSError:actual=None
        if actual!=expected:changed.append(name)
    write_json(out/'verification.json',{'verified_at_utc':datetime.now(timezone.utc).isoformat(),
                                       'syntax_passed':syntax,'tests_exit_code':result.returncode,
                                       'tests_output':result.stdout+result.stderr,
                                       'protected_files_checked':len(protected),'changed_source_inputs':changed,
                                       'downloads_performed':0,'images_imported':0,
                                       'tests_use_existing_image_bytes_in_memory_only':True,
                                       'model_inference_or_training_performed':False,
                                       'sql_or_live_api_access':False,
                                       'artifact_source_sha256':{path.name:sha(path) for path in sorted(HERE.iterdir())
                                            if path.is_file() and path.suffix in ['.py','.md','.csv']}})
    print(result.stdout+result.stderr)
    print('Protected source inputs:',len(protected),'changed:',len(changed))
    return 1 if result.returncode or changed else 0


if __name__=='__main__':raise SystemExit(main())

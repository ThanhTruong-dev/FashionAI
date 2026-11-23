"""Inspect a local archive/folder against a planned batch, without importing images.

Computed local hashes are not upstream authentication. Provenance and rights
columns stay blank for curator verification; no image URL is constructed.
"""
import argparse
from hm_common import *
from import_batch import Source


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',required=True)
    p.add_argument('--plan',required=True)
    p.add_argument('--batch',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    plan=[r for r in read_csv(args.plan) if r['batch']==args.batch]
    if not 1<=len(plan)<=200:raise ValueError('Select a real batch containing 1..200 planned IDs')
    _,lookup=catalog()
    source=Source(args.source)
    out=new_dir(args.output)
    results=[]
    try:
        for row in plan:
            aid=row['article_id']
            if not ID_RE.fullmatch(aid) or aid not in lookup:raise ValueError('Plan contains unknown article_id')
            member=f'images/{aid[:3]}/{aid}.jpg'
            try:
                import io,hashlib
                content=source.read(member)
                info=inspect_image(io.BytesIO(content))
                results.append({'article_id':aid,'source_relative_path':member,'present':True,
                                'computed_local_sha256':hashlib.sha256(content).hexdigest(),
                                'bytes':len(content),**info,'rights_verified':False,
                                'upstream_identity_verified':False})
            except Exception as e:
                results.append({'article_id':aid,'source_relative_path':member,'present':False,'error':str(e)})
    finally:source.close()
    write_jsonl(out/'source_inventory.jsonl',results)
    write_json(out/'summary.json',{'planned':len(plan),'present_readable':sum(r['present'] for r in results),
                                  'absent_or_invalid':sum(not r['present'] for r in results),
                                  'images_copied':0,'downloads':0,'upstream_or_rights_approval_inferred':False})


if __name__=='__main__':main()

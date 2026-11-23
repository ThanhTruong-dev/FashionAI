"""Offline, manifest-driven image staging. Default dry-run; zero network code.

Never writes to source datasets/runtime directories. All staged records need human
photo QA; no label, URL or runtime availability is created. Batches <=200 entries.
"""
import argparse
import hashlib
import io
import stat
from pathlib import Path
import zipfile
from hm_common import *

REQUIRED=['article_id','source_relative_path','source_sha256','source_type','source_dataset',
          'source_version','source_inventory_ref','rights_evidence','pairing_verified_by',
          'pairing_evidence','use_scope']


class Source:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.archive=zipfile.ZipFile(self.path) if self.path.is_file() and zipfile.is_zipfile(self.path) else None
        if not self.archive and not self.path.is_dir():raise ValueError('Source must be a local folder or ZIP archive')
        if self.archive:
            names=[r.filename for r in self.archive.infolist()]
            if len(names)!=len(set(names)):raise ValueError('Ambiguous duplicate ZIP member names')

    def read(self,name,max_bytes=25*1024*1024):
        name=safe_relative(name)
        if self.archive:
            info=self.archive.getinfo(name)
            if info.is_dir() or stat.S_ISLNK(info.external_attr>>16):raise ValueError('ZIP directory/symlink is not an image')
            if info.file_size>max_bytes:raise ValueError('Source image too large')
            with self.archive.open(info) as f:content=f.read(max_bytes+1)
        else:
            p=(self.path/name).resolve()
            if not p.is_relative_to(self.path) or not p.is_file():raise ValueError('Source missing or escapes root')
            if p.stat().st_size>max_bytes:raise ValueError('Source image too large')
            content=p.read_bytes()
        if not content or len(content)>max_bytes:raise ValueError('Empty or oversized image')
        return content

    def close(self):
        if self.archive:self.archive.close()


def validate_record(row,lookup):
    if any(not row.get(k,'').strip() for k in REQUIRED):raise ValueError('Missing provenance/rights/mapping fields')
    aid=row['article_id']
    if not ID_RE.fullmatch(aid) or aid not in lookup:raise ValueError('Unknown article_id or leading zeros lost')
    if scope(lookup[aid])!='adult_garment_metadata_scope':raise ValueError('Outside adult garment metadata scope')
    name=safe_relative(row['source_relative_path'])
    p=Path(name)
    if p.stem!=aid or p.suffix.lower() not in {'.jpg','.jpeg','.png','.webp'}:
        raise ValueError('Filename must be the exact article_id and supported raster extension')
    if row['source_type'] not in ['official_kaggle_archive','licensed_partner_archive']:
        raise ValueError('Unapproved source type; no inferred mirror URLs')
    if row['source_type']=='official_kaggle_archive' and name!=f'images/{aid[:3]}/{aid}.jpg':
        raise ValueError('Official Kaggle image path must match images/<first3>/<article_id>.jpg')
    if not re.fullmatch(r'[0-9a-f]{64}',row['source_sha256']):raise ValueError('Expected upstream/approved receipt SHA256 required')
    if row['use_scope'] not in ['noncommercial_research','separately_licensed_use']:
        raise ValueError('Specify lawful use scope; public/commercial use is not implicitly granted')
    return aid,name


def inspect_record(row,lookup,source,existing):
    aid,name=validate_record(row,lookup)
    content=source.read(name)
    digest=hashlib.sha256(content).hexdigest()
    if digest!=row['source_sha256']:raise ValueError('Source SHA256 differs from approved inventory/receipt')
    info=inspect_image(io.BytesIO(content))
    expected_fmt={'.jpg':'JPEG','.jpeg':'JPEG','.png':'PNG','.webp':'WEBP'}[Path(name).suffix.lower()]
    if info['format']!=expected_fmt:raise ValueError('Magic/decoder format does not match file extension')
    record={'article_id':aid,'product_name':lookup[aid]['prod_name'],'sha256':digest,
            'source_relative_path':name,**{k:row[k] for k in REQUIRED if k not in ['article_id','source_relative_path','source_sha256']},
            **info,'qa_status':'pending_human_review','qa_reviewer':'','runtime_eligible':False,
            'status':'staged_pending_human_review','exact_duplicate_of':[], 'near_duplicate_candidates':[]}
    for old in existing:
        if not old.get('pixel_sha256'):continue
        if old.get('sha256')==digest or old['pixel_sha256']==info['pixel_sha256']:
            record['exact_duplicate_of'].append({'article_id':old['article_id'],'path':old.get('image_path',old.get('object_path'))})
            record['status']=('quarantine_cross_article_duplicate' if old['article_id']!=aid else
                               ('already_present_skip' if record['status']!='quarantine_cross_article_duplicate' else record['status']))
        elif old['article_id']==aid:
            record['quality_flags'].append('different_image_already_exists_for_article_review_version')
        elif old.get('dhash64'):
            distance=(int(old['dhash64'],16)^int(info['dhash64'],16)).bit_count()
            if distance<=3:record['near_duplicate_candidates'].append({'article_id':old['article_id'],'distance':distance})
    if record['near_duplicate_candidates'] or record['quality_flags']:
        if record['status']=='staged_pending_human_review':record['status']='quarantine_quality_or_similarity_review'
    return record,content


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',required=True)
    p.add_argument('--source',required=True,help='Local approved folder or ZIP, never an HTTP URL')
    p.add_argument('--existing-inventory',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--max-items',type=int,default=100)
    p.add_argument('--apply',action='store_true')
    p.add_argument('--authorization-ref',default='',help='Specific batch approval record; required only to copy')
    args=p.parse_args()
    rows=read_csv(args.manifest)
    if not 1<=args.max_items<=200 or not 1<=len(rows)<=args.max_items:raise ValueError('Empty or oversized batch; maximum 200')
    if len({r.get('article_id') for r in rows})!=len(rows):raise ValueError('A batch must have one primary image per article_id')
    if args.apply and not args.authorization_ref.strip():raise ValueError('Copying requires explicit batch authorization-ref')
    _,lookup=catalog()
    old=read_jsonl(args.existing_inventory)
    source=Source(args.source)
    out=new_dir(args.output)
    results=[]
    if args.apply:(out/'objects').mkdir()
    try:
        for row in rows:
            try:
                r,content=inspect_record(row,lookup,source,old)
                if args.apply and r['status']!='already_present_skip':
                    name=r['sha256']+Path(row['source_relative_path']).suffix.lower()
                    dest=out/'objects'/name
                    if not dest.exists():
                        with dest.open('xb') as f:f.write(content)
                    if sha(dest)!=r['sha256']:raise ValueError('Copied object checksum mismatch')
                    r['object_path']='objects/'+name
                else:r['object_path']=None
                results.append(r)
                old.append({**r,'image_path':r.get('object_path')})
            except Exception as e:
                results.append({'article_id':row.get('article_id'),'status':'rejected','error':str(e),'runtime_eligible':False})
    finally:source.close()
    write_jsonl(out/'staged_manifest.jsonl',results)
    from collections import Counter
    write_json(out/'summary.json',{'dry_run':not args.apply,'input_rows':len(rows),
                                  'status_counts':dict(Counter(r['status'] for r in results)),
                                  'objects_copied':sum(bool(r.get('object_path')) for r in results),
                                  'authorization_ref':args.authorization_ref,
                                  'manifest_sha256':sha(args.manifest),'catalog_sha256':sha(CATALOG),
                                  'existing_inventory_sha256':sha(args.existing_inventory),
                                  'source_path':str(Path(args.source).resolve()),
                                  'network_requests':0,'runtime_changes':False,'training_performed':False})
    print('DRY RUN' if not args.apply else 'STAGING ONLY',out)
    return 2 if any(r['status']=='rejected' for r in results) else 0


if __name__=='__main__':raise SystemExit(main())

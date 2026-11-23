"""Audit products.csv and every discovered local H&M image directory. No downloads."""
import argparse
from collections import Counter,defaultdict
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re

from hm_common import *


def discover(root=ROOT):
    roots = set()
    examined = 0
    excluded = {'.git','node_modules','.venv','venv','__pycache__','.pytest_cache'}
    for folder,dirs,files in os.walk(root):
        dirs[:]=[d for d in dirs if d not in excluded and (Path(folder)/d).resolve()!=HERE]
        for name in files:
            examined += 1
            p = Path(folder)/name
            if p.suffix.lower() in IMAGE_EXTS and re.fullmatch(r'\d{9,12}',p.stem):
                roots.add(p.parent.resolve())
    # Known serving roots are included even if empty or filenames are malformed.
    for name in ['recommendation_body_shape_v1','recommendation_body_shape_v2_p0_20261107']:
        p=ROOT/'ai-service/datasets'/name/'images'
        if p.exists(): roots.add(p.resolve())
    minimal=[p for p in sorted(roots) if not any(p!=other and p.is_relative_to(other) for other in roots)]
    return minimal,examined


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--output',required=True)
    p.add_argument('--catalog',default=str(CATALOG))
    args=p.parse_args()
    out=new_dir(args.output)
    rows,lookup=catalog(args.catalog)
    roots,examined=discover()
    records,errors=[],[]
    for folder in roots:
        for path in sorted(folder.rglob('*')):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS: continue
            aid=path.stem
            r={'image_path':path.relative_to(ROOT).as_posix(),'directory':folder.relative_to(ROOT).as_posix(),
               'article_id':aid,'exact_filename_id':bool(ID_RE.fullmatch(aid)),
               'catalog_match':aid in lookup,'file_bytes':path.stat().st_size,'sha256':sha(path),
               'is_backup':'backup' in path.as_posix().lower(),'decodable':False}
            try:
                r.update(inspect_image(path));r['decodable']=True
            except Exception as e:
                r['decode_error']=str(e);errors.append({'image_path':r['image_path'],'error':str(e)})
            if aid in lookup:
                r.update(product_name=lookup[aid]['prod_name'],scope=scope(lookup[aid]))
            records.append(r)
    write_jsonl(out/'image_inventory.jsonl',records)
    available={r['article_id'] for r in records if r['decodable'] and r['catalog_match'] and not r['is_backup']}
    all_available={r['article_id'] for r in records if r['decodable'] and r['catalog_match']}
    bypixel,byfile,byid=defaultdict(list),defaultdict(list),defaultdict(list)
    for r in records:
        byfile[r['sha256']].append(r['image_path']);byid[r['article_id']].append(r)
        if r.get('pixel_sha256'): bypixel[r['pixel_sha256']].append(r)
    duplicate_groups=[{'pixel_sha256':h,'article_ids':sorted({r['article_id'] for r in rs}),
                       'members':[r['image_path'] for r in rs]} for h,rs in bypixel.items() if len(rs)>1]
    write_json(out/'exact_duplicate_groups.json',duplicate_groups)
    unique=[rs[0] for rs in bypixel.values()]
    near=[]
    for i,a in enumerate(unique):
        for b in unique[i+1:]:
            if a['article_id']==b['article_id']:continue
            dist=(int(a['dhash64'],16)^int(b['dhash64'],16)).bit_count()
            if dist<=3:near.append({'article_id_a':a['article_id'],'article_id_b':b['article_id'],
                                    'hamming_distance':dist,'status':'review_candidate_not_identity_proof'})
    write_json(out/'near_duplicate_candidates.json',near)
    columns=['article_id','prod_name','index_group_name','product_group_name','product_type_name',
             'colour_group_name','graphical_appearance_name']
    coverage=[]
    for i,row in enumerate(rows):
        coverage.append({**{k:row[k] for k in columns},'csv_row_index':i,'scope':scope(row),
                         'has_decodable_local_image':row['article_id'] in available,
                         'style_hint_not_verified':style_hint(row)})
    write_csv(out/'catalog_image_coverage.csv',coverage,columns+['csv_row_index','scope','has_decodable_local_image','style_hint_not_verified'])
    breakdown={}
    for field in ['index_group_name','product_group_name','product_type_name','colour_group_name','graphical_appearance_name']:
        groups=defaultdict(list)
        for r in rows:groups[r[field]].append(r)
        breakdown[field]={k:{'products':len(rs),'with_image':sum(r['article_id'] in available for r in rs),
                             'adult_garments':sum(scope(r)=='adult_garment_metadata_scope' for r in rs)} for k,rs in sorted(groups.items())}
    write_json(out/'coverage_breakdown.json',breakdown)
    raw_ids=[r['article_id'] for r in rows]
    scopes=Counter(scope(r) for r in rows)
    scope_coverage={key:{'total':n,'with_image':sum(scope(r)==key and r['article_id'] in available for r in rows),
                         'missing_image':sum(scope(r)==key and r['article_id'] not in available for r in rows)} for key,n in scopes.items()}
    # Read-only mapping consistency with the existing embedding ledger, no model inference.
    import numpy as np
    embeddings=ROOT/'ai-service/models/product_emb.npy'
    emb=np.load(embeddings,mmap_mode='r',allow_pickle=False)
    lock=read_json(ROOT/'ai-service/experiments/recommendation_v1/catalog.lock.json')
    ordered_hash=hashlib.sha256(('\n'.join(raw_ids)+'\n').encode()).hexdigest()
    mapping={'embedding_shape':list(emb.shape),'embedding_dtype':str(emb.dtype),
             'rows_match':len(emb)==len(rows),'csv_sha256':sha(args.catalog),
             'embedding_sha256':sha(embeddings),'ordered_ids_sha256':ordered_hash,
             'lock_ordered_ids_match':lock.get('ordered_article_ids')==raw_ids}
    mapping['lock_identity_match']=lock.get('identity')=={
        'csv_sha256':mapping['csv_sha256'],'embedding_sha256':mapping['embedding_sha256'],
        'rows':len(rows),'embedding_shape':list(emb.shape),'embedding_dtype':str(emb.dtype),
        'ordered_ids_sha256':ordered_hash}
    write_json(out/'embedding_mapping_check.json',mapping)
    protected={str(Path(args.catalog).resolve().relative_to(ROOT)):sha(args.catalog),
               embeddings.relative_to(ROOT).as_posix():mapping['embedding_sha256']}
    for r in records:protected[r['image_path']]=r['sha256']
    for file in (ROOT/'ai-service/models/recommendation_scorer_v1').glob('*'):
        if file.is_file():protected[file.relative_to(ROOT).as_posix()]=sha(file)
    write_json(out/'protected_inputs.json',protected)
    report={'audited_at_utc':datetime.now(timezone.utc).isoformat(),'catalog_products':len(rows),
            'unique_article_ids':len(lookup),'leading_zero_ids_preserved':True,
            'repository_files_considered_for_discovery':examined,
            'discovered_image_directories':[str(p.relative_to(ROOT)).replace('\\','/') for p in roots],
            'image_file_copies':len(records),'unique_image_article_ids_nonbackup':len(available),
            'unique_image_article_ids_including_backup':len(all_available),
            'missing_catalog_images':len(rows)-len(available),'scope_coverage':scope_coverage,
            'directory_counts':dict(Counter(r['directory'] for r in records)),
            'invalid_filename_or_unknown_id':[r['image_path'] for r in records if not r['exact_filename_id'] or not r['catalog_match']],
            'decode_errors':errors,'exact_duplicate_groups':len(duplicate_groups),
            'cross_article_exact_duplicate_groups':sum(len(g['article_ids'])>1 for g in duplicate_groups),
            'same_article_different_pixel_contents':[aid for aid,rs in byid.items() if len({r.get('pixel_sha256') for r in rs})>1],
            'near_duplicate_candidates':len(near),'source_images_downloaded':0,'images_imported':0,
            'semantic_product_identity_independently_reverified':False,
            'upstream_kaggle_hashes_available':False,'rights_reverified':False,'training_performed':False}
    write_json(out/'summary.json',report)
    print('Audit completed:',out)


if __name__=='__main__': main()

"""Plan diverse missing adult-garment image batches; never download or import."""
import argparse
from collections import Counter,defaultdict
from hm_common import *


def select_diverse(rows, existing, count):
    groups=defaultdict(list)
    for r in rows:
        if scope(r)=='adult_garment_metadata_scope' and r['article_id'] not in existing:
            groups[r['product_type_name']].append(r)
    selected=[]
    coverage=Counter()
    for r in rows:
        if r['article_id'] in existing:
            for k,v in [('colour',r['colour_group_name']),('audience',r['index_group_name']),
                        ('pattern',r['graphical_appearance_name']),('style',style_hint(r))]:coverage[(k,v)]+=1
    # Round-robin by garment type. Within a type prefer least-covered colour,
    # audience, pattern and text style hint. Seed order is deterministic.
    while groups and len(selected)<count:
        for kind in sorted(list(groups)):
            candidates=groups[kind]
            chosen=min(candidates,key=lambda r:(
                coverage[('colour',r['colour_group_name'])],
                coverage[('audience',r['index_group_name'])],
                coverage[('pattern',r['graphical_appearance_name'])],
                coverage[('style',style_hint(r))],r['article_id']))
            candidates.remove(chosen)
            if not candidates:del groups[kind]
            selected.append(chosen)
            for k,v in [('colour',chosen['colour_group_name']),('audience',chosen['index_group_name']),
                        ('pattern',chosen['graphical_appearance_name']),('style',style_hint(chosen))]:coverage[(k,v)]+=1
            if len(selected)>=count:break
    return selected


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--audit',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--count',type=int,default=1000)
    p.add_argument('--batch-size',type=int,default=100)
    args=p.parse_args()
    if not 1<=args.count<=10000 or not 1<=args.batch_size<=200:
        raise ValueError('count 1..10000; batch-size 1..200')
    rows,_=catalog()
    existing={r['article_id'] for r in read_jsonl(Path(args.audit)/'image_inventory.jsonl') if r['catalog_match'] and r['decodable']}
    selected=select_diverse(rows,existing,args.count)
    out=new_dir(args.output)
    plan=[]
    for i,r in enumerate(selected):
        aid=r['article_id']
        plan.append({'batch':f'batch-{i//args.batch_size+1:03d}','article_id':aid,
                     'product_name':r['prod_name'],'product_type':r['product_type_name'],
                     'audience_group':r['index_group_name'],'colour':r['colour_group_name'],
                     'pattern':r['graphical_appearance_name'],'style_hint_not_verified':style_hint(r),
                     'expected_kaggle_member_path':f'images/{aid[:3]}/{aid}.jpg',
                     'availability_in_official_archive':'not_checked','image_url':'',
                     'source_sha256':'','source_dataset':'','source_version':'','source_inventory_ref':'',
                     'rights_evidence':'','pairing_verified_by':'','pairing_evidence':'','use_scope':''})
    if plan:write_csv(out/'priority-plan.csv',plan,list(plan[0]))
    write_json(out/'summary.json',{'planned':len(plan),'batch_size':args.batch_size,
                                  'batch_count':len({r['batch'] for r in plan}),
                                  'all_adult_garment_metadata_scope':all(scope(r)=='adult_garment_metadata_scope' for r in selected),
                                  'types':dict(Counter(r['product_type_name'] for r in selected)),
                                  'colours':dict(Counter(r['colour_group_name'] for r in selected)),
                                  'audiences':dict(Counter(r['index_group_name'] for r in selected)),
                                  'style_hints_not_verified':dict(Counter(style_hint(r) for r in selected)),
                                  'selection':'type_round_robin_then_current_colour_audience_pattern_style_coverage',
                                  'downloads_or_imports_performed':False,
                                  'note':'Local archive paths are expectations, not confirmed inventory or HTTP URLs. Fill a separate reviewed import manifest from actual source inventory.'})


if __name__=='__main__':main()

"""Read-only technical integration checks. No app boot, HTTP, SQL or model inference."""
import argparse
import ast
from hm_common import *


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--output',required=True)
    args=p.parse_args()
    out=new_dir(args.output)
    paths={
        'catalog_hybrid':ROOT/'ai-service/app/services/catalog_hybrid.py',
        'scorer':ROOT/'ai-service/app/services/recommendation_scorer.py',
        'pipeline':ROOT/'ai-service/training/recommendation_scorer_v1/feature_pipeline.py',
        'ranking':ROOT/'ai-service/app/services/unified_recommendation.py',
        'image_route':ROOT/'ai-service/app/api/routes/recommendation.py'}
    text={k:p.read_text(encoding='utf-8') for k,p in paths.items()}
    trees={k:ast.parse(t) for k,t in text.items()}
    top=next(n for n in ast.walk(trees['ranking']) if isinstance(n,ast.FunctionDef) and n.name=='_select_top3_deduplicated')
    # Verify the stop condition, without running potentially changing service imports.
    top_three=any(isinstance(n,ast.Compare) and isinstance(n.left,ast.Call) and
                  isinstance(n.left.func,ast.Name) and n.left.func.id=='len' and
                  any(isinstance(c,ast.Constant) and c.value==3 for c in n.comparators) for n in ast.walk(top))
    transform=next(n for n in ast.walk(trees['pipeline']) if isinstance(n,ast.FunctionDef) and n.name=='transform')
    strings={n.value for n in ast.walk(transform) if isinstance(n,ast.Constant) and isinstance(n.value,str)}
    result={'checks_type':'static_source_inspection_no_model_or_app_execution',
            'top3_selector_stops_at_three':top_three,
            'image_fields_referenced_in_feature_transform':sorted(strings & {'image_url','image_path','image','pixels'}),
            'runtime_image_dirs_are_fixed': 'HM_IMAGE_DIRS = (' in text['catalog_hybrid'],
            'runtime_image_id_cache_lru': '@lru_cache(maxsize=1)\ndef get_local_hm_image_ids' in text['catalog_hybrid'],
            'runtime_requires_image_to_emit_hm_candidate': 'if img_url is None:\n            continue' in text['catalog_hybrid'],
            'technical_conclusion':'Images for existing catalog IDs can enrich candidate availability without fitting the metadata scorer. Current artifact staging is not a runtime-serving directory.',
            'training_performed':False,'source_sha256':{paths[k].relative_to(ROOT).as_posix():sha(paths[k]) for k in paths}}
    write_json(out/'integration-check.json',result)
    if not top_three or result['image_fields_referenced_in_feature_transform']:
        raise ValueError('Source assumptions changed; revise integration report')


if __name__=='__main__':main()

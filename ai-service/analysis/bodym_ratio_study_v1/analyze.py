"""Read-only train EDA, image triage and a subject split PROPOSAL. No models/labels.

All writes are under a NEW results directory next to this script. Existing testA/
testB values and images are not used for statistics, selection or thresholds.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
DATA = BASE/'datasets/bodym_full_v1'
OUT = HERE/'results'
METRICS = ('waist_hip', 'chest_hip', 'waist_chest', 'hip_chest',
           'chest_hip_relative_difference', 'waist_min_chest_hip',
           'waist_max_chest_hip', 'shoulder_breadth_mesh_height')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(name, value):
    with (OUT/name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def read_train(name):
    rows = []
    with (DATA/name).open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['source_split'] == 'train':
                rows.append(row)
    return rows


def target_ratios(subject):
    require(subject['source_split'] == 'train', 'Heldout subject not allowed')
    require(subject['measurement_unit'] == 'cm', 'Unknown units')
    m = subject['measurements_original_cm']
    c, w, h, s, height = (float(m[k]) for k in ('chest', 'waist', 'hip', 'shoulder-breadth', 'height'))
    require(all(math.isfinite(v) and v > 0 for v in (c, w, h, s, height)), 'Invalid source number')
    return {'waist_hip': w/h, 'chest_hip': c/h, 'waist_chest': w/c, 'hip_chest': h/c,
            'chest_hip_relative_difference': abs(c-h)/max(c, h), 'waist_min_chest_hip': w/min(c, h),
            'waist_max_chest_hip': w/max(c, h), 'shoulder_breadth_mesh_height': s/height}


def ratio_statistics(subjects):
    cohorts = {'all': subjects, 'female': [r for r in subjects if r['metadata_original']['gender'] == 'female'],
               'male': [r for r in subjects if r['metadata_original']['gender'] == 'male']}
    stats = {}
    for cohort, rows in cohorts.items():
        ratios = [target_ratios(row) for row in rows]
        metrics = {}
        for name in METRICS:
            a = np.array([r[name] for r in ratios])
            q = np.quantile(a, [0, .05, .25, .5, .75, .95, 1])
            metrics[name] = {**dict(zip(('min', 'p05', 'p25', 'median', 'p75', 'p95', 'max'), map(float, q))),
                             'mean': float(np.mean(a)), 'std': float(np.std(a, ddof=1)), 'subject_count': len(a)}
        stats[cohort] = {'subject_count': len(rows), 'metrics': metrics,
                         'pearson_waist_hip_chest_hip': float(np.corrcoef([r['waist_hip'] for r in ratios],
                                                                       [r['chest_hip'] for r in ratios])[0, 1])}
    return stats


def split_proposal(subjects):
    parts = {'fit': [], 'validation': [], 'calibration': []}
    for gender in sorted({r['metadata_original']['gender'] for r in subjects}):
        rows = sorted((r for r in subjects if r['metadata_original']['gender'] == gender),
                      key=lambda r: hashlib.sha256(('bodym-ratio-proposal-v1:'+r['subject_id']).encode()).hexdigest())
        nfit, nval = round(len(rows)*.8), round(len(rows)*.1)
        for role, group in (('fit', rows[:nfit]), ('validation', rows[nfit:nfit+nval]), ('calibration', rows[nfit+nval:])):
            parts[role].extend(r['subject_key'] for r in group)
    sets = {name: set(values) for name, values in parts.items()}
    require(not (sets['fit'] & sets['validation'] or sets['fit'] & sets['calibration'] or
                 sets['validation'] & sets['calibration']), 'Split proposal overlaps')
    require(set.union(*sets.values()) == {r['subject_key'] for r in subjects}, 'Incomplete subject grouping')
    by_key = {r['subject_key']: r for r in subjects}
    ids = {name: {by_key[key]['subject_id'] for key in values} for name, values in parts.items()}
    require(not (ids['fit'] & ids['validation'] or ids['fit'] & ids['calibration'] or
                 ids['validation'] & ids['calibration']), 'Person ID leakage')
    return {'status': 'proposal_only_not_an_approved_training_split', 'source_split': 'train',
            'group_by': 'subject_id; all photo IDs and variants of a person follow the same role',
            'stratification': 'gender metadata only, not body-shape labels or target outcomes',
            'roles': {name: sorted(values) for name, values in parts.items()},
            'counts': {name: len(values) for name, values in parts.items()},
            'training_enabled': False, 'testA_testB_used': False,
            'note': 'Freeze again after image/view approval; fit scalers on fit only, tune on validation only; reserve calibration from model/rule tuning.'}


def image_triage(item):
    require(item['source_split'] == 'train' and item['source_variant'] == 'mask', 'Only train mask objects can be opened')
    path = DATA/item['local_path']
    require(path.resolve().is_relative_to(DATA/'images/train/mask'), 'Unsafe or heldout image path')
    with Image.open(path) as image:
        binary = (np.asarray(image.convert('L')) > 0).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    foreground = int(binary.sum())
    if n <= 1:
        return {'key': item['key'], 'subject_key': item['subject_key'], 'local_path': item['local_path'],
                'quality_flags': ['empty_mask'], 'main_area_share': 0., 'minimum_main_margin_fraction': 0.,
                'source_split': 'train', 'official_view': 'unknown'}
    main = 1+int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h, area = map(int, stats[main])
    H, W = binary.shape
    margins = {'left': x/W, 'top': y/H, 'right': (W-x-w)/W, 'bottom': (H-y-h)/H}
    share = area/foreground
    flags = []
    if min(margins.values()) < .01:
        flags.append('main_component_within_1pct_frame')
    if share < .98:
        flags.append('more_than_2pct_foreground_outside_main_component')
    return {'key': item['key'], 'subject_key': item['subject_key'], 'local_path': item['local_path'],
            'source_split': 'train', 'source_variant': 'mask', 'decoded_pixels_sha256': item['decoded_pixels_sha256'],
            'width': W, 'height': H, 'component_count': n-1, 'foreground_pixels': foreground,
            'main_component_bbox_xywh': [x, y, w, h], 'main_area_share': share,
            'minimum_main_margin_fraction': min(margins.values()), 'main_margins_normalized': margins,
            'source_any_foreground_touches_frame': bool(item['foreground_touches_edges']),
            'quality_flags': flags, 'official_view': 'unknown', 'pose_and_clothing_verified': False,
            'precheck_meaning': 'Engineering triage only; not proof of one complete front-facing person or anatomical outline'}


def select_candidates(subjects, triage_rows):
    grouped = defaultdict(list)
    for row in triage_rows:
        grouped[row['subject_key']].append(row)
    selected = []
    for subject in subjects:
        rows = grouped[subject['subject_key']]
        require(rows, 'Missing mask object for source subject')
        clean = [r for r in rows if not r['quality_flags']]
        # Image quality only; do not use targets, hypothetical classes or validation performance.
        clean.sort(key=lambda r: (-r['main_area_share'], -r['minimum_main_margin_fraction'], r['key']))
        selected.append({'subject_key': subject['subject_key'], 'gender_from_metadata': subject['metadata_original']['gender'],
                         'source_split': 'train', 'source_mask_count': len(rows),
                         'unique_mask_contents': len({r.get('decoded_pixels_sha256') for r in rows}),
                         'structural_precheck_pass_count': len(clean), 'candidate': clean[0] if clean else None,
                         'selection_status': 'provisional_requires_view_pose_clothing_review' if clean else 'no_structurally_clean_candidate',
                         'front_view_verified': False, 'approved_for_training': False,
                         'body_shape_label_assigned': False})
    return selected


def plots(subjects):
    os.environ['MPLCONFIGDIR'] = str(OUT/'plot_cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    female = [target_ratios(r) for r in subjects if r['metadata_original']['gender'] == 'female']
    male = [target_ratios(r) for r in subjects if r['metadata_original']['gender'] == 'male']
    fig, axes = plt.subplots(2, 4, figsize=(16, 7))
    for ax, metric in zip(axes.flat, METRICS):
        ax.hist([r[metric] for r in female], bins=30, density=True, alpha=.55, label=f'female n={len(female)}')
        ax.hist([r[metric] for r in male], bins=30, density=True, alpha=.45, label=f'male n={len(male)}')
        ax.set_title(metric.replace('_', ' / ') if metric in ('waist_hip','chest_hip','waist_chest','hip_chest') else metric, fontsize=10)
        ax.set_ylabel('Density'); ax.grid(alpha=.15)
    axes.flat[0].legend(fontsize=8)
    fig.suptitle('BodyM train only: one record per subject; 13 hard-held records excluded; no shape labels')
    fig.tight_layout()
    fig.savefig(OUT/'ratio_distributions.png', dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 6))
    for label, rows in (('female', female), ('male', male)):
        ax.scatter([r['chest_hip'] for r in rows], [r['waist_hip'] for r in rows], s=12, alpha=.5, label=label)
    ax.set(xlabel='Chest girth / Hip girth', ylabel='Waist girth / Hip girth',
           title='Two independent ratio targets; metadata groups, no shape labels')
    ax.legend(); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(OUT/'two_ratio_targets.png', dpi=150); plt.close(fig)


def visual_sample(selected, triage_rows):
    sample = []
    for gender in ('female', 'male'):
        rows = sorted((r for r in selected if r['candidate'] and r['gender_from_metadata'] == gender),
                      key=lambda r: hashlib.sha256(('bodym-visual-audit:'+r['subject_key']).encode()).hexdigest())[:8]
        sample.extend({**r['candidate'], 'sample_role': 'structural_candidate', 'gender_from_metadata': gender} for r in rows)
    flagged = sorted((r for r in triage_rows if r['quality_flags']), key=lambda r: r['key'])
    seen = set()
    for row in flagged:
        if row['subject_key'] in seen:
            continue
        sample.append({**row, 'sample_role': 'flagged_example'})
        seen.add(row['subject_key'])
        if len(seen) == 8:
            break
    for page in range(math.ceil(len(sample)/8)):
        canvas = Image.new('RGB', (1200, 900), '#edf2f7')
        draw = ImageDraw.Draw(canvas)
        for offset, row in enumerate(sample[page*8:page*8+8]):
            x, y = (offset%4)*300, (offset//4)*450
            with Image.open(DATA/row['local_path']) as image:
                thumb = image.convert('RGB'); thumb.thumbnail((280, 375))
                canvas.paste(thumb, (x+(300-thumb.width)//2, y+55))
            draw.text((x+7,y+4), f"#{page*8+offset+1:02d} {row['sample_role']}", fill='black')
            draw.text((x+7,y+21), row['key'].split('/')[-1][:25], fill='black')
            draw.text((x+7,y+38), f"share={row['main_area_share']:.3f}, margin={row['minimum_main_margin_fraction']:.3f}", fill='black')
        canvas.save(OUT/f'visual_audit_{page+1}.jpg', quality=92)
    return sample


def protected_inputs():
    paths = [p for p in DATA.iterdir() if p.is_file()]
    paths += list((BASE/'data_prep/bodym_full_v1').glob('*'))
    paths += list((BASE/'data_prep/bodym_pilot_v1').glob('*'))
    paths += list((BASE/'datasets/body_shape_measurements/bodym_raw').rglob('*.csv'))
    paths += list((BASE/'weights').glob('*.pt')) + list((BASE/'models').rglob('*.pt'))
    paths += [BASE/'app/services/body_outline_analyzer.py', BASE/'app/services/body_measurement.py',
              BASE/'app/services/pose_detector.py', BASE/'app/services/person_segmenter.py']
    return {str(p.relative_to(BASE)).replace('\\','/'): digest(p) for p in paths if p.is_file()}


def run():
    require(not OUT.exists(), 'Results directory exists; do not overwrite an analysis')
    OUT.mkdir()
    before = protected_inputs()
    write_json('protected_inputs_before.json', before)
    source_train = read_train('subject_manifest.jsonl')
    subjects = [r for r in source_train if not r['hard_holds']]
    require(len({r['subject_id'] for r in subjects}) == len(subjects), 'Duplicate person ID in train analysis')
    by_key = {r['subject_key']: r for r in subjects}
    images = [r for r in read_train('image_manifest.jsonl') if r['subject_key'] in by_key]
    stats = ratio_statistics(subjects)
    trial = read_json(DATA/'rule_trial_40.json')['examples']
    require(all(r['source_split'] == 'train' for r in trial), 'Heldout trial forbidden')
    unknown = Counter(reason for r in trial for reason in r['unknown_reasons'])
    near = Counter(boundary['label']+':'+boundary['ratio'] for r in trial for boundary in r['near_boundaries'])
    cv2.setNumThreads(1)
    mask_images = [r for r in images if r['source_variant'] == 'mask']
    print(f'New analysis: {len(subjects)} train subjects; structural triage of {len(mask_images)} train/mask objects only.', flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        triage_rows = []
        for index, row in enumerate(pool.map(image_triage, mask_images), 1):
            triage_rows.append(row)
            if index % 1000 == 0:
                print(f'Image structural triage {index}/{len(mask_images)}', flush=True)
    selected = select_candidates(subjects, triage_rows)
    split = split_proposal(subjects)
    write_json('ratio_statistics.json', stats)
    with (OUT/'ratio_statistics.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['cohort','metric','subject_count','min','p05','p25','median','p75','p95','max','mean','std'])
        writer.writeheader()
        for cohort, data in stats.items():
            for metric, values in data['metrics'].items():
                writer.writerow({'cohort':cohort, 'metric':metric, **values})
    for name, rows in (('image_structural_audit.jsonl', triage_rows), ('one_image_proposals.jsonl', selected)):
        with (OUT/name).open('x', encoding='utf-8') as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False)+'\n')
    write_json('subject_split_proposal.json', split)
    plots(subjects)
    sample = visual_sample(selected, triage_rows)
    write_json('visual_sample.json', sample)
    structural_pass = [r for r in selected if r['candidate']]
    summary = {'created_at': datetime.now(timezone.utc).isoformat(), 'source_train_subjects': len(source_train),
               'analysis_train_subjects': len(subjects), 'hard_held_train_subjects_not_analyzed': len(source_train)-len(subjects),
               'gender_counts': dict(Counter(r['metadata_original']['gender'] for r in subjects)),
               'statistical_flag_subjects_retained': sum(r['statistical_screen_only'] for r in subjects),
               'unknown_reasons_existing_40': dict(unknown), 'near_boundaries_existing_40_cells': dict(near),
               'ratios_computed_once_per_subject': True, 'shape_rules_applied_to_train_population': False,
               'eligible_train_png_objects_both_variants': len(images), 'mask_objects_structurally_inspected': len(triage_rows),
               'existing_frame_flags_by_variant': {variant: sum(bool(r['foreground_touches_edges']) for r in images if r['source_variant']==variant)
                                                    for variant in ('mask','mask_left')},
               'structural_flag_counts': dict(Counter(flag for r in triage_rows for flag in r['quality_flags'])),
               'mask_objects_passing_structural_checks': sum(not r['quality_flags'] for r in triage_rows),
               'subjects_with_one_provisional_image': len(structural_pass),
               'provisional_images_by_gender': dict(Counter(r['gender_from_metadata'] for r in structural_pass)),
               'subjects_without_structurally_clean_mask_candidate': len(selected)-len(structural_pass),
               'visual_sample_count': len(sample), 'officially_verified_front_images': 0,
               'split_proposal_counts': split['counts'], 'split_subject_ids_overlap': False,
               'heldout_image_files_opened': 0, 'heldout_ratios_analyzed': 0,
               'labels_accepted': 0, 'models_loaded': 0, 'training_performed': False}
    write_json('summary.json', summary)
    changed = [name for name, sha in before.items() if digest(BASE/name) != sha]
    require(not changed, f'Protected inputs changed: {changed}')
    write_json('integrity.json', {'checked_existing_input_files': len(before), 'changed': changed,
                                'only_output_directory_written': str(OUT.relative_to(BASE)),
                                'note': 'PNG originals opened read-only; no copy, crop or rewrite in the dataset'})
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    run()

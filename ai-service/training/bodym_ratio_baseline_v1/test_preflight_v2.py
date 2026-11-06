"""Read-only checks of real preflight artifacts; no training or heldout image opens."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import copy
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import unittest
from urllib.parse import unquote, urlsplit

import numpy as np
from PIL import Image
import torch

from data import BodyMRatioDataset, fit_target_scaler, letterbox_tensor, read_rows
from image_filter import FILTER_CONFIG, classify_feature_geometry, features
from model import pretrained_path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
OUT = HERE / 'preflight_v2'
DATA = BASE / 'datasets/bodym_full_v1'
STUDY = BASE / 'analysis/bodym_ratio_study_v1/results'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []
        self.links = []
        self.cards = []
        self.ids = set()
        self.scripts = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if tag == 'img':
            self.images.append(a['src'])
        if tag == 'a' and 'href' in a:
            self.links.append(a['href'])
        if tag == 'article':
            self.cards.append(a)
        if tag == 'script':
            self.in_script = True

    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            self.scripts.append(data)


class PreflightChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.candidates = read_rows(OUT / 'candidate_manifest.jsonl')
        cls.filtered = read_rows(OUT / 'filtered_manifest.jsonl')
        cls.core = read_rows(OUT / 'baseline_manifest.jsonl')
        cls.deferred = read_rows(OUT / 'deferred_manifest.jsonl')
        cls.release = read(OUT / 'baseline_release.json')
        cls.images = {r['key']: r for r in read_rows(DATA / 'image_manifest.jsonl')
                      if r['source_split'] == 'train'}
        cls.subjects = {r['subject_key']: r for r in read_rows(DATA / 'subject_manifest.jsonl')
                        if r['source_split'] == 'train'}
        cls.scaler = read(OUT / 'core_target_scaler_fit_only.json')
        torch.set_num_threads(4)

    def test_source_keys_and_original_targets(self):
        for row in self.filtered:
            image = self.images[row['key']]
            subject = self.subjects[row['subject_key']]
            self.assertEqual(image['subject_key'], row['subject_key'])
            self.assertEqual(subject['subject_id'], row['subject_id'])
            self.assertEqual(row['image_path'], 'datasets/bodym_full_v1/' + image['local_path'])
            self.assertEqual(row['source_variant'], 'mask')
            self.assertEqual(row['source_split'], 'train')
            self.assertEqual(row['hard_holds'], [])
            original = subject['measurements_original_cm']
            for name in ('waist', 'chest', 'hip'):
                self.assertEqual(row['target_measurements_cm'][name], original[name])
                self.assertGreater(float(original[name]), 0)
            expected = [math.log(float(original[n]) / float(original['hip'])) for n in ('waist', 'chest')]
            np.testing.assert_allclose(row['targets_log'], expected, atol=1e-12)

    def test_selected_image_checksums_and_no_cross_role_content(self):
        content_roles = defaultdict(set)
        for row in self.filtered:
            source = self.images[row['key']]
            self.assertEqual(sha(BASE / row['image_path']), source['sha256'])
            content_roles[source['decoded_pixels_sha256']].add(row['split_role'])
        self.assertTrue(all(len(roles) == 1 for roles in content_roles.values()))

    def test_subject_roles_preserved_and_disjoint(self):
        roles = read(STUDY / 'subject_split_proposal.json')['roles']
        lookup = {key: role for role, keys in roles.items() for key in keys}
        self.assertEqual(len(self.core), 1758)
        self.assertEqual(Counter(r['split_role'] for r in self.core),
                         {'fit': 1404, 'validation': 179, 'calibration': 175})
        ids = [r['subject_id'] for r in self.candidates]
        self.assertEqual(len(ids), len(set(ids)))
        for row in self.candidates:
            self.assertEqual(row['split_role'], lookup[row['subject_key']])
            self.assertEqual(row['metadata_model_inputs'], [])
            self.assertEqual(row['model_input_fields'], ['image_tensor'])

    def test_conservative_cohort_and_pending_cases(self):
        core_keys = {r['key'] for r in self.core}
        deferred_keys = {r['key'] for r in self.deferred}
        self.assertEqual(len(self.filtered), 1889)
        self.assertEqual(len(self.deferred), 131)
        self.assertFalse(core_keys & deferred_keys)
        self.assertEqual(core_keys | deferred_keys, {r['key'] for r in self.filtered})
        self.assertTrue(all(not r['boundary_review_flags'] for r in self.core))
        self.assertEqual(sum(bool(r['boundary_review_flags']) for r in self.deferred), 130)
        review = read(OUT / 'human_review_needed.json')
        self.assertFalse(review['all_dataset_manual_review_required'])
        self.assertEqual(review['number_to_view'], 13)
        requested = review['only_these_examples_for_potential_reinclusion']
        self.assertEqual({r['display_id'] for r in requested}, {'R31'} | {f'B{i:02d}' for i in range(1, 13)})
        self.assertTrue({r['key'] for r in requested} <= deferred_keys)
        audit = read(OUT / 'assistant_visual_audit.json')
        self.assertEqual(audit['final_core_members_in_random_sample'],
                         sum(r['key'] in core_keys for r in audit['assessments']))

    def test_random_sample_reproducible_and_config_frozen(self):
        sample = read(OUT / 'random_audit_sample.json')
        expected = random.Random(20261021).sample(sorted(self.filtered, key=lambda r: r['subject_key']), 60)
        self.assertEqual([r['key'] for r in sample['rows']], [r['key'] for r in expected])
        self.assertEqual(sample['cohort_manifest_sha256'], sha(OUT / 'filtered_manifest.jsonl'))
        self.assertEqual(read(OUT / 'filter_config.json'), FILTER_CONFIG)
        self.assertEqual(self.release['filter_config_sha256'], sha(OUT / 'filter_config.json'))

    def test_geometric_filter_rejects_quality_failures(self):
        good = self.core[0]['features']
        self.assertTrue(classify_feature_geometry(good)['filter_pass'])
        cases = [({'main_frame_margin_fraction': 0}, 'main_mask_near_frame'),
                 ({'main_area_share': .5}, 'fragmented_mask'),
                 ({'analysis_band_three_run_fraction': 0}, 'arm_torso_separation_insufficient'),
                 ({'feet_two_run_fraction': 0}, 'lower_body_evidence_insufficient'),
                 ({'symmetry_iou': .2}, 'large_projection_asymmetry'),
                 ({'internal_hole_fraction_foreground': .2}, 'large_internal_mask_holes')]
        for changes, flag in cases:
            result = classify_feature_geometry({**good, **changes})
            self.assertFalse(result['filter_pass'])
            self.assertIn(flag, result['quality_flags'])
        # Must reject the split before even trying to open a heldout image.
        for split in ('testA', 'testB'):
            with self.assertRaisesRegex(ValueError, 'Only source train'):
                features('never_open_this.png', source_split=split, source_variant='mask')

    def test_empirical_view_records_keep_official_unknown(self):
        pairs = read(OUT / 'comparison_48.json')
        self.assertEqual(len(pairs), 48)
        for pair in pairs:
            self.assertEqual({r['subject_key'] for r in pair['images']}, {pair['subject_key']})
            variants = {r['source_variant']: r for r in pair['images']}
            self.assertEqual(variants['mask']['estimated_view'], 'frontal_projection_like')
            self.assertEqual(variants['mask_left']['estimated_view'], 'side_projection_like')
            self.assertTrue(all(r['official_view'] == 'unknown' for r in pair['images']))
        self.assertFalse(self.release['official_camera_mapping_verified'])
        self.assertFalse(self.release['individual_images_all_human_approved'])

    def test_target_scaler_has_no_validation_or_calibration_leakage(self):
        scaler = fit_target_scaler(self.core)
        self.assertEqual(scaler, self.scaler)
        changed = copy.deepcopy(self.core)
        for row in changed:
            if row['split_role'] != 'fit':
                row['targets_log'] = [100., -100.]
        self.assertEqual(scaler, fit_target_scaler(changed))
        self.assertEqual(scaler['subject_count'], 1404)

    def test_dataloader_release_and_split_guards(self):
        manifest = OUT / 'baseline_manifest.jsonl'
        with self.assertRaisesRegex(ValueError, 'QC release'):
            BodyMRatioDataset(manifest, 'fit')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            BodyMRatioDataset(OUT / 'filtered_manifest.jsonl', 'fit', release=self.release)
        for role in ('testA', 'testB'):
            with self.assertRaises(ValueError):
                BodyMRatioDataset(manifest, role, release=self.release)
        for role in ('validation', 'calibration'):
            with self.assertRaisesRegex(ValueError, 'Augmentation'):
                BodyMRatioDataset(manifest, role, augment=True, release=self.release)
        for role, count in self.release['split_counts'].items():
            dataset = BodyMRatioDataset(manifest, role, scaler=self.scaler, release=self.release)
            self.assertEqual(len(dataset), count)
        dataset = BodyMRatioDataset(manifest, 'fit', scaler=self.scaler, release=self.release)
        item = dataset[0]
        self.assertEqual(set(item), {'image', 'target', 'target_log', 'subject_key'})
        self.assertEqual(tuple(item['image'].shape), (3, 256, 256))
        recovered = item['target'] * torch.tensor(self.scaler['std']) + torch.tensor(self.scaler['mean'])
        torch.testing.assert_close(recovered, item['target_log'])

    def test_letterbox_retains_aspect_and_flip(self):
        path = BASE / self.core[0]['image_path']
        x = letterbox_tensor(path)
        y = letterbox_tensor(path, flip=True)
        torch.testing.assert_close(y, x.flip(-1))
        black = -torch.tensor([.485, .456, .406]) / torch.tensor([.229, .224, .225])
        # The actual 720x960 source becomes 192x256 with 32px padding each side.
        with Image.open(path) as source:
            self.assertEqual(source.size, (720, 960))
        torch.testing.assert_close(x[:, :, :32], black[:, None, None].expand(3, 256, 32))
        torch.testing.assert_close(x[:, :, -32:], black[:, None, None].expand(3, 256, 32))
        self.assertTrue(torch.isfinite(x).all())

    def test_pretrained_and_recorded_real_smoke(self):
        origin = read(HERE / 'assets/imagenet_weights_source.json')
        self.assertEqual(sha(pretrained_path()), origin['sha256'])
        self.assertEqual(origin['url'], 'https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth')
        smoke = read(OUT / 'core_smoke_forward_backward.json')
        self.assertTrue(smoke['passed'])
        self.assertTrue(smoke['backbone_and_head_gradients_finite'])
        self.assertTrue(smoke['backbone_and_head_updated_in_memory'])
        self.assertEqual(smoke['optimizer_steps'], 1)
        self.assertEqual(smoke['full_training_epochs'], 0)
        self.assertFalse(smoke['trained_checkpoint_saved'])
        self.assertFalse(smoke['validation_or_calibration_evaluated'])
        self.assertEqual(smoke['model_input_fields'], ['image'])
        fit = {r['subject_key'] for r in self.core if r['split_role'] == 'fit'}
        self.assertTrue(set(smoke['fit_batch_subject_keys']) <= fit)

    def test_html_local_images_links_controls_and_javascript(self):
        node = shutil.which('node')
        self.assertIsNotNone(node, 'Node is needed for static JavaScript syntax validation')
        for filename, cards, image_count in [('review.html', 120, 168), ('review_focused.html', 13, 13)]:
            text = (OUT / filename).read_text(encoding='utf-8')
            page = Page()
            page.feed(text)
            self.assertEqual(len(page.cards), cards)
            self.assertEqual(len(page.images), image_count)
            for target in page.links + page.images:
                link = urlsplit(target)
                self.assertFalse(link.scheme)
                if link.path:
                    self.assertTrue((OUT / unquote(link.path)).resolve().is_file(), target)
                elif link.fragment:
                    self.assertIn(link.fragment, page.ids)
            self.assertEqual(text.count('data-field="quality_decision"'), cards + 1)
            self.assertIn('JSON.stringify', text)
            result = subprocess.run([node, '--check', '-'], input='\n'.join(page.scripts),
                                    text=True, encoding='utf-8', capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('\ufffd', text)
        focused = Page()
        focused.feed((OUT / 'review_focused.html').read_text(encoding='utf-8'))
        self.assertTrue({'R31'} | {f'B{i:02d}' for i in range(1, 13)} <= focused.ids)

    def test_protected_originals_unchanged(self):
        protected = read(OUT / 'protected_inputs_before.json')
        self.assertEqual(len(protected), 77)
        changed = [name for name, checksum in protected.items() if sha(BASE / name) != checksum]
        self.assertEqual(changed, [])


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PreflightChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'created_at': datetime.now(timezone.utc).isoformat(), 'passed': result.wasSuccessful(),
              'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'protected_original_files_checked': 77, 'selected_train_image_checksums_checked': 1889,
              'heldout_images_opened': 0, 'training_run': False,
              'HTML_validation': 'Local links, controls and Node JavaScript syntax; no browser interaction test'}
    path = OUT / 'validation.json'
    if path.exists():
        path = OUT / ('validation_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.json')
    with path.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    raise SystemExit(0 if result.wasSuccessful() else 1)

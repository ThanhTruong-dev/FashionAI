"""Read-only unit checks. Real source image bytes stay in memory; no image imports."""
import hashlib
import io
import json
import stat
import unittest
import zipfile

from hm_common import *
from import_batch import Source,inspect_record,validate_record
from drive_bundle import approved,validated_bundle,check_catalog_scope
from plan_batches import select_diverse


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.lookup=catalog()
        cls.root=ROOT/'ai-service/datasets/recommendation_body_shape_v1/images'
        cls.image=next(cls.root.glob('*.jpg'))
        cls.aid=cls.image.stem
        cls.content=cls.image.read_bytes()
        cls.info=inspect_image(io.BytesIO(cls.content))

    def record(self):
        # These strings test schema handling; they do not constitute real rights/QA approval.
        return {'article_id':self.aid,'source_relative_path':self.image.name,
                'source_sha256':hashlib.sha256(self.content).hexdigest(),
                'source_type':'licensed_partner_archive','source_dataset':'unit-test fixture only',
                'source_version':'unit-test','source_inventory_ref':'unit-test not a source receipt',
                'rights_evidence':'unit-test placeholder, not a license',
                'pairing_verified_by':'unit-test','pairing_evidence':'unit-test',
                'use_scope':'noncommercial_research'}

    def test_catalog_ids_and_leading_zero_integrity(self):
        self.assertEqual(len(self.rows),105100)
        self.assertEqual(len(self.lookup),105100)
        self.assertTrue(self.aid.startswith('0'))
        r=self.record();r['article_id']=str(int(self.aid))
        with self.assertRaises(ValueError):validate_record(r,self.lookup)

    def test_children_and_non_garments_are_not_selected(self):
        c=next(r for r in self.rows if scope(r)=='baby_children')
        n=next(r for r in self.rows if scope(r)=='other_non_garment_or_unknown')
        self.assertEqual(scope(c),'baby_children')
        for row in [c,n]:
            record=self.record();record['article_id']=row['article_id']
            with self.assertRaises(ValueError):validate_record(record,self.lookup)

    def test_path_traversal_windows_drive_and_unsafe_absolute_paths(self):
        for path in ['../image.jpg','/image.jpg','C:/image.jpg','images\\image.jpg','images/./image.jpg','images//image.jpg']:
            with self.subTest(path=path),self.assertRaises(ValueError):safe_relative(path)

    def test_exact_article_filename_and_official_prefix_required(self):
        r=self.record();r['source_relative_path']='0000000000.jpg'
        with self.assertRaises(ValueError):validate_record(r,self.lookup)
        r=self.record();r['source_type']='official_kaggle_archive';r['source_relative_path']=f'images/999/{self.aid}.jpg'
        with self.assertRaises(ValueError):validate_record(r,self.lookup)
        r['source_relative_path']=f'images/{self.aid[:3]}/{self.aid}.jpg'
        self.assertEqual(validate_record(r,self.lookup)[0],self.aid)

    def test_no_missing_provenance_or_mirror_shortcut(self):
        for field in ['rights_evidence','source_inventory_ref','source_sha256','pairing_evidence']:
            r=self.record();r[field]=''
            with self.assertRaises(ValueError):validate_record(r,self.lookup)
        r=self.record();r['source_type']='public_mirror'
        with self.assertRaises(ValueError):validate_record(r,self.lookup)

    def test_real_image_decode_hash_and_staged_not_runtime_approved(self):
        source=Source(self.root)
        try:
            record,content=inspect_record(self.record(),self.lookup,source,[])
        finally:source.close()
        self.assertEqual(content,self.content)
        self.assertEqual(record['qa_status'],'pending_human_review')
        self.assertFalse(record['runtime_eligible'])
        self.assertNotIn('object_path',record)

    def test_digest_mismatch_rejected_before_import(self):
        r=self.record();r['source_sha256']='0'*64
        source=Source(self.root)
        try:
            with self.assertRaises(ValueError):inspect_record(r,self.lookup,source,[])
        finally:source.close()

    def test_html_payload_is_not_an_image(self):
        with self.assertRaises(Exception):inspect_image(io.BytesIO(b'<html>Access denied</html>'))

    def test_exact_duplicate_skip_and_cross_article_quarantine(self):
        existing={'article_id':self.aid,'image_path':str(self.image),'sha256':hashlib.sha256(self.content).hexdigest(),**self.info}
        source=Source(self.root)
        try:
            r,_=inspect_record(self.record(),self.lookup,source,[existing])
            self.assertEqual(r['status'],'already_present_skip')
            existing={**existing,'article_id':next(a for a in self.lookup if a!=self.aid)}
            r,_=inspect_record(self.record(),self.lookup,source,[existing])
            self.assertEqual(r['status'],'quarantine_cross_article_duplicate')
        finally:source.close()

    def test_near_duplicate_is_review_candidate_not_automatic_identity(self):
        dh=int(self.info['dhash64'],16)^1
        existing={'article_id':'0000000000','pixel_sha256':'f'*64,'sha256':'f'*64,'dhash64':f'{dh:016x}'}
        source=Source(self.root)
        try:r,_=inspect_record(self.record(),self.lookup,source,[existing])
        finally:source.close()
        self.assertEqual(r['status'],'quarantine_quality_or_similarity_review')
        self.assertEqual(r['near_duplicate_candidates'][0]['distance'],1)
        self.assertFalse(r['runtime_eligible'])

    def test_missing_photo_qa_cannot_be_packaged(self):
        with self.assertRaises(ValueError):approved({'article_id':self.aid,'qa_status':'pending_human_review'})

    def test_restore_rejects_unknown_or_child_article_even_if_archive_is_self_consistent(self):
        child=next(r for r in self.rows if scope(r)=='baby_children')
        for aid in ['0000000000',child['article_id']]:
            with self.assertRaises(ValueError):check_catalog_scope([{'article_id':aid}])

    def test_source_folder_cannot_escape_read_root(self):
        source=Source(self.root)
        try:
            with self.assertRaises(ValueError):source.read('../manifest.json')
            with self.assertRaises(ValueError):source.read('C:/Windows/file.jpg')
        finally:source.close()

    def test_zip_slip_is_blocked_in_memory_no_files_extracted(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:
            z.writestr('manifest.json','{}');z.writestr('../outside.jpg',b'not-an-image')
        buffer.seek(0)
        with zipfile.ZipFile(buffer) as z:
            with self.assertRaises(ValueError):validated_bundle(z)

    def test_zip_symlink_blocked(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:
            z.writestr('manifest.json','{}')
            info=zipfile.ZipInfo('images/link.jpg');info.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(info,b'outside')
        buffer.seek(0)
        with zipfile.ZipFile(buffer) as z:
            with self.assertRaises(ValueError):validated_bundle(z)

    def bundle(self,expected_sha):
        # QA metadata is symbolic test data, never written as approved dataset records.
        row={'article_id':self.aid,'qa_status':'approved','qa_reviewer':'unit-test only',
             'qa_evidence':'unit-test','rights_evidence':'unit-test','pairing_evidence':'unit-test',
             'sha256':expected_sha,'pixel_sha256':self.info['pixel_sha256'],
             'bundle_path':f'images/{self.aid[:3]}/{self.aid}.jpg'}
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as z:
            z.writestr('manifest.json',json.dumps({'schema':'fashionai-hm-image-bundle-v1','images':[row]}))
            z.writestr(row['bundle_path'],self.content)
        buffer.seek(0)
        return buffer

    def test_bundle_checksum_round_trip_in_memory_without_import(self):
        with zipfile.ZipFile(self.bundle(hashlib.sha256(self.content).hexdigest())) as z:
            self.assertEqual(len(validated_bundle(z)['images']),1)
        with zipfile.ZipFile(self.bundle('0'*64)) as z:
            with self.assertRaises(ValueError):validated_bundle(z)

    def test_plan_is_adult_diverse_deterministic_and_excludes_existing_ids(self):
        existing={self.aid}
        a=select_diverse(self.rows,existing,80)
        b=select_diverse(self.rows,existing,80)
        self.assertEqual([r['article_id'] for r in a],[r['article_id'] for r in b])
        self.assertTrue(all(scope(r)=='adult_garment_metadata_scope' and r['article_id'] not in existing for r in a))
        self.assertGreater(len({r['product_type_name'] for r in a}),10)
        self.assertEqual(len({r['article_id'] for r in a}),80)

    def test_output_cannot_escape_artifact_workspace(self):
        with self.assertRaises(ValueError):output(ROOT/'ai-service/datasets/illegal')
        self.assertTrue(output(HERE/'future-staging').is_relative_to(HERE))


if __name__=='__main__':unittest.main()

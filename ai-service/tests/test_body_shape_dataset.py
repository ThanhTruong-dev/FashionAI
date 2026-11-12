"""Disposable CODE fixtures only. No generated fixture is human validation data."""

from contextlib import redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from app.data_prep.body_shape_dataset import (
    MEASUREMENTS, SHAPES, TEMPLATES, add_item, audit_splits, check_dataset,
    create_splits, identity_groups, initialize, load_manifest,
)
from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import image_fingerprint, read_json, sha256, write_json
import manage_body_shape_dataset as cli


class BodyShapeDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="shape_unit_only_", dir=SERVICE_ROOT / "uploads")
        self.root = initialize(Path(self.temp.name))
        self.serial = 0

    def tearDown(self):
        self.temp.cleanup()

    def save(self, manifest):
        write_json(self.root / "manifest.json", manifest, overwrite=True)

    def edit(self, image_id, change):
        manifest = load_manifest(self.root)
        item = next(i for i in manifest["items"] if i["image_id"] == image_id)
        change(item)
        self.save(manifest)

    def evidence_file(self, path, content="UNIT TEST SIMULATION, not real evidence"):
        write_json(self.root / path, {"test_only": content})
        return path, sha256(self.root / path)

    def register(self, image_id=None, subject=None, group=None, domain="real", family=None):
        self.serial += 1
        image_id = image_id or f"i{self.serial}"
        subject = subject or f"person{self.serial}"
        group = group or f"lineage{self.serial}"
        source = Image.fromarray(np.random.default_rng(self.serial).integers(0, 256, (160, 96, 3), dtype=np.uint8))
        source.save(self.root / "images" / "real" / f"{image_id}.png")
        add_item(self.root, image_id, f"images/real/{image_id}.png", domain=domain,
                 subject_id=subject, leakage_group_id=group)
        path, digest = self.evidence_file(f"permissions/{image_id}.json")
        def change(item):
            item["source"].update(reference="TEST ONLY", rights_status="confirmed",
                                  license_or_permission="Temporary code fixture", evidence_path=path, evidence_sha256=digest)
            item["notes"] = "UNIT TEST ONLY; never human or mesh validation evidence"
            if domain == "synthetic_3d":
                mesh, mesh_hash = self.evidence_file(f"assets/mesh_{image_id}.json", image_id)
                params, params_hash = self.evidence_file(f"assets/params_{image_id}.json")
                render, render_hash = self.evidence_file(f"assets/render_{image_id}.json")
                item["synthetic"].update(generator="test_stub", version="0", family_id=family or group,
                                         mesh_path=mesh, mesh_sha256=mesh_hash, parameters_path=params,
                                         parameters_sha256=params_hash, render_settings_path=render,
                                         render_settings_sha256=render_hash)
        self.edit(image_id, change)
        return image_id

    def reviewers(self, decision=None):
        return [{"reviewer_id": f"test_reviewer_{i}", "reviewed_at": "2026-01-01T00:00:00Z",
                 "decision": decision, "rationale": "Simulated test-only decision"} for i in (1, 2)]

    def approve_fixture_protocol(self):
        # Simulates document completeness, NOT scientific validity of any rule.
        protocol = read_json(self.root / "protocol.json")
        path, digest = self.evidence_file("evidence/protocol_simulation.json")
        protocol.update(status="approved", version="test_simulation_1", scope="CODE FIXTURES ONLY",
                        decision_rules={shape: "SIMULATED RULE, NOT A REAL LABELING STANDARD" for shape in SHAPES},
                        validation_evidence_path=path, validation_evidence_sha256=digest,
                        approvals=self.reviewers())
        write_json(self.root / "protocol.json", protocol, overwrite=True)

    def verify_fixture_label(self, image_id, value="pear"):
        item = next(i for i in load_manifest(self.root)["items"] if i["image_id"] == image_id)
        method, digest = self.evidence_file(f"evidence/method_{image_id}.json")
        evidence = read_json(TEMPLATES / "measurement.template.json")
        evidence.update(subject_id=item["subject_id"], kind="measured_person" if item["domain"] == "real" else "measured_mesh",
                        measured_at="2026-01-01T00:00:00Z", assessor_id="test_assessor",
                        method_document_path=method, method_document_sha256=digest,
                        measurements={name: {"value": 50.0, "uncertainty": 1.0} for name in MEASUREMENTS},
                        mesh_sha256=item["synthetic"].get("mesh_sha256", ""), notes="SIMULATED CODE FIXTURE ONLY")
        path = f"evidence/measured_{image_id}.json"
        write_json(self.root / path, evidence)
        def change(record):
            record["capture"].update(view="front", pose="standing_neutral", full_body="yes", occlusion="none", clothing_fit="fitted")
            record["label"].update(value=value, status="verified", protocol_version="test_simulation_1",
                                   evidence_path=path, evidence_sha256=sha256(self.root / path),
                                   reviewers=self.reviewers(value), rationale="SIMULATED CODE TEST")
            record["visual_review"].update(status="reviewed", reviewer_id="test_visual", reviewed_at="2026-01-01T00:00:00Z",
                                           observability="clear", reason="SIMULATED CODE TEST")
        self.edit(image_id, change)

    def test_empty_idempotent_not_training_ready(self):
        before = (self.root / "manifest.json").read_bytes()
        initialize(self.root)
        result = check_dataset(self.root)
        self.assertEqual(before, (self.root / "manifest.json").read_bytes())
        self.assertEqual(result["included_images"], 0)
        self.assertEqual(result["supervised_eligible_images"], 0)
        self.assertEqual(result["training_readiness"], "not_assessed_data_preparation_only")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["protocol_status"], "draft")

    def test_registration_defaults_never_create_label_or_rights(self):
        Image.new("RGB", (96, 160), "white").save(self.root / "images/real/new.png")
        item = add_item(self.root, "new", "images/real/new.png")
        self.assertEqual(item["label"]["value"], "unknown")
        self.assertEqual(item["label"]["status"], "pending")
        self.assertEqual(item["source"]["rights_status"], "pending")
        self.assertTrue(check_dataset(self.root)["errors"])

    def test_cannot_reuse_outline_validation_manifest(self):
        manifest = read_json(self.root / "manifest.json")
        manifest["purpose"] = "model_2_2_validation_not_training"
        self.save(manifest)
        before = (self.root / "manifest.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "manifest"):
            initialize(self.root)
        self.assertEqual(before, (self.root / "manifest.json").read_bytes())

    def test_safe_paths_and_duplicate_ids(self):
        image_id = self.register()
        for path in ("../outside.png", "permissions/i1.json"):
            with self.assertRaises(ValueError):
                add_item(self.root, "other", path)
        with self.assertRaisesRegex(ValueError, "already exists"):
            add_item(self.root, image_id, "images/real/i1.png")
        with self.assertRaises(ValueError):
            initialize(SERVICE_ROOT.parent / "outside_scope")

    def test_corrupt_and_modified_images(self):
        self.register()
        image = self.root / "images/real/i1.png"
        image.write_bytes(b"broken")
        self.assertTrue(check_dataset(self.root)["errors"])
        Image.new("RGB", (96, 160), "red").save(image)
        self.assertIn("changed since registration", " ".join(check_dataset(self.root)["errors"]))

    def test_usage_evidence_hash_required_even_when_null(self):
        self.register()
        self.edit("i1", lambda r: r["source"].update(evidence_sha256=None))
        self.assertIn("hash mismatch", " ".join(check_dataset(self.root)["errors"]))

    def test_unknown_is_valid_inventory_but_not_supervised_class(self):
        self.register()
        self.edit("i1", lambda r: r["label"].update(status="unknown", rationale="Missing independent measurements"))
        result = check_dataset(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["declared_label_counts"]["unknown"], 1)
        self.assertEqual(result["supervised_eligible_images"], 0)
        self.assertNotIn("unknown", result["verified_label_counts"])

    def test_cannot_mark_unknown_as_verified_sixth_class(self):
        self.register()
        self.edit("i1", lambda r: r["label"].update(status="verified"))
        self.assertIn("not a verified sixth", " ".join(check_dataset(self.root)["errors"]))

    def test_verified_label_blocked_under_draft_protocol(self):
        self.register()
        self.edit("i1", lambda r: r["label"].update(value="pear", status="verified"))
        self.assertIn("approved protocol", " ".join(check_dataset(self.root)["errors"]))

    def test_pending_known_proposal_not_supervised(self):
        self.register()
        self.edit("i1", lambda r: r["label"].update(value="apple", status="pending"))
        result = check_dataset(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["verified_label_counts"]["apple"], 0)
        self.assertEqual(result["supervised_eligible_images"], 0)

    def test_verified_measurement_fixture_gates_not_scientific_readiness(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        result = check_dataset(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["supervised_eligible_images"], 1)
        self.assertEqual(result["training_readiness"], "not_assessed_data_preparation_only")

    def test_protocol_approval_cannot_have_empty_rules(self):
        self.approve_fixture_protocol()
        protocol = read_json(self.root / "protocol.json")
        protocol["decision_rules"]["apple"] = None
        write_json(self.root / "protocol.json", protocol, overwrite=True)
        with self.assertRaisesRegex(ValueError, "decision rules"):
            check_dataset(self.root)

    def test_unreliable_view_not_supervised_even_with_known_body_label(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        for field, value in (("view", "side"), ("full_body", "no"), ("clothing_fit", "loose"), ("occlusion", "partial")):
            with self.subTest(field=field):
                old = load_manifest(self.root)
                self.edit("i1", lambda r: r["capture"].update({field: value}))
                self.assertEqual(check_dataset(self.root)["supervised_eligible_images"], 0)
                self.save(old)

    def test_missing_review_or_ambiguous_photo_excluded(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        self.edit("i1", lambda r: r["visual_review"].update(observability="uncertain"))
        self.assertEqual(check_dataset(self.root)["supervised_eligible_images"], 0)

    def test_reviewers_must_be_independent_and_agree(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        original = load_manifest(self.root)
        self.edit("i1", lambda r: r["label"]["reviewers"][1].update(reviewer_id="test_reviewer_1"))
        self.assertIn("different people", " ".join(check_dataset(self.root)["errors"]))
        self.save(original)
        self.edit("i1", lambda r: r["label"]["reviewers"][1].update(decision="rectangle"))
        self.assertIn("must agree", " ".join(check_dataset(self.root)["errors"]))

    def test_model_outline_is_not_independent_measurement_evidence(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        path = self.root / "evidence/measured_i1.json"
        data = read_json(path)
        data["kind"] = "estimated_visible_outline"
        write_json(path, data, overwrite=True)
        self.edit("i1", lambda r: r["label"].update(evidence_sha256=sha256(path)))
        self.assertIn("independent subject-bound", " ".join(check_dataset(self.root)["errors"]))

    def test_changed_evidence_invalidates_label(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        path = self.root / "evidence/measured_i1.json"
        data = read_json(path)
        data["notes"] = "altered"
        write_json(path, data, overwrite=True)
        self.assertIn("hash mismatch", " ".join(check_dataset(self.root)["errors"]))

    def test_measurement_uncertainty_cannot_be_negative_or_missing(self):
        self.register()
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1")
        path = self.root / "evidence/measured_i1.json"
        for value in (-1, None, True):
            data = read_json(path)
            data["measurements"]["hip_circumference"]["uncertainty"] = value
            write_json(path, data, overwrite=True)
            self.edit("i1", lambda r: r["label"].update(evidence_sha256=sha256(path)))
            self.assertIn("uncertainty", " ".join(check_dataset(self.root)["errors"]))

    def test_exact_duplicates_even_with_different_compression(self):
        self.register()
        self.register()
        with Image.open(self.root / "images/real/i1.png") as source:
            source.save(self.root / "images/real/i2.png", compress_level=0)
        self.edit("i2", lambda r: r.update(fingerprint=image_fingerprint(self.root / "images/real/i2.png")))
        result = check_dataset(self.root)
        self.assertEqual(len(result["exact_duplicates"]), 1)
        with self.assertRaisesRegex(ValueError, "Fix inventory"):
            create_splits(self.root)

    def near_pair(self, group=None):
        self.register()
        self.register(group=group)
        source = np.asarray(Image.open(self.root / "images/real/i1.png")).copy()
        source = np.minimum(source.astype(np.int16) + 1, 255).astype(np.uint8)
        Image.fromarray(source).save(self.root / "images/real/i2.png")
        self.edit("i2", lambda r: r.update(fingerprint=image_fingerprint(self.root / "images/real/i2.png")))

    def test_near_duplicates_require_lineage_or_specific_review(self):
        self.near_pair()
        result = check_dataset(self.root)
        self.assertEqual(len(result["near_duplicates"]), 1)
        self.assertTrue(result["errors"])
        self.edit("i2", lambda r: r.update(leakage_group_id="lineage1"))
        self.assertEqual(check_dataset(self.root)["errors"], [])

    def test_near_duplicate_distinct_review_is_hash_bound(self):
        self.near_pair()
        manifest = load_manifest(self.root)
        manifest["near_duplicate_decisions"] = [{
            "image_ids": ["i1", "i2"], "decision": "distinct_people", "reviewer_id": "test_reviewer",
            "reviewed_at": "2026-01-01T00:00:00Z", "reason": "SIMULATED TEST REVIEW",
            "file_sha256": {i["image_id"]: i["fingerprint"]["file_sha256"] for i in manifest["items"]},
        }]
        self.save(manifest)
        self.assertEqual(check_dataset(self.root)["errors"], [])
        manifest["near_duplicate_decisions"][0]["file_sha256"]["i1"] = "stale"
        self.save(manifest)
        self.assertIn("Stale near-duplicate", " ".join(check_dataset(self.root)["errors"]))

    def test_same_person_different_declared_groups_still_unioned(self):
        self.register(subject="same_person")
        self.register(subject="same_person")
        self.assertEqual(len(identity_groups(check_dataset(self.root)["records"])), 1)

    def test_synthetic_family_not_render_or_mesh_id_is_split_unit(self):
        self.register(domain="synthetic_3d", family="one_family")
        self.register(domain="synthetic_3d", family="one_family")
        result = check_dataset(self.root)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["independent_groups"], 1)
        self.edit("i1", lambda r: r["synthetic"].update(mesh_sha256="invalid"))
        self.assertIn("hash mismatch", " ".join(check_dataset(self.root)["errors"]))

    def test_cross_domain_lineage_also_stays_together(self):
        self.register(group="digital_twin_family")
        self.register(domain="synthetic_3d", group="digital_twin_family")
        self.assertEqual(check_dataset(self.root)["independent_groups"], 1)

    def test_synthetic_measurement_must_match_source_mesh(self):
        self.register(domain="synthetic_3d")
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1", "rectangle")
        self.assertEqual(check_dataset(self.root)["supervised_eligible_images"], 1)
        path = self.root / "evidence/measured_i1.json"
        evidence = read_json(path)
        evidence["mesh_sha256"] = "different_mesh"
        write_json(path, evidence, overwrite=True)
        self.edit("i1", lambda r: r["label"].update(evidence_sha256=sha256(path)))
        self.assertIn("match source mesh", " ".join(check_dataset(self.root)["errors"]))

    def test_transitive_identity_components_cannot_be_split(self):
        self.register(subject="same", group="family_a")
        self.register(subject="same", group="family_b")
        self.register(subject="other", group="family_b")
        self.assertEqual(check_dataset(self.root)["independent_groups"], 1)

    def test_conflicting_labels_for_one_person_block_splits(self):
        self.register(subject="same")
        self.register(subject="same")
        self.approve_fixture_protocol()
        self.verify_fixture_label("i1", "pear")
        self.verify_fixture_label("i2", "apple")
        self.assertIn("Conflicting verified label", " ".join(check_dataset(self.root)["errors"]))

    def test_changed_protocol_validation_evidence_revokes_completeness(self):
        self.approve_fixture_protocol()
        write_json(self.root / "evidence/protocol_simulation.json", {"changed": True}, overwrite=True)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            check_dataset(self.root)

    def test_split_audit_separates_real_and_synthetic_and_excludes_unknown(self):
        self.approve_fixture_protocol()
        for domain in ("real", "real", "synthetic_3d", "synthetic_3d"):
            image_id = self.register(domain=domain)
            if image_id != "i4":
                self.verify_fixture_label(image_id, "hourglass")
        path, audit = create_splits(self.root)
        self.assertEqual(sum(s["supervised_labels"].get("hourglass", 0) for s in audit["counts"].values()), 3)
        self.assertEqual(sum(s["real_supervised_labels"].get("hourglass", 0) for s in audit["counts"].values()), 2)
        self.assertTrue(all("unknown" not in s["supervised_labels"] for s in audit["counts"].values()))
        self.assertEqual(read_json(path)["assignments"].keys(), {"i1", "i2", "i3", "i4"})

    def test_small_or_empty_dataset_refuses_three_splits(self):
        with self.assertRaisesRegex(ValueError, "three independent"):
            create_splits(self.root)
        self.register()
        self.register()
        with self.assertRaisesRegex(ValueError, "three independent"):
            create_splits(self.root)
        self.assertEqual(list((self.root / "splits").iterdir()), [])

    def test_invalid_ratios_refused(self):
        for ratios in ((1, 0, 0), (.7, .2, .2), (.7, .3), (float("nan"), .2, .3)):
            with self.subTest(ratios=ratios), self.assertRaises(ValueError):
                create_splits(self.root, ratios=ratios)

    def test_split_determinism_nonempty_and_no_source_changes(self):
        for n in range(9):
            self.register(subject=f"person_{n // 2}")
        before = {p: sha256(p) for p in self.root.rglob("*") if p.is_file()}
        a, audit = create_splits(self.root, "splits/a.json", seed=77)
        b, _ = create_splits(self.root, "splits/b.json", seed=77)
        self.assertTrue(audit["split_integrity_passed"])
        self.assertEqual(read_json(a)["assignments"], read_json(b)["assignments"])
        for p, digest in before.items():
            self.assertEqual(sha256(p), digest)
        self.assertTrue(all(x["images"] for x in audit["counts"].values()))
        self.assertTrue(all(not x["supervised_labels"] for x in audit["counts"].values()))
        self.assertTrue(audit["warnings"])  # Splitting unknowns is not evidence of readiness.

    def test_split_audit_detects_person_leakage_even_after_manual_plan_edit(self):
        self.register(subject="same")
        self.register(subject="same")
        for _ in range(3):
            self.register()
        path, _ = create_splits(self.root)
        plan = read_json(path)
        plan["assignments"]["i1"] = "train"
        plan["assignments"]["i2"] = "test"
        self.assertIn("leakage", " ".join(audit_splits(self.root, plan)["errors"]))

    def test_split_stale_after_metadata_or_protocol_change(self):
        for _ in range(3):
            self.register()
        path, _ = create_splits(self.root)
        plan = read_json(path)
        self.edit("i1", lambda r: r.update(notes="later review"))
        self.assertIn("Stale split", " ".join(audit_splits(self.root, plan)["errors"]))

    def test_no_split_overwrite_or_output_escape(self):
        for _ in range(3):
            self.register()
        path, _ = create_splits(self.root)
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "overwrite"):
            create_splits(self.root)
        self.assertEqual(before, path.read_bytes())
        with self.assertRaises(ValueError):
            create_splits(self.root, "../escape.json")
        with self.assertRaises(ValueError):
            create_splits(self.root, "manifest_copy.json")

    def test_excluded_records_not_used_and_unregistered_images_reported(self):
        self.register()
        self.edit("i1", lambda r: r.update(include=False))
        Image.new("RGB", (96, 160)).save(self.root / "images/real/unregistered.png")
        result = check_dataset(self.root)
        self.assertEqual(result["included_images"], 0)
        self.assertEqual(result["valid_inventory_images"], 0)
        self.assertIn("images/real/unregistered.png", result["unregistered_files"])

    def test_cli_check_read_only_and_report_new_file(self):
        before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        with redirect_stdout(io.StringIO()) as stream:
            code = cli.main(["--dataset", str(self.root), "check"])
        self.assertEqual(code, 0)
        self.assertEqual(before, sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()))
        self.assertIn('"included_images": 0', stream.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["--dataset", str(self.root), "report", "--output", "reports/unit.json"]), 0)
        self.assertTrue((self.root / "reports/unit.json").is_file())

    def test_malformed_item_is_reported_without_crashing_check(self):
        manifest = load_manifest(self.root)
        manifest["items"] = [None, {"image_id": "bad", "include": "yes"}]
        self.save(manifest)
        self.assertEqual(len(check_dataset(self.root)["errors"]), 2)


if __name__ == "__main__":
    unittest.main()

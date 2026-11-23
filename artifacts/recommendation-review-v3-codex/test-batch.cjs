// Contract tests for Batch Review V3.1 against the real 395-pair snapshot (in-memory only).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require('./review-core.js');
const B = require('./batch-core.js');
const evaluate = require('./styling-rule.snapshot.cjs');
const data = JSON.parse(fs.readFileSync(path.join(__dirname, 'data.json'), 'utf8'));
const dup = data.items.find(a => data.items.some(b => a.article_id === b.article_id && a.pair_id !== b.pair_id));
const run = () => { const s = B.fresh(data); B.evaluateAll(s, data, evaluate); return s; };

test('AI đánh giá tất cả: 395 nhãn, đều là ai_suggested, không human_verified', () => {
  const s = run();
  assert.equal(Object.keys(s.ai).length, 395);
  const sum = B.summary(s, data);
  assert.equal(sum.ai_evaluated, 395); assert.equal(sum.pending, 0); assert.equal(sum.ai_only, 395);
  assert.equal(sum.corrected, 0); assert.equal(sum.independent_verified, 0);
  for (const r of data.items) {
    const e = B.effective(s, data, r.pair_id);
    assert.equal(e.label_source, 'ai_suggested'); assert.equal(e.human_verified, false);
    assert.ok([0, 1, 2, 'uncertain'].includes(e.final_label));
    assert.equal(s.ai[r.pair_id].confidence, null);
  }
});

test('Chỉ sửa nhãn không đồng ý; chạy lại AI giữ nguyên nhãn đã sửa', () => {
  const s = run();
  const id = data.items[0].pair_id, other = (s.ai[id].label === 2 ? 0 : 2);
  B.correct(s, data, id, other);
  let e = B.effective(s, data, id);
  assert.equal(e.final_label, other); assert.equal(e.label_source, 'human_corrected_after_ai');
  assert.equal(e.human_verified, false); assert.equal(e.independent_final_test_eligible, false);
  B.evaluateAll(s, data, evaluate);
  e = B.effective(s, data, id);
  assert.equal(e.final_label, other); assert.equal(s.batch_runs.length, 2);
  assert.equal(B.summary(s, data).corrected, 1);
});

test('Không thể sửa trước khi AI chạy; nhãn không hợp lệ bị từ chối', () => {
  const s = B.fresh(data);
  assert.throws(() => B.correct(s, data, data.items[0].pair_id, 1));
  const t = run();
  assert.throws(() => B.correct(t, data, data.items[0].pair_id, 5));
});

test('Loại sản phẩm theo article_id và hoàn tác giữ nguyên nhãn', () => {
  const s = run();
  B.correct(s, data, dup.pair_id, 'uncertain');
  const n = B.exclude(s, data, dup.article_id, 'blurred');
  assert.equal(n, data.all_pairs.filter(r => r.article_id === dup.article_id).length);
  const siblings = data.items.filter(r => r.article_id === dup.article_id);
  for (const r of siblings) { const e = B.effective(s, data, r.pair_id); assert.equal(e.excluded, true); assert.equal(e.final_label, null); }
  assert.throws(() => B.correct(s, data, dup.pair_id, 1));
  B.restore(s, data, dup.article_id);
  assert.equal(B.effective(s, data, dup.pair_id).final_label, 'uncertain');
  assert.throws(() => B.restore(s, data, dup.article_id));
});

test('Xuất/nhập JSON giữ nguyên AI, nhãn sửa và loại sản phẩm', () => {
  const s = run();
  B.correct(s, data, data.items[3].pair_id, 'uncertain'); B.exclude(s, data, dup.article_id, 'cropped');
  const text = JSON.stringify(B.snapshot(s, data));
  const back = B.importProgress(B.fresh(data), data, text, 'json', L).state;
  assert.deepEqual(B.summary(back, data), B.summary(s, data));
});

test('Xuất/nhập CSV khứ hồi, và sửa final_label trong CSV được nhận là human_corrected_after_ai', () => {
  const s = run();
  B.correct(s, data, data.items[5].pair_id, 'uncertain'); B.exclude(s, data, dup.article_id, 'missing');
  const csv = B.exportCSV(s, data, L);
  const back = B.importProgress(B.fresh(data), data, csv, 'csv', L).state;
  assert.deepEqual(B.summary(back, data), B.summary(s, data));
  // User edits one final_label in the spreadsheet.
  const rows = L.csvParse(csv), head = rows[0], fi = head.indexOf('final_label'), si = head.indexOf('sample_id');
  const target = rows.findIndex((r, i) => i > 0 && r[si] === data.items[10].pair_id);
  const cur = rows[target][fi]; rows[target][fi] = cur === '2' ? '0' : '2';
  const edited = B.importProgress(B.fresh(data), data, L.csvEncode(rows), 'csv', L).state;
  const e = B.effective(edited, data, data.items[10].pair_id);
  assert.equal(e.label_source, 'human_corrected_after_ai'); assert.equal(String(e.final_label), rows[target][fi]);
});

test('CSV không được khai báo human_verified', () => {
  const s = run(); const rows = L.csvParse(B.exportCSV(s, data, L));
  rows[1][rows[0].indexOf('label_source')] = 'human_verified';
  assert.throws(() => B.importProgress(B.fresh(data), data, L.csvEncode(rows), 'csv', L));
});

test('Lý do bắt đầu bằng = được trung hòa khi xuất CSV và khôi phục khi nhập', () => {
  const s = run(); const id = data.items[2].pair_id;
  B.correct(s, data, id, 1, '=HYPERLINK("x")');
  const csv = B.exportCSV(s, data, L);
  const rows = L.csvParse(csv), ri = rows[0].indexOf('reason');
  const cell = rows.find(r => r[0] === id)[ri];
  assert.ok(!/^[=+\-@]/.test(cell), 'reason cell must not start with a formula character');
  const back = B.importProgress(B.fresh(data), data, csv, 'csv', L).state;
  assert.equal(back.corrections[id].reason, '=HYPERLINK("x")');
});

test('Tiến độ V3 cũ (chế độ blind) được giữ thành nhãn cũ, không thành human_verified', () => {
  const old = L.empty(data); const r = data.items[0];
  old.decisions[r.pair_id] = {pair_id: r.pair_id, article_id: r.article_id, body_shape: r.body_shape, label: 1,
    reviewer: 'QA', reason: 'cũ', at: new Date().toISOString(), ai_seen_at_decision: false};
  const s = B.migrateLegacy(old, data);
  B.evaluateAll(s, data, evaluate);
  const e = B.effective(s, data, r.pair_id);
  assert.equal(e.final_label, 1); assert.equal(e.label_source, 'legacy_human_review_unverified'); assert.equal(e.human_verified, false);
  assert.equal(s.legacy_archives.length, 1);
});

test('Ảnh không hiển thị → AI đề xuất Uncertain (guard), không bịa nhãn', () => {
  const s = B.fresh(data); s.image_failures[dup.article_id] = {at: 'x', reason: 'browser_image_decode_failed'};
  B.evaluateAll(s, data, evaluate);
  for (const r of data.items.filter(x => x.article_id === dup.article_id)) {
    assert.equal(s.ai[r.pair_id].label, 'uncertain'); assert.equal(s.ai[r.pair_id].guard_applied, true);
  }
});

test('Không cho phép xác nhận hàng loạt khi chưa xem hết toàn bộ 395 mẫu', () => {
  const s = run();
  B.markViewed(s, data, data.items.slice(0, 24).map(r => r.pair_id));
  const cs = B.confirmationStats(s, data);
  assert.equal(cs.viewed_count, 24);
  assert.equal(cs.all_viewed, false);
  assert.equal(cs.can_confirm_remaining, false);
  assert.throws(() => B.confirmRemainingAI(s, data), /xem qua toàn bộ/);
  assert.equal(B.summary(s, data).not_human_verified, 395);
});

test('Xác nhận đơn lẻ và "Xác nhận các nhãn AI còn lại" sau khi xem đủ 395 mẫu chuyển sang human_verified', () => {
  const s = run();
  const firstId = data.items[0].pair_id;
  const secondId = data.items[1].pair_id;
  const uncertainId = data.items[2].pair_id;

  // 1. Single confirmation on firstId
  B.confirmSample(s, data, firstId);
  let e1 = B.effective(s, data, firstId);
  assert.equal(e1.human_verified, true);
  assert.equal(e1.label_source, 'human_verified');
  assert.equal(e1.independent_final_test_eligible, false);

  // 2. Correct secondId (unconfirmed correction) and set uncertainId to 'uncertain'
  B.correct(s, data, secondId, s.ai[secondId].label === 2 ? 1 : 2);
  B.correct(s, data, uncertainId, 'uncertain');
  assert.equal(B.effective(s, data, secondId).human_verified, false);

  // 3. View all remaining pages/samples, then confirm remaining AI labels
  B.markAllViewed(s, data);
  const csBefore = B.confirmationStats(s, data);
  assert.equal(csBefore.all_viewed, true);
  assert.equal(csBefore.can_confirm_remaining, true);

  const confirmedCount = B.confirmRemainingAI(s, data);
  assert.equal(confirmedCount, 393); // 395 total - 1 already confirmed - 1 uncertain = 393
  const csAfter = B.confirmationStats(s, data);
  assert.equal(csAfter.human_verified_count, 394);
  assert.equal(csAfter.can_confirm_remaining, false);
  assert.equal(B.effective(s, data, uncertainId).human_verified, false);

  // 4. Round-trip CSV & JSON preserve human_verified confirmations when provenance exists
  const csv = B.exportCSV(s, data, L);
  const fromCsv = B.importProgress(B.fresh(data), data, csv, 'csv', L).state;
  assert.equal(B.confirmationStats(fromCsv, data).human_verified_count, 394);
});

test('Đồng bộ 395 mẫu người dùng đã xác nhận thủ công trước khi có nút xác nhận: human_verified=395, corrected=0, không đổi nhãn, bảo toàn provenance AI', () => {
  const preState = JSON.parse(fs.readFileSync(path.join(__dirname, 'preconfirmed-state.json'), 'utf8'));
  const backupJson = JSON.parse(fs.readFileSync(path.join(__dirname, '../../ai-service/datasets/recommendation_review_v3_reviewed/backups_pre_confirm_sync_20261110/review_v3_batch.json'), 'utf8'));
  const syncedJson = JSON.parse(fs.readFileSync(path.join(__dirname, '../../ai-service/datasets/recommendation_review_v3_reviewed/review_v3_batch.json'), 'utf8'));
  const syncedCsv = fs.readFileSync(path.join(__dirname, '../../ai-service/datasets/recommendation_review_v3_reviewed/review_v3_batch.csv'), 'utf8');

  // Simulate user's previous browser state (395 AI evaluated, 12 viewed on page 1, 0 confirmed)
  const partialBrowserState = B.fresh(data);
  partialBrowserState.ai = B.clone(backupJson.state.ai);
  B.markViewed(partialBrowserState, data, data.items.slice(0, 12).map(r => r.pair_id));
  assert.equal(B.confirmationStats(partialBrowserState, data).viewed_count, 12);
  assert.equal(B.confirmationStats(partialBrowserState, data).human_verified_count, 0);

  // Sync with preconfirmed_state
  const dataWithPre = { ...data, preconfirmed_state: preState };
  const res = B.syncPreconfirmedState(partialBrowserState, dataWithPre);
  assert.equal(res.synced, true);

  const sum = B.summary(res.state, data);
  const cs = B.confirmationStats(res.state, data);
  assert.equal(sum.total, 395);
  assert.equal(sum.ai_evaluated, 395);
  assert.equal(sum.human_verified, 395);
  assert.equal(sum.not_human_verified, 0);
  assert.equal(sum.corrected, 0);
  assert.equal(cs.viewed_count, 395);
  assert.equal(cs.human_verified_count, 395);

  // Check zero label changes and zero data loss across all 395 rows
  assert.equal(syncedJson.labels.length, 395);
  for (let i = 0; i < 395; i++) {
    const before = backupJson.labels[i];
    const after = syncedJson.labels[i];
    assert.equal(after.sample_id, before.sample_id);
    assert.equal(after.article_id, before.article_id);
    assert.equal(after.body_shape, before.body_shape);
    assert.equal(after.ai_label, before.ai_label);
    assert.equal(after.final_label, before.final_label);
    assert.equal(after.reason, before.reason);
    assert.equal(after.human_verified, true);
    assert.equal(after.label_source, 'human_verified');
    assert.equal(after.original_label_source, 'ai_suggested');
    assert.equal(after.confirmation_source, 'user_manual_review_before_confirm_feature_added');
  }

  // Verify CSV round-trip of synced review_v3_batch.csv
  const importedCsvState = B.importProgress(B.fresh(data), data, syncedCsv, 'csv', L).state;
  assert.equal(B.confirmationStats(importedCsvState, data).human_verified_count, 395);
  assert.equal(B.confirmationStats(importedCsvState, data).viewed_count, 395);
  assert.equal(B.summary(importedCsvState, data).corrected, 0);
});

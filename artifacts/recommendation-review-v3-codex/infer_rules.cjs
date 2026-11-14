// Execute the exact snapshotted, existing project rule. No training or made-up confidence.
const fs = require('node:fs');
const evaluate = require('./styling-rule.snapshot.cjs');
const data = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const output = {};
for (const item of data.items) {
  const raw = evaluate(item)[item.body_shape];
  const enough = item.image_status === 'decodable' && item.detail_desc.trim().length >= 20 && raw;
  output[item.pair_id] = {
    label: enough ? raw.label : 'uncertain',
    reason: enough ? raw.reason : 'Chưa đủ cơ sở: thiếu ảnh đọc được hoặc mô tả sản phẩm quá ngắn.',
    engine: data.engine.id, engine_type: data.engine.type,
    confidence: null, confidence_note: 'Rule không cung cấp xác suất tin cậy đã hiệu chuẩn.',
    visual_analysis: false, metadata_only: true,
    image_quality_manually_verified: false,
    rule_function_sha256: data.engine.extracted_function_sha256,
    guard_applied: !enough,
    warning: 'Đề xuất từ mô tả, chưa kiểm tra ảnh cắt/mờ/sai sản phẩm; người duyệt có thể sửa hoặc chọn Uncertain.'
  };
}
process.stdout.write(JSON.stringify(output));

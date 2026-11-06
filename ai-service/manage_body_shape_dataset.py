"""Prepare a separate five-shape dataset; never train or automatically label."""

import argparse
import json
from pathlib import Path
import sys

from app.data_prep.body_shape_dataset import (
    DEFAULT_DATASET, add_item, audit_splits, check_dataset, create_splits,
    initialize, public_inventory,
)
from app.validation.outline_dataset import dataset_root, local_path, read_json, write_json


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chuẩn bị dataset 5 dáng người; không suy luận nhãn, không train")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Tạo dataset và protocol nháp riêng, không ghi đè dữ liệu")
    add = commands.add_parser("add", help="Đăng ký ảnh đã có trong images/, nhãn mặc định unknown/pending")
    add.add_argument("image_id")
    add.add_argument("--file", required=True)
    add.add_argument("--domain", choices=["unknown", "real", "synthetic_3d"], default="unknown")
    add.add_argument("--subject", default="")
    add.add_argument("--group", default="")
    check = commands.add_parser("check", help="Chỉ đọc: kiểm tra ảnh, metadata, nhãn, chứng cứ, trùng và split")
    check.add_argument("--splits", help="File split tương đối với dataset, ví dụ splits/pilot_v1.json")
    report = commands.add_parser("report", help="Ghi báo cáo inventory JSON mới; không tự chạy model")
    report.add_argument("--output", required=True, help="File mới trong reports/")
    split = commands.add_parser("split", help="Tạo danh sách train/validation/test theo người và họ mesh; không di chuyển ảnh")
    split.add_argument("--output", default="splits/pilot_v1.json")
    split.add_argument("--seed", type=int, default=42)
    split.add_argument("--ratios", nargs=3, type=float, default=(.7, .15, .15), metavar=("TRAIN", "VAL", "TEST"))
    args = parser.parse_args(argv)
    try:
        root = dataset_root(args.dataset)
        if args.command == "init":
            print(f"Dataset: {initialize(root)}\nChưa tạo ảnh, nhãn đúng hoặc bằng chứng độ chính xác.")
        elif args.command == "add":
            item = add_item(root, args.image_id, args.file, domain=args.domain,
                            subject_id=args.subject, leakage_group_id=args.group)
            print(f"Đã đăng ký {item['image_id']}; nhãn unknown/pending. Điền metadata và chứng cứ trong manifest.json.")
        elif args.command in {"check", "report"}:
            result = public_inventory(check_dataset(root))
            if args.command == "check" and args.splits:
                result["split_audit"] = audit_splits(root, read_json(local_path(root, args.splits)))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if args.command == "report":
                path = local_path(root, args.output)
                if not path.is_relative_to(local_path(root, "reports")):
                    raise ValueError("Reports must be new files under reports/.")
                write_json(path, result)
                print(f"Report: {path}")
            return 1 if result["errors"] or result.get("split_audit", {}).get("errors") else 0
        elif args.command == "split":
            path, audit = create_splits(root, args.output, seed=args.seed, ratios=args.ratios)
            print(json.dumps(audit, ensure_ascii=False, indent=2))
            print(f"Split: {path}\nChỉ phân chia dữ liệu; chưa xác nhận đủ điều kiện fine-tuning.")
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

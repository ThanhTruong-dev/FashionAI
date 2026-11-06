"""Raw-preserving reference-label curation CLI; never trains."""

import argparse
import json
from pathlib import Path
import sys

from app.data_prep.roboflow_cleaning import (
    DEFAULT_OUTPUT, DEFAULT_RAW, DEFAULT_REVIEW, audit_raw, build_cleaned, quality_scan, verify_cleaned,
)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Rà soát Roboflow, giữ raw; nhãn tham khảo chưa xác thực số đo")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Kiểm tra ảnh, hash, quan hệ nguồn và hồ sơ rà soát")
    audit.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    audit.add_argument("--review", type=Path, default=DEFAULT_REVIEW)
    commands.add_parser("quality", help="Dùng YOLO Pose local chỉ sàng lọc chất lượng, không gán dáng người")
    build = commands.add_parser("build", help="Sao chép độc lập ảnh được giữ, tạo split theo nhóm, không tạo augmentation")
    build.add_argument("--seed", type=int, default=42)
    commands.add_parser("check", help="Chỉ đọc: kiểm tra raw nguyên vẹn, hash bản sao và không rò nhóm nguồn")
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            result = audit_raw(args.raw, args.output, args.review)
            print(f"Ảnh raw: {len(result['records'])}; nhóm tên nguồn: {len(result['representatives'])}")
        elif args.command == "quality":
            result = quality_scan(args.output)
            print(f"Đã sàng lọc {len(result['items'])} nhóm; kết quả chỉ là cờ cần người kiểm tra.")
        elif args.command == "build":
            print(json.dumps(build_cleaned(args.output, seed=args.seed), ensure_ascii=False, indent=2))
        elif args.command == "check":
            result = verify_cleaned(args.output)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 1 if result["errors"] else 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

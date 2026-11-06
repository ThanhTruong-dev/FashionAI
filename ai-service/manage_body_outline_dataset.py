"""Model 2.2 validation manager; no classifier labels, training or downloads."""

import argparse
from pathlib import Path
import sys

from app.validation.outline_dataset import (
    DEFAULT_DATASET,add_item,check_dataset,dataset_root,initialize,
    public_inventory,utc_now,write_json,
)
from app.validation.outline_evaluation import report_dataset,run_dataset


def main(argv=None):
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Quản lý dataset kiểm chứng Model 2.2; không train")
    parser.add_argument("--dataset",type=Path,default=DEFAULT_DATASET)
    commands = parser.add_subparsers(dest="command",required=True)
    commands.add_parser("init",help="Tạo thư mục và manifest rỗng, không ghi đè dữ liệu")
    add = commands.add_parser("add",help="Đăng ký ảnh đã đặt trong images/, metadata mặc định chưa xác nhận")
    add.add_argument("image_id")
    add.add_argument("--file",required=True,help="Đường dẫn tương đối, ví dụ images/img_001.jpg")
    commands.add_parser("check",help="Chỉ đọc: kiểm tra metadata, ảnh, trùng và chia tập")
    annotate = commands.add_parser("annotate",help="Mở công cụ đánh dấu thủ công trên ảnh gốc, không YOLO")
    annotate.add_argument("image_id")
    annotate.add_argument("--reviewer",required=True)
    annotate.add_argument("--output",help="File mới trong annotations/; mặc định theo manifest")
    run = commands.add_parser("run",help="Chạy model thật sau khi hoàn tất quyền sử dụng và đánh giá độc lập")
    run.add_argument("--split",choices=["development","holdout","all"],default="development")
    report = commands.add_parser("report",help="Thống kê kết quả và sai số; không tự chạy model")
    report.add_argument("--run",type=Path,help="Thư mục run cụ thể; bỏ trống để báo chưa có bằng chứng")
    args = parser.parse_args(argv)
    try:
        root = dataset_root(args.dataset)
        if args.command=="init":
            print(f"Dataset: {initialize(root)}\nManifest rỗng; chưa có ảnh người thật được kiểm chứng.")
        elif args.command=="add":
            item = add_item(root,args.image_id,args.file)
            print(f"Đã đăng ký {item['image_id']}. Hãy điền nguồn/quyền sử dụng, ảnh thật, capture và đánh giá thủ công trong manifest.json.")
        elif args.command=="check":
            result = public_inventory(check_dataset(root))
            print(f"Ảnh đăng ký: {result['active_images']} | ảnh thật hợp lệ theo khai báo: {result['valid_real_images']} | người: {result['subjects']}")
            print(f"Nhóm: {result['groups']}\nChia tập: {result['splits']}")
            print(f"Trùng chính xác: {len(result['duplicates'])} | nghi trùng: {len(result['near_duplicates'])}")
            for error in result["errors"]:
                print(f"ERROR: {error}")
            for warning in result["warnings"]:
                print(f"WARNING: {warning}")
            return 1 if result["errors"] else 0
        elif args.command=="annotate":
            from app.validation.outline_annotator import annotate as annotate_image
            annotate_image(root,args.image_id,args.reviewer,args.output)
        elif args.command=="run":
            print(f"Run: {run_dataset(root,split=args.split)}")
        elif args.command=="report":
            summary = report_dataset(root,args.run)
            filename = "summary_"+utc_now().replace(":","").replace("-","").replace(".","")+".json"
            output = root/"reports"/filename
            write_json(output,summary)
            print(f"Ảnh thật hợp lệ theo khai báo: {summary['inventory']['valid_real_images']}")
            print(f"Kết quả model hợp lệ: {summary['model_status_counts'] or 'chưa có'}")
            print(f"Lý do từ chối: {summary['reason_counts'] or 'chưa có'}")
            print(f"Pilot: {summary['pilot_acceptance']} | không dùng báo cáo này làm nhãn dáng người")
            for gate in summary["gates"]:
                if not gate["passed"]:
                    print(f"NOT READY: {gate['name']} ({gate['detail']})")
            print(f"Report: {output}")
    except (ValueError,OSError,KeyError,TypeError,ImportError) as exc:
        parser.exit(1,f"Error: {exc}\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())

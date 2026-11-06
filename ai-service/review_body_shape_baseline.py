"""Build an offline post-hoc review from saved predictions; no inference/train."""
import argparse
import json
from pathlib import Path
import sys

from training.body_shape_baseline.review import DEFAULT_OUTPUT, NOTES, OUTPUT, RUN, build


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Rà soát nhãn tham khảo, không suy luận lại hoặc sửa dataset")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--observations", type=Path, default=NOTES)
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.dataset, args.run, args.output, args.observations), ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()

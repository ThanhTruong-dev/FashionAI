"""Standalone baseline CLI, independent of the website and existing models."""

import argparse
import json
from pathlib import Path
import sys

from training.body_shape_baseline.pipeline import (
    CLEANED, CONFIG, benchmark, configuration, preflight, smoke, train,
)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="ResNet18 baseline trên nhãn tham khảo; không phải xác nhận dáng cơ thể thật")
    parser.add_argument("--dataset", type=Path, default=CLEANED)
    parser.add_argument("--config", type=Path, default=CONFIG)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preflight")
    bench = commands.add_parser("benchmark")
    bench.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("smoke")
    check.add_argument("--benchmark", type=Path, required=True)
    check.add_argument("--output", type=Path, required=True)
    fit = commands.add_parser("train")
    fit.add_argument("--benchmark", type=Path, required=True)
    fit.add_argument("--smoke", type=Path, required=True)
    fit.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        config = configuration(args.config)
        if args.command == "preflight":
            result = preflight(args.dataset, config)
            print(json.dumps({k: v for k, v in result.items() if k not in {"dataset_files", "protected_files"}}, ensure_ascii=False, indent=2))
        elif args.command == "benchmark":
            print(benchmark(args.dataset, args.output, config))
        elif args.command == "smoke":
            print(smoke(args.dataset, args.output, config, args.benchmark))
        elif args.command == "train":
            print(json.dumps(train(args.dataset, args.output, config, args.benchmark, args.smoke), ensure_ascii=False, indent=2))
    except (ValueError, OSError, RuntimeError, KeyError, ImportError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

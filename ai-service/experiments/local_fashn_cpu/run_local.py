#!/usr/bin/env python3
"""Run the official FASHN model offline in an isolated process, with a JSON report."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import gc
import importlib.util
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUNTIME = ROOT / "runtime/fashn_cpu"
DEFAULT_WEIGHTS = ROOT / "models/fashn_vton_1_5"


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--person", type=Path)
    parser.add_argument("--garment", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--job-id", default=None)
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_RUNTIME / "source")
    parser.add_argument("--packages-dir", type=Path, default=DEFAULT_RUNTIME / "packages")
    parser.add_argument("--weights-dir", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--hf-home", type=Path, default=DEFAULT_WEIGHTS / "hf-cache")
    parser.add_argument("--category", choices=("tops", "bottoms", "one-pieces"), default="tops")
    parser.add_argument("--garment-photo-type", choices=("flat-lay", "model"), default="flat-lay")
    parser.add_argument("--steps", type=int, default=20, help="4/8 for a smoke run; 20 is official fast quality")
    parser.add_argument("--dynamic-int8", action="store_true", help="Experimental dynamic int8 Linear layers on CPU; checkpoint files stay unchanged")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--guidance-scale", type=float, default=1.5)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--min-available-memory-gib", type=float, default=6.0,
                        help="Fail before model loading below this available physical RAM; lower explicitly to permit paging")
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.steps <= 100 or not 1 <= args.threads <= 64:
        parser.error("steps must be 1..100 and threads must be 1..64")
    if not 0 <= args.min_available_memory_gib <= 1024 or not 0 <= args.guidance_scale <= 20:
        parser.error("Invalid memory threshold or guidance scale")
    if not args.preflight_only and not all((args.person, args.garment, args.output)):
        parser.error("--person, --garment and --output are required for generation")
    input_paths = {path.resolve() for path in (args.person, args.garment) if path}
    if args.output and args.output.resolve() in input_paths:
        parser.error("Output must not overwrite either input image")
    if args.report.resolve() in input_paths or (args.output and args.report.resolve() == args.output.resolve()):
        parser.error("Report must not overwrite an input or output image")
    return args


def _deny_network(*_args, **_kwargs):
    raise RuntimeError("Network access is disabled in the local FASHN worker")


def bootstrap(args: argparse.Namespace) -> None:
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1",
                      HF_HOME=str(args.hf_home.resolve()),
                      HF_HUB_CACHE=str((args.hf_home / "hub").resolve()),
                      HUGGINGFACE_HUB_CACHE=str((args.hf_home / "hub").resolve()),
                      OMP_NUM_THREADS=str(args.threads), MKL_NUM_THREADS=str(args.threads),
                      MPLBACKEND="Agg", TOKENIZERS_PARALLELISM="false")
    sys.dont_write_bytecode = True
    sys.path[:0] = [str((args.source_dir / "src").resolve()), str(args.packages_dir.resolve())]
    # Offline Hub flags cover model resolution; also prevent accidental Python
    # HTTP requests from dependencies in this dedicated inference process.
    socket.socket.connect = _deny_network
    socket.socket.connect_ex = _deny_network
    socket.create_connection = _deny_network


def preflight(args: argparse.Namespace) -> dict:
    import psutil
    required = [args.source_dir / "src/fashn_vton/pipeline.py", args.weights_dir / "model.safetensors",
                args.weights_dir / "dwpose/yolox_l.onnx", args.weights_dir / "dwpose/dw-ll_ucoco_384.onnx"]
    required.extend(path for path in (args.person, args.garment) if path)
    missing = [str(path.resolve()) for path in required if not path.is_file() or not path.stat().st_size]
    snapshots = args.hf_home / "hub/models--fashn-ai--fashn-human-parser/snapshots"
    parser_cached = any(all((snapshot / name).is_file() and (snapshot / name).stat().st_size for name in
                            ("model.safetensors", "config.json", "preprocessor_config.json"))
                        for snapshot in snapshots.glob("*"))
    if not parser_cached:
        missing.append("Human parser model/config/preprocessor are not fully cached under " + str(snapshots))
    dependencies = ("torch", "torchvision", "PIL", "numpy", "cv2", "safetensors", "huggingface_hub",
                    "onnxruntime", "einops", "tqdm", "matplotlib", "transformers", "fashn_human_parser")
    missing_deps = []
    for name in dependencies:
        spec = importlib.util.find_spec(name)
        if spec is None or spec.origin is None:
            missing_deps.append(name)
    available = psutil.virtual_memory().available / 1024 ** 3
    return {"missing_assets": missing, "missing_dependencies": missing_deps,
            "available_memory_gib": round(available, 3),
            "min_available_memory_gib": args.min_available_memory_gib,
            "memory_sufficient": available >= args.min_available_memory_gib,
            "parser_cached": parser_cached}


class Report:
    def __init__(self, args: argparse.Namespace):
        self.path = args.report.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = {"job_id": args.job_id, "model_id": "fashn-ai/fashn-vton-1.5", "device": "cpu",
                     "dtype": "float32", "quantization": "dynamic_int8_linear" if args.dynamic_int8 else "none", "status": "running", "stage": "preflight",
                     "started_at": time.time(), "created_at": datetime.now(timezone.utc).isoformat(),
                     "steps": args.steps, "threads": args.threads, "seed": args.seed,
                     "category": args.category, "garment_photo_type": args.garment_photo_type,
                     "guidance_scale": args.guidance_scale, "segmentation_free": True,
                     "network_access": False, "real_inference_verified": False, "output_path": None}
        self.update()

    def update(self, **fields) -> None:
        self.data.update(fields)
        self.data["elapsed_seconds"] = round(time.time() - self.data["started_at"], 3)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        for attempt in range(10):
            try:
                os.replace(temporary, self.path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.025)


class MemorySampler:
    def __init__(self):
        import psutil
        self.process = psutil.Process()
        self.peak_rss = 0
        self.peak_commit = 0
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self):
        while not self.stopped.is_set():
            info = self.process.memory_info()
            self.peak_rss = max(self.peak_rss, info.rss, getattr(info, "peak_wset", 0))
            self.peak_commit = max(self.peak_commit, getattr(info, "private", info.vms))
            self.stopped.wait(0.25)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.stopped.set()
        self.thread.join(timeout=1)

    def result(self) -> dict:
        return {"peak_rss_gib": round(self.peak_rss / 1024 ** 3, 3),
                "peak_commit_gib": round(self.peak_commit / 1024 ** 3, 3)}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    args = arguments()
    report = Report(args)
    sampler = None
    try:
        bootstrap(args)
        checks = preflight(args)
        report.update(preflight=checks)
        if checks["missing_assets"] or checks["missing_dependencies"]:
            raise RuntimeError("Local assets or dependencies are incomplete; see preflight details")
        if not checks["memory_sufficient"]:
            raise MemoryError(f"Available RAM {checks['available_memory_gib']:.2f} GiB is below "
                              f"the configured {args.min_available_memory_gib:.2f} GiB loading threshold")
        if args.preflight_only:
            report.update(status="preflight_passed", stage="preflight")
            print(json.dumps(report.data), flush=True)
            return 0
        with MemorySampler() as sampler:
            report.update(stage="fingerprinting_assets")
            report.update(input_person_sha256=file_sha256(args.person),
                          input_garment_sha256=file_sha256(args.garment),
                          model_sha256=file_sha256(args.weights_dir / "model.safetensors"))
            report.update(stage="loading_model")
            load_started = time.monotonic()
            import torch
            from PIL import Image, ImageOps
            from fashn_vton import TryOnPipeline
            torch.set_num_threads(args.threads)
            torch.set_num_interop_threads(1)
            pipeline = TryOnPipeline(weights_dir=str(args.weights_dir.resolve()), device="cpu")
            if args.dynamic_int8:
                report.update(stage="quantizing_model")
                engines = torch.backends.quantized.supported_engines
                engine = "x86" if "x86" in engines else "onednn" if "onednn" in engines else None
                if engine is None:
                    raise RuntimeError("No supported x86/oneDNN quantized CPU engine is available")
                torch.backends.quantized.engine = engine
                pipeline.tryon_model = torch.ao.quantization.quantize_dynamic(
                    pipeline.tryon_model, {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
                gc.collect()
                report.update(quantization_engine=engine)
            load_seconds = time.monotonic() - load_started
            with Image.open(args.person) as source:
                person = ImageOps.exif_transpose(source).convert("RGB")
            with Image.open(args.garment) as source:
                garment = ImageOps.exif_transpose(source).convert("RGB")
            report.update(stage="generating", model_load_seconds=round(load_seconds, 3),
                          input_person_size=list(person.size), input_garment_size=list(garment.size),
                          torch_version=torch.__version__, **sampler.result())
            inference_started = time.monotonic()
            official_forward = pipeline.tryon_model.forward_for_cfg
            completed_steps = 0

            def forward_with_progress(*forward_args, **forward_kwargs):
                nonlocal completed_steps
                step_started = time.monotonic()
                report.update(stage="sampling", completed_steps=completed_steps,
                              total_steps=args.steps, active_step=completed_steps + 1)
                prediction = official_forward(*forward_args, **forward_kwargs)
                completed_steps += 1
                report.update(completed_steps=completed_steps,
                              last_step_seconds=round(time.monotonic() - step_started, 3),
                              inference_elapsed_seconds=round(time.monotonic() - inference_started, 3),
                              **sampler.result())
                return prediction

            # Observe the official model call without changing its predictions.
            pipeline.tryon_model.forward_for_cfg = forward_with_progress
            result = pipeline(person_image=person, garment_image=garment, category=args.category,
                              garment_photo_type=args.garment_photo_type, num_samples=1,
                              num_timesteps=args.steps, guidance_scale=args.guidance_scale,
                              seed=args.seed, segmentation_free=True)
            inference_seconds = time.monotonic() - inference_started
            if len(result.images) != 1:
                raise RuntimeError("Official pipeline did not return exactly one generated image")
            generated = result.images[0].convert("RGB")
            if min(generated.size) < 8:
                raise RuntimeError("Official pipeline returned an invalid output size")
            # The official pipeline removes its person-image padding. Save the
            # generated image directly; no source-image compositing is applied.
            args.output.parent.mkdir(parents=True, exist_ok=True)
            temporary = args.output.with_suffix(".tmp.png")
            generated.save(temporary, format="PNG")
            with Image.open(temporary) as verified:
                verified.verify()
            os.replace(temporary, args.output)
            digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
            report.update(status="succeeded", stage="complete", output_path=str(args.output.resolve()),
                          output_size=list(generated.size), output_sha256=digest,
                          inference_seconds=round(inference_seconds, 3),
                          real_inference_verified=True, completed_at=datetime.now(timezone.utc).isoformat(),
                          **sampler.result())
        print(json.dumps(report.data), flush=True)
        return 0
    except Exception as exc:
        report.update(status="failed", stage=report.data["stage"], error_type=type(exc).__name__,
                      error=str(exc), output_path=None, real_inference_verified=False,
                      **(sampler.result() if sampler else {}))
        traceback.print_exc()
        print(json.dumps(report.data), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

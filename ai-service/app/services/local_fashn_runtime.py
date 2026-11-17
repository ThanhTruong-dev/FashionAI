"""Isolated background runner for locally installed FASHN VTON 1.5.

This module imports no ML packages and never installs or downloads assets. Each
job runs in a separate interpreter so its model memory is released on exit.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from importlib.machinery import PathFinder
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
import time
from typing import Any
from uuid import uuid4

SERVICE_ROOT = Path(__file__).resolve().parents[2]
WORKER_SCRIPT = SERVICE_ROOT / "experiments" / "local_fashn_cpu" / "run_local.py"
CATEGORY_MAP = {"upper": "tops", "lower": "bottoms", "dress": "one-pieces",
                "tops": "tops", "bottoms": "bottoms", "one-pieces": "one-pieces"}


def _default_python() -> Path:
    local = SERVICE_ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return local if local.is_file() else Path(sys.executable)


@dataclass(frozen=True)
class LocalFashnConfig:
    python: Path = field(default_factory=_default_python)
    source_dir: Path = SERVICE_ROOT / "runtime" / "fashn_cpu" / "source"
    packages_dir: Path = SERVICE_ROOT / "runtime" / "fashn_cpu" / "packages"
    weights_dir: Path = SERVICE_ROOT / "models" / "fashn_vton_1_5"
    hf_home: Path = SERVICE_ROOT / "models" / "fashn_vton_1_5" / "hf-cache"
    jobs_dir: Path = SERVICE_ROOT / "uploads" / "local_fashn_jobs"
    threads: int = 4
    dynamic_int8: bool = False
    min_available_memory_gib: float = 6.0

    def __post_init__(self) -> None:
        if not 1 <= self.threads <= 64:
            raise ValueError("threads must be between 1 and 64")
        if not 0 <= self.min_available_memory_gib <= 1024:
            raise ValueError("min_available_memory_gib must be between 0 and 1024")
        for name in ("python", "source_dir", "packages_dir", "weights_dir", "hf_home", "jobs_dir"):
            object.__setattr__(self, name, Path(getattr(self, name)).resolve())

    @classmethod
    def from_env(cls) -> "LocalFashnConfig":
        defaults = cls()
        paths = {name: Path(os.environ.get("LOCAL_FASHN_" + name.upper(), str(getattr(defaults, name))))
                 for name in ("python", "source_dir", "packages_dir", "weights_dir", "hf_home", "jobs_dir")}
        return cls(**paths, threads=int(os.environ.get("LOCAL_FASHN_THREADS", "4")),
                   dynamic_int8=os.environ.get("LOCAL_FASHN_DYNAMIC_INT8", "0").lower() in {"1", "true", "yes"},
                   min_available_memory_gib=float(os.environ.get("LOCAL_FASHN_MIN_AVAILABLE_MEMORY_GIB", "6")))


class LocalFashnBusyError(RuntimeError):
    """A generation is already using this runtime's model memory."""


class LocalFashnRuntime:
    """Start one subprocess at a time; poll or await its generated image.

    Keep one instance in the hosting process. The API owns authorization and
    validation of the input image paths before passing them to this adapter.
    """

    def __init__(self, config: LocalFashnConfig | None = None):
        self.config = config or LocalFashnConfig.from_env()
        self._lock = Lock()
        self._processes: dict[str, subprocess.Popen] = {}

    def readiness(self) -> dict[str, Any]:
        import psutil
        c = self.config
        required = [c.python, WORKER_SCRIPT, c.source_dir / "src/fashn_vton/pipeline.py"]
        weight_sizes = {c.weights_dir / "model.safetensors": 1943668048,
                        c.weights_dir / "dwpose/yolox_l.onnx": 216746733,
                        c.weights_dir / "dwpose/dw-ll_ucoco_384.onnx": 134399116}
        missing = [str(path) for path in required + list(weight_sizes) if not path.is_file()]
        invalid = [str(path) for path, size in weight_sizes.items()
                   if path.is_file() and path.stat().st_size != size]
        parser_root = c.hf_home / "hub/models--fashn-ai--fashn-human-parser/snapshots"
        parser_cached = any(all((snapshot / name).is_file() and (snapshot / name).stat().st_size > 0
                                for name in ("model.safetensors", "config.json", "preprocessor_config.json"))
                            and (snapshot / "model.safetensors").stat().st_size == 256146352
                            for snapshot in parser_root.glob("*"))
        if not parser_cached:
            missing.append(str(parser_root / "*/{model.safetensors,config.json,preprocessor_config.json}"))
        search_paths = [str(c.source_dir / "src"), str(c.packages_dir), *sys.path]
        dependencies = ("torch", "torchvision", "PIL", "numpy", "cv2", "safetensors", "huggingface_hub",
                        "onnxruntime", "einops", "tqdm", "matplotlib", "transformers", "fashn_human_parser")
        missing_deps = []
        for name in dependencies:
            spec = PathFinder.find_spec(name, search_paths)
            if spec is None or spec.origin is None:
                missing_deps.append(name)
        available = psutil.virtual_memory().available / 1024 ** 3
        with self._lock:
            busy = any(process.poll() is None for process in self._processes.values())
        return {"configured": not missing and not invalid and not missing_deps,
                "missing_assets": missing, "invalid_assets": invalid, "missing_dependencies": missing_deps,
                "model_id": "fashn-ai/fashn-vton-1.5", "device": "cpu", "network_access": False,
                "available_memory_gib": round(available, 3),
                "min_available_memory_gib": c.min_available_memory_gib,
                "memory_sufficient": available >= c.min_available_memory_gib, "busy": busy,
                "real_inference_verified": False}

    def start(self, *, person_path: str | Path, garment_path: str | Path,
              category: str, garment_photo_type: str = "flat-lay", steps: int = 20,
              seed: int = 42, guidance_scale: float = 1.5) -> dict[str, Any]:
        category = CATEGORY_MAP.get(category, "")
        if not category:
            raise ValueError("category must be upper/lower/dress or tops/bottoms/one-pieces")
        if garment_photo_type not in {"flat-lay", "model"}:
            raise ValueError("garment_photo_type must be flat-lay or model")
        if not isinstance(steps, int) or not 1 <= steps <= 100:
            raise ValueError("steps must be between 1 and 100")
        if not 0 <= guidance_scale <= 20:
            raise ValueError("guidance_scale must be between 0 and 20")
        person, garment = Path(person_path).resolve(), Path(garment_path).resolve()
        for path in (person, garment):
            if not path.is_file():
                raise FileNotFoundError(path)
        state = self.readiness()
        if not state["configured"]:
            raise FileNotFoundError("Local FASHN assets or dependencies are incomplete")
        with self._lock:
            if any(process.poll() is None for process in self._processes.values()):
                raise LocalFashnBusyError("A local FASHN generation is already running")
            job_id = uuid4().hex
            folder = self.config.jobs_dir / job_id
            folder.mkdir(parents=True, exist_ok=False)
            report, output = folder / "report.json", folder / "result.png"
            queued = {"job_id": job_id, "status": "queued", "stage": "starting",
                      "created_at": datetime.now(timezone.utc).isoformat(),
                      "model_id": "fashn-ai/fashn-vton-1.5", "device": "cpu", "steps": steps, "category": category,
                      "output_path": None, "real_inference_verified": False}
            report.write_text(json.dumps(queued, indent=2), encoding="utf-8")
            command = [str(self.config.python), "-u", str(WORKER_SCRIPT),
                       "--person", str(person), "--garment", str(garment), "--output", str(output),
                       "--report", str(report), "--job-id", job_id, "--category", category,
                       "--garment-photo-type", garment_photo_type, "--steps", str(steps),
                       "--seed", str(seed), "--guidance-scale", str(guidance_scale),
                       "--threads", str(self.config.threads),
                       "--min-available-memory-gib", str(self.config.min_available_memory_gib),
                       "--source-dir", str(self.config.source_dir),
                       "--packages-dir", str(self.config.packages_dir),
                       "--weights-dir", str(self.config.weights_dir), "--hf-home", str(self.config.hf_home)]
            if self.config.dynamic_int8:
                command.append("--dynamic-int8")
            env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                       HF_HOME=str(self.config.hf_home), HF_HUB_DISABLE_TELEMETRY="1",
                       PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
            try:
                with (folder / "worker.log").open("wb") as log:
                    process = subprocess.Popen(command, cwd=SERVICE_ROOT, env=env, stdout=log,
                                               stderr=subprocess.STDOUT,
                                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                self._processes[job_id] = process
            except OSError as exc:
                queued.update(status="failed", stage="starting", error_type=type(exc).__name__, error=str(exc))
                report.write_text(json.dumps(queued, indent=2), encoding="utf-8")
                raise
        return self.get(job_id)

    def get(self, job_id: str) -> dict[str, Any]:
        if len(job_id) != 32 or any(char not in "0123456789abcdef" for char in job_id):
            raise ValueError("Invalid local FASHN job id")
        folder = self.config.jobs_dir / job_id
        report = folder / "report.json"
        if not report.is_file():
            raise KeyError(job_id)
        data = json.loads(report.read_text(encoding="utf-8"))
        with self._lock:
            process = self._processes.get(job_id)
            returncode = process.poll() if process else None
        terminal = data.get("status") in {"succeeded", "failed", "cancelled"}
        if not terminal and ((process is not None and returncode is not None) or process is None):
            data.update(status="failed", stage="worker_exited", exit_code=returncode,
                        error="Local worker exited without a completed result" if process else
                        "Job is not attached to this runtime instance; inspect worker.log before retrying",
                        output_path=None, real_inference_verified=False)
        data["job_id"] = job_id
        data["log_path"] = str(folder / "worker.log")
        data["report_path"] = str(report)
        if data.get("started_at") and not terminal:
            data["elapsed_seconds"] = round(time.time() - float(data["started_at"]), 2)
        if data.get("status") == "succeeded" and not (folder / "result.png").is_file():
            data.update(status="failed", error="Generated output is missing", output_path=None,
                        real_inference_verified=False)
        return data

    def is_active(self, job_id: str) -> bool:
        """True only for a still-running worker owned by this runtime instance."""
        with self._lock:
            process = self._processes.get(job_id)
            return process is not None and process.poll() is None

    def cancel(self, job_id: str) -> dict[str, Any]:
        """Terminate only this instance's owned Popen; never trust persisted PIDs."""
        state = self.get(job_id)
        if state["status"] in {"succeeded", "failed", "cancelled"}:
            return state
        with self._lock:
            process = self._processes.get(job_id)
            if process is None:
                raise RuntimeError("The worker is not owned by this runtime")
            report = self.config.jobs_dir / job_id / "report.json"
            current = json.loads(report.read_text(encoding="utf-8"))
            if current.get("status") in {"succeeded", "failed", "cancelled"}:
                return current
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            current.update(status="cancelled", stage="cancelled", output_path=None,
                           real_inference_verified=False,
                           cancelled_at=datetime.now(timezone.utc).isoformat())
            if current.get("started_at"):
                current["elapsed_seconds"] = round(time.time() - current["started_at"], 3)
            temporary = report.with_suffix(".cancel.tmp")
            temporary.write_text(json.dumps(current, indent=2), encoding="utf-8")
            os.replace(temporary, report)
        return self.get(job_id)

    async def wait(self, job_id: str, *, poll_seconds: float = 1.0,
                   timeout_seconds: float | None = None) -> dict[str, Any]:
        """Await without blocking the host event loop; timeout leaves the job running."""
        started = time.monotonic()
        while True:
            state = await asyncio.to_thread(self.get, job_id)
            if state["status"] in {"succeeded", "failed", "cancelled"}:
                return state
            if timeout_seconds is not None and time.monotonic() - started >= timeout_seconds:
                raise TimeoutError("Local FASHN generation is still running")
            await asyncio.sleep(max(0.1, poll_seconds))

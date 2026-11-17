# Local FASHN CPU prototype

This worker invokes the official FASHN VTON 1.5 pipeline on local photos. It saves the returned generated image directly. No image compositing, source-image fallback, remote inference, or automatic downloads run in the worker. The model uses CPU float32 at its official 864 x 576 internal resolution and removes padding before saving.

## Layout

Paths below are relative to `ai-service/`:

- `runtime/fashn_cpu/source/src/fashn_vton/`: official inference source
- `runtime/fashn_cpu/packages/`: isolated extra Python packages
- `models/fashn_vton_1_5/model.safetensors`: try-on checkpoint
- `models/fashn_vton_1_5/dwpose/yolox_l.onnx`: person detector
- `models/fashn_vton_1_5/dwpose/dw-ll_ucoco_384.onnx`: pose estimator
- `models/fashn_vton_1_5/hf-cache/hub/models--fashn-ai--fashn-human-parser/`: complete Hugging Face parser cache, including its `refs/main` and snapshot

The four model weight files total approximately 2.55 GB on disk. CPU conversion makes the main model about 3.9 GB; loading it temporarily also retains the roughly 1.94 GB checkpoint. Other models and activations need additional memory. A four-step float32 smoke run completed in approximately nine minutes on the development machine; 20-step quality and int8 timing are evaluated separately.

## Separate provisioning step

The parent task provisions public source, dependencies and model weights. These commands are documentation, not actions performed by the worker. Run them from `ai-service/` only when preparing the runtime:

```powershell
.\.venv\Scripts\python.exe -m pip install --no-deps --target runtime/fashn_cpu/packages -r experiments/local_fashn_cpu/requirements-extra.txt
$env:PYTHONPATH = (Resolve-Path runtime/fashn_cpu/packages).Path
$env:HF_HOME = (Resolve-Path models/fashn_vton_1_5/hf-cache).Path
.\.venv\Scripts\python.exe runtime/fashn_cpu/source/scripts/download_weights.py --weights-dir models/fashn_vton_1_5
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('fashn-ai/fashn-human-parser', allow_patterns=['model.safetensors','config.json','preprocessor_config.json'])"
```

Do not install the official project with dependency resolution into the existing environment: its dependency list includes `onnxruntime-gpu`. This worker imports the source directly and reuses the existing CPU `onnxruntime`. The extra package versions are pinned; their complete import compatibility must be checked after provisioning.

## Offline preflight and smoke run

Run from `ai-service/`:

```powershell
.\.venv\Scripts\python.exe experiments/local_fashn_cpu/run_local.py --preflight-only --report experiments/local_fashn_cpu/preflight.json
.\.venv\Scripts\python.exe experiments/local_fashn_cpu/run_local.py --person <local-person-image> --garment <local-garment-image> --category tops --garment-photo-type flat-lay --steps 8 --threads 4 --output <output.png> --report <report.json>
```

Use `--steps 4` or `--steps 8` only to verify that real local inference completes. `--steps 20` is the official fast setting; the official default is 30. The eight-step smoke run does not establish production image quality.

The default preflight requires 6 GiB available physical RAM. It fails before loading the model if that threshold is unmet. `--min-available-memory-gib <number>` is an explicit operator configuration to permit a different threshold; lowering it can cause paging and does not reduce model memory. `--threads 8` is available for comparison with the default four threads. Guidance 1 does not avoid the official model's doubled guidance batch, and segmentation-free mode still uses the parser.

The worker applies EXIF orientation, leaves resizing and padding to the official pipeline, and records input/output dimensions. Reports include stage, elapsed time, model load time, inference time, sampled peak RSS, Windows process memory commit, output SHA-256 and whether genuine inference completed. The output is atomically saved only after the returned image passes decoding verification. Logs contain the official sampler progress.

All model resolution is offline. The worker sets Hugging Face offline flags and blocks Python socket connections before importing ML packages. No photo leaves the process.

## Background adapter

`app.services.local_fashn_runtime.LocalFashnRuntime` imports no ML dependencies and starts a dedicated worker interpreter. Keep one instance in the host service:

```python
runtime = LocalFashnRuntime()
job = runtime.start(person_path=person_path, garment_path=garment_path,
                    category="upper", steps=20)
state = runtime.get(job["job_id"])
completed = await runtime.wait(job["job_id"], timeout_seconds=3600)
```

`start()` returns immediately; jobs are persisted under `uploads/local_fashn_jobs/<job_id>/`. A second start while the existing worker runs raises `LocalFashnBusyError`. Async wait timeouts leave inference running. Finished jobs retain their image, report and worker log. The hosting API must enforce user authorization on inputs and job access. The authenticated host HTTP bridge below exposes this adapter.

Configuration is available through `LocalFashnConfig` or `LOCAL_FASHN_PYTHON`, `LOCAL_FASHN_SOURCE_DIR`, `LOCAL_FASHN_PACKAGES_DIR`, `LOCAL_FASHN_WEIGHTS_DIR`, `LOCAL_FASHN_HF_HOME`, `LOCAL_FASHN_JOBS_DIR`, `LOCAL_FASHN_THREADS` and `LOCAL_FASHN_MIN_AVAILABLE_MEMORY_GIB`.

## Official sources

- FASHN VTON 1.5: https://github.com/fashn-AI/fashn-vton-1.5
- Checkpoint: https://huggingface.co/fashn-ai/fashn-vton-1.5
- Pose checkpoints: https://huggingface.co/fashn-ai/DWPose
- Parser: https://github.com/fashn-AI/fashn-human-parser


## Authenticated local HTTP bridge

The host bridge reads `uploads/local_fashn_runtime.key` at startup and fails if the key is missing or shorter than 32 characters. Provision that file separately and keep its value out of logs. Every endpoint requires the `X-Local-Fashn-Key` header, including health/status. Start from `ai-service/`:

```powershell
$env:LOCAL_FASHN_MIN_AVAILABLE_MEMORY_GIB = "1.5"
.\.venv\Scripts\python.exe -m uvicorn experiments.local_fashn_cpu.server:app --host 0.0.0.0 --port 18001
```

The explicit RAM setting permits paging on this development machine. Defaults remain 6 GiB, four CPU threads and float32. The server has `GET /health`, `GET /status`, `POST /jobs`, `GET /jobs/{job_id}` and `DELETE /jobs/{job_id}`. Job submission requires multipart `person_image`, `garment_image` and category `upper`, `lower` or `dress`; `garment_name` is accepted as metadata. It always requests 20 steps. No external image URL is accepted. Status responses contain progress and messages; successful jobs contain a `TryOn2DResponse` result with the generated PNG encoded in base64. Internal filesystem paths and logs are excluded.

One owned worker can run at a time. A different request while it is busy returns HTTP 429. Cancellation terminates only the owned `Popen`, waits up to five seconds, and kills that same process if needed. It never terminates a process using a PID read from a persisted report.

### Exact-input cache

Canonical RGB PNG bytes, ordered person/garment hashes, category, 20 steps, seed 42, guidance 1.5, segmentation settings and quantization version determine the cache key. Entries under `uploads/local_fashn_cache/` point to local job IDs. An identical request can reuse a currently running job only when this server instance owns its process. Completed results are reused only when the report verifies genuine inference, settings match, the output is the job's generated PNG, and its SHA-256 matches the report. Failed or cancelled results are not reused. Repeated completed requests return the existing result without loading the model again.

For operator-only registration of a separately verified CLI run, copy its result PNG and successful report into `uploads/local_fashn_jobs/<32-character-job-id>/result.png` and `report.json`; update only the report's job ID and output path. Preserve its steps, seed, guidance, quantization and output hash. The helpers `canonical_png_bytes`, `content_cache_key`, and `write_cache_entry` in `server.py` calculate and persist the matching cache entry. Decode the exact source images with `decode_upload` before canonicalizing them, and pass the run's `dynamic_int8` setting. Registration has no public HTTP endpoint. A report from a four-step smoke run cannot satisfy the 20-step cache checks.

### Optional dynamic int8

`run_local.py --dynamic-int8` quantizes only `torch.nn.Linear` layers in memory using PyTorch's dynamic quantization. The engine is `x86` where supported, otherwise `onednn`; the installed CPU build uses oneDNN. Original checkpoint files remain unchanged. Reports record the actual mode/engine and input/model/output SHA-256 values. Enable this for the server with `LOCAL_FASHN_DYNAMIC_INT8=1` only after evaluating an actual generated result. The default is disabled. `LOCAL_FASHN_THREADS=8` is available for a measured comparison.

Run the isolated server and cache tests without model inference:

```powershell
.\.venv\Scripts\python.exe -m unittest experiments.local_fashn_cpu.test_server -v
```


**Local validation 15/11/2026:** the oneDNN dynamic-int8 20-step sample produced severe visible noise and was rejected. Keep dynamic int8 disabled; it is an experimental switch, not the validated default. A successful process/PNG decode alone does not establish visual quality.

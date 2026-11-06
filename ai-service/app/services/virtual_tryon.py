"""Offline research CatVTON adapter. Never substitutes overlays or source images."""
from io import BytesIO
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock

import numpy as np

from app.services.analyze_recommend_service import ROOT, UploadInputError, temporary_workspace

CONFIG = ROOT/'models/virtual_tryon/deployment.json'
DEPENDENCIES = ('diffusers', 'transformers', 'accelerate', 'safetensors', 'huggingface_hub')


class TryOnUnavailable(RuntimeError):
    def __init__(self, readiness):
        super().__init__('Virtual try-on runtime is not ready')
        self.readiness = readiness


def local_path(value):
    path = (ROOT/value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('VTO assets must stay inside ai-service')
    return path


def readiness(config_path=CONFIG):
    import torch
    blockers = []
    missing = [name for name in DEPENDENCIES if importlib.util.find_spec(name) is None]
    if missing:
        blockers.append('missing_vto_dependencies')
    cuda = torch.cuda.is_available()
    vram = round(torch.cuda.get_device_properties(0).total_memory/1024**3, 2) if cuda else None
    if not cuda:
        blockers.append('cuda_runtime_unavailable')
    elif vram < 8:
        blockers.append('gpu_below_8gib_experiment_budget')
    if not config_path.is_file():
        blockers.extend(['model_assets_not_configured', 'license_review_missing'])
    else:
        try:
            config = json.loads(config_path.read_text(encoding='utf-8'))
            if config.get('model_id') != 'catvton_sd15' or config.get('usage') != 'noncommercial_research':
                blockers.append('unsupported_model_or_usage_scope')
            review = config.get('license_review', {})
            if review.get('approved') is not True or not review.get('reviewed_by'):
                blockers.append('license_review_missing')
            else:
                from training.recommendation_v1.pipeline import digest, timestamp
                timestamp(review['reviewed_at'])
                if digest(local_path(review['evidence_path'])) != review['evidence_sha256']:
                    blockers.append('license_evidence_changed')
            for key in ('repo_dir', 'base_model_dir', 'attention_dir', 'hf_cache_dir'):
                if not local_path(config[key]).is_dir():
                    blockers.append('missing_'+key)
            repo = local_path(config['repo_dir'])
            if not (repo/'model/pipeline.py').is_file() or not (repo/'utils.py').is_file():
                blockers.append('official_pipeline_code_missing')
            base = local_path(config['base_model_dir'])
            if not all((base/name).is_dir() for name in ('scheduler','unet','safety_checker','feature_extractor')):
                blockers.append('base_inpainting_components_missing')
            if not any(local_path(config['attention_dir']).glob('mix-48k-1024/attention/*')):
                blockers.append('catvton_attention_weights_missing')
            if not any(local_path(config['hf_cache_dir']).glob('models--stabilityai--sd-vae-ft-mse/snapshots/*/config.json')):
                blockers.append('offline_sd_vae_cache_missing')
            # Pin all runtime source and weights with operator-supplied hashes.
            hashes = config.get('asset_sha256', {})
            if not hashes:
                blockers.append('asset_hash_manifest_missing')
            else:
                from training.recommendation_v1.pipeline import digest
                required = {p.resolve() for key in ('repo_dir', 'base_model_dir', 'attention_dir', 'hf_cache_dir')
                            for p in local_path(config[key]).rglob('*') if p.is_file()
                            and '__pycache__' not in str(p) and '.git' not in p.parts}
                declared = {local_path(name) for name in hashes}
                if not required or not required <= declared:
                    blockers.append('asset_hash_manifest_incomplete')
                elif any(digest(local_path(name)) != expected for name, expected in hashes.items()):
                    blockers.append('asset_checksum_mismatch')
        except (ValueError, KeyError, TypeError, OSError):
            blockers.append('invalid_vto_configuration')
    return dict(status='blocked' if blockers else 'configured_unverified',
                model_id='catvton_sd15', available=not blockers, blockers=sorted(set(blockers)),
                missing_dependencies=missing, cuda_available=cuda, gpu_vram_gib=vram,
                usage_scope='noncommercial_research', real_inference_verified=False,
                garment_mask_required=True,
                warnings=['Generated previews do not predict physical fit or garment size.',
                          'CatVTON CC BY-NC-SA 4.0 is not a commercial deployment authorization.'])


def validate_mask(person, mask):
    if person.size != mask.size:
        raise UploadInputError(422, 'mask_size_mismatch', 'Mask must match EXIF-corrected person image size')
    array = np.asarray(mask.convert('RGB'))
    if not np.all(array[:, :, 0] == array[:, :, 1]) or not np.all(array[:, :, 1] == array[:, :, 2]) or not np.isin(array, (0, 255)).all():
        raise UploadInputError(422, 'invalid_garment_mask', 'Mask must be opaque black/white; white marks garment replacement region')
    coverage = float((array[:, :, 0] == 255).mean())
    if not 0 < coverage < 1:
        raise UploadInputError(422, 'invalid_garment_mask', 'Mask must contain both black preserved and white replacement pixels')
    return coverage


class VirtualTryOnService:
    def __init__(self, config_path=CONFIG):
        self.config_path = config_path
        self.lock = Lock()

    def generate(self, person, garment, mask, seed, steps):
        validate_mask(person, mask)
        state = readiness(self.config_path)
        if not state['available']:
            raise TryOnUnavailable(state)
        # One GPU job at a time. Reject overload instead of keeping user photos
        # queued without bounds. Separate process avoids polluting the ML env.
        if not self.lock.acquire(blocking=False):
            raise UploadInputError(429, 'try_on_busy', 'One try-on is running; retry later')
        try:
            with temporary_workspace(ROOT/'uploads/virtual_tryon') as folder:
                person.save(folder/'person.png')
                garment.save(folder/'garment.png')
                mask.convert('L').save(folder/'mask.png')
                env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1',
                           HF_HUB_DISABLE_TELEMETRY='1', PYTHONDONTWRITEBYTECODE='1')
                worker_log = folder/'worker.log'
                try:
                    with worker_log.open('w', encoding='utf-8') as log:
                        result = subprocess.run([sys.executable, '-X', 'utf8', '-B',
                            str(ROOT/'experiments/virtual_tryon_v1/worker.py'), '--config', str(self.config_path),
                            '--folder', str(folder), '--seed', str(seed), '--steps', str(steps)],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                except subprocess.TimeoutExpired as exc:
                    raise UploadInputError(504, 'try_on_timeout', 'Try-on exceeded 240 seconds') from exc
                if result.returncode != 0 or not (folder/'output.png').is_file():
                    import logging
                    logging.getLogger(__name__).error('VTO worker failed: %s', worker_log.read_text(encoding='utf-8')[-4000:])
                    raise RuntimeError('Try-on worker failed')
                from app.utils.image_utils import load_image
                with load_image(folder/'output.png') as image:
                    if image.size != (768, 1024):
                        raise RuntimeError('Unexpected try-on output dimensions')
                    buffer = BytesIO()
                    image.save(buffer, format='PNG')
                return buffer.getvalue()
        finally:
            self.lock.release()

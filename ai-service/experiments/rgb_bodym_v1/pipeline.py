"""Experimental RGB -> unchanged YOLO modules -> BodyM preprocessing -> ratios.

No training, shape labels, RGB accuracy claims or calibration coverage guarantees.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image, ImageDraw
import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import draw_pose, load_image
from training.bodym_ratio_baseline_v1.data import letterbox_tensor
from training.bodym_ratio_baseline_v1.model import build_regressor

MODEL_DIR = SERVICE_ROOT / 'models/bodym_ratio_baseline/mobilenetv3_small_v1'
DEFAULT_OUTPUT = SERVICE_ROOT / 'uploads/rgb_bodym_results'
TARGETS = ('waist_hip', 'chest_hip')
LOG_TARGETS = ['log(waist/hip)', 'log(chest/hip)']
MEAN = [.485, .456, .406]
STD = [.229, .224, .225]


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def prepare_silhouette(mask, image_size, output):
    """Keep native frame, never crop, align anatomy, fill holes or invent pixels."""
    a = np.asarray(mask)
    width, height = image_size
    if (a.shape != (height, width) or (not np.issubdtype(a.dtype,np.number) and a.dtype!=bool) or not np.isfinite(a).all()
            or not np.isin(a, [0, 1]).all() or not a.any()):
        raise ValueError('Mask must be nonempty binary and aligned with the EXIF-corrected image')
    native = Path(output) / 'person_mask_native.png'
    Image.fromarray(a.astype(np.uint8) * 255).save(native)
    # Exact same function used by BodyMRatioDataset during baseline training.
    tensor = letterbox_tensor(native, flip=False, size=256)
    preview = torch.round((tensor[0] * STD[0] + MEAN[0]) * 255).clamp(0, 255).to(torch.uint8).numpy()
    Image.fromarray(preview).save(Path(output) / 'silhouette_256.png')
    np.save(Path(output) / 'mobilenet_input_normalized.npy', tensor.numpy(), allow_pickle=False)
    scale = 256 / max(image_size)
    resized = [round(width*scale), round(height*scale)]
    return tensor, {'source_size_wh': [width, height], 'native_mask_values': [0,255],
                    'foreground': 'white person INCLUDING visible clothing/hair', 'background': 'black',
                    'training_function': 'training.bodym_ratio_baseline_v1.data.letterbox_tensor',
                    'resize_interpolation': 'PIL NEAREST', 'resized_wh': resized,
                    'padding_left_top': [(256-resized[0])//2, (256-resized[1])//2],
                    'output_shape_chw': [3,256,256], 'grayscale_repeated_channels': 3,
                    'division_by': 255, 'normalization_mean': MEAN, 'normalization_std': STD,
                    'flip': False, 'stretch_crop_recenter_hole_filling': False,
                    'tensor_sha256': hashlib.sha256(tensor.numpy().tobytes()).hexdigest()}


class BodyMRatioPredictor:
    """Read-only best checkpoint, fit scaler and optional SAME-model calibration."""
    def __init__(self, model_dir=MODEL_DIR):
        self.root = Path(model_dir).resolve()
        self.path = self.root / 'best.pt'
        locked = read_json(self.root / 'model_selection_locked.json')
        if digest(self.path) != locked['checkpoint_sha256']:
            raise ValueError('Checkpoint does not match locked baseline; stop')
        checkpoint = torch.load(self.path, map_location='cpu', weights_only=True)
        if (checkpoint.get('targets') != LOG_TARGETS or checkpoint.get('input_fields') != ['image']
                or checkpoint.get('metadata_model_inputs') or checkpoint.get('input_size') != 256):
            raise ValueError('Unsupported regression checkpoint contract')
        self.scaler = checkpoint['target_scaler']
        if self.scaler != read_json(self.root / 'target_scaler.json'):
            raise ValueError('Checkpoint target scaler mismatch')
        training_environment = read_json(self.root / 'environment.json')
        if digest(Path(letterbox_tensor.__code__.co_filename)) != training_environment['source_code_hashes']['data.py']:
            raise ValueError('Training preprocessing source has changed; review compatibility before inference')
        mean, std = np.asarray(self.scaler['mean']), np.asarray(self.scaler['std'])
        if mean.shape != (2,) or std.shape != (2,) or not np.isfinite(mean).all() or not np.isfinite(std).all() or not (std>0).all():
            raise ValueError('Invalid fit target scaler')
        self.model = build_regressor().to('cpu')
        self.model.load_state_dict(checkpoint['model_state_dict'], strict=True)
        self.model.eval()
        self.model.requires_grad_(False)
        self.calibration, self.calibration_warning = None, None
        calibration_path = self.root / 'calibration_intervals.json'
        if calibration_path.is_file():
            cal = read_json(calibration_path)
            q = np.asarray(cal['thresholds']['absolute_error_quantiles'], dtype=np.float64)
            if (q.shape != (2,) or not np.isfinite(q).all() or not (q>=0).all()
                    or cal['calibration_used_to_select_or_modify_model']
                    or cal['thresholds']['scope'] != 'separate marginal intervals, not simultaneous 90% coverage of both targets'):
                raise ValueError('Incompatible baseline calibration')
            self.calibration = {'half_widths':q.tolist(), 'source':str(calibration_path),
                                'source_sha256':digest(calibration_path), 'nominal_coverage_on_source':cal['thresholds']['nominal_marginal_coverage']}
        else:
            self.calibration_warning = 'Không có calibration tương thích; không trả khoảng dự đoán.'
        self.metadata = {'checkpoint':str(self.path), 'checkpoint_sha256':digest(self.path),
                         'architecture':'MobileNetV3-Small, unchanged trained baseline', 'device':'cpu',
                         'targets':LOG_TARGETS, 'model_inputs':['image'], 'metadata_inputs':[],
                         'source_domain':'BodyM silhouette', 'rgb_accuracy_validated':False}

    @torch.inference_mode()
    def predict(self, tensor):
        if tuple(tensor.shape) != (3,256,256) or tensor.dtype != torch.float32 or not torch.isfinite(tensor).all():
            raise ValueError('Expected finite float32 normalized 3x256x256 silhouette')
        standardized = self.model(tensor.unsqueeze(0)).numpy()[0].astype(np.float64)
        log_ratios = standardized * np.asarray(self.scaler['std']) + np.asarray(self.scaler['mean'])
        ratios = np.exp(log_ratios)
        if not np.isfinite(ratios).all() or not (ratios>0).all():
            raise ValueError('Nonfinite or nonpositive regression output')
        intervals = None
        if self.calibration is not None:
            q = np.asarray(self.calibration['half_widths'])
            intervals = {'values':{name:{'lower':float(max(0.,ratios[i]-q[i])), 'upper':float(ratios[i]+q[i]),
                                                'half_width':float(q[i])} for i,name in enumerate(TARGETS)},
                         'status':'source_BodyM_intervals_extrapolated_to_RGB_NOT_RGB_calibrated',
                         'coverage_guaranteed_for_rgb':False, 'rgb_coverage':'unknown',
                         'nominal_source_marginal_coverage':self.calibration['nominal_coverage_on_source'],
                         'source':self.calibration['source'], 'source_sha256':self.calibration['source_sha256'],
                         'warning':'Khoảng từ BodyM chỉ để tham khảo trong thử nghiệm; không bảo đảm độ phủ trên RGB hoặc đồng thời hai tỷ lệ.'}
        return {'ratios':dict(zip(TARGETS,map(float,ratios))), 'predicted_log_ratios':log_ratios.tolist(),
                'standardized_outputs':standardized.tolist(), 'intervals':intervals,
                'meaning':'model-predicted circumference ratios, not observed pixel-width ratios or real cm measurements',
                'model':self.metadata, 'calibration_warning':self.calibration_warning}


def mask_summary(mask):
    a = np.asarray(mask, dtype=bool)
    ys,xs = np.nonzero(a)
    if not len(xs):
        raise ValueError('Empty mask')
    height,width = a.shape
    return {'size_wh':[width,height], 'mode':'L', 'values':[0,255], 'frame_aspect':width/height,
            'bbox_xywh':[int(xs.min()),int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)],
            'person_height_over_frame':float((ys.max()-ys.min()+1)/height),
            'foreground_area_over_frame':float(a.mean()),
            'minimum_frame_margin_fraction':float(min(xs.min()/width,ys.min()/height,(width-1-xs.max())/width,(height-1-ys.max())/height))}


def bodym_format_comparison(mask, output, limit=8):
    """Read ONLY first fixed fit examples; format comparison, no threshold tuning."""
    records = []
    with (MODEL_DIR/'manifest_locked.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            r = json.loads(line)
            if r['source_split']=='train' and r['split_role']=='fit':
                records.append(r)
                if len(records)==limit:
                    break
    samples = []
    contact = Image.new('RGB',(9*150,270),'#e8edf3')
    draw = ImageDraw.Draw(contact)
    paths = [Path(output)/'silhouette_256.png']
    for r in records:
        if not r['image_path'].startswith('datasets/bodym_full_v1/images/train/mask/'):
            raise ValueError('Comparison must use released source train/mask only')
        path = SERVICE_ROOT/r['image_path']
        with Image.open(path) as im:
            a = np.asarray(im.convert('L'))
            samples.append({'subject_key':r['subject_key'], 'split_role':'fit', 'source_split':'train',
                            'path':r['image_path'], 'pixel_values_observed':np.unique(a).tolist(),
                            **mask_summary(a>0)})
        t = letterbox_tensor(path)
        preview = torch.round((t[0]*STD[0]+MEAN[0])*255).clamp(0,255).to(torch.uint8).numpy()
        preview_path = Path(output)/f'bodym_fit_reference_{len(samples):02d}.png'
        Image.fromarray(preview).save(preview_path)
        paths.append(preview_path)
    for i,path in enumerate(paths):
        with Image.open(path) as im:
            thumb=im.convert('RGB');thumb.thumbnail((145,220))
            contact.paste(thumb,(i*150+(150-thumb.width)//2,30))
        draw.text((i*150+6,8),'RGB -> YOLO' if i==0 else f'BodyM fit {i}',fill='black')
    contact.save(Path(output)/'silhouette_comparison.jpg',quality=95)
    result = {'rgb_yolo':mask_summary(mask), 'bodym_fixed_fit_examples':samples,
              'comparison_scope':'format and framing only, not measured RGB prediction accuracy',
              'preprocessing_function_identical':True, 'testA_testB_used':False,
              'crop_or_warp_to_force_match':False,
              'domain_differences':[
                  'YOLO sees clothes/hair/accessories and may omit or merge body parts; mask is not an anatomical outline.',
                  'BodyM binary silhouette sources, camera semantics and clothing are not fully equivalent to arbitrary RGB photos.',
                  'Source BodyM frames are 720x960; arbitrary RGB aspect/framing changes occupied area and padding after the same letterbox.',
                  'Arms, legs, camera pitch, perspective and foreshortening can differ from the accepted BodyM poses.',
                  'Same 0/255 pixels and normalization do not establish a matched distribution or accurate circumference prediction.'
              ]}
    write_json(Path(output)/'format_comparison.json',result)
    return result


def save_segmentation_overlay(image, mask, path):
    pixels=np.asarray(image).copy()
    if mask is not None:
        a=np.asarray(mask,dtype=bool)
        pixels[a]=(pixels[a]*.65+np.array([20,210,235])*.35).astype(np.uint8)
        contours,_=cv2.findContours(a.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(pixels,contours,-1,(255,55,180),2)
    preview=Image.fromarray(pixels)
    if mask is None:
        draw=ImageDraw.Draw(preview)
        draw.rectangle((0,0,preview.width,32),fill='black')
        draw.text((4,8),'No unique person mask selected',fill='white')
    preview.save(path)


def run_pipeline(image_path, *, output_root=DEFAULT_OUTPUT, view='unknown', clothing='unknown',
                 analyzer=None, predictor_factory=BodyMRatioPredictor, compare_bodym=True):
    source=Path(image_path).expanduser().resolve()
    root=Path(output_root).expanduser().resolve()
    if not root.is_relative_to(SERVICE_ROOT):
        raise ValueError('Outputs must stay under ai-service')
    image=load_image(source)
    now=datetime.now(timezone.utc)
    folder=root/f'{source.stem[:50]}_{now:%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(source,folder/('source_original'+source.suffix.lower()))
    image.save(folder/'rgb_exif_corrected.png')
    analyzer=analyzer if analyzer is not None else BodyOutlineAnalyzer()
    quality,mask=analyzer.analyze(image,view=view,clothing=clothing)
    # Preserve every existing gate, including explicit view/clothing declarations.
    # No caller can request inference on a rejected image.
    report={'schema_version':1,'stage':'experimental_RGB_to_BodyM_ratios','created_at_utc':now.isoformat(),
            'source':str(source),'status':'cannot_estimate','quality_status':quality['status'],
            'reasons':quality['reasons'],'warnings':quality.get('warnings',[]),
            'capture_declarations':quality['capture_declarations'],
            'body_shape':None,'body_measurements_cm':None,'ratios':None,'intervals':None,
            'mobilenet_invoked':False,'silhouette_created':False,'silhouette_fed_to_model':False,
            'quality':quality,'preprocessing':None,'prediction':None,'format_comparison':None,
            'limitations':[
                'Research pipeline only: RGB predictions have not been evaluated against true measurements.',
                'Quality gates are unvalidated engineering heuristics, not proof of correct silhouette or full-body/front view.',
                'View/fitted clothing are operator declarations; models cannot reliably verify them.',
                'BodyM calibration has no established coverage on RGB images.',
                'No body-shape classification or website/API integration.'
            ]}
    draw_pose(image,quality['pose']).save(folder/'pose.png')
    valid_mask=mask is not None and np.asarray(mask).shape==(image.height,image.width)
    overlay_mask=None
    if valid_mask:
        a=np.asarray(mask)
        if ((np.issubdtype(a.dtype,np.number) or a.dtype==bool) and np.isfinite(a).all() and np.isin(a,[0,1]).all()):
            overlay_mask=a.astype(bool)
    save_segmentation_overlay(image,overlay_mask,folder/'segmentation.png')
    if valid_mask:
        try:
            tensor,preprocessing=prepare_silhouette(mask,image.size,folder)
        except ValueError:
            if not any(r['code']=='segmentation_mask_invalid' for r in report['reasons']):
                report['reasons'].append({'code':'segmentation_mask_invalid','message':'Không tạo được silhouette nhị phân hợp lệ.'})
        else:
            report['silhouette_created']=True
            report['preprocessing']=preprocessing
            if compare_bodym:
                report['format_comparison']=bodym_format_comparison(mask,folder)
            if quality['status']=='estimated_visible_outline' and not report['reasons']:
                predictor=predictor_factory()
                prediction=predictor.predict(tensor)
                report.update(status='experimental_prediction',mobilenet_invoked=True,silhouette_fed_to_model=True,
                              prediction=prediction,ratios=prediction['ratios'],intervals=prediction['intervals'])
    elif quality['status']=='estimated_visible_outline':
        report['reasons'].append({'code':'segmentation_mask_invalid','message':'Mask không khớp kích thước ảnh.'})
    report['outputs']={name:str(folder/name) for name in ['rgb_exif_corrected.png','pose.png','segmentation.png','result.json']}
    if report['silhouette_created']:
        report['outputs'].update({name:str(folder/name) for name in ['person_mask_native.png','silhouette_256.png','mobilenet_input_normalized.npy']})
        report['preprocessing']['candidate_only_not_fed_when_rejected']=not report['mobilenet_invoked']
    write_json(folder/'result.json',report)
    return report,folder

"""Locked BodyM silhouette-only research baseline. Never reads testA/testB images."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import shutil
import sys
import time

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
import torchvision

from data import BASE, BodyMRatioDataset, fit_target_scaler, read_rows
from metrics import TARGETS, regression_metrics, conformal_thresholds, interval_audit
from model import build_regressor, pretrained_path

HERE = Path(__file__).resolve().parent
PREFLIGHT = HERE / 'preflight_v2'
DEFAULT_OUT = BASE / 'models/bodym_ratio_baseline/mobilenetv3_small_v1'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def original_ratios(prediction, scaler):
    return np.exp(np.asarray(prediction, dtype=np.float64) * np.asarray(scaler['std']) + np.asarray(scaler['mean']))


def verify_and_lock(out, config):
    """Verify frozen paths/splits/checksums; do not rerun the image preflight."""
    manifest = PREFLIGHT / 'baseline_manifest.jsonl'
    release = read(PREFLIGHT / 'baseline_release.json')
    if sha(manifest) != release['manifest_sha256']:
        raise ValueError('Cohort changed since release; stop without changing data')
    rows = read_rows(manifest)
    if len(rows) != 1758 or Counter(r['split_role'] for r in rows) != {'fit':1404, 'validation':179, 'calibration':175}:
        raise ValueError('Unexpected split counts')
    if len({r['subject_id'] for r in rows}) != len(rows):
        raise ValueError('Subject leakage or repeated subject')
    source = {r['key']:r for r in read_rows(BASE / 'datasets/bodym_full_v1/image_manifest.jsonl') if r['source_split']=='train'}
    roles = read(BASE / 'analysis/bodym_ratio_study_v1/results/subject_split_proposal.json')['roles']
    expected_role = {key:role for role, keys in roles.items() for key in keys}
    content_roles = defaultdict(set)
    snapshot = read(PREFLIGHT / 'protected_inputs_before.json')
    snapshot.update({str(p.relative_to(BASE)).replace('\\','/'):sha(p) for p in PREFLIGHT.iterdir() if p.is_file()})
    snapshot.update({str(p.relative_to(BASE)).replace('\\','/'):sha(p) for p in HERE.glob('*.py')})
    snapshot[str((HERE/'train_config_v1.json').relative_to(BASE)).replace('\\','/')] = sha(HERE/'train_config_v1.json')
    snapshot[str(pretrained_path().relative_to(BASE)).replace('\\','/')] = sha(pretrained_path())
    all_existing = read(PREFLIGHT / 'protected_inputs_before.json')
    changed = [name for name, checksum in all_existing.items() if sha(BASE/name) != checksum]
    if changed:
        raise ValueError('Protected source changed since preflight: '+str(changed))
    for row in rows:
        if row['split_role'] != expected_role[row['subject_key']] or row['source_split'] != 'train':
            raise ValueError('Subject role or source split changed')
        if row['hard_holds'] or not row['filter_pass'] or row['boundary_review_flags']:
            raise ValueError('Review/held subject in released cohort')
        if row['source_variant']!='mask' or row['metadata_model_inputs']:
            raise ValueError('Wrong input variant or tabular features')
        path = (BASE/row['image_path']).resolve()
        if not path.is_relative_to(BASE/'datasets/bodym_full_v1/images/train/mask') or not path.is_file():
            raise ValueError('Invalid image path')
        src = source[row['key']]
        if src['subject_key'] != row['subject_key'] or sha(path) != src['sha256']:
            raise ValueError('Image linkage or checksum mismatch')
        content_roles[src['decoded_pixels_sha256']].add(row['split_role'])
        snapshot[str(path.relative_to(BASE)).replace('\\','/')] = src['sha256']
        m = row['target_measurements_cm']
        values = [float(m[name]) for name in ('waist','chest','hip')]
        if not all(math.isfinite(v) and v>0 for v in values):
            raise ValueError('Invalid target; do not fix source automatically')
        expected = [math.log(values[0]/values[2]),math.log(values[1]/values[2])]
        if not np.allclose(expected,row['targets_log'],rtol=0,atol=1e-12):
            raise ValueError('Target derivation mismatch')
    if any(len(x)>1 for x in content_roles.values()):
        raise ValueError('Identical selected image content crosses subject roles')
    scaler = fit_target_scaler(rows)
    if scaler != read(PREFLIGHT/'core_target_scaler_fit_only.json'):
        raise ValueError('Fit-only target scaler changed')
    fit_targets = np.exp(np.asarray([r['targets_log'] for r in rows if r['split_role']=='fit']))
    median = np.median(fit_targets,axis=0)
    calibration_keys = sorted(r['subject_key'] for r in rows if r['split_role']=='calibration')
    random.Random(config['calibration_seed']).shuffle(calibration_keys)
    split = {'source':'frozen preflight_v2 cohort; source train only', 'manifest_sha256':sha(manifest),
             'roles':{role:sorted(r['subject_key'] for r in rows if r['split_role']==role) for role in ('fit','validation','calibration')},
             'calibration_subroles':{'interval_fit':calibration_keys[:config['calibration_fit_subjects']],
                                     'coverage_audit':calibration_keys[config['calibration_fit_subjects']:]},
             'testA_testB_accessed':False, 'model_inputs':['image'], 'metadata_inputs':[]}
    if len(split['calibration_subroles']['coverage_audit']) != config['calibration_audit_subjects']:
        raise ValueError('Calibration subrole count mismatch')
    write_json(out/'split_lock.json',split)
    write_json(out/'protected_inputs_before.json',snapshot)
    write_json(out/'target_scaler.json',scaler)
    write_json(out/'train_median_baseline.json',{'ratios':list(TARGETS),'medians':median.tolist(),'fitted_subjects':1404,'fitted_role':'fit'})
    shutil.copyfile(manifest,out/'manifest_locked.jsonl')
    write_json(out/'input_verification.json',{'passed':True,'subjects':1758,'counts':dict(Counter(r['split_role'] for r in rows)),
               'subject_roles_preserved':True,'selected_image_checksums_verified':1758,'source_preflight_not_rerun':True,
               'testA_testB_images_opened':0,'protected_files':len(snapshot),'manifest_sha256':sha(manifest)})
    return manifest, release, rows, scaler, median, split, snapshot


def configure_stage(model, stage, config):
    for param in model.parameters():
        param.requires_grad_(False)
    for param in model.classifier.parameters():
        param.requires_grad_(True)
    groups = []
    if stage == 'partial_backbone':
        for block in model.features[config['partial_backbone_start_index']:]:
            for param in block.parameters():
                param.requires_grad_(True)
        groups.append({'params':[p for p in model.features.parameters() if p.requires_grad],
                       'lr':config['backbone_learning_rate']})
    groups.append({'params':list(model.classifier.parameters()),
                   'lr':config['head_learning_rate'] if stage=='head' else config['finetune_head_learning_rate']})
    return torch.optim.AdamW(groups,weight_decay=config['weight_decay'])


def training_mode(model):
    model.train()
    # BatchNorm running statistics remain ImageNet values in both stages.
    for module in model.modules():
        if isinstance(module, nn.modules.batchnorm._BatchNorm):
            module.eval()


@torch.inference_mode()
def evaluate(model, loader, scaler):
    model.eval()
    targets, outputs, keys = [], [], []
    loss_sum = 0.
    for batch in loader:
        prediction = model(batch['image'])
        loss = nn.functional.huber_loss(prediction,batch['target'],delta=1.)
        if not torch.isfinite(prediction).all() or not torch.isfinite(loss):
            raise RuntimeError('Nonfinite evaluation output; stop')
        loss_sum += float(loss) * len(prediction)
        targets.append(batch['target_log'].numpy())
        outputs.append(prediction.numpy())
        keys.extend(batch['subject_key'])
    actual, predicted = np.exp(np.concatenate(targets).astype(np.float64)), original_ratios(np.concatenate(outputs),scaler)
    return {'metrics':regression_metrics(actual,predicted),'loss':loss_sum/len(actual),
            'actual':actual,'predicted':predicted,'subject_keys':keys}


def save_predictions(path, result, rows, median, subroles=None, intervals=None):
    lookup = {r['subject_key']:r for r in rows}
    fields = ['subject_key','subject_id','split_role','calibration_subrole','image_path']
    for name in TARGETS:
        fields.extend([name+'_actual',name+'_predicted',name+'_error',name+'_median_baseline'])
        if intervals is not None:
            fields.extend([name+'_interval_lower',name+'_interval_upper',name+'_covered'])
    with path.open('x',encoding='utf-8',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        for i,key in enumerate(result['subject_keys']):
            src = lookup[key]
            row = {name:src[name] for name in ('subject_key','subject_id','split_role','image_path')}
            row['calibration_subrole'] = subroles[key] if subroles else ''
            for j,name in enumerate(TARGETS):
                row.update({name+'_actual':float(result['actual'][i,j]),name+'_predicted':float(result['predicted'][i,j]),
                            name+'_error':float(result['predicted'][i,j]-result['actual'][i,j]),name+'_median_baseline':float(median[j])})
                if intervals is not None:
                    lower,upper,covered = intervals
                    row.update({name+'_interval_lower':float(lower[i,j]),name+'_interval_upper':float(upper[i,j]),name+'_covered':bool(covered[i,j])})
            writer.writerow(row)


def charts(out, history, validation):
    os.environ['MPLCONFIGDIR'] = str(out/'matplotlib_cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    epochs = [r['epoch'] for r in history]
    fig,axes = plt.subplots(1,2,figsize=(12,4))
    axes[0].plot(epochs,[r['train_loss'] for r in history],label='Train (augmentation)')
    axes[0].plot(epochs,[r['validation_loss'] for r in history],label='Validation')
    axes[0].set(ylabel='Huber loss on standardized log ratios',xlabel='Epoch')
    axes[1].plot(epochs,[r['validation_mae_waist_hip'] for r in history],label='Validation W/H')
    axes[1].plot(epochs,[r['validation_mae_chest_hip'] for r in history],label='Validation C/H')
    axes[1].plot(epochs,[r['train_mean_mae'] for r in history],label='Train mean (augmentation)',alpha=.65)
    axes[1].set(ylabel='MAE in original ratio units',xlabel='Epoch')
    for ax in axes:
        ax.axvline(5.5,ls=':',c='gray',label='Partial backbone begins')
        ax.legend(fontsize=8)
        ax.grid(alpha=.2)
    fig.tight_layout();fig.savefig(out/'loss_mae.png',dpi=160);plt.close(fig)
    fig,axes = plt.subplots(1,2,figsize=(9,4))
    for i,ax in enumerate(axes):
        a,p = validation['actual'][:,i],validation['predicted'][:,i]
        low,high = min(a.min(),p.min()),max(a.max(),p.max())
        ax.scatter(a,p,s=14,alpha=.6);ax.plot([low,high],[low,high],'k--')
        ax.set(xlabel='BodyM source ratio',ylabel='Predicted ratio',title=TARGETS[i]);ax.grid(alpha=.2)
    fig.tight_layout();fig.savefig(out/'validation_scatter.png',dpi=160);plt.close(fig)


def report(out, summary, history):
    vm,bm,cal = summary['validation'],summary['median_validation'],summary['calibration']
    lines = ['# MobileNetV3-Small — baseline hồi quy BodyM v1','',
             'Đây là baseline nghiên cứu từ silhouette BodyM. Chưa chứng minh dự đoán đúng trên ảnh RGB người mặc quần áo; chưa phân loại 5 dáng người.','',
             f"- Cohort giữ nguyên: 1.404 fit, 179 validation, 175 calibration; mỗi subject một ảnh `mask/`, hình chiếu giống chính diện theo preflight, chưa xác minh mapping camera chính thức.",
             f"- Thiết bị: CPU, {summary['cpu_threads']} threads. Seed: {summary['seed']}. Không cài thêm thư viện, không sử dụng DirectML.",
             f"- Đã train {summary['epochs_completed']} epoch: head {summary['head_epochs_completed']}, mở một phần backbone {summary['partial_backbone_epochs_completed']}. Thời gian phần train + validation: {summary['training_seconds']:.1f} giây ({summary['training_seconds']/60:.2f} phút).",
             f"- Best checkpoint: epoch {summary['best_epoch']} ({summary['best_stage']}); chọn trước theo trung bình hai MAE ở thang tỷ lệ gốc = {vm['mean_MAE']:.6f}. Lý do dừng: {summary['stop_reason']}.",'',
             '| Tỷ lệ | MAE model | MAE trung vị train | Cải thiện MAE | RMSE model | Bias model | P90 sai số tuyệt đối |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for name in TARGETS:
        v,b = vm[name],bm[name]
        improvement = (1-v['MAE']/b['MAE'])*100
        lines.append(f"| {name} | {v['MAE']:.6f} | {b['MAE']:.6f} | {improvement:.1f}% | {v['RMSE']:.6f} | {v['bias']:+.6f} | {v['P90_absolute_error']:.6f} |")
    useful = vm['mean_MAE'] < bm['mean_MAE']
    lines.extend(['',f"So với trung vị fit, trung bình MAE {'giảm' if useful else 'không giảm'} {(1-vm['mean_MAE']/bm['mean_MAE'])*100:.1f}%. "+
                  ('Có bằng chứng model học được tín hiệu hữu ích trong phạm vi cohort và validation này.' if useful else 'Chưa có bằng chứng model tốt hơn bộ dự đoán hằng trên validation này.'),
                  'Chưa đánh giá testA/testB, chưa có kết luận tổng quát hóa ngoài BodyM. MAE 0,01 là sai số tỷ lệ 0,01, không phải số cm và không phải 1% sai số tương đối.','',
                  '## Calibration sau khi khóa model','',
                  'Giữ nguyên role calibration 175 subject, tách cố định bằng seed trước train: 87 hiệu chỉnh và 88 kiểm tra độ phủ. Không dùng các subject này để chọn checkpoint, learning rate hay số epoch.',
                  'Khoảng split-conformal dùng sai số tuyệt đối ở thang tỷ lệ gốc; rank ceil((87+1)×0,9)=80. Mục tiêu 90% là riêng từng tỷ lệ, không bảo đảm đồng thời cả hai. Giả thiết subject mới trao đổi được với tập hiệu chỉnh cần được cân nhắc; không áp dụng bảo đảm cho ảnh website khác miền dữ liệu.','',
                  '| Tỷ lệ | q (nửa độ rộng) | Độ phủ trên 88 audit | Wilson 95% cho độ phủ |',
                  '|---|---:|---:|---:|'])
    for name in TARGETS:
        v = cal['audit'][name]
        lines.append(f"| {name} | {v['half_width_q']:.6f} | {v['covered']}/{v['total']} ({100*v['coverage']:.1f}%) | {100*v['coverage_Wilson95'][0]:.1f}–{100*v['coverage_Wilson95'][1]:.1f}% |")
    lines.extend(['',f"Độ phủ đồng thời cả hai (chỉ mô tả): {100*cal['audit']['joint_both_coverage_descriptive_only']:.1f}%.",
                  'Không điều chỉnh alpha/ngưỡng/model sau khi xem coverage. Tập audit 88 còn nhỏ, khoảng độ phủ có bất định. Kết quả trên 87 fit intervals không dùng như đánh giá độc lập.','',
                  '## Quy trình và giới hạn','',
                  '- Đầu vào duy nhất là tensor ảnh. Số đo nguồn chỉ tạo đích log(W/H), log(C/H). Không đưa chiều cao, cân nặng, giới tính hoặc ID vào mạng.',
                  '- Giữ dataloader preflight: letterbox 256×256, giữ tỷ lệ, lặp ảnh xám thành 3 kênh và chuẩn hóa ImageNet; chỉ train có lật ngang. Không tăng cường ảnh trước chia tập.',
                  '- Head được train trước; sau đó khởi tạo từ best head, mở features[8:] và head. BatchNorm running statistics giữ cố định; AdamW, cosine scheduler, gradient clipping, Huber loss trên log ratio đã chuẩn hóa bằng fit.',
                  '- Early stopping dùng validation với patience 7 và min_delta 0,0001; checkpoint lưu theo mọi cải thiện MAE nghiêm ngặt. Tối đa 30 epoch tổng cộng. Không chạy vòng thử siêu tham số tiếp theo.',
                  '- Hình chiếu silhouette không xác định đầy đủ chiều sâu/chu vi, nên sai số và khoảng dự đoán vẫn cần báo cáo; chest của BodyM chưa được xác minh hoàn toàn tương đương bust trong protocol thời trang.',
                  '- Phạm vi giấy phép BodyM theo hồ sơ nguồn: nghiên cứu phi thương mại, còn các điểm cần làm rõ trước mở rộng sử dụng. Không tạo nhãn 5 dáng hoặc API.',
                  '- Dữ liệu gốc, manifest preflight và model cũ được bảo vệ bằng checksum trước/sau. Không sửa dữ liệu nguồn để làm kết quả đẹp hơn.','',
                  '## Tệp kết quả','',
                  '- `best.pt`: state_dict, cấu hình, target scaler, selection metric và thông tin epoch; `best_head.pt` giữ mốc chuyển giai đoạn.',
                  '- `config.json`, `environment.json`, `split_lock.json`, `manifest_locked.jsonl`, `target_scaler.json`: tái lập và khóa dữ liệu.',
                  '- `history.json`, `history.csv`, `loss_mae.png`, `validation_scatter.png`: diễn biến huấn luyện.',
                  '- `validation_predictions.csv`, `calibration_predictions.csv`, `calibration_intervals.json`, `metrics.json`, `integrity.json`: dự đoán và đánh giá.','',
                  'Tài liệu phương pháp: [Torchvision MobileNetV3](https://docs.pytorch.org/vision/master/models/mobilenetv3.html), [Distribution-Free Predictive Inference for Regression](https://www.stat.berkeley.edu/~ryantibs/papers/conformal-jasa.pdf).'])
    with (out/'REPORT_VI.md').open('x',encoding='utf-8') as stream:
        stream.write('\n'.join(lines)+'\n')


def train(out, config):
    out = out.resolve()
    if not out.is_relative_to(BASE) or out.exists():
        raise ValueError('Output must be NEW directory under ai-service; no existing run overwrite')
    if config['max_epochs']>30 or not 1<=config['head_epochs']<config['max_epochs']:
        raise ValueError('Invalid epoch bound')
    if config['device']!='cpu' or config['metadata_model_inputs'] or config['model_input_fields']!=['image']:
        raise ValueError('Unexpected device/input contract')
    out.mkdir(parents=True)
    started_all = time.perf_counter()
    random.seed(config['seed']);np.random.seed(config['seed']);torch.manual_seed(config['seed'])
    torch.set_num_threads(config['cpu_threads'])
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    write_json(out/'config.json',config)
    write_json(out/'environment.json',{'created_at':datetime.now(timezone.utc).isoformat(),'python':sys.version,'torch':torch.__version__,
               'torchvision':torchvision.__version__,'numpy':np.__version__,'platform':platform.platform(),
               'processor':platform.processor(),'device':'cpu','threads':torch.get_num_threads(),
               'deterministic_algorithms':True,'installed_packages_modified':False,'initial_weights_sha256':sha(pretrained_path()),
               'source_code_hashes':{p.name:sha(p) for p in HERE.glob('*.py')},'config_source_sha256':sha(HERE/'train_config_v1.json')})
    manifest,release,rows,scaler,median,split,snapshot = verify_and_lock(out,config)
    print('INPUT_VERIFIED '+json.dumps({'fit':1404,'validation':179,'calibration':175,'manifest_sha256':sha(manifest)}),flush=True)
    datasets = {role:BodyMRatioDataset(manifest,role,scaler=scaler,augment=role=='fit',release=release)
                for role in ('fit','validation')}
    generator = torch.Generator().manual_seed(config['seed'])
    loaders = {role:DataLoader(dataset,batch_size=config['batch_size'],shuffle=role=='fit',num_workers=0,
                              generator=generator if role=='fit' else None)
               for role,dataset in datasets.items()}
    model = build_regressor().to('cpu')
    history = []
    best, best_epoch, best_stage = float('inf'), 0, None
    stop_reason = 'maximum_30_epochs'
    train_started = time.perf_counter()
    epoch = 0
    for stage,epochs in [('head',config['head_epochs']),('partial_backbone',config['max_epochs']-config['head_epochs'])]:
        if stage=='partial_backbone':
            state = torch.load(out/'best_head.pt',map_location='cpu',weights_only=True)
            model.load_state_dict(state['model_state_dict'],strict=True)
        optimizer = configure_stage(model,stage,config)
        scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer,lambda e:.1+.9*(1+math.cos(math.pi*e/epochs))/2)
        significant_best,stale = best,0
        for stage_epoch in range(1,epochs+1):
            epoch+=1
            epoch_started = time.perf_counter()
            training_mode(model)
            train_sum,absolute_sum,seen = 0.,0.,0
            lrs = [group['lr'] for group in optimizer.param_groups]
            for step,batch in enumerate(loaders['fit'],1):
                optimizer.zero_grad(set_to_none=True)
                prediction = model(batch['image'])
                loss = nn.functional.huber_loss(prediction,batch['target'],delta=config['huber_delta'])
                if not torch.isfinite(loss) or not torch.isfinite(prediction).all():
                    raise RuntimeError('Nonfinite train loss/prediction; source left unchanged')
                loss.backward()
                norm = nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],config['gradient_clip_norm'],error_if_nonfinite=True)
                if not torch.isfinite(norm):
                    raise RuntimeError('Nonfinite gradient')
                optimizer.step()
                n = len(prediction)
                train_sum+=float(loss.detach())*n
                raw = original_ratios(prediction.detach().numpy(),scaler)
                actual = np.exp(batch['target_log'].numpy().astype(np.float64))
                absolute_sum+=float(np.abs(raw-actual).sum());seen+=n
                if step%22==0:
                    print(f'PROGRESS epoch={epoch} stage={stage} batch={step}/{len(loaders["fit"])} elapsed={time.perf_counter()-epoch_started:.1f}s',flush=True)
            validation = evaluate(model,loaders['validation'],scaler)
            score = validation['metrics']['mean_MAE']
            improved = score<best
            if improved:
                best,best_epoch,best_stage=score,epoch,stage
                checkpoint = {'model_state_dict':model.state_dict(),'architecture':'torchvision.mobilenet_v3_small with 576->128->2 regression head',
                              'targets':list(model.regression_targets),'target_scaler':scaler,'config':config,
                              'epoch':epoch,'stage':stage,'selection_metric':config['selection_metric'],
                              'validation_mean_MAE':score,'validation_metrics':validation['metrics'],
                              'manifest_sha256':sha(manifest),'input_fields':['image'],'metadata_model_inputs':[],
                              'input_size':256,'scope':'BodyM silhouette research baseline; not validated on clothed RGB',
                              'testA_testB_used':False,'five_shape_labels_created':False}
                torch.save(checkpoint,out/'best.pt')
                if stage=='head':
                    torch.save(checkpoint,out/'best_head.pt')
            if score < significant_best-config['early_stopping_min_delta']:
                significant_best,stale=score,0
            else:
                stale+=1
            record = {'epoch':epoch,'stage':stage,'stage_epoch':stage_epoch,'train_loss':train_sum/seen,
                      'train_mean_mae':absolute_sum/(seen*2),'validation_loss':validation['loss'],
                      'validation_mae_waist_hip':validation['metrics']['waist_hip']['MAE'],
                      'validation_mae_chest_hip':validation['metrics']['chest_hip']['MAE'],'validation_mean_mae':score,
                      'new_best':improved,'stale_epochs':stale,'learning_rates':lrs,
                      'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),
                      'epoch_seconds':time.perf_counter()-epoch_started}
            history.append(record)
            # This run owns history files. Existing datasets/runs are never overwritten.
            (out/'history.json').write_text(json.dumps(history,indent=2,allow_nan=False),encoding='utf-8')
            print('EPOCH '+json.dumps(record,allow_nan=False),flush=True)
            scheduler.step()
            if stage=='partial_backbone' and stale>=config['early_stopping_patience']:
                stop_reason='early_stopping_validation_MAE_patience_7'
                break
    training_seconds = time.perf_counter()-train_started
    best_checkpoint = torch.load(out/'best.pt',map_location='cpu',weights_only=True)
    model.load_state_dict(best_checkpoint['model_state_dict'],strict=True)
    # Best is now locked. Calibration is not instantiated/evaluated until this point.
    write_json(out/'model_selection_locked.json',{'epoch':best_epoch,'stage':best_stage,'validation_mean_MAE':best,
               'checkpoint_sha256':sha(out/'best.pt'),'created_at':datetime.now(timezone.utc).isoformat(),
               'calibration_used_for_selection':False,'testA_testB_used':False})
    validation = evaluate(model,loaders['validation'],scaler)
    if abs(validation['metrics']['mean_MAE']-best)>1e-10:
        raise RuntimeError('Reloaded best checkpoint metric differs')
    baseline_val = regression_metrics(validation['actual'],np.broadcast_to(median,validation['actual'].shape))
    save_predictions(out/'validation_predictions.csv',validation,rows,median)
    calibration_dataset = BodyMRatioDataset(manifest,'calibration',scaler=scaler,release=release)
    calibration = evaluate(model,DataLoader(calibration_dataset,batch_size=config['batch_size'],shuffle=False,num_workers=0),scaler)
    interval_fit_keys = set(split['calibration_subroles']['interval_fit'])
    fit_mask = np.asarray([key in interval_fit_keys for key in calibration['subject_keys']])
    thresholds = conformal_thresholds(calibration['actual'][fit_mask],calibration['predicted'][fit_mask],config['calibration_alpha'])
    audit,_,_,_ = interval_audit(calibration['actual'][~fit_mask],calibration['predicted'][~fit_mask],thresholds)
    fit_diag,_,_,_ = interval_audit(calibration['actual'][fit_mask],calibration['predicted'][fit_mask],thresholds)
    _,lower,upper,covered = interval_audit(calibration['actual'],calibration['predicted'],thresholds)
    cal_summary = {'fit_subjects':int(fit_mask.sum()),'audit_subjects':int((~fit_mask).sum()),'thresholds':thresholds,'audit':audit,
                   'fit_diagnostics_not_independent_coverage':fit_diag,'all_175_regression_metrics_descriptive_only':calibration['metrics'],
                   'calibration_used_to_select_or_modify_model':False,'alpha_retuned_after_audit':False}
    write_json(out/'calibration_intervals.json',cal_summary)
    subroles = {key:('interval_fit' if key in interval_fit_keys else 'coverage_audit') for key in calibration['subject_keys']}
    save_predictions(out/'calibration_predictions.csv',calibration,rows,median,subroles,(lower,upper,covered))
    summary = {'seed':config['seed'],'device':'cpu','cpu_threads':config['cpu_threads'],'subjects':{'fit':1404,'validation':179,'calibration':175},
               'epochs_completed':epoch,'head_epochs_completed':sum(r['stage']=='head' for r in history),
               'partial_backbone_epochs_completed':sum(r['stage']=='partial_backbone' for r in history),
               'best_epoch':best_epoch,'best_stage':best_stage,'stop_reason':stop_reason,'training_seconds':training_seconds,
               'validation':validation['metrics'],'median_validation':baseline_val,'calibration':cal_summary,
               'checkpoint':str((out/'best.pt').relative_to(BASE)).replace('\\','/'),
               'testA_testB_used':False,'model_inputs':['image'],'five_shape_labels_created':False,
               'total_elapsed_seconds_before_charts':time.perf_counter()-started_all}
    write_json(out/'metrics.json',summary)
    with (out/'history.csv').open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(history[0]));writer.writeheader();writer.writerows(history)
    charts(out,history,validation)
    changed = [name for name,checksum in snapshot.items() if sha(BASE/name)!=checksum]
    write_json(out/'integrity.json',{'protected_files_checked':len(snapshot),'changed':changed,'testA_testB_images_opened':0})
    if changed:
        raise RuntimeError('Protected file modified during run: '+str(changed))
    report(out,summary,history)
    write_json(out/'run_complete.json',{'completed_at':datetime.now(timezone.utc).isoformat(),'success':True,
               'checkpoint_sha256':sha(out/'best.pt'),'total_wall_seconds':time.perf_counter()-started_all,
               'epochs':epoch,'best_epoch':best_epoch,'best_validation_mean_MAE':best})
    print('COMPLETE '+json.dumps(summary,ensure_ascii=False,allow_nan=False),flush=True)
    return summary


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT_OUT)
    args = parser.parse_args()
    output_existed = args.output.exists()
    try:
        train(args.output,read(HERE/'train_config_v1.json'))
    except Exception as exc:
        if not output_existed and args.output.exists() and args.output.resolve().is_relative_to(BASE):
            error_path = args.output/'FAILED.json'
            if not error_path.exists():
                write_json(error_path,{'error_type':type(exc).__name__,'error':str(exc),'source_data_not_modified':True})
        raise

"""Lazy adapters for existing FashionNet, Pose and Seg; no retraining/downloads."""
import base64
import csv
from io import BytesIO
from threading import Lock

import numpy as np

from app.services.analyze_recommend_service import ROOT, ModelUnavailableError, temporary_workspace, UploadInputError


class FashionNetService:
    def __init__(self):
        self.lock=Lock()
        self.model=None

    def _load(self):
        import torch
        from app.services.fashionnet_model import FashionNet
        checkpoint=ROOT/'models/fashionnet.pt'
        ck=torch.load(checkpoint,map_location='cpu',weights_only=True)
        if set(ck['tasks']) != {'type','colour','pattern'} or ck['emb_dim'] != 256 or ck['img_size'] != 128:
            raise ValueError('Unexpected FashionNet checkpoint schema')
        model=FashionNet(ck['num_classes'],ck['emb_dim'])
        model.load_state_dict(ck['state'],strict=True)
        model.eval()
        mapping={task:{} for task in ck['tasks']}
        with (ROOT/'models/products.csv').open(encoding='utf-8-sig',newline='') as stream:
            for row in csv.DictReader(stream):
                for task,column in ck['tasks'].items():
                    index=int(row[task])
                    value=row[column]
                    if index in mapping[task] and mapping[task][index] != value:
                        raise ValueError('Ambiguous FashionNet class-to-name mapping')
                    mapping[task][index]=value
        for task,count in ck['num_classes'].items():
            if set(mapping[task]) != set(range(count)):
                raise ValueError('Incomplete FashionNet label mapping')
        torch.set_num_threads(4)
        self.model,self.checkpoint,self.mapping=model,ck,mapping

    def analyze(self,image,include_embedding=False):
        import torch
        from app.services.fashionnet_model import prepare_image
        with self.lock:
            if self.model is None:
                try:
                    self._load()
                except Exception as exc:
                    raise ModelUnavailableError('Cannot load FashionNet checkpoint or label catalog') from exc
            with temporary_workspace(ROOT/'uploads/fashionnet_api') as folder:
                image.save(folder/'input.png')
                tensor=prepare_image(folder/'input.png',self.checkpoint['img_size'])
                captured=[]
                hook=self.model.embed.register_forward_hook(lambda module,args,result: captured.append(result))
                try:
                    with torch.inference_mode():
                        outputs=self.model(tensor)
                finally:
                    hook.remove()
            attributes={}
            for task,logits in outputs.items():
                if not torch.isfinite(logits).all():
                    raise RuntimeError('FashionNet returned non-finite logits')
                probs=logits.softmax(dim=1)[0]
                values,ids=probs.topk(min(3,len(probs)))
                attributes[task]=[{'class_id':int(i),'label':self.mapping[task][int(i)],'confidence':float(p)}
                                  for p,i in zip(values,ids)]
            embedding=captured[0][0]
            if not torch.isfinite(embedding).all() or float(embedding.norm()) <= 0:
                raise RuntimeError('Invalid FashionNet embedding')
            return dict(model='fashionnet_local_v1',status='ok',attributes=attributes,
                        embedding=(embedding/embedding.norm()).tolist() if include_embedding else None,
                        embedding_dimension=self.checkpoint['emb_dim'],confidence_is_accuracy=False,
                        warnings=['Product-photo attribute predictions have not been independently evaluated on the new catalog.',
                                  'Embedding is L2-normalized; no product-to-row assignment or retrieval quality is implied.'])


class VisionModelsService:
    def __init__(self):
        self.lock=Lock()
        self.pose=None
        self.seg=None

    def analyze_pose(self,image):
        with self.lock:
            if self.pose is None:
                try:
                    from app.services.pose_detector import PoseDetector
                    self.pose=PoseDetector()
                except Exception as exc:
                    raise ModelUnavailableError('Cannot load pose weights') from exc
            report=self.pose.analyze(image)
            # Remove local weights path; only public runtime metadata.
            report['inference'].pop('weights',None)
            return report

    def segment(self,image,include_masks=False):
        if image.width*image.height > 4_000_000:
            raise UploadInputError(422,'segmentation_image_too_large','Resize segmentation input to at most 4 million pixels')
        with self.lock:
            if self.seg is None:
                try:
                    from app.services.person_segmenter import PersonSegmenter
                    self.seg=PersonSegmenter()
                except Exception as exc:
                    raise ModelUnavailableError('Cannot load segmentation weights') from exc
            raw=self.seg.segment(image)
            if include_masks and len(raw['instances']) > 10:
                raise UploadInputError(422,'too_many_masks','At most 10 person masks may be returned; request metadata only')
            instances=[]
            for index,instance in enumerate(raw['instances']):
                mask=instance['mask']
                encoded=None
                coverage=None
                if mask is not None:
                    coverage=float(mask.mean())
                    if include_masks:
                        from PIL import Image
                        with Image.fromarray(mask.astype(np.uint8)*255) as im:
                            buffer=BytesIO()
                            im.save(buffer,format='PNG')
                        encoded=base64.b64encode(buffer.getvalue()).decode('ascii')
                instances.append(dict(person_id=index+1,bbox_xyxy=instance['bbox_xyxy'],confidence=instance['confidence'],
                                      mask_available=mask is not None,mask_coverage=coverage,mask_png_base64=encoded))
            return dict(model='yolov8n-seg',status='ok' if instances else 'no_person',person_count=len(instances),
                        image={'width':image.width,'height':image.height,'coordinates':'exif_corrected_pixels'},
                        mask_encoding='base64 PNG; white=visible person, black=background',instances=instances,
                        warnings=['Visible person includes clothing; this is not garment parsing or a try-on replacement mask.',
                                  'No independently labelled fashion-domain mask IoU or segmentation mAP is available.'])

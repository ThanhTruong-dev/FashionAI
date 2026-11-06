"""Malformed model outputs are code fixtures, never ground-truth model scores."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import torch
from PIL import Image

from app.services.person_segmenter import PersonSegmenter
from app.services.pose_detector import build_pose_report


class VisionRuntimeValidationTests(unittest.TestCase):
    def segmentation(self,bbox=None,confidence=.8,mask=None):
        class Boxes(SimpleNamespace):
            def __len__(self):
                return len(self.conf)
        result=SimpleNamespace(boxes=Boxes(xyxy=torch.tensor([bbox or [1,2,30,70]],dtype=torch.float32),
            conf=torch.tensor([confidence])),masks=SimpleNamespace(data=mask) if mask is not None else None)
        service=PersonSegmenter.__new__(PersonSegmenter)
        service.model=Mock(predict=Mock(return_value=[result]))
        service.confidence=.5
        service.device='cpu'
        service.image_size=640
        service.weights='SOFTWARE_FIXTURE_ONLY'
        with Image.new('RGB',(40,80)) as image:
            return service.segment(image)

    def test_segmentation_rejects_nan_confidence_and_inverted_box(self):
        for kwargs in ({'confidence':float('nan')},{'confidence':1.1},{'bbox':[30,2,1,70]}):
            with self.assertRaises(ValueError):
                self.segmentation(**kwargs)

    def test_segmentation_rejects_wrong_size_or_nonfinite_mask(self):
        for mask in (torch.zeros((1,40,40)),torch.full((1,80,40),float('nan'))):
            with self.assertRaises(ValueError):
                self.segmentation(mask=mask)

    def test_missing_segmentation_mask_remains_explicit(self):
        result=self.segmentation()
        self.assertIsNone(result['instances'][0]['mask'])

    def test_pose_rejects_mismatched_detection_arrays(self):
        result=SimpleNamespace(boxes=Mock(),keypoints=None)
        result.boxes.__len__=Mock(return_value=1)
        result.boxes.xyxy=torch.tensor([[1,2,30,70]],dtype=torch.float32)
        result.boxes.conf=torch.tensor([])
        result.boxes.cls=torch.tensor([0])
        with self.assertRaises(ValueError):
            build_pose_report(result,(40,80))


if __name__=='__main__':
    unittest.main()

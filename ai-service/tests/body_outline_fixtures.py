"""Synthetic geometry for testing arithmetic; NOT training data or a human photo."""

import numpy as np
from PIL import Image, ImageDraw

from app.utils.validators import KEYPOINT_NAMES


def outline_fixture():
    positions = [
        (200,80),(212,70),(188,70),(220,80),(180,80),
        (250,140),(150,140),(290,230),(110,230),(300,330),(100,330),
        (235,300),(165,300),(230,440),(170,440),(230,590),(170,590),
    ]
    points = [{"index":i,"name":name,"x":float(x),"y":float(y),"confidence":.95,"reliable":True}
              for i,(name,(x,y)) in enumerate(zip(KEYPOINT_NAMES,positions))]
    box = [85.,40.,315.,630.]
    pose = {"status":"pose_ready","model":"synthetic_pose_for_unit_tests","person_count":1,
            "persons":[{"person_id":1,"bbox_xyxy":box.copy(),"confidence":.95,
                        "keypoints":points,"missing_required_keypoints":[]}]}
    mask_image = Image.new("L",(400,700),0)
    draw = ImageDraw.Draw(mask_image)
    draw.ellipse((175,45,225,105),fill=1)
    draw.rectangle((188,95,212,145),fill=1)
    draw.polygon([(140,130),(260,130),(260,170),(240,236),(255,300),(255,325),
                  (240,400),(240,610),(220,620),(210,420),(190,420),(180,620),
                  (160,610),(160,400),(145,325),(145,300),(160,236),(140,170)],fill=1)
    draw.line([(250,140),(290,230),(300,330)],fill=1,width=24)
    draw.line([(150,140),(110,230),(100,330)],fill=1,width=24)
    draw.rectangle((218,590,248,624),fill=1)
    draw.rectangle((152,590,182,624),fill=1)
    mask = np.asarray(mask_image).astype(bool)
    segmentation = {"model":"synthetic_mask_for_unit_tests","instances":[
        {"bbox_xyxy":box.copy(),"confidence":.95,"mask":mask}],"inference":{"fixture":True}}
    image = Image.new("RGB",(400,700),"#e7edf5")
    image.paste("#596679",(0,0,400,700),mask_image.point(lambda v:v*255))
    return image,pose,segmentation

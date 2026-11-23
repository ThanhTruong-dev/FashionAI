"""Shared deterministic geometry for training and evaluation (Kaggle imports)."""
from PIL import Image, ImageOps

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]


class Letterbox:
    def __init__(self, size=224):
        self.size = size

    def __call__(self, image):
        image = ImageOps.exif_transpose(image).convert('RGB')
        scale = self.size / max(image.size)
        wh = tuple(max(1, round(v*scale)) for v in image.size)
        image = image.resize(wh, Image.Resampling.BILINEAR)
        canvas = Image.new('RGB', (self.size, self.size), tuple(round(v*255) for v in MEAN))
        canvas.paste(image, ((self.size-wh[0])//2, (self.size-wh[1])//2))
        return canvas


def transform(train=False, domain='silhouette'):
    from torchvision import transforms as T
    steps = [Letterbox()]
    if train:
        steps.append(T.RandomHorizontalFlip())
        if domain == 'real_clothed':
            steps.append(T.ColorJitter(brightness=.1, contrast=.1, saturation=.05))
    # No crop, stretch, perspective or nonuniform scaling.
    return T.Compose(steps + [T.ToTensor(), T.Normalize(MEAN, STD)])


class ShapeDataset:
    def __init__(self, rows, root, augment=False, domain='silhouette'):
        self.rows, self.root = rows, root
        self.transform = transform(augment, domain)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        from common import CLASSES, image_path
        r = self.rows[index]
        with Image.open(image_path(self.root, r)) as image:
            x = self.transform(image)
        return x, CLASSES.index(r['label']), index

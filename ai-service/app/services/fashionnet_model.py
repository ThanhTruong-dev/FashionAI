"""FashionNet multi-task product attribute & embedding model.

CLI usage from FashionAI/ai-service:
    python -m app.services.fashionnet_model path/to/photo.jpg
"""
from pathlib import Path
import argparse
import torch
from torch import nn
from torch.nn import functional as F
from PIL import Image
import numpy as np
import pandas as pd


class ResBlock(nn.Module):
    def __init__(self, cin, cout, stride):
        super().__init__()
        self.c1 = nn.Conv2d(cin, cout, 3, stride, 1, bias=False)
        self.b1 = nn.BatchNorm2d(cout)
        self.c2 = nn.Conv2d(cout, cout, 3, 1, 1, bias=False)
        self.b2 = nn.BatchNorm2d(cout)
        self.skip = (nn.Identity() if stride == 1 and cin == cout else nn.Sequential(
            nn.Conv2d(cin, cout, 1, stride, bias=False), nn.BatchNorm2d(cout)))

    def forward(self, x):
        y = F.relu(self.b1(self.c1(x)))
        return F.relu(self.b2(self.c2(y)) + self.skip(x))


class FashionNet(nn.Module):
    def __init__(self, num_classes, emb_dim=256):
        super().__init__()
        self.stem = nn.Sequential(nn.Conv2d(3, 32, 3, 1, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU())
        self.body = nn.Sequential(
            ResBlock(32, 64, 2), ResBlock(64, 64, 1),
            ResBlock(64, 128, 2), ResBlock(128, 128, 1),
            ResBlock(128, 256, 2), ResBlock(256, 256, 1),
            ResBlock(256, 384, 2), ResBlock(384, 384, 1))
        self.embed = nn.Sequential(nn.Linear(384, emb_dim), nn.BatchNorm1d(emb_dim))
        self.heads = nn.ModuleDict({f'head_{t}': nn.Linear(emb_dim, n) for t, n in num_classes.items()})

    def forward(self, x):
        h = self.body(self.stem(x)).mean((2, 3))
        e = self.embed(h)
        return {k[5:]: head(F.relu(e)) for k, head in self.heads.items()}


def prepare_image(path, size):
    with Image.open(path) as src:
        im = src.convert('RGB')
    im.thumbnail((size, size))
    canvas = Image.new('RGB', (size, size), (255, 255, 255))
    canvas.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    arr = np.asarray(canvas).copy()
    return torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).float().div(255).sub(0.5).div(0.5)


def main():
    parser = argparse.ArgumentParser(description='FashionNet product image inference')
    parser.add_argument('image', help='Path to JPG/PNG product photo')
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[2]
    checkpoint = base / 'models' / 'fashionnet.pt'
    csv_path = base / 'models' / 'products.csv'
    if not checkpoint.is_file():
        parser.error(f'Missing checkpoint: {checkpoint}')
    if not Path(args.image).is_file():
        parser.error(f'Image not found: {args.image}')
    if not csv_path.is_file():
        parser.error(f'Missing products.csv: {csv_path}')

    ck = torch.load(checkpoint, map_location='cpu', weights_only=True)
    model = FashionNet(ck['num_classes'], ck['emb_dim'])
    model.load_state_dict(ck['state'], strict=True)
    model.eval()
    x = prepare_image(args.image, int(ck['img_size']))
    df = pd.read_csv(csv_path, low_memory=False)
    with torch.inference_mode():
        outputs = model(x)
    print('FashionNet checkpoint loaded successfully.')
    for task, column in ck['tasks'].items():
        if task not in df or column not in df:
            print(f'{task}: missing columns {task}/{column} in products.csv')
            continue
        mapping = df[[task, column]].dropna().drop_duplicates()
        label_map = {int(row[0]): str(row[1]) for row in mapping.itertuples(index=False, name=None)}
        probs = outputs[task].softmax(dim=1)[0]
        idx = int(probs.argmax().item())
        print(f'{task}: {label_map.get(idx, "Unknown label #" + str(idx))} ({probs[idx].item():.1%} model confidence)')


if __name__ == '__main__':
    main()

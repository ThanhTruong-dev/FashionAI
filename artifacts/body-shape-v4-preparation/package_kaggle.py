"""Copy only a reviewed release into a new derived Kaggle package. Sources untouched."""
import argparse
import shutil
from common import image_path, new_dir, read_jsonl, sha256, write_json, write_jsonl
from prepare_splits import validate


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--data-root', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    rows = read_jsonl(args.manifest)
    errors = validate(rows, args.data_root, True)
    if errors:
        raise ValueError(f'Cannot package unapproved release: {len(errors)} errors')
    out = new_dir(args.output)
    images = out/'images'
    images.mkdir()
    result = []
    for r in rows:
        src = image_path(args.data_root, r)
        name = r['file_sha256']+src.suffix.lower()
        dest = images/name
        if dest.exists():
            raise ValueError('Duplicate content in package')
        shutil.copyfile(src, dest)
        if sha256(dest) != r['file_sha256']:
            raise ValueError('Copy checksum mismatch')
        # Reviews remain bound to file SHA256; source path retained for traceability.
        result.append({**r, 'original_image_path': r['image_path'], 'image_path': 'images/'+name})
    write_jsonl(out/'manifest.jsonl', result)
    write_json(out/'package.json', {'source_manifest_sha256': sha256(args.manifest),
                                   'images': len(result), 'training_performed': False,
                                   'upload_performed': False})


if __name__ == '__main__':
    main()

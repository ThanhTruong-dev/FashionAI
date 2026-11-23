"""Prepare/restore checksum-verified PRIVATE Drive bundles, with no Drive API/upload.

Default preview only. --apply copies only after explicit authorization, never to
runtime dataset paths. ZIP restoration uses manifest allowlisting, no extractall.
"""
import argparse
import io
from pathlib import Path
import stat
import zipfile
import hashlib
from hm_common import *


def approved(row):
    if row.get('qa_status')!='approved' or not row.get('qa_reviewer') or not row.get('qa_evidence'):
        raise ValueError('Human photo QA approval, reviewer and evidence required')
    if not row.get('rights_evidence') or not row.get('pairing_evidence'):
        raise ValueError('Rights and article pairing evidence required')
    if not ID_RE.fullmatch(row.get('article_id','')) or not re.fullmatch(r'[a-f0-9]{64}',row.get('sha256','')):
        raise ValueError('Invalid article/hash')


def validated_bundle(z):
    infos=z.infolist()
    names=[i.filename for i in infos]
    if len(names)!=len(set(names)):raise ValueError('Duplicate ZIP members')
    if sum(i.file_size for i in infos)>512*1024*1024:raise ValueError('Bundle exceeds 512 MiB uncompressed budget')
    if 'manifest.json' not in names:raise ValueError('Missing bundle manifest')
    if z.getinfo('manifest.json').file_size>10*1024*1024:raise ValueError('Manifest too large')
    for info in infos:
        safe_relative(info.filename)
        if info.is_dir() or stat.S_ISLNK(info.external_attr>>16):raise ValueError('Unexpected ZIP directory/symlink')
    manifest=json.loads(z.read('manifest.json'))
    if manifest.get('schema')!='fashionai-hm-image-bundle-v1':raise ValueError('Unsupported bundle schema')
    rows=manifest['images']
    if not rows or len(rows)>200:raise ValueError('Bundle must contain 1..200 images')
    if len({r['article_id'] for r in rows})!=len(rows):raise ValueError('Duplicate article IDs')
    expected={'manifest.json'}
    for r in rows:
        approved(r)
        member=safe_relative(r['bundle_path'])
        aid=r['article_id']
        if member!=f'images/{aid[:3]}/{aid}.jpg':raise ValueError('Bundle article/path mismatch')
        expected.add(member)
    if set(names)!=expected:raise ValueError('Unmanifested or missing files in ZIP')
    for r in rows:
        info=z.getinfo(r['bundle_path'])
        if info.file_size>25*1024*1024:raise ValueError('Image too large')
        content=z.read(r['bundle_path'])
        if hashlib.sha256(content).hexdigest()!=r['sha256']:raise ValueError('Bundle image checksum mismatch')
        actual=inspect_image(io.BytesIO(content))
        if actual['format']!='JPEG' or actual['pixel_sha256']!=r['pixel_sha256']:raise ValueError('Decoded content mismatch')
    return manifest


def check_catalog_scope(rows):
    _,lookup=catalog()
    for r in rows:
        if r['article_id'] not in lookup or scope(lookup[r['article_id']])!='adult_garment_metadata_scope':
            raise ValueError('Bundle contains unknown or out-of-scope article')


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='command',required=True)
    pack=sub.add_parser('pack')
    pack.add_argument('--manifest',required=True)
    pack.add_argument('--object-root',required=True)
    restore=sub.add_parser('restore')
    restore.add_argument('--archive',required=True)
    restore.add_argument('--archive-sha256',required=True)
    for cmd in [pack,restore]:
        cmd.add_argument('--output',required=True)
        cmd.add_argument('--apply',action='store_true')
        cmd.add_argument('--authorization-ref',default='')
    args=p.parse_args()
    if args.apply and not args.authorization_ref.strip():raise ValueError('Explicit pack/restore authorization-ref required')
    out_path=output(args.output)
    if out_path.exists():raise ValueError('Use a new output directory')
    if args.command=='pack':
        rows=read_jsonl(args.manifest)
        if not 1<=len(rows)<=200 or len({r['article_id'] for r in rows})!=len(rows):raise ValueError('Need 1..200 unique article IDs')
        check_catalog_scope(rows)
        root=Path(args.object_root).resolve()
        prepared=[]
        for r in rows:
            approved(r)
            path=(root/safe_relative(r['object_path'])).resolve()
            if not path.is_relative_to(root) or sha(path)!=r['sha256']:raise ValueError('Object path/checksum mismatch')
            actual=inspect_image(path)
            if actual['format']!='JPEG' or actual['pixel_sha256']!=r['pixel_sha256']:raise ValueError('Use exact approved original JPEG; no implicit conversion')
            aid=r['article_id']
            prepared.append({**r,'bundle_path':f'images/{aid[:3]}/{aid}.jpg'})
        out=new_dir(out_path)
        manifest={'schema':'fashionai-hm-image-bundle-v1','images':prepared,'source_manifest_sha256':sha(args.manifest),
                  'catalog_sha256':sha(CATALOG),'sharing':'restricted_authorized_participants_only',
                  'authorization_ref':args.authorization_ref}
        write_json(out/'bundle-preview.json',manifest)
        if args.apply:
            archive=out/'hm-images.zip'
            with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
                z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False))
                for r in prepared:z.write(root/r['object_path'],r['bundle_path'])
            write_json(out/'archive-receipt.json',{'archive':archive.name,'sha256':sha(archive),
                                                 'bytes':archive.stat().st_size,'upload_performed':False})
    else:
        if sha(args.archive)!=args.archive_sha256:raise ValueError('Archive SHA256 differs from Drive receipt')
        with zipfile.ZipFile(args.archive) as z:
            manifest=validated_bundle(z)
            check_catalog_scope(manifest['images'])
            if manifest.get('catalog_sha256')!=sha(CATALOG):raise ValueError('Catalog version differs; reconcile article metadata before restore')
            out=new_dir(out_path)
            write_json(out/'restore-preview.json',manifest)
            if args.apply:
                for r in manifest['images']:
                    dest=out/r['bundle_path']
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with dest.open('xb') as f:f.write(z.read(r['bundle_path']))
                write_json(out/'restore-receipt.json',{'restored_images':len(manifest['images']),
                                                      'archive_sha256':args.archive_sha256,
                                                      'runtime_changes':False,'authorization_ref':args.authorization_ref})
    print('PREVIEW ONLY' if not args.apply else 'DERIVED COPY ONLY',out_path)


if __name__=='__main__':main()

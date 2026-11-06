"""Real model HTTP integration for 3.1→3.5, truthful VTO blocked responses.

No synthetic training/relevance labels. Replacement mask below is only a
software-validation fixture and never becomes a VTO quality/evaluation record.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from io import BytesIO
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import numpy as np
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tests'))
from unified_fixtures import mock_request
from test_analyze_recommend_http import api_temp_dirs


def png(image):
    stream=BytesIO()
    image.save(stream,format='PNG')
    return stream.getvalue()


def main():
    folder=ROOT/'validation/full_ai_http'/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True,exist_ok=False)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    log=(folder/'uvicorn.log').open('w',encoding='utf-8')
    before=api_temp_dirs()
    owned_before={str(p) for base in ('virtual_tryon','fashionnet_api') for p in (ROOT/'uploads'/base).glob('_api_*')}
    server=subprocess.Popen([sys.executable,'-X','utf8','-B','-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--workers','1'],
                            cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    checks=[]
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=240,trust_env=False) as client:
            deadline=time.monotonic()+60
            while True:
                if server.poll() is not None:
                    raise RuntimeError('Server exited; inspect log')
                try:
                    if client.get('/health',timeout=2).status_code==200:
                        break
                except httpx.HTTPError:
                    pass
                if time.monotonic()>deadline:
                    raise RuntimeError('Server start timed out')
                time.sleep(.2)
            def check(name,response,status=200):
                assert response.status_code==status,(name,response.status_code,response.text[:500])
                data=response.json()
                assert str(ROOT).replace('\\','\\\\') not in response.text
                checks.append({'case':name,'http_status':status})
                print(name,status,flush=True)
                return data
            def post_image(endpoint,path,**kwargs):
                mime='image/png' if path.suffix.lower()=='.png' else 'image/jpeg'
                return client.post(endpoint,files={'image':(path.name,path.read_bytes(),mime)},**kwargs)
            product=ROOT/'uploads/ao.jpg'
            attributes=check('real_fashionnet_product',post_image('/v1/fashionnet/analyze',product,data={'include_embedding':'true'}))
            assert len(attributes['embedding'])==256 and abs(np.linalg.norm(attributes['embedding'])-1)<1e-5
            assert all(len(v)==3 for v in attributes['attributes'].values())
            assert not attributes['confidence_is_accuracy']
            repeat=check('real_fashionnet_repeat',post_image('/v1/fashionnet/analyze',product,data={'include_embedding':'true'}))
            assert repeat==attributes
            (folder/'fashionnet_response.json').write_text(json.dumps(attributes,ensure_ascii=False,indent=2),encoding='utf-8')
            sample=ROOT/'uploads/pose_test_inputs'
            poses={}
            for name in ('no_person.png','single_person.jpg','upper_body.jpg','bus.jpg'):
                result=check('real_pose_'+name,post_image('/v1/pose',sample/name))
                poses[name]=result
                assert all(len(p['keypoints'])==17 for p in result['persons'])
                assert result['body_shape'] is None and result['body_measurements'] is None
            assert poses['no_person.png']['status']=='no_person'
            assert poses['bus.jpg']['status']=='multiple_people'
            assert poses['single_person.jpg']['person_count']==1
            assert poses['upper_body.jpg']['status']=='insufficient_keypoints'
            (folder/'pose_response.json').write_text(json.dumps(poses['single_person.jpg'],ensure_ascii=False,indent=2),encoding='utf-8')
            for name in ('no_person.png','single_person.jpg','upper_body.jpg','bus.jpg'):
                result=check('real_segmentation_'+name,post_image('/v1/segment',sample/name,data={'include_masks':'true'}))
                if name=='no_person.png':
                    assert result['person_count']==0
                elif name=='single_person.jpg':
                    assert result['person_count']==1
                for instance in result['instances']:
                    assert instance['mask_available']
                    with Image.open(BytesIO(base64.b64decode(instance['mask_png_base64']))) as mask:
                        assert mask.size==(result['image']['width'],result['image']['height'])
                        assert set(np.unique(np.asarray(mask))) <= {0,255}
                        assert 0<instance['mask_coverage']<1
            metadata=check('segmentation_metadata_default',post_image('/v1/segment',sample/'single_person.jpg'))
            assert metadata['instances'][0]['mask_png_base64'] is None
            (folder/'segmentation_response.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
            # Real FashionNet output is used as preferences, not as supervision.
            payload=mock_request()
            payload['preferences']={'product_types':[attributes['attributes']['type'][0]['label']],
                                    'colours':[attributes['attributes']['colour'][0]['label']]}
            body=ROOT/'uploads/body_test_01.jpg'
            form={k:json.dumps(v) for k,v in payload.items()}
            combined=check('real_fashionnet_bodyshape_unified_recommendation',post_image('/v1/analyze-and-recommend',body,data=form))
            assert combined['returned_count']==10
            assert len({p['product_key'] for p in combined['items']})==10
            assert {p['source'] for p in combined['items']}=={'sql_server','external'}
            assert all({'product_id','source','name','price','image_url','product_url','score','reason'}<=set(p) for p in combined['items'])
            assert not combined['analysis']['shape_verified']
            (folder/'integrated_response.json').write_text(json.dumps(combined,ensure_ascii=False,indent=2),encoding='utf-8')
            check('legacy_analysis_still_works',post_image('/analyze-and-recommend',body))
            for endpoint in ('/v1/fashionnet/analyze','/v1/pose','/v1/segment'):
                check(endpoint+'_missing',client.post(endpoint),422)
                check(endpoint+'_bad_image',client.post(endpoint,files={'image':('bad.png',b'bad','image/png')}),422)
                check(endpoint+'_mime_mismatch',client.post(endpoint,files={'image':('bad.jpg',product.read_bytes(),'image/png')}),422)
            ready=check('vto_readiness_actual_environment',client.get('/v1/virtual-try-on/readiness'))
            assert not ready['available'] and 'model_assets_not_configured' in ready['blockers']
            (folder/'vto_readiness.json').write_text(json.dumps(ready,ensure_ascii=False,indent=2),encoding='utf-8')
            with Image.open(body) as original:
                mask=Image.new('RGB',original.size,'black')
                ImageDraw.Draw(mask).rectangle((original.width//3,original.height//3,original.width*2//3,original.height*2//3),fill='white')
                mask_bytes=png(mask)
                mask.close()
            files={'person_image':('person.jpg',body.read_bytes(),'image/jpeg'),
                   'garment_image':('garment.jpg',product.read_bytes(),'image/jpeg'),
                   'mask_image':('software_mask_only.png',mask_bytes,'image/png')}
            blocked=check('vto_valid_structural_request_no_fake_preview',client.post('/v1/virtual-try-on',files=files),503)
            assert blocked['detail']['code']=='try_on_unavailable'
            check('vto_missing_fields',client.post('/v1/virtual-try-on'),422)
            check('vto_bad_steps',client.post('/v1/virtual-try-on',files=files,data={'steps':99}),422)
            bad_files=dict(files,mask_image=('bad.png',b'bad','image/png'))
            check('vto_bad_mask',client.post('/v1/virtual-try-on',files=bad_files),422)
            # Verify locking/liveness across two different vision APIs.
            with ThreadPoolExecutor(max_workers=2) as pool:
                jobs=[pool.submit(post_image,'/v1/pose',sample/'single_person.jpg'),
                      pool.submit(post_image,'/v1/fashionnet/analyze',product)]
                check('health_during_vision',client.get('/health',timeout=5))
                for i,job in enumerate(jobs):
                    check('concurrent_vision_'+str(i),job.result())
            spec=check('openapi_all_stages',client.get('/openapi.json'))
            for endpoint in ('/v1/fashionnet/analyze','/v1/pose','/v1/segment','/v1/analyze-and-recommend','/v1/virtual-try-on'):
                assert endpoint in spec['paths']
            (folder/'openapi.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
            check('health_after',client.get('/health'))
        owned_after={str(p) for base in ('virtual_tryon','fashionnet_api') for p in (ROOT/'uploads'/base).glob('_api_*')}
        assert api_temp_dirs()==before and owned_after==owned_before
        result=dict(checks_passed=len(checks),cases=checks,real_model_stages=['3.1','3.2','3.3','3.4','3.5'],
                    virtual_tryon='blocked_prerequisites_no_generated_output',mock_catalog_only=True,
                    software_mask_is_not_quality_ground_truth=True,training_performed=False,
                    accuracy_evaluated=False,temporary_directories_cleaned=True)
        (folder/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print('RESULT:',folder,flush=True)
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        log.close()


if __name__=='__main__':
    main()

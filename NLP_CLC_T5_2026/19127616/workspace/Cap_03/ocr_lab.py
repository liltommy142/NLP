"""Use the public site's observed OCR workflow, without stored credentials.

Schema source: https://kimhannom.fit.hcmus.edu.vn/js/hannom.js
Stops on access denial. Does not search for tokens or bypass login/limits.
"""
import argparse
import json
from pathlib import Path
import requests
HERE=Path(__file__).resolve().parent
BASE='https://kimhannom.fit.hcmus.edu.vn'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=int,default=326)
    args=parser.parse_args()
    folder=HERE/'07_OCR_GPU/LabCLC';folder.mkdir(parents=True,exist_ok=True)
    target=folder/f'{args.page-1:03}.json'
    if target.exists():
        old=json.loads(target.read_text(encoding='utf-8'))
        if old.get('ocr',{}).get('is_success'):
            print('Successful cached Lab OCR exists.');return
    source=HERE/f'07_OCR_GPU/Qwen25/{args.page-1:03}_input.png'
    if not source.exists():raise FileNotFoundError('Prepare the same region used by the GPU pilot first.')
    session=requests.Session()
    with source.open('rb') as stream:
        response=session.post(BASE+'/api/web/clc-sinonom/image-upload',files={'image_file':(source.name,stream,'image/png')},timeout=(15,60))
    try:uploaded=response.json()
    except ValueError:uploaded={'is_success':False,'message':response.text[:500]}
    data={'pdf_page':args.page,'endpoint_source':BASE+'/js/hannom.js','authentication':'anonymous; no stored token used',
          'upload_status':response.status_code,'upload':uploaded,'status':'OCR_THO_CHUA_RA_ANH'}
    if response.status_code>=400 or not uploaded.get('is_success'):
        target.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'stage':'upload','http_status':response.status_code,'success':False,'message':uploaded.get('message')},ensure_ascii=False));return
    payload={'ocr_id':1,'file_name':uploaded['data']['file_name'],'lang_type':2,'font_type':1,'reading_direction':1,'epitaph':0}
    response=session.post(BASE+'/api/web/clc-sinonom/image-ocr',json=payload,timeout=(15,90))
    try:data['ocr']=response.json()
    except ValueError:data['ocr']={'is_success':False,'message':response.text[:500]}
    data['ocr_status']=response.status_code;data['request']=payload
    target.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'stage':'ocr','http_status':response.status_code,'success':data['ocr'].get('is_success'),
                      'data_keys':list(data['ocr'].get('data',{})) if isinstance(data['ocr'].get('data'),dict) else [],
                      'message':data['ocr'].get('message')},ensure_ascii=False))
if __name__=='__main__':main()

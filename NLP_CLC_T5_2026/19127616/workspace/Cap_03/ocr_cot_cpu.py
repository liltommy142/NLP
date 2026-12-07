"""Independent CPU recognition on the same geometry as the GPU column pilot."""
import argparse
import json
import os
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
os.environ['OMP_THREAD_LIMIT']=os.environ.get('CV16_OCR_THREADS','4')
os.environ['PADDLE_PDX_CACHE_HOME']=str(WORK/'.cache/paddle')
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK']='True'

def main():
    p=argparse.ArgumentParser();p.add_argument('--engine',choices=['tesseract','paddle'],required=True);p.add_argument('--pages',default='326,325,324,270,210,169');p.add_argument('--device',default='cpu');a=p.parse_args()
    if a.engine=='tesseract':
        from tesserocr import PyTessBaseAPI,PSM
        engine=PyTessBaseAPI(path=str(WORK/'.cache/tessdata'),lang='chi_tra_vert',psm=PSM.SINGLE_BLOCK_VERT_TEXT)
    else:
        import numpy as np
        from paddleocr import TextRecognition
        engine=TextRecognition(model_name='PP-OCRv5_server_rec',device=a.device,cpu_threads=int(os.environ['OMP_THREAD_LIMIT']),enable_mkldnn=False)
    folder=HERE/'07_OCR_GPU'/('Tesseract_Cot_v2' if a.engine=='tesseract' else 'Paddle_Cot_v2');folder.mkdir(parents=True,exist_ok=True)
    for page in map(int,a.pages.split(',')):
        target=folder/f'{page-1:03}.json'
        if target.exists():print(page,'cached',flush=True);continue
        source=json.loads((HERE/f'07_OCR_GPU/Cot_doc_v2/{page-1:03}.json').read_text(encoding='utf-8'));boxes=[]
        if a.engine=='tesseract':
            for box in source['boxes']:
                with Image.open(box['image']) as im:engine.SetImage(im);text=engine.GetUTF8Text();confidence=engine.MeanTextConf()/100
                boxes.append({**box,'transcription':text,'confidence':confidence})
        else:
            crops=[]
            for box in source['boxes']:
                with Image.open(box['image']) as im:crops.append(np.rot90(np.asarray(im.convert('RGB'))[:,:,::-1]).copy())
            for prediction,box in zip(engine.predict(crops,batch_size=4),source['boxes'],strict=True):
                data=prediction.json['res'];boxes.append({**box,'transcription':data['rec_text'],'confidence':float(data['rec_score'])})
        target.write_text(json.dumps({'pdf_page':page,'engine':a.engine,'device':a.device,'geometry_version':2,'status':'OCR_THO_CHUA_RA_ANH','boxes':boxes},ensure_ascii=False,indent=2),encoding='utf-8')
        print(a.engine,page,len(boxes),'columns',flush=True)
    if a.engine=='tesseract':engine.End()
if __name__=='__main__':main()

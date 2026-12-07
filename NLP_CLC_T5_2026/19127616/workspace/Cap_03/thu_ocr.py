"""Independent PaddleOCR trial. Never replaces the original OCR automatically."""
import argparse
import json
import os
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
os.environ['PADDLE_PDX_CACHE_HOME'] = str(HERE.parent / '.cache/paddle')
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'
os.environ['PADDLE_PDX_MODEL_SOURCE'] = 'BOS'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', type=int, default=3)
    args = parser.parse_args()
    from paddleocr import TextRecognition
    from ocr_nom_align.tokens import is_nom_char
    recognizer = TextRecognition(model_name='PP-OCRv5_server_rec', device='cpu',cpu_threads=4,enable_mkldnn=False)
    output = HERE / '06_Cai_tien/ocr_paddle'
    output.mkdir(parents=True,exist_ok=True)
    for page in range(326,max(168,326-args.pages),-1):
        target = output / f'{page-1:03}.json'
        if target.exists():
            print(f'{page}: cached',flush=True)
            continue
        raw=json.loads((HERE / f'01_OCR/ocr_tho/NOM/{page-1:03}.json').read_text(encoding='utf-8'))
        with Image.open(HERE / f'01_OCR/imgFromPdf/{page-1:03}.png') as source:
            source=source.convert('RGB')
            w,h=source.size
            selected=[]
            for box in raw['boxes']:
                text=box['transcription']
                points=box['points']
                x0,y0=points[0]
                x1,y1=points[2]
                count=sum(is_nom_char(c) for c in text)
                if count>=4 and count/max(1,sum(c.isalnum() for c in text))>=.6 and .21*w<(x0+x1)/2<.76*w and x1-x0>=.025*w:
                    selected.append((box, [max(0,x0-3),max(0,y0-3),min(w,x1+3),min(h,y1+3)]))
            crops=[np.rot90(np.asarray(source.crop(bounds))[:,:,::-1]).copy() for _,bounds in selected]
        boxes=[]
        for prediction,(old,bounds) in zip(recognizer.predict(crops,batch_size=4),selected,strict=True):
            data=prediction.json['res']
            boxes.append({'transcription':data['rec_text'],'confidence':float(data['rec_score']),
                          'points':old['points'],'tesseract_text':old['transcription'],'difficult':False})
        target.write_text(json.dumps({'pdf_page':page,'engine':'paddleocr','status':'THU_NGHIEM_CHUA_RA_ANH',
                                      'limitation':'Cột dò bằng Tesseract; chưa chứng minh đủ cột hoặc đúng chữ Nôm.', 'boxes':boxes},ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'{page}: {len(boxes)} columns',flush=True)

if __name__=='__main__':
    main()

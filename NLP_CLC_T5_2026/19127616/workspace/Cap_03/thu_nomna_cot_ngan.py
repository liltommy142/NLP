"""Trial existing NomNaSite weights on v2 geometry with whitespace-safe shorter crops."""
import json,time
from pathlib import Path
from thu_nomna import model,preprocess,tf
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
OUT=HERE/'09_Thu_cot_ngan';OUT.mkdir(exist_ok=True)

def slices(im,count):
    pixels=np.asarray(im.convert('L'));width,height=im.size
    # Ignore column rules at the sides; find a low-ink horizontal cut near each
    # nominal boundary. This uses pixels only, never the Vietnamese words.
    center=pixels[:,max(0,int(width*.18)):max(1,int(width*.82))]
    mass=(center<140).sum(axis=1)
    boundaries=[0]
    for i in range(1,count):
        midpoint=height*i//count;radius=max(8,min(60,height//(count*6)))
        lo=max(boundaries[-1]+1,midpoint-radius);hi=min(height,midpoint+radius)
        smooth=np.convolve(mass,np.ones(5)/5,mode='same')
        at=min(range(lo,hi),key=lambda y:(smooth[y],abs(y-midpoint)))
        boundaries.append(at)
    boundaries.append(height)
    return [(a,b,im.crop((0,a,width,b))) for a,b in zip(boundaries,boundaries[1:])]

def main():
    tf.config.threading.set_intra_op_parallelism_threads(4);tf.config.threading.set_inter_op_parallelism_threads(1)
    network,lookup=model()
    for page in [326,325,324,270,210,169]:
        target=OUT/f'{page-1:03}.json'
        if target.exists():continue
        geometry=json.loads((HERE/f'07_OCR_GPU/Cot_doc_v2/{page-1:03}.json').read_text(encoding='utf-8'))
        boxes=[];start=time.perf_counter()
        for ci,box in enumerate(geometry['boxes'],1):
            variants=[]
            with Image.open(box['image']) as im:
                for count in [1,2,3]:
                    regions=slices(im,count);inputs=tf.stack([preprocess(crop) for a,b,crop in regions])
                    probabilities=network(inputs,training=False).numpy()
                    tokens=tf.keras.backend.ctc_decode(probabilities,np.full(count,probabilities.shape[1]),greedy=True)[0][0].numpy()
                    pieces=[]
                    for (top,bottom,crop),indices in zip(regions,tokens,strict=True):
                        valid=indices[indices>1]  # no hard truncation to 24 characters
                        text=tf.strings.reduce_join(lookup(valid)).numpy().decode('utf-8')
                        name=f'{page-1:03}_c{ci:02}_s{count}_{top:04}.png';crop.save(OUT/name)
                        pieces.append({'top':top,'bottom':bottom,'image':name,'transcription':text})
                    variants.append({'segments':count,'transcription':''.join(p['transcription'] for p in pieces),'pieces':pieces})
            boxes.append({**box,'variants':variants})
        target.write_text(json.dumps({'pdf_page':page,'engine':'NomNaSite_CRNN','geometry_version':2,'boxes':boxes,
          'status':'EXPERIMENT_NOT_ACCEPTED','translation_provided_to_model':False,'seconds':round(time.perf_counter()-start,2),
          'note':'Compare fixed segmentation settings; no OCR reference gold or automatic source replacement.'},ensure_ascii=False,indent=2),encoding='utf-8')
        print('NomNa short-column trial',page,len(boxes),'columns',round(time.perf_counter()-start,1),'seconds',flush=True)

if __name__=='__main__':main()

"""Read-only, whole-page holdout test of actual printed source glyphs.

No Quốc ngữ or held-out labels are used to choose a prediction. Labels from
the held-out page are used only after prediction to measure accuracy. Nothing
in this experiment writes working_candidates, Label, fileState or submission.
"""
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from thu_nghiem_goi_y_tu_anh import split_column
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
B=next((D/'02_nguon').glob('Cặp*'));O=D/'05_ra_soat_anh/dot_03/thu_nghiem_mau_anh'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def cells(page):
    a=load(D/f'05_ra_soat_anh/dot_03/nom_{page}/page.json');assert a['approval']
    im=Image.open(B/a['image']).convert('RGB');out=[]
    for box in a['boxes']:
        parts=split_column(im,box['points'],len(box['transcription']))
        for (ink,rect),c in zip(parts,box['transcription']):out.append((ink,rect,c))
    return im,out
def evaluate(train,test):
    _,tr=cells(train);im,te=cells(test)
    a=np.array([x[0].flatten()>0 for x in tr],dtype=np.float32)
    b=np.array([x[0].flatten()>0 for x in te],dtype=np.float32)
    ad=np.array([cv2.distanceTransform(255-x[0],cv2.DIST_L2,3).flatten() for x in tr])
    bd=np.array([cv2.distanceTransform(255-x[0],cv2.DIST_L2,3).flatten() for x in te])
    distances=((b@ad.T)/np.maximum(b.sum(1,keepdims=True),1)+(bd@a.T)/np.maximum(a.sum(1)[None,:],1))/2
    labels=list(dict.fromkeys(x[2] for x in tr));indices={c:[i for i,x in enumerate(tr) if x[2]==c] for c in labels}
    scores=np.array([distances[:,indices[c]].min(axis=1) for c in labels]).T
    predictions=[]
    for i,x in enumerate(te):
        order=np.argsort(scores[i]);j,k=int(order[0]),int(order[1]);c=labels[j]
        predictions.append(dict(index=i,prediction=c,gold=x[2],correct=c==x[2],
            seen_in_training=x[2] in indices,distance=float(scores[i,j]),margin=float(scores[i,k]-scores[i,j]),
            source_rect=x[1],training_rect=tr[int(np.argmin(np.where(np.array([q[2]==c for q in tr]),distances[i],np.inf)))][1]))
    seen=[r for r in predictions if r['seen_in_training']]
    summary=dict(train_page=train,test_page=test,test_characters=len(te),training_classes=len(labels),
        covered_characters=len(seen),covered_accuracy=sum(r['correct'] for r in seen)/len(seen),
        overall_accuracy=sum(r['correct'] for r in predictions)/len(predictions),confidence_bands=[])
    for distance,margin in [(0.6,0.4),(0.8,0.35),(1.0,0.3),(1.25,0.3),(1.5,0.25)]:
        s=[r for r in predictions if r['distance']<=distance and r['margin']>=margin]
        summary['confidence_bands'].append(dict(max_distance=distance,min_margin=margin,predictions=len(s),
            correct=sum(r['correct'] for r in s),accuracy=sum(r['correct'] for r in s)/len(s) if s else None))
    O.mkdir(parents=True,exist_ok=True);dest=O/f'{train}_to_{test}';dest.mkdir(exist_ok=True)
    for name,data in [('summary',summary),('predictions',predictions)]:
        (dest/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    font=ImageFont.truetype(str(D/'00_dau_vao_v2/NomNaTong.ttf'),38);sm=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',13)
    selected=sorted(predictions,key=lambda x:(x['distance'],-x['margin']))[:48]
    proof=Image.new('RGB',(1200,6*115),'white');dr=ImageDraw.Draw(proof)
    for i,r in enumerate(selected):
        x=(i%8)*150;y=(i//8)*115;crop=im.crop(tuple(r['source_rect']));crop.thumbnail((50,55));proof.paste(crop,(x,y))
        dr.text((x+57,y),r['prediction'],font=font,fill='black' if r['correct'] else 'red')
        dr.text((x,y+59),f"#{r['index']} d={r['distance']:.2f}",font=sm,fill='black')
        dr.text((x,y+78),f"margin={r['margin']:.2f}",font=sm,fill='black')
    proof.save(dest/'proof.png')
    return summary
if __name__=='__main__':
    result=dict(mode='EXPERIMENT_READ_ONLY_NOT_APPROVED',source_files_modified=False,results=[evaluate(326,325),evaluate(325,326)],
        note='Two-page feasibility check only. Confidence thresholds have not been independently validated for other pages.')
    (O/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False))

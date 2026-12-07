"""Detect vertical columns independently of OCR text and retain source coordinates."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from scipy.signal import find_peaks
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent

def prepare(page):
    out=HERE/'07_OCR_GPU/Cot_doc_v2';out.mkdir(parents=True,exist_ok=True)
    source=HERE/f'01_OCR/imgFromPdf/{page-1:03}.png'
    gray=np.array(Image.open(source).convert('L'));h,w=gray.shape
    binary=(gray<170).astype('uint8')
    count,labels,stats,_=cv2.connectedComponentsWithStats(binary,8)
    bw,bh,area=stats[:,cv2.CC_STAT_WIDTH],stats[:,cv2.CC_STAT_HEIGHT],stats[:,cv2.CC_STAT_AREA]
    small=(bw>=5)&(bw<=32)&(bh>=5)&(bh<=30)&(area>=15)&(area<=550);small[0]=False
    ornaments=small[labels]
    vertical=np.convolve(ornaments[int(.14*h):int(.82*h)].sum(axis=0).astype(float),np.ones(7)/7,'same')
    xs=np.arange(w)
    frame_left=int(np.argmax(np.where((xs>.08*w)&(xs<.25*w),vertical,0)))
    frame_right=int(np.argmax(np.where((xs>.68*w)&(xs<.86*w),vertical,0)))
    horizontal=np.convolve(ornaments[:,frame_left+10:frame_right-10].sum(axis=1).astype(float),np.ones(7)/7,'same')
    ys=np.arange(h)
    frame_top=int(np.argmax(np.where((ys>.06*h)&(ys<.14*h),horizontal,0)))
    frame_bottom=int(np.argmax(np.where((ys>.78*h)&(ys<.92*h),horizontal,0)))
    y0,y1=frame_top+35,frame_bottom-35
    text=(bw>=10)&(bw<=150)&(bh>=25)&(bh<=160)&(area>=120);text[0]=False
    ink=text[labels][y0:y1].sum(axis=0).astype(float)
    smooth=np.convolve(ink,np.ones(31)/31,'same')
    peaks,_=find_peaks(smooth,distance=int(.04*w),prominence=smooth.max()*.04)
    centers=[int(x) for x in peaks if frame_left+30<x<frame_right-30 and smooth[x]>=smooth.max()*.06]
    if not 4<=len(centers)<=12:raise ValueError(f'{page}: suspicious column count {len(centers)}')
    overlay=Image.fromarray(gray).convert('RGB');draw=ImageDraw.Draw(overlay)
    boxes=[]
    for i,c in enumerate(centers):
        left=max(frame_left+30,int((centers[i-1]+c)/2)-3 if i else frame_left+30)
        right=min(frame_right-30,int((c+centers[i+1])/2)+3 if i+1<len(centers) else frame_right-30)
        pixels=gray[y0:y1,left:right].copy()
        binary=cv2.threshold(pixels,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)[1]
        rules=cv2.morphologyEx(binary,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,max(80,pixels.shape[0]//4))))
        pixels[cv2.dilate(rules,np.ones((2,2),dtype=np.uint8))>0]=255
        name=f'{page-1:03}_c{len(centers)-i:02}.png'
        Image.fromarray(pixels).convert('RGB').save(out/name)
        points=[[left,y0],[right,y0],[right,y1],[left,y1]]
        boxes.append({'image':str(out/name),'points':points,'projection_mass':round(float(smooth[c]),2)})
        draw.rectangle((left,y0,right,y1),outline='red',width=3)
        draw.text((left,y0+5),str(len(centers)-i),fill='blue')
    boxes.reverse()
    overlay.thumbnail((850,1300));overlay.save(out/f'{page-1:03}_overlay.png')
    (out/f'{page-1:03}.json').write_text(json.dumps({'pdf_page':page,'algorithm':'ornamental frame detection + large-component vertical projection; no OCR labels used',
       'version':2,'frame':[frame_left,frame_top,frame_right,frame_bottom],
       'review_status':'CHUA_RA_DU_COT_TREN_ANH','boxes':boxes},ensure_ascii=False,indent=2),encoding='utf-8')
    return boxes

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pages',default='326,325,324,270,210,169');a=p.parse_args()
    for n in map(int,a.pages.split(',')):print(n,len(prepare(n)),flush=True)

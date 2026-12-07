"""Read-only experiment: rank dictionary glyphs by source-image stroke shape.

This uses the reviewed Quốc ngữ reading only to limit candidates. It does not
approve OCR, replace source text, or write Label/fileState. A poor visual match
must remain unresolved, not be filled from Quốc ngữ. Statistics are local
diagnostics, never the official v2.6 quality score.
"""
import argparse,csv,json,re,struct
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont

P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
B=next((D/'02_nguon').glob('Cặp*'));O=D/'05_ra_soat_anh/dot_03/thu_nghiem_goi_y'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')

fontfile=D/'00_dau_vao_v2/NomNaTong.ttf'
font=ImageFont.truetype(str(fontfile),64)
def cmap12():
    b=fontfile.read_bytes();u16=lambda o:struct.unpack_from('>H',b,o)[0];u32=lambda o:struct.unpack_from('>I',b,o)[0]
    tables={b[12+i*16:16+i*16]:(u32(20+i*16),u32(24+i*16)) for i in range(u16(4))}
    o=tables[b'cmap'][0];codes=set()
    for i in range(u16(o+2)):
        _,_,sub=struct.unpack_from('>HHI',b,o+4+8*i);t=o+sub
        if u16(t)!=12:continue
        for j in range(u32(t+12)):
            a,z,g=struct.unpack_from('>III',b,t+16+12*j)
            if g:codes.update(range(a,z+1))
    return codes

def normalize(ink):
    ys,xs=np.where(ink>0)
    if not len(xs):return np.zeros((40,40),np.uint8)
    crop=ink[ys.min():ys.max()+1,xs.min():xs.max()+1]
    scale=36/max(crop.shape);ww=max(1,round(crop.shape[1]*scale));hh=max(1,round(crop.shape[0]*scale))
    small=cv2.resize(crop,(ww,hh),interpolation=cv2.INTER_AREA)
    out=np.zeros((40,40),np.uint8);out[(40-hh)//2:(40-hh)//2+hh,(40-ww)//2:(40-ww)//2+ww]=small
    return np.where(out>95,255,0).astype(np.uint8)

def split_column(image,points,n):
    l=min(x for x,y in points);r=max(x for x,y in points);t=min(y for x,y in points);b=max(y for x,y in points)
    gray=np.array(image.convert('L'))[t:b,l:r]
    ink=np.where(gray<155,255,0).astype(np.uint8)
    # Remove long printed rules rather than their coordinates' whole margins.
    vertical=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((max(45,round((b-t)/n*1.7)),1),np.uint8))
    horizontal=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,max(34,round((r-l)*.85))),np.uint8))
    rules=cv2.dilate(vertical,np.ones((1,2),np.uint8))|horizontal
    ink=cv2.bitwise_and(ink,cv2.bitwise_not(rules))
    profile=(ink>0).sum(axis=1);active=np.where(profile>3)[0]
    if not len(active):raise ValueError('No body ink in source column')
    top=max(0,int(active[0])-1);bottom=min(len(profile),int(active[-1])+2)
    pitch=(bottom-top)/(n-.2)
    cuts=[top]
    smooth=np.convolve(profile,np.ones(3)/3,mode='same')
    for k in range(1,n):
        ideal=top+(k-.1)*pitch
        aa=max(cuts[-1]+2,round(ideal-.23*pitch));zz=min(bottom-2,round(ideal+.23*pitch))
        if aa>=zz:raise ValueError('Invalid cell split')
        candidates=np.arange(aa,zz+1);cost=smooth[candidates]+.06*np.abs(candidates-ideal)
        cuts.append(int(candidates[np.argmin(cost)]))
    cuts.append(bottom)
    return [(normalize(ink[a:z]),[l,t+a,r,t+z]) for a,z in zip(cuts,cuts[1:])]

@lru_cache(maxsize=10000)
def template(char):
    im=Image.new('L',(140,140),255);dr=ImageDraw.Draw(im);dr.text((15,10),char,font=font,fill=0)
    a=normalize(255-np.array(im));dt=cv2.distanceTransform(255-a,cv2.DIST_L2,3)
    return a,dt

def rank(ink,candidates):
    if not ink.any():return []
    dt=cv2.distanceTransform(255-ink,cv2.DIST_L2,3);out=[]
    for c in candidates:
        mask,dd=template(c)
        if not mask.any():continue
        distance=(float(dd[ink>0].mean())+float(dt[mask>0].mean()))/2
        out.append((c,round(distance,5)))
    return sorted(out,key=lambda x:x[1])

def main(page):
    codes=cmap12();dic={}
    with (D/'01_dong_ky_tu/tu_dien_chinh_bo_sung.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            c=r['SinoNom']
            if len(c)==1 and ord(c) in codes and not (0xE000<=ord(c)<=0xF8FF or ord(c)>=0xF0000):dic.setdefault(r['QuocNgu'].lower(),set()).add(c)
    expected=load(D/'05_ra_soat_anh/page_transcriptions.json')['vi'][str(333-page)]
    words=re.findall(r'[^\W_]+',expected)
    mapping=next(x for x in load(B/'bang_doi_ten_va_toa_do.json') if x['pdf_page']==page)
    source=Image.open(B/mapping['delivered']).convert('RGB');gold=None
    if page==326:
        p=load(D/'05_ra_soat_anh/dot_03/nom_326/page.json');regions=[(b['points'],len(b['transcription'])) for b in p['boxes']];gold=''.join(b['transcription'] for b in p['boxes'])
    else:
        g=load(W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{page-1:03}.json')['boxes']
        assert len(words)%len(g)==0,'Cannot assume a uniform column length for this page'
        n=len(words)//len(g)
        regions=[([[round(x*mapping['scale_x']),round(y*mapping['scale_y'])] for x,y in b['points']],n) for b in g]
    cells=[c for pts,n in regions for c in split_column(source,pts,n)]
    assert len(cells)==len(words)
    rows=[]
    for i,((ink,rect),word) in enumerate(zip(cells,words)):
        ranked=rank(ink,dic.get(word.lower(),set()));best=ranked[0] if ranked else ('',None)
        rows.append(dict(index=i,qn=word,source_rect=rect,prediction=best[0],distance=best[1],
            top3=ranked[:3],reviewed_source_char=gold[i] if gold else None,
            matches_reviewed_source=(gold[i]==best[0]) if gold else None))
    dest=O/str(page);dest.mkdir(parents=True,exist_ok=True)
    save(dest/'predictions.json',rows)
    summary=dict(page=page,characters=len(rows),mode='EXPERIMENT_NOT_APPROVED_FOR_SOURCE_REPLACEMENT',
        source_files_modified=False,official_quality_score=None)
    if gold:
        summary.update(matches=sum(r['matches_reviewed_source'] for r in rows),
            comparison_accuracy=sum(r['matches_reviewed_source'] for r in rows)/len(rows),
            gold_missing_from_candidate_set=sum(gold[i] not in dic.get(word.lower(),set()) for i,word in enumerate(words)))
    save(dest/'summary.json',summary)
    # Compact per-character review includes actual pixels, proposed glyph and
    # reading. A mismatch remains visible; it cannot be silently autoaccepted.
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',13);nom=ImageFont.truetype(str(fontfile),36)
    for offset in range(0,len(rows),72):
        subset=rows[offset:offset+72];im=Image.new('RGB',(1200,((len(subset)+11)//12)*105),'white');dr=ImageDraw.Draw(im)
        for j,r in enumerate(subset):
            x=j%12*100;y=j//12*105;l,t,rr,b=r['source_rect'];crop=source.crop((l,t,rr,b));crop.thumbnail((44,52));im.paste(crop,(x,y))
            dr.text((x+46,y),r['prediction'] or '?',font=nom,fill='black')
            color='red' if r['matches_reviewed_source'] is False else 'black'
            dr.text((x+2,y+58),f"{r['index']} {r['qn']}",font=small,fill=color)
            dr.text((x+2,y+80),str(r['distance']),font=small,fill=color)
        im.save(dest/f'proof_{offset//72:02}.png')
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--page',type=int,default=326);main(p.parse_args().page)

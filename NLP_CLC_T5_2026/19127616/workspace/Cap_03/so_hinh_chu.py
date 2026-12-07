"""Build an image-comparison bank from explicitly read source columns.

This is a candidate-retrieval aid. It never changes candidates.json, labels, or
submission files. Its internal cross-page diagnostic uses provisional AI
transcriptions and must not be reported as independent OCR accuracy or CER.
"""
import argparse,hashlib,json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
REVIEW=WORK/'Ra_soat_submission_20261129'
COLUMNS=HERE/'07_OCR_GPU/Cot_doc_v2'
OUT=HERE/'11_So_hinh_chu'

def mask_without_rules(path):
    gray=np.asarray(Image.open(path).convert('L'))
    mask=(gray<165).astype(np.uint8)
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask,8)
    height,width=mask.shape
    for i in range(1,count):
        x,y,w,h,area=stats[i]
        if h>height*.25 or (w>width*.8 and h<8) or (w<=3 and h>10 and (x<width*.25 or x>width*.75)):
            mask[labels==i]=0
    # Broken/dotted column rules are short components, so component-height
    # filtering alone does not remove them. Body glyphs occupy the centre.
    margin=max(6,round(width*.15))
    mask[:,:margin]=0;mask[:,-margin:]=0
    return mask

def lattice(mask):
    """Find low-ink seams of 24 uniformly spaced printed character slots."""
    projection=mask.sum(axis=1).astype(float)
    smooth=np.convolve(projection,np.ones(5),mode='same')
    best=None
    for pitch in np.arange(77,83.01,.25):
        for origin in range(10,41):
            seams=np.rint(origin+pitch*np.arange(25)).astype(int)
            if seams[-1]>=len(projection)-2:continue
            cost=float(smooth[seams].sum())+.03*(pitch-80)**2+.001*(origin-20)**2
            if best is None or cost<best[0]:best=(cost,float(origin),float(pitch))
    assert best is not None
    return best[1:]

def character(mask,origin,pitch,position):
    y0=max(0,int(round(origin+pitch*position)))
    y1=min(mask.shape[0],int(round(origin+pitch*(position+1))))
    crop=mask[y0:y1]
    ys,xs=np.where(crop)
    if len(xs)<12:return None
    cropped=crop[ys.min():ys.max()+1,xs.min():xs.max()+1]
    canvas=Image.new('L',(48,48),0)
    image=Image.fromarray(cropped*255)
    image.thumbnail((42,42),Image.Resampling.BILINEAR)
    canvas.paste(image,((48-image.width)//2,(48-image.height)//2))
    vector=np.asarray(canvas,dtype=np.float32).reshape(-1)/255
    vector/=max(float(np.linalg.norm(vector)),1e-8)
    return vector,np.asarray(canvas)

def query_page(number,bank,entries,pictures,render_boards=True):
    """Render candidate boards for an unread page; no candidate is promoted."""
    plan=json.loads((COLUMNS/f'{number-1:03}.json').read_text(encoding='utf-8'))
    destination=OUT/f'page_{number:03}';destination.mkdir(exist_ok=True)
    result=[]
    for col,box in enumerate(plan['boxes'],1):
        path=Path(box['image']);mask=mask_without_rules(path);origin,pitch=lattice(mask)
        items=[]
        for position in range(24):
            cut=character(mask,origin,pitch,position)
            if cut is None:continue
            vector,picture=cut;similarities=bank@vector
            order=np.argsort(-similarities);top=[];seen=set()
            for j in order:
                label=entries[int(j)]['character']
                if label in seen:continue
                seen.add(label);top.append(int(j))
                if len(top)==3:break
            first,second=top[:2];score=float(similarities[first]);margin=score-float(similarities[second])
            item={'page':number,'column':col,'grid_slot':position+1,
                  'candidates':[{'character':entries[j]['character'],'codepoint':entries[j]['codepoint'],
                                  'image_cosine':float(similarities[j]),'reference_index':j} for j in top],
                  'passes_candidate_threshold':score>=.90 and margin>=.06,
                  'source_image':str(path),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                  'requires_direct_source_review':True,'promoted_to_dataset':False}
            result.append(item);items.append((item,picture,top))
        if not render_boards:continue
        board=Image.new('RGB',(900,40+78*max(1,len(items))),'white');draw=ImageDraw.Draw(board)
        draw.text((5,5),f'P{number} C{col}: SOURCE | reference-image candidates; 24-slot layout assumption, verify source',fill='black')
        for i,(item,picture,top) in enumerate(items):
            y=35+i*78;draw.text((4,y+2),f"slot {item['grid_slot']} {'candidate' if item['passes_candidate_threshold'] else 'uncertain'}",fill='black')
            for k,pic in enumerate([picture]+[pictures[j] for j in top]):
                im=Image.fromarray(255-pic).convert('RGB').resize((60,60));board.paste(im,(180+k*175,y))
                if k:draw.text((245+k*175,y+8),entries[top[k-1]]['codepoint'],fill='black')
        board.save(destination/f'column_{col:02}.png')
    payload={'page':number,'layout_status':'ASSUMED_24_SLOTS_PER_COLUMN_REQUIRES_SOURCE_REVIEW',
             'candidate_only':True,'dataset_modified':False,'items':result}
    (destination/'candidates.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'query_page':number,'candidate_slots':len(result),'threshold_candidate_slots':sum(x['passes_candidate_threshold'] for x in result),
                      'dataset_modified':False,'output':str(destination)},ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query-page',type=int,action='append',default=[])
    parser.add_argument('--query-range',type=int,nargs=2,metavar=('START','END'))
    parser.add_argument('--reuse-bank',action='store_true',help='Use existing immutable reference labels/vectors; skip rebuilding internal diagnostics.')
    parser.add_argument('--no-boards',action='store_true',help='Write candidate JSON only; source column images remain available.')
    options=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if options.query_range:
        start,end=options.query_range;assert 169<=start<=end<=326
        options.query_page.extend(range(start,end+1))
    options.query_page=list(dict.fromkeys(options.query_page))
    if options.reuse_bank:
        data=np.load(OUT/'glyph_bank.npz')
        entries=json.loads((OUT/'glyph_bank.json').read_text(encoding='utf-8'))
        assert len(entries)==len(data['vectors'])==len(data['pictures'])
        for page in options.query_page:
            query_page(page,data['vectors'],entries,data['pictures'],not options.no_boards)
        return
    reference_pages=sorted(int(p.name.split('_')[1]) for p in REVIEW.glob('cap03_*_doc_tay.json'))
    metadata=[json.loads((REVIEW/f'cap03_{p}_doc_tay.json').read_text(encoding='utf-8')) for p in reference_pages]
    excluded={(170,1,18),(170,1,19),(170,3,15),(170,5,7)}
    entries=[];vectors=[];pictures=[];grids=[]
    for page in metadata:
        number=page['nom_pdf_page'];columns=page['columns_right_to_left']
        masks=[mask_without_rules(COLUMNS/f'{number-1:03}_c{i:02}.png') for i in range(1,len(columns)+1)]
        full=[lattice(m) for text,m in zip(columns,masks) if len(text)==24]
        origin,pitch=map(float,np.median(full,axis=0))
        for col,(text,mask) in enumerate(zip(columns,masks),1):
            if (number==171 and col in (4,5)) or (number==172 and col in (2,3)) or (number==174 and col in (1,2)) or (number==177 and col in (4,6)) or (number==179 and col in (4,5)) or (number==182 and col in (9,10)) or (number==184 and col in (8,9)) or (number==193 and col in (6,7)) or (number==198 and col in (6,7,8)):
                continue # Centered large title/subtitle are not a 24-slot body column.
            start,step=lattice(mask) if len(text)==24 else (origin,pitch)
            path=COLUMNS/f'{number-1:03}_c{col:02}.png'
            grids.append({'page':number,'column':col,'origin_y':start,'pitch_y':step,'characters':len(text),
                          'image':str(path),'image_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            for i,label in enumerate(text):
                if label=='□' or (number,col,i+1) in excluded:continue
                result=character(mask,start,step,i)
                if result is None:continue
                vector,picture=result
                entries.append({'page':number,'column':col,'position':i+1,'character':label,'codepoint':f'U+{ord(label):04X}',
                                'reference_status':'PROVISIONAL_AI_IMAGE_TRANSCRIPTION_NOT_INDEPENDENT_GOLD'})
                vectors.append(vector);pictures.append(picture)
    bank=np.stack(vectors);pages=np.array([x['page'] for x in entries]);glyphs=np.array([x['character'] for x in entries])
    similarities=bank@bank.T
    predictions=[]
    for i,e in enumerate(entries):
        eligible=np.flatnonzero(pages!=e['page'])
        seen_label=bool(np.any(glyphs[eligible]==e['character']))
        order=eligible[np.argsort(-similarities[i,eligible])]
        top=[];seen=set()
        for j in order:
            if glyphs[j] in seen:continue
            seen.add(glyphs[j]);top.append(int(j))
            if len(top)==3:break
        first,second=top[:2];score=float(similarities[i,first]);margin=score-float(similarities[i,second])
        predictions.append({'reference_index':i,'candidate_indices':top,'score':score,'margin':margin,
                            'reference_label_seen_in_other_pages':seen_label,
                            'matches_ai_reference':bool(glyphs[first]==e['character']),
                            'passes_candidate_threshold':bool(score>=.90 and margin>=.06)})
    accepted=[x for x in predictions if x['passes_candidate_threshold']]
    report={'diagnostic_type':'INTERNAL_CROSS_PAGE_IMAGE_RETRIEVAL_AGAINST_AI_REFERENCES',
       'independent_gold':False,'dataset_modified':False,'promote_to_dataset':False,'reference_pages':reference_pages,
       'reference_positions':len(entries),'distinct_glyphs':len(set(glyphs)),
       'cross_page_queries':len(predictions),'seen_label_cross_page_queries':sum(x['reference_label_seen_in_other_pages'] for x in predictions),
       'unseen_label_cross_page_queries':sum(not x['reference_label_seen_in_other_pages'] for x in predictions),
       'top1_matches_ai_reference':sum(x['matches_ai_reference'] for x in predictions),
       'candidate_threshold':{'image_cosine':.90,'different_label_margin':.06},
       'threshold_queries':len(accepted),'threshold_matches_ai_reference':sum(x['matches_ai_reference'] for x in accepted),
       'threshold_queries_with_unseen_label':sum(not x['reference_label_seen_in_other_pages'] for x in accepted),
       'excluded_contextual_positions':sorted(excluded),
       'limitation':'AI reference transcriptions and automatic slot crops may be wrong. These are candidate-retrieval diagnostics, not independent CER/accuracy. Open source/candidate images before any promotion.'}
    np.savez_compressed(OUT/'glyph_bank.npz',vectors=bank,pictures=np.stack(pictures))
    for name,value in [('glyph_bank.json',entries),('column_grids.json',grids),('cross_page_candidates.json',predictions),('pilot_report.json',report)]:
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    # Audit board: highest-scoring wrong candidates first, followed by the least-separated candidates.
    selected=sorted(predictions,key=lambda x:(x['matches_ai_reference'],-x['score']))[:24]
    board=Image.new('RGB',(900,24*78+30),'white');draw=ImageDraw.Draw(board)
    draw.text((5,5),'SOURCE | three source-image candidates (hex labels); AI-reference diagnostic only',fill='black')
    for line,item in enumerate(selected):
        y=30+line*78;i=item['reference_index'];e=entries[i]
        draw.text((4,y+2),f"P{e['page']} C{e['column']}:{e['position']} {e['codepoint']}",fill='black')
        for k,j in enumerate([i]+item['candidate_indices']):
            im=Image.fromarray(255-pictures[j]).convert('RGB').resize((60,60))
            board.paste(im,(190+k*170,y))
            draw.text((254+k*170,y+8),entries[j]['codepoint'],fill='black')
        draw.text((4,y+30),f"{item['score']:.3f} gap {item['margin']:.3f}",fill='black')
    board.save(OUT/'audit_board.png')
    print(json.dumps(report,ensure_ascii=False))
    for page in options.query_page:query_page(page,bank,entries,pictures,not options.no_boards)

if __name__=='__main__':main()

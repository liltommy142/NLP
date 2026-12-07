"""Extract original embedded JPEGs; preserve page numbering and original pixels."""
import hashlib,json,shutil
from pathlib import Path
from PIL import Image,ImageDraw
from pypdf import PdfReader
from pypdf.generic import ContentStream
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
pdf=next((W/'00_Dau_vao/PDF/Cap_03_Han_Nom').glob('*.pdf'));book=pdf.stem
B=D/'02_nguon'/book;B.mkdir(parents=True,exist_ok=True)
target=B/pdf.name
if not target.exists():shutil.copy2(pdf,target)
assert hashlib.sha256(target.read_bytes()).digest()==hashlib.sha256(pdf.read_bytes()).digest()
r=PdfReader(pdf);assets={x.name.rsplit('.',1)[0]:x for x in r.pages[0].images}
mapping=[]
for i,page in enumerate(r.pages,1):
    draws=[str(args[0]).lstrip('/') for args,op in ContentStream(page.get_contents(),r).operations if op==b'Do']
    assert len(draws)==1,(i,draws)
    asset=assets[draws[0]];assert asset.name.endswith('.jpg')
    folder='ch' if 169<=i<=326 else 'vi' if 7<=i<=164 else 'phan_loai_cho_ra'
    dest=B/folder/f'{book}.{i:03}.jpg';dest.parent.mkdir(exist_ok=True)
    if not dest.exists():dest.write_bytes(asset.data)
    with Image.open(dest) as native:sz=native.size
    old=W/f'Cap_03/01_OCR/imgFromPdf/{i-1:03}.png'
    with Image.open(old) as prior:oldsize=prior.size
    mapping.append(dict(pdf_page=i,delivered=dest.relative_to(B).as_posix(),native_size=list(sz),
        previous_image=str(old),previous_size=list(oldsize),scale_x=sz[0]/oldsize[0],scale_y=sz[1]/oldsize[1],sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
    if i%50==0:print('Original JPEG pages extracted:',i,flush=True)
(B/'bang_doi_ten_va_toa_do.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf8')
pairs={'pairs':[{'ch':[f'{book}.{p:03}.jpg'],'vi':[f'{book}.{333-p:03}.jpg']} for p in range(326,168,-1)]}
(B/f'{book}_image_map.json').write_text(json.dumps(pairs,ensure_ascii=False,indent=2),encoding='utf8')
# Pilot source169: the page and VI164 were opened and read by the AI reviewer.
# Correct short-column, Amen and closing-title boxes, not the old huge blank box.
meta=json.loads((W/'Ra_soat_submission_20261129/cap03_169_doc_tay.json').read_text(encoding='utf8'))
oldboxes=json.loads((W/'Cap_03/07_OCR_GPU/Cot_doc_v2/168.json').read_text(encoding='utf8'))['boxes']
cols=meta['columns_right_to_left'];boxes=[]
for col,text in zip(oldboxes[:5],cols[:5]):
    pts=col['points'];boxes.append((text,[pts[0][0],390,pts[1][0],2306]))
assert cols[5].endswith('亞綿')
boxes.extend([(cols[5][:-2],[725,390,801,945]),('亞綿',[725,1100,801,1265]),('終畢',[635,1330,706,1510])])
snapshot=json.loads((D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json').read_text(encoding='utf8'))
rows=[x for x in snapshot if x['id'].startswith('Cap03.169.')]
assert ''.join(c for c,b in boxes)==''.join(x['han'] for x in rows)
qn=' '.join(x['viet'] for x in rows);assert qn.endswith('Chung tất.')
pilot=D/'03_pilot_Label';pilot.mkdir(exist_ok=True)
allpilot=[]
for side,page,items in [('ch',169,boxes),('vi',164,[(qn[:-len('Chung tất.')].rstrip(),[160,525,1580,1410]),('Chung tất.',[610,1625,1120,1750])])]:
    entry=mapping[page-1];sx=entry['scale_x'];sy=entry['scale_y']
    destination=pilot/side;destination.mkdir(exist_ok=True)
    image_name=Path(entry['delivered']).name;shutil.copy2(B/entry['delivered'],destination/image_name)
    label=[]
    for text,(x1,y1,x2,y2) in items:
        pts=[[round(x1*sx),round(y1*sy)],[round(x2*sx),round(y1*sy)],[round(x2*sx),round(y2*sy)],[round(x1*sx),round(y2*sy)]]
        assert all(0<=x<=entry['native_size'][0] and 0<=y<=entry['native_size'][1] for x,y in pts)
        label.append(dict(transcription=text,points=pts))
    image_path=f'{side}/{image_name}'
    (destination/'Label.txt').write_text(image_path+'\t'+json.dumps(label,ensure_ascii=False)+'\n',encoding='utf8')
    (destination/'fileState.txt').write_text(image_path+'\t0\n',encoding='utf8')
    im=Image.open(destination/image_name).convert('RGB');draw=ImageDraw.Draw(im)
    for n,b in enumerate(label,1):
        pp=b['points'];draw.rectangle([tuple(pp[0]),tuple(pp[2])],outline='red',width=2);draw.text(tuple(pp[0]),str(n),fill='blue')
    im.save(pilot/f'{side}_bbox_review.png')
    flat=''.join(x['transcription'] for x in label);expected=''.join(x['han' if side=='ch' else 'viet'] for x in rows)
    assert ''.join(flat.split())==''.join(expected.split())
    allpilot.append(dict(side=side,image=image_name,boxes=len(label),text_conservation=True))
(pilot/'verification.json').write_text(json.dumps(dict(pages=allpilot,native_coordinates=True,bbox_review='REQUIRES_VISUAL_INSPECTION',cross_page_sentence_pending=True,
    submission_ready=False,reason='Page169 begins with a sentence continued from page170. Remaining pages have not received final Label synchronization.'),ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'pages':len(mapping),'native_jpegs':True,'pilot':str(pilot),'book_directory':str(B)},ensure_ascii=False))

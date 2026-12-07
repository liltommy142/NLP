"""Source-image transcription and physical column Label for Nôm PDF326.

Prepare before acceptance. Dictionary agreement cannot approve a glyph reading.
The source image, vertical proof and native bounding boxes must be inspected.
"""
import argparse,copy,hashlib,json,unicodedata,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
B=next((D/'02_nguon').glob('Cặp*'));O=D/'05_ra_soat_anh/dot_03/nom_326'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

# Each record follows one actual printed column, right to left; not a sentence
# pasted into a legacy OCR box. Coordinates are on the original 1920x2725 PNG.
columns=[
    ('title','段次台𨒒𠃩',[1330,930,1458,1650]),
    ('subtitle1','吶𧗱仍斫魔鬼排達濫垠阻仍几別𢜝罪磊命麻固意悶除改',[1227,351,1325,2250]),
    ('subtitle2','吏割義罷塊麻事苓仍几𱍸㐌約泑時常𱒁無益',[1127,579,1227,2090]),
    ('body1','固𡗉几㐌別𢗼事磊命㐌犯麻悶補塘罪仍麻魔鬼吏𱒁飭嚉',[1027,350,1127,2250]),
    ('body2','詐几𱍸浪命唉群特𤯩𥹰𣈜𢖕仕呂吏拱特庄𢗼之魔鬼常排',[927,350,1027,2250]),
    ('body3','理怒理箕朱奴浪沛𢗼處跡件怒沛攑朱衝役編箕㐌庄丕時',[827,350,927,2250]),
    ('body4','庄固理芾麻料役靈魂朱論特共庄固理芾朱安𢚸麻濫役苓',[727,350,827,2250]),
    ('body5','特塊𱍸𦉼斫魔鬼排達麻固𡗉𠊚㐌默沛斫𱍸初𫢩吧恒𣈜群',[627,350,727,2250]),
    ('body6','固𡗉几拱默沛奴如丕女雙離仍几㐌沛困難体𱍸時庄𥙩理',[527,350,627,2250]),
    ('body7','芾麻助命特沒沛責命爲㐌𧜐乃濫丙仍役濫朱名吒奇創吧',[427,350,527,2250]),
]

def prepare():
    O.mkdir(parents=True,exist_ok=True)
    if (O/'page.json').exists() and load(O/'page.json').get('approval'):
        history=O/'history';history.mkdir(exist_ok=True)
        rev=history/f'{len(list(history.iterdir()))+1:03}';rev.mkdir()
        for name in ['page.json','source_changes.json','vertical_source_proof.png','full_page_overlay.png']:
            if (O/name).exists():shutil.copy2(O/name,rev/name)
    mapping=next(x for x in load(B/'bang_doi_ten_va_toa_do.json') if x['pdf_page']==326)
    native=Image.open(B/mapping['delivered']).convert('RGB');boxes=[]
    original=Image.open(W/'Cap_03/01_OCR/imgFromPdf/325.png').convert('RGB')
    font=ImageFont.truetype(str(D/'00_dau_vao_v2/NomNaTong.ttf'),56)
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    proof=Image.new('RGB',(1900,2000),'white');dr=ImageDraw.Draw(proof)
    for i,(name,text,(l,t,r,b)) in enumerate(columns):
        assert len(text)==(5 if i==0 else 19 if i==2 else 24)
        text=unicodedata.normalize('NFC',text)
        pts=[[round(x*mapping['scale_x']),round(y*mapping['scale_y'])] for x,y in [(l,t),(r,t),(r,b),(l,b)]]
        boxes.append(dict(transcription=text,points=pts,difficult=False))
        x=i*190;dr.text((x+4,5),name,font=small,fill='black')
        crop=original.crop((l,t,r,b));crop.thumbnail((90,1900));proof.paste(crop,(x,40))
        # Source cells span the column. Preserve their vertical reading order.
        for j,c in enumerate(text):dr.text((x+103,40+j*78),c,font=font,fill='black')
    draw=ImageDraw.Draw(native)
    for i,b in enumerate(boxes,1):
        p=[tuple(x) for x in b['points']];draw.line(p+[p[0]],fill='red',width=1);draw.text(p[0],str(i),fill='blue')
    native.save(O/'full_page_overlay.png');proof.save(O/'vertical_source_proof.png')
    save(O/'page.json',dict(side='ch',pdf_page=326,image=mapping['delivered'],image_sha256=sha(B/mapping['delivered']),
        boxes=boxes,approval=False,source_transcription='Direct image reading with source-to-font glyph comparisons; Unicode31481 verified by identical font outline and external dictionary.',
        dictionary_review_separate=True))
    save(O/'unicode_sources.json',dict(
        ra=dict(source_reading='ra',unicode='U+31481',legacy_font_code='U+F1710',
            font_proof='Exactly identical glyf bytes in supplied NomNaTong.ttf; both glyphs visually compared to source.',
            sources=['https://hvdic.thivien.net/wnom/%F0%B1%92%81','https://nomnaviet.com/word/ra']),
        go=dict(unicode='U+6511',sources=['https://www.hannom-rcv.org/Lookup-CHNC.html?uiLang=vi','https://nomnaviet.com/character/%F0%B1%A0%86']),
        note='No blanket replacement of similar-looking source glyphs or automatic approval of other pages.'))
    print('10 physical columns prepared, 216 source characters. Active source/Label unchanged until acceptance.')

def accept():
    p=load(O/'page.json');assert sha(B/p['image'])==p['image_sha256']
    assert (O/'vertical_source_proof.png').exists() and (O/'full_page_overlay.png').exists()
    rows=load(D/'working_candidates.json');old=copy.deepcopy(rows);by={r['id']:r for r in rows}
    texts=[x['transcription'] for x in p['boxes']]
    edits={
        'Cap03.326.1_TIEUDE':texts[0],
        'Cap03.326.1_PHUDE_01':texts[1],
        'Cap03.326.1_PHUDE_02':texts[2],
        'Cap03.326.1_NOIDUNG':texts[3]+texts[4][:20],
        'Cap03.326.2':texts[4][20:]+texts[5]+texts[6]+texts[7][:2],
        'Cap03.326.3':texts[7][2:]+texts[8][:10],
        'Cap03.326.4':texts[8][10:]+texts[9],
    }
    assert ''.join(edits.values())==''.join(texts)
    changes=[]
    for k,h in edits.items():
        r=by[k];assert r['source_pages']['han']==[326]
        changes.append(dict(id=k,before=r['han'],after=h))
        r['han']=h;r['source_ocr_review_v26']='AI_DIRECT_IMAGE_REVIEW_PDF326'
        r['character_review_pending']=['Adjudicate dictionary differences after source OCR; do not inherit legacy final labels.']
        r['resolved_source_labels']=False
    for cap in ['Cap_01','Cap_02']:
        assert [r for r in rows if r['cap']==cap]==[r for r in old if r['cap']==cap]
    backup=O/'before_working_candidates.json'
    if not backup.exists():backup.write_bytes((D/'working_candidates.json').read_bytes())
    label=B/'ch/Label.txt';state=B/'ch/fileState.txt'
    for f in [label,state]:
        backup=O/('before_'+f.name)
        if not backup.exists():backup.write_bytes(f.read_bytes())
    lines=label.read_text(encoding='utf8').splitlines();found=0
    for i,line in enumerate(lines):
        n,data=line.split('\t',1)
        if n==p['image']:lines[i]=n+'\t'+json.dumps(p['boxes'],ensure_ascii=False);found+=1
    assert found==1;label.write_text('\n'.join(lines)+'\n',encoding='utf8')
    lines=state.read_text(encoding='utf8').splitlines()
    for i,line in enumerate(lines):
        n,v=line.rsplit('\t',1)
        if n==p['image']:lines[i]=n+'\t1'
    state.write_text('\n'.join(lines)+'\n',encoding='utf8')
    v=load(D/'05_ra_soat_anh/page_transcriptions.json');v.setdefault('ch',{})['326']=''.join(texts);save(D/'05_ra_soat_anh/page_transcriptions.json',v)
    p.update(approval=True,fileState=1,reviewer='AI_DIRECT_IMAGE_REVIEW',
        label_payload_sha256=hashlib.sha256(json.dumps(p['boxes'],ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest(),
        overlay_sha256=sha(O/'full_page_overlay.png'),proof_sha256=sha(O/'vertical_source_proof.png'),
        scope='Complete printed Nôm source columns; sentence boundary and dictionary judgments remain separate.')
    save(O/'page.json',p);save(O/'source_changes.json',dict(changes=changes,cap1_cap2_unchanged=True))
    save(D/'working_candidates.json',rows)
    v=load(D/'tien_do.json');v.update(nom_source_pages_completed=1,last_completed_source_page='Nôm326',submission_ready=False,derived_files_stale=True);save(D/'tien_do.json',v)
    print('Source OCR and physical column Label updated. Derived alignment/CSV/XLSX must be rebuilt before use.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','accept']);args=parser.parse_args()
    if args.command=='prepare':prepare()
    else:accept()

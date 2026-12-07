"""Prepare/accept image-backed page Label revisions with stable provenance.

Preparation never changes the active Label. Accept only after opening the native
overlay and verifying every transcription. This utility does not infer text from
the alignment table or authorize unseen pages.
"""
import argparse,copy,hashlib,json,unicodedata
from pathlib import Path
from PIL import Image,ImageDraw

P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
B=next((D/'02_nguon').glob('Cặp*'));R=D/'05_ra_soat_anh/dot_03'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
flat=lambda s:''.join(unicodedata.normalize('NFC',s).split())
def prepare_vi():
    mappings={x['pdf_page']:x for x in load(B/'bang_doi_ten_va_toa_do.json')}
    frozen={n:json.loads(data) for n,data in (line.split('\t',1) for line in (D/'00_dau_vao_v2/Label_VIET.txt').read_text(encoding='utf8').splitlines())}
    expected=load(D/'05_ra_soat_anh/page_transcriptions.json')['vi']
    for page in [7,8,56,57]:
        old=copy.deepcopy(frozen[f'Cap03.{page:03}.png']);review=[]
        if page==7:
            # The old OCR saw only the first of the five italic source lines.
            old[1]['transcription']='ĐOẠN THỨ HAI MƯƠI CHÍN'
            subtitle=[
                ('Nói về những chước ma quỷ bày đặt',[329,597,1548,680]),
                ('làm ngăn trở những kẻ biết sợ tội lỗi',[280,714,1600,794]),
                ('mình mà có ý muốn chừa cải. Lại cắt',[280,838,1600,918]),
                ('nghĩa bởi đâu mà sự lành những kẻ ấy',[277,958,1600,1040]),
                ('đã ước ao thì thường ra vô ích.',[400,1082,1460,1160]),
            ]
            extra=[dict(transcription=t,points=[[l,y],[rr,y],[rr,b],[l,b]]) for t,(l,y,rr,b) in subtitle]
            old=old[1:2]+extra+old[3:]
            for b in old:
                t=b['transcription']
                if t.startswith('-dối'):t=t[1:]
                t=t.replace('được đầu.', 'được đâu.').replace('nhiều kề','nhiều kẻ')
                b['transcription']=t
        elif page==8:
            old[0]['transcription']=old[0]['transcription'].replace('rôi linh hôn','rỗi linh hồn')
            old[6]['transcription']=old[6]['transcription'].replace('ru 2','ru ?')
        elif page==56:
            old[0]['transcription']=old[0]['transcription'].replace('bông chốc','bỗng chốc')
            old[14]['transcription']=old[14]['transcription'].replace('thể .','thể')
            old[-1]['transcription']=old[-1]['transcription'].removesuffix(" '")
        else:
            old=old[1:-1]
            old[0]['transcription']=old[0]['transcription'].removesuffix(':')
            old[7]['transcription']=old[7]['transcription'].replace('kề ấy','kẻ ấy')
        m=mappings[page];name=m['delivered'];im=Image.open(B/name).convert('RGB')
        boxes=[]
        for b in old:
            pts=[[round(x*m['scale_x']),round(y*m['scale_y'])] for x,y in b['points']]
            # One native pixel of padding prevents rounding from clipping ink.
            l=min(x for x,y in pts)-1;rr=max(x for x,y in pts)+1
            t=min(y for x,y in pts)-1;bb=max(y for x,y in pts)+1
            pts=[[l,t],[rr,t],[rr,bb],[l,bb]]
            boxes.append(dict(transcription=b['transcription'],points=pts,difficult=False))
        assert flat(' '.join(b['transcription'] for b in boxes))==flat(expected[str(page)]),page
        assert all(0<=x<im.width and 0<=y<im.height for b in boxes for x,y in b['points'])
        out=R/f'vi_{page:03}';out.mkdir(parents=True,exist_ok=True)
        save(out/'page.json',dict(side='vi',pdf_page=page,image=name,image_sha256=sha(B/name),
            boxes=boxes,transcription_source='Direct source-image reading, frozen OCR line geometry rescaled to native JPG; missing italic lines drawn individually.',
            approval=False,scope='Complete Quốc ngữ source page, not Nôm or final character alignment'))
        draw=ImageDraw.Draw(im)
        for i,b in enumerate(boxes,1):
            pts=[tuple(p) for p in b['points']];draw.line(pts+[pts[0]],fill='red',width=1)
            draw.text((max(0,pts[0][0]-15),pts[0][1]),str(i),fill='blue')
        im.save(out/'overlay.png')
        print(page,len(boxes),'lines prepared; active Label unchanged')

def accept(page):
    out=R/f'vi_{page:03}';p=load(out/'page.json')
    assert p['side']=='vi' and p['pdf_page']==page and sha(B/p['image'])==p['image_sha256']
    assert (out/'overlay.png').exists()
    expected=load(D/'05_ra_soat_anh/page_transcriptions.json')['vi'][str(page)]
    assert flat(' '.join(b['transcription'] for b in p['boxes']))==flat(expected)
    label=B/'vi/Label.txt';state=B/'vi/fileState.txt'
    for f in [label,state]:
        back=out/('before_'+f.name)
        if not back.exists():back.write_bytes(f.read_bytes())
    lines=label.read_text(encoding='utf8').splitlines();found=0
    for i,line in enumerate(lines):
        n,data=line.split('\t',1)
        if n==p['image']:lines[i]=n+'\t'+json.dumps(p['boxes'],ensure_ascii=False);found+=1
    assert found==1
    label.write_text('\n'.join(lines)+'\n',encoding='utf8')
    lines=state.read_text(encoding='utf8').splitlines();found=0
    for i,line in enumerate(lines):
        n,s=line.rsplit('\t',1)
        if n==p['image']:lines[i]=n+'\t1';found+=1
    assert found==1
    state.write_text('\n'.join(lines)+'\n',encoding='utf8')
    # Maintain the existing integrity check with the newly inspected line boxes.
    approvals_path=D/'05_ra_soat_anh/VI_4_trang_da_doc_va_kiem_tra.json';a=load(approvals_path)
    item=next(x for x in a['pages'] if x['pdf_page']==page)
    item.update(label_payload_sha256=hashlib.sha256(json.dumps(p['boxes'],ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest(),
        overlay_sha256=sha(out/'overlay.png'),scope='Complete page; individual physical text-line boxes inspected on native JPG',evidence=str(out/'page.json'))
    save(approvals_path,a)
    p.update(approval=True,reviewer='AI_DIRECT_IMAGE_REVIEW',native_overlay_sha256=sha(out/'overlay.png'),fileState=1)
    save(out/'page.json',p)
    print(page,'accepted with',len(p['boxes']),'source-line boxes')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare_vi','accept_vi']);parser.add_argument('--page',type=int)
    args=parser.parse_args()
    if args.command=='prepare_vi':prepare_vi()
    else:
        assert args.page in [7,8,56,57]
        accept(args.page)

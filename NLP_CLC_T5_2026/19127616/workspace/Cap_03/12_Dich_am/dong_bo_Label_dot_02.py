"""Synchronize four directly read Quốc ngữ pages, without approving Nôm pages."""
import hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw

P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';O=D/'05_ra_soat_anh'
B=next((D/'02_nguon').glob('Cặp*'))
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')

def main():
    r=load(D/'working_candidates.json');rows=[x for x in r if x['cap']=='Cap_03']
    page_text={}
    for page in [7,8,56,57]:
        parts=[]
        for x in rows:
            if page not in x['source_pages']['viet']:continue
            if len(x['source_pages']['viet'])==1:parts.append(x['viet'])
            else:parts.append(x['source_page_text']['viet'][str(page)])
        page_text[str(page)]=' '.join(' '.join(parts).split())
    assert page_text['57'].startswith('Trời cùng') and page_text['57'].endswith('ấy nữa.')
    assert page_text['56'].endswith('Đức Chúa')
    assert page_text['8'].startswith('việc rỗi linh hồn mình mà chớ.')
    assert not any(s in ''.join(page_text.values()) for s in ['^>=','ru 2','kề ấy','bông chốc'])
    target=B/'vi/Label.txt';backup=O/'Label_VI_truoc_dot_02.txt'
    if not backup.exists():backup.write_bytes(target.read_bytes())
    output=[];audit=[]
    for line in target.read_text(encoding='utf8').splitlines():
        name,data=line.split('\t',1);page=int(Path(name).stem.rsplit('.',1)[-1])
        if str(page) not in page_text:output.append(line);continue
        text=page_text[str(page)]
        if page==7:
            title,rest=text.split(' Nói về',1);subtitle,body=('Nói về'+rest).split(' Có nhiều kẻ',1)
            regions=[(title,[145,170,650,207]),(subtitle,[108,245,670,477]),('Có nhiều kẻ'+body,[97,511,696,979])]
        elif page==8:regions=[(text,[70,214,723,874])]
        elif page==56:
            a,b=text.split(' Ví bằng',1)
            regions=[(a,[69,217,697,428]),('Ví bằng'+b,[69,465,717,861])]
        else:regions=[(text,[96,231,679,818])]
        boxes=[]
        for text,(l,t,rr,b) in regions:
            boxes.append(dict(transcription=text,points=[[l,t],[rr,t],[rr,b],[l,b]],difficult=False))
        assert ' '.join(b['transcription'] for b in boxes)==page_text[str(page)]
        output.append(name+'\t'+json.dumps(boxes,ensure_ascii=False))
        im=Image.open(B/name).convert('RGB');draw=ImageDraw.Draw(im)
        for i,box in enumerate(boxes,1):
            pts=[tuple(z) for z in box['points']];draw.line(pts+[pts[0]],fill='red',width=2)
            draw.text((pts[0][0]+2,pts[0][1]+2),str(i),fill='red')
        im.save(O/f'VI_{page:03}_Label_overlay.png')
        audit.append(dict(side='vi',pdf_page=page,boxes=len(boxes),
                          transcription_review='AI_DIRECT_IMAGE_REVIEW',
                          native_overlay_review='PENDING',fileState=0))
    target.write_text('\n'.join(output)+'\n',encoding='utf8')
    save(O/'page_transcriptions.json',dict(vi=page_text,ch={},
        note='Four Quốc ngữ source pages directly read. This overrides baseline page expectations only for reviewed pages. Nôm source pages remain pending.'))
    save(O/'Label_dot_02.json',dict(pages=audit,
        backup_sha256=hashlib.sha256(backup.read_bytes()).hexdigest(),
        full_nom_label_sync=False,full_book_quality_approval=False))
    print('Updated four Quốc ngữ Label pages; all fileState remain0. Native overlays require inspection.')

if __name__=='__main__':main()

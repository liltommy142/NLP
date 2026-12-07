"""Explicit source-image boundary decision; never rebuild from the baseline."""
import copy,hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
B=next((D/'02_nguon').glob('Cặp*'));O=D/'05_ra_soat_anh/dot_03/nom_325'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def prepare():
    O.mkdir(parents=True,exist_ok=True)
    m=next(x for x in load(B/'bang_doi_ten_va_toa_do.json') if x['pdf_page']==325)
    pts=[[round(x*m['scale_x']),round(y*m['scale_y'])] for x,y in [(1200,380),(1330,380),(1330,925),(1200,925)]]
    box=dict(transcription='役𡂳靈魂命麻渚',points=pts,difficult=False)
    save(O/'first_fragment.json',dict(image=m['delivered'],image_sha256=sha(B/m['delivered']),boxes=[box],
        scope='Only the first seven source characters; not a complete page Label',page_fileState=0))
    (O/'partial_Label.txt').write_text(m['delivered']+'\t'+json.dumps([box],ensure_ascii=False)+'\n',encoding='utf8')
    im=Image.open(B/m['delivered']).convert('RGB');dr=ImageDraw.Draw(im);p=[tuple(x) for x in pts];dr.line(p+[p[0]],fill='red',width=2);im.save(O/'first_fragment_overlay.png')
    print('Partial seven-character source region prepared; active files unchanged.')

def accept():
    result=O/'boundary_326_325.json'
    assert not result.exists(),'Boundary already applied'
    fragment=load(O/'first_fragment.json');assert sha(B/fragment['image'])==fragment['image_sha256']
    file=D/'working_candidates.json';rows=load(file);before=copy.deepcopy(rows);by={r['id']:r for r in rows}
    a,b=by['Cap03.326.4'],by['Cap03.325.1']
    assert rows.index(b)==rows.index(a)+1
    assert a['viet'].endswith('sáng và') and b['viet']=='việc rỗi linh hồn mình mà chớ.'
    assert b['han']=='百卉二人站人人'
    old_b=b['han'];b['han']='役𡂳靈魂命麻渚'
    # Stage only the physically reviewed prefix in the active page annotation.
    # Preserve the former unverified OCR line verbatim for later comparison.
    # An incomplete PPOCRLabel page legitimately stays fileState0.
    label=B/'ch/Label.txt';label_lines=label.read_text(encoding='utf8').splitlines();found=0
    for i,line in enumerate(label_lines):
        n,payload=line.split('\t',1)
        if n==fragment['image']:
            raw=O/'raw_nom325_Label.txt'
            if not raw.exists():raw.write_text(line+'\n',encoding='utf8')
            label_lines[i]=n+'\t'+json.dumps(fragment['boxes'],ensure_ascii=False);found+=1
    assert found==1
    sources=[copy.deepcopy(a),copy.deepcopy(b)]
    a['source_page_text']={key:{str(r['source_pages'][key][0]):r[key] for r in sources} for key in ['han','viet']}
    a['han']+=b['han'];a['viet']=a['viet'].rstrip()+' '+b['viet']
    for key in ['han','viet']:
        a['source_pages'][key]=list(dict.fromkeys(a['source_pages'][key]+b['source_pages'][key]))
        a['images'][key]=list(dict.fromkeys(a['images'][key]+b['images'][key]))
    a['boundary_source_ids']=[r['id'] for r in sources]
    a['boundary_review_v26']='AI_DIRECT_IMAGE_REVIEW: source sentence continues after và, through first seven characters of Nôm325/QN8.'
    a['resolved_source_labels']=False
    rows.remove(b)
    for cap in ['Cap_01','Cap_02']:
        assert [r for r in rows if r['cap']==cap]==[r for r in before if r['cap']==cap]
    assert len(rows)==len(before)-1 and len({r['id'] for r in rows})==len(rows)
    # Quốc ngữ only changes its row boundary; no source words are removed.
    flat=lambda s:''.join(s.split())
    assert flat(''.join(r['viet'] for r in rows))==flat(''.join(r['viet'] for r in before))
    evidence=[]
    for pg in [326,325,7,8]:
        p=W/f'Cap_03/01_OCR/imgFromPdf/{pg-1:03}.png';evidence.append(dict(pdf_page=pg,path=str(p),sha256=sha(p)))
    backup=O/'before_boundary_working_candidates.json'
    if not backup.exists():backup.write_bytes(file.read_bytes())
    save(result,dict(operation='restore_seven_source_characters_and_join_cross_page_sentence',sources=[r['id'] for r in sources],
        before_nom_fragment=old_b,after_nom_fragment=b['han'],
        output_id=a['id'],output_han=a['han'],output_viet=a['viet'],
        source_page_text=a['source_page_text'],evidence=evidence,nom325_complete_page_approved=False,
        cap1_cap2_unchanged=True,quoc_ngu_full_text_conserved=True))
    save(file,rows)
    label.write_text('\n'.join(label_lines)+'\n',encoding='utf8')
    fragment.update(approved_partial=True,active_label_contains_reviewed_prefix_only=True,
        raw_ocr_archived='raw_nom325_Label.txt',page_fileState=0,full_page_completed=False)
    save(O/'first_fragment.json',fragment)
    v=load(D/'tien_do.json');v.update(derived_files_stale=True,submission_ready=False);save(D/'tien_do.json',v)
    print('Cross-page sentence joined; source IDs/pages retained. Complete Nôm325 Label still pending.')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','accept']);a=p.parse_args()
    prepare() if a.command=='prepare' else accept()

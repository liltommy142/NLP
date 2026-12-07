"""Manual source proof for Nôm325. Preparation never approves source data."""
import csv,json,re,hashlib,copy,shutil,unicodedata
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
O=D/'05_ra_soat_anh/dot_03/nom_325';B=next((D/'02_nguon').glob('Cặp*'))
load=lambda p:json.loads(p.read_text(encoding='utf8'))
columns=[
 '役𡂳靈魂命麻渚爲丕渚之仃埃呐浪枚枚仕咍沒呐浪自歆',
 '𫢩自悲𪱡祝爲芾別碎固特𤯩旦枚庄吧油別實仕𤯩旦枚默',
 '𢚸裊群簡𱒁庄呂吏咹𱔪罪朱急時事𱍸固沛羅𨁪碎悶𡂳靈',
 '魂'+chr(0x20c4b)+'裊群底朱碎默沛𨁪跡恪買濫丕固沛羅𨁪悶碎特陣共',
 '魔鬼'+chr(0x20c4b)+'因爲事𱍸埃悶塊斫嚉詐尼吧仍斫恪㐌呐𥪞段畧時',
 '沛𦖑㗂德主天噲𥪞𢚸朱急義羅欺德主天𤐝創些朱特呂吏',
 '共𠊚時沛𠳐據即時庄可悶空咍羅篤𢚸戈丕麻催爲事悶吧',
 '事篤𢚸体𱍸㐌嚉詐濫虛𡗉𠊚凛麻事𱍸在仍理些仕計𢖕尼',
 '理次一濫朱些舌害爲悶吧篤𢚸空丕時罷𢚸些群忌命諸別',
 '忌德主天𱍸羅涅驕傲謹冉咍生𱒁事𣋁芯羕𱍸朱年靈魂𥙩',
]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def page_prepare():
    if (O/'page.json').exists():
        assert load(O/'page.json').get('approval'),'Review or accept existing draft before replacing it'
        history=O/'history';history.mkdir(exist_ok=True);rev=history/f'{len(list(history.iterdir()))+1:03}';rev.mkdir()
        for name in ['page.json','source_changes.json','full_page_overlay.png','vertical_source_proof.png']:
            if (O/name).exists():shutil.copy2(O/name,rev/name)
        shutil.copy2(D/'working_candidates.json',rev/'before_working_candidates.json')
    prepare()
    m=next(x for x in load(B/'bang_doi_ten_va_toa_do.json') if x['pdf_page']==325)
    im=Image.open(B/m['delivered']).convert('RGB');dr=ImageDraw.Draw(im);boxes=[]
    original=Image.open(W/'Cap_03/01_OCR/imgFromPdf/324.png').convert('RGB')
    proof=Image.new('RGB',(1900,2000),'white');pd=ImageDraw.Draw(proof)
    ft=ImageFont.truetype(str(D/'00_dau_vao_v2/NomNaTong.ttf'),56)
    sm=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    for i,text in enumerate(columns):
        center=1265-i*100;l,t,r,b=center-48,380,center+48,2270
        pts=[[round(x*m['scale_x']),round(y*m['scale_y'])] for x,y in [(l,t),(r,t),(r,b),(l,b)]]
        boxes.append(dict(transcription=text,points=pts,difficult=False))
        points=[tuple(p) for p in pts];dr.line(points+[points[0]],fill='red',width=1);dr.text(points[0],str(i+1),fill='blue')
        crop=original.crop((l,t,r,b));crop.thumbnail((90,1900));proof.paste(crop,(i*190,40))
        pd.text((i*190,5),str(i+1),font=sm,fill='black')
        for j,c in enumerate(text):pd.text((i*190+100,40+j*78),c,font=ft,fill='black')
    im.save(O/'full_page_overlay.png');proof.save(O/'vertical_source_proof.png')
    save(O/'page.json',dict(side='ch',pdf_page=325,image=m['delivered'],image_sha256=sha(B/m['delivered']),boxes=boxes,
        approval=False,source_transcription='Direct source image reading; per-position font comparisons retained in this review folder.',
        dictionary_review_separate=True))
    print('Full source proof and native column boxes prepared; not accepted yet.')
def accept():
    page=load(O/'page.json');assert not page['approval']
    assert sha(B/page['image'])==page['image_sha256']
    texts=[b['transcription'] for b in page['boxes']];assert texts==columns
    full=''.join(texts);assert len(full)==240 and unicodedata.normalize('NFC',full)==full
    file=D/'working_candidates.json';rows=load(file);before=copy.deepcopy(rows);changes=[]
    relevant=[r for r in rows if r['cap']=='Cap_03' and 325 in r['source_pages']['han']]
    by={r['id']:r for r in relevant};assert list(by)==['Cap03.326.4','Cap03.325.2','Cap03.325.3','Cap03.325.4','Cap03.325.5']
    vi=' '.join(b['transcription'] for b in load(D/'05_ra_soat_anh/dot_03/vi_008/page.json')['boxes'])
    token=lambda s:re.findall(r'[^\W\d_]+',s,re.UNICODE)
    source_vi=token(vi);offset=0;joined_vi=[]
    for r in relevant:
        v=r['source_page_text']['viet']['8'] if r['id']=='Cap03.326.4' else r['viet']
        n=len(token(v));joined_vi+=token(v);part=full[offset:offset+n];assert len(part)==n
        old=r['han']
        if r['id']=='Cap03.326.4':
            assert part=='役𡂳靈魂命麻渚' and n==7
            assert r['source_page_text']['han']['325']==part
        else:r['han']=part
        changes.append(dict(id=r['id'],before=old,after=r['han'],page_325_offset=[offset,offset+n]))
        r['source_ocr_review_v26']='AI_DIRECT_IMAGE_REVIEW_PDF325'
        r['resolved_source_labels']=False
        r['character_review_pending']=['Source OCR reviewed; dictionary errors and the trailing 325→324 boundary still require adjudication.']
        offset+=n
    assert offset==240 and joined_vi==source_vi
    assert [r for r in rows if r['cap']!='Cap_03']==[r for r in before if r['cap']!='Cap_03']
    assert [r['viet'] for r in rows]==[r['viet'] for r in before]
    if not (O/'before_full_page_working_candidates.json').exists():shutil.copy2(file,O/'before_full_page_working_candidates.json')
    for name in ['Label.txt','fileState.txt']:
        f=B/'ch'/name;backup=O/('before_full_page_'+name)
        if not backup.exists():shutil.copy2(f,backup)
        lines=f.read_text(encoding='utf8').splitlines();found=0
        for i,line in enumerate(lines):
            key,payload=line.split('\t',1)
            if key==page['image']:
                lines[i]=key+'\t'+(json.dumps(page['boxes'],ensure_ascii=False) if name=='Label.txt' else '1');found+=1
        assert found==1;f.write_text('\n'.join(lines)+'\n',encoding='utf8')
    overrides=load(D/'05_ra_soat_anh/page_transcriptions.json');overrides.setdefault('ch',{})['325']=full;save(D/'05_ra_soat_anh/page_transcriptions.json',overrides)
    page.update(approval=True,fileState=1,reviewer='AI_DIRECT_IMAGE_REVIEW',
        label_payload_sha256=hashlib.sha256(json.dumps(page['boxes'],ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest(),
        overlay_sha256=sha(O/'full_page_overlay.png'),proof_sha256=sha(O/'vertical_source_proof.png'),
        scope='Complete 240 source characters in 10 actual printed columns; dictionary/color judgments remain separate.')
    save(O/'page.json',page);save(O/'source_changes.json',dict(changes=changes,cap1_cap2_unchanged=True,quoc_ngu_unchanged=True))
    save(file,rows)
    state=load(D/'tien_do.json');state.update(nom_source_pages_completed=2,last_completed_source_page='Nôm325',derived_files_stale=True,submission_ready=False);save(D/'tien_do.json',state)
    print('Accepted complete Nôm325 source and physical boxes; Cap1/2 and Quốc ngữ unchanged. Rebuild all derived outputs.')
def fontcheck():
    image=Image.open(W/'Cap_03/01_OCR/imgFromPdf/324.png').convert('RGB')
    fontfiles=[D/'00_dau_vao_v2/NomNaTong.ttf',Path('C:/Users/pqt01/AppData/Local/Microsoft/Windows/Fonts/HAN NOM A.ttf'),Path('C:/Users/pqt01/AppData/Local/Microsoft/Windows/Fonts/HAN NOM B.ttf')]
    picks=[(1,24,'歆𣋚歎'),(3,2,'裊嬝𡠿𡀮'),(4,8,'默黙黓𪐝'),(4,2,''.join(chr(c) for c in [0x20c4b,0x5460,0x7531])),(8,13,'凛凜'),(10,18,'羕𱻊𱻌'),(1,19,'唅咍哈')]
    im=Image.new('RGB',(1700,len(picks)*360),'white');dr=ImageDraw.Draw(im);sm=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    for i,(col,pos,cs) in enumerate(picks):
        y=i*360;center=1265-(col-1)*100;top=388+(pos-1)*78.4
        crop=image.crop((center-43,round(top),center+43,round(top+77))).resize((215,192));im.paste(crop,(0,y+30));dr.text((0,y),f'{col}.{pos}',font=sm,fill='black')
        for f,fp in enumerate(fontfiles):
            ft=ImageFont.truetype(str(fp),85)
            dr.text((230+f*480,y),fp.stem,font=sm,fill='black')
            for j,c in enumerate(cs):
                x=230+f*480+j*115;dr.text((x,y+40),c,font=ft,fill='black');dr.text((x,y+145),f'{ord(c):X}',font=sm,fill='black')
    im.save(O/'fontcheck.png')
def detail():
    a=load(O/'manual_review_positions.json')
    picks=[(1,24),(2,1),(2,4),(3,2),(3,9),(3,10),(3,20),(4,2),(4,8),(6,2),(6,3),(6,7),(6,18),(8,11),(8,13),(10,17),(10,18)]
    image=Image.open(W/'Cap_03/01_OCR/imgFromPdf/324.png').convert('RGB')
    ft=ImageFont.truetype(str(D/'00_dau_vao_v2/NomNaTong.ttf'),80)
    sm=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    for z in range(0,len(picks),4):
        canvas=Image.new('RGB',(1820,4*430),'white');dr=ImageDraw.Draw(canvas)
        for j,(col,pos) in enumerate(picks[z:z+4]):
            r=a[(col-1)*24+pos-1];y=j*430;center=1265-(col-1)*100;top=388+(pos-1)*78.4
            crop=image.crop((center-43,round(top),center+43,round(top+77)));crop=crop.resize((172,154))
            canvas.paste(crop,(0,y+32));dr.text((0,y),f'{col}.{pos}: {r["vi"]}',font=sm,fill='black')
            for k,c in enumerate(r['candidates']):
                x=200+(k%16)*100;yy=y+(k//16)*135
                dr.text((x,yy),c,font=ft,fill='black');dr.text((x,yy+90),f'{ord(c):X}',font=sm,fill='black')
        canvas.save(O/f'detail_{z//4+1:02}.png')
def prepare():
    O.mkdir(parents=True,exist_ok=True)
    vi=' '.join(b['transcription'] for b in load(D/'05_ra_soat_anh/dot_03/vi_008/page.json')['boxes'])
    tokens=re.findall(r"[^\W\d_]+",vi,re.UNICODE)
    assert len(tokens)==240,len(tokens)
    image=Image.open(W/'Cap_03/01_OCR/imgFromPdf/324.png').convert('RGB')
    font=ImageFont.truetype(str(D/'00_dau_vao_v2/NomNaTong.ttf'),45)
    latin=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    dic={}
    with (D/'01_dong_ky_tu/tu_dien_chinh_bo_sung.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            c=r['SinoNom']
            if len(c)==1 and not (0xE000<=ord(c)<=0xF8FF or ord(c)>=0xF0000):
                dic.setdefault(r['QuocNgu'].lower(),[])
                if c not in dic[r['QuocNgu'].lower()]:dic[r['QuocNgu'].lower()].append(c)
    manifest=[]
    for i,txt in enumerate(columns):
        assert len(txt)==24,(i+1,len(txt))
        center=1265-i*100
        proof=Image.new('RGB',(1800,24*95+35),'white');dr=ImageDraw.Draw(proof)
        dr.text((5,5),'SOURCE | proposed Unicode | QN | dictionary candidates (NOT accepted automatically)',font=latin,fill='black')
        for j,c in enumerate(txt):
            y=35+j*95;top=388+j*78.4
            proof.paste(image.crop((center-43,round(top),center+43,round(top+77))),(0,y))
            dr.text((100,y),c,font=font,fill='black')
            token=tokens[i*24+j];dr.text((160,y+4),f'{i+1}.{j+1} {token}',font=latin,fill='black')
            dr.text((160,y+27),f'U+{ord(c):04X}',font=latin,fill='black')
            cand=dic.get(token.lower(),[])
            for k,q in enumerate(cand[:60]):
                x=300+(k%30)*49;yy=y+(k//30)*45
                dr.text((x,yy),q,font=font,fill='blue' if q==c else 'black')
            dr.line((0,y+94,1800,y+94),fill='#cccccc')
            manifest.append(dict(column=i+1,position=j+1,source_draft=c,vi=token,candidates=cand))
        proof.save(O/f'column_{i+1:02}_review.png')
    (O/'manual_review_positions.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print('Prepared 240 image/font comparisons. No working source or Label has changed.')
if __name__=='__main__':
    import sys
    if '--fontcheck' in sys.argv:fontcheck()
    elif '--detail' in sys.argv:detail()
    elif '--page' in sys.argv:page_prepare()
    elif '--accept' in sys.argv:accept()
    else:prepare()

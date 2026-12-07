"""Port OCR boxes onto native JPEGs and stage compatible manual transcripts.

All staged pages remain fileState0. This is a review workspace, never an automatic
assertion that bounding boxes, source characters or alignments are finalized.
"""
import hashlib,json,re,shutil
from collections import defaultdict
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';V=W.parents[1]/'_v2/CV16_19127616'
B=next((D/'02_nguon').glob('Cặp*'));maps=json.loads((B/'bang_doi_ten_va_toa_do.json').read_text(encoding='utf8'));by_page={x['pdf_page']:x for x in maps}
frozen=json.loads((D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json').read_text(encoding='utf8'))
nom=defaultdict(list)
for r in frozen:
    if r['cap']=='Cap_03' and len(r['source_pages']['han'])==1:nom[r['source_pages']['han'][0]].append(r['han'])
flat=lambda s:''.join(s.split())
audit=[]
for side,oldside in [('ch','NOM'),('vi','VIET')]:
    old=V/f'02_ocr_tho/Cap_03/{oldside}/Label.txt';snapshot=D/f'00_dau_vao_v2/Label_{oldside}.txt'
    if snapshot.exists():assert snapshot.read_bytes()==old.read_bytes()
    else:shutil.copy2(old,snapshot)
    entries=[];states=[]
    for line in snapshot.read_text(encoding='utf8').splitlines():
        name,data=line.split('\t',1);page=int(re.search(r'(\d+)\.png$',name).group(1));info=by_page[page]
        boxes=json.loads(data);source_kind='RAW_OCR_NOT_FINAL'
        meta=W/f'Ra_soat_submission_20261129/cap03_{page}_doc_tay.json'
        geom=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{page-1:03}.json'
        if side=='ch' and meta.exists() and geom.exists():
            m=json.loads(meta.read_text(encoding='utf8'));cols=m.get('columns_right_to_left',[]);g=json.loads(geom.read_text(encoding='utf8'))['boxes']
            if cols and len(cols)==len(g) and flat(''.join(cols))==flat(''.join(nom[page])):
                boxes=[dict(transcription=c,points=b['points']) for c,b in zip(cols,g)]
                source_kind='PRIOR_AI_IMAGE_TRANSCRIPTION_BOX_REVIEW_PENDING'
        sx=info['scale_x'];sy=info['scale_y']
        for box in boxes:
            assert len(box['points'])==4
            box['points']=[[round(x*sx),round(y*sy)] for x,y in box['points']]
            assert all(0<=x<=info['native_size'][0] and 0<=y<=info['native_size'][1] for x,y in box['points'])
        image=Path(info['delivered']).name;path=f'{side}/{image}'
        pilot=D/f'03_pilot_Label/{side}/Label.txt'
        if page==(169 if side=='ch' else 164):
            pilotpath,payload=pilot.read_text(encoding='utf8').strip().split('\t',1);assert pilotpath==path
            boxes=json.loads(payload);source_kind='PILOT_IMAGE_READING_AND_NATIVE_BOX_OVERLAY_INSPECTED'
        entries.append(path+'\t'+json.dumps(boxes,ensure_ascii=False));states.append(path+'\t0')
        audit.append(dict(side=side,pdf_page=page,boxes=len(boxes),source_kind=source_kind,reviewed=False))
    assert len(entries)==158
    (B/side/'Label.txt').write_text('\n'.join(entries)+'\n',encoding='utf8')
    (B/side/'fileState.txt').write_text('\n'.join(states)+'\n',encoding='utf8')
outside={1:'mixed_cover_with_translated_title_REQUIRES_ALIGNMENT',2:'misc',3:'blank',4:'blank',5:'misc',6:'blank',165:'ref_optional',166:'ref_optional',167:'misc',168:'blank',340:'blank',341:'blank'}
outside.update({p:'toc_quoc_ngu_only_optional' for p in range(327,340)})
classification=[dict(pdf_page=i,category=outside[i],method='Contact-sheet visual review; page1 additionally opened at full resolution') for i in sorted(outside)]
(B/'phan_loai_trang.json').write_text(json.dumps(classification,ensure_ascii=False,indent=2),encoding='utf8')
(D/'03_pilot_Label/Label_review_queue.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
summary=dict(staged_pages=len(audit),prior_manual_nom_pages=sum(x['source_kind'].startswith('PRIOR') for x in audit),pilot_pages=2,
    all_fileState_zero=True,source_originals_unchanged=True,all_coordinates_rescaled_to_native=True,quality_approved=False,
    cover_alignment_pending=True,extra_fields='Any retained confidence field belongs to legacy raw OCR, not an accuracy grade.')
(D/'03_pilot_Label/staging_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(summary))

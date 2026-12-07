"""Validate staged files and expose outstanding quality failures explicitly."""
import csv,hashlib,json,re
from collections import defaultdict
from pathlib import Path
from openpyxl import load_workbook
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';B=next((D/'02_nguon').glob('Cặp*'));O=D/'04_dong_hang_nhap'
def read(p):return json.loads(p.read_text(encoding='utf8'))
manifest=read(D/'00_dau_vao_v2/source_manifest.json')
for x in manifest['files']:assert hashlib.sha256(Path(x['path']).read_bytes()).hexdigest()==x['sha256']
working=read(D/'working_candidates.json')
expected=sum(r['cap']=='Cap_03' for r in working)
rows=read(O/'Cap_03_v26.json');assert len(rows)==len({r['sentence_id'] for r in rows})==expected
import unicodedata
canonical=[r for r in working if r['cap']=='Cap_03']
cross_page_with_parts=0;cross_page_missing_parts=[]
for r,w in zip(rows,canonical):
    assert r['ch_txt']==re.sub(r'\s+','',unicodedata.normalize('NFC',w['han'])), 'Stale exported Nôm text; rebuild from working source'
    assert r['vi_txt']==' '.join(unicodedata.normalize('NFC',w['viet']).split()), 'Stale exported Quốc ngữ text; rebuild from working source'
    if any(len(w['source_pages'][k])>1 for k in ['han','viet']):
        if 'source_page_text' not in w:cross_page_missing_parts.append(w['id'])
        else:
            for key in ['han','viet']:
                parts=w['source_page_text'][key]
                assert set(parts)=={str(p) for p in w['source_pages'][key]}
                assert ''.join(''.join(parts[str(p)].split()) for p in w['source_pages'][key])==''.join(w[key].split())
            cross_page_with_parts+=1
with (O/'Cap_03_v26.csv').open(encoding='utf-8-sig',newline='') as f:cr=list(csv.DictReader(f))
assert len(cr)==len(rows)
book=load_workbook(O/'Cap_03_v26.xlsx',read_only=True,data_only=True)
assert book.sheetnames==['DONG_HANG'];s=book['DONG_HANG']
actual=list(s.iter_rows(min_row=2,max_col=5,values_only=True));assert len(actual)==len(rows)
for r,c,x in zip(rows,cr,actual):
    assert list(x)==[r['img_id'],r['sentence_id'],r['ch_txt'],r['vi_txt'],json.dumps(r['text_diff'],ensure_ascii=False,separators=(',',':'))]
    assert c['ch_txt']==r['ch_txt'] and c['vi_txt']==r['vi_txt'] and json.loads(c['text_diff'])==r['text_diff']
    assert '\n' not in r['ch_txt']+r['vi_txt'] and '\r' not in r['ch_txt']+r['vi_txt']
    assert (B/'ch'/r['img_id']).exists()
book.close()
frozen=read(D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json');grouped={k:defaultdict(list) for k in ['ch','vi']}
for r in frozen:
    if r['cap']!='Cap_03':continue
    for side,key in [('ch','han'),('vi','viet')]:
        if len(r['source_pages'][key])==1:grouped[side][r['source_pages'][key][0]].append(r[key])
normalize=lambda text,side:re.sub(r'[\s-]' if side=='vi' else r'\s','',text)
reviewed_path=D/'05_ra_soat_anh/page_transcriptions.json'
reviewed=read(reviewed_path) if reviewed_path.exists() else {}
for side in ['ch','vi']:
    for page,text in reviewed.get(side,{}).items():grouped[side][int(page)]=[text]
label_checks={}
approval_file=D/'05_ra_soat_anh/VI_4_trang_da_doc_va_kiem_tra.json'
approvals={x['image']:x for x in read(approval_file)['pages']} if approval_file.exists() else {}
for reviewed_page in sorted((D/'05_ra_soat_anh').glob('dot_*/*/page.json')):
    a=read(reviewed_page)
    if a.get('approval') and a.get('label_payload_sha256'):approvals[a['image']]=a
working_pages={k:defaultdict(list) for k in ['han','viet']}
for r in canonical:
    for key in working_pages:
        if len(r['source_pages'][key])==1:
            working_pages[key][r['source_pages'][key][0]].append(r[key])
        elif key in r.get('source_page_text',{}):
            for pg,txt in r['source_page_text'][key].items():working_pages[key][int(pg)].append(txt)
approved_page_text_checks=0
finished={}
for side in ['ch','vi']:
    matched=[];unmatched=[];labels=(B/side/'Label.txt').read_text(encoding='utf8').splitlines()
    states=dict(line.rsplit('\t',1) for line in (B/side/'fileState.txt').read_text(encoding='utf8').splitlines())
    assert len(states)==158 and set(states.values())<={'0','1'}
    finished[side]=sum(s=='1' for s in states.values())
    assert len(labels)==158
    for line in labels:
        name,payload=line.split('\t',1);assert (B/name).exists();boxes=json.loads(payload)
        assert all(len(b['points'])==4 for b in boxes)
        assert all(0<=x<=800 and 0<=y<=1135 for b in boxes for x,y in b['points'])
        if states[name]=='1':
            assert name in approvals, 'Completed page lacks explicit image review evidence'
            approval=approvals[name]
            assert hashlib.sha256((B/name).read_bytes()).hexdigest()==approval['image_sha256']
            assert hashlib.sha256(json.dumps(boxes,ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest()==approval['label_payload_sha256'], 'Label changed after source-page approval'
            pg=int(Path(name).stem.rsplit('.',1)[-1]);key='han' if side=='ch' else 'viet'
            assert normalize(''.join(working_pages[key][pg]),side)==normalize(''.join(b['transcription'] for b in boxes),side), 'Approved Label and current alignment source differ'
            approved_page_text_checks+=1
        page=int(Path(name).stem.rsplit('.',1)[-1]);text=''.join(b['transcription'] for b in boxes)
        (matched if normalize(text,side)==normalize(''.join(grouped[side][page]),side) else unmatched).append(page)
    label_checks[side]=dict(pages=158,text_matches_expected_source=len(matched),mismatching_pages=unmatched,
        expectation='Frozen source text except explicitly reviewed page transcription overrides')
summary=dict(source_v2_unchanged=True,rows=len(rows),all_rows_csv_xlsx_equal=True,unique_ids=True,jpg_references_exist=True,
    no_cell_linebreaks=True,native_coordinate_boxes_four_points=True,label_text_checks=label_checks,
    all_book_label_conservation_pass=all(not x['mismatching_pages'] for x in label_checks.values()),
    completed_source_pages_by_side=finished,completed_page_approval_hashes_valid=True,
    approved_page_label_matches_working_alignment=approved_page_text_checks,
    cross_page_rows_with_text_parts_validated=cross_page_with_parts,cross_page_rows_missing_text_parts=cross_page_missing_parts,
    submission_ready=False,quality_score_v26=None,
    remaining=['Source OCR and dictionary adjudication','Cross-page boundary review outside pilot','Full Label synchronization','Translated cover alignment','Source scope verification and Cap1/2 packaging','Final report and submission rebuild'])
(D/'kiem_tra_hien_trang.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
state=read(D/'tien_do.json');state.update(phase='SOURCE_OCR_AND_BOUNDARY_REVIEW',native_jpeg_pages=341,staged_label_pages=316,
    manual_nom_transcripts_staged=65,explicit_boundary_decisions=3,draft_v26_rows=len(rows),rows=len(working),cap03_rows=expected,submission_ready=False,
    next_action='Continue page-level OCR/Label reconciliation and image/dictionary adjudication; do not publish the diagnostic workbook as finalized data.')
(D/'tien_do.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in summary.items() if k!='label_text_checks'},ensure_ascii=False))
print('Label text matches:',{k:v['text_matches_expected_source'] for k,v in label_checks.items()})

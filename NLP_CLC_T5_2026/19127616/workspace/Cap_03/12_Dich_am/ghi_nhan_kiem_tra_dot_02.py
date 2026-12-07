"""Explicit decisions after opening this batch's source/overlay/Excel images.

Not an automatic approval rule for unseen pages. Approval here covers only the
four Quốc ngữ source transcriptions and boxes, not the corresponding Nôm data.
"""
import hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';O=D/'05_ra_soat_anh'
B=next((D/'02_nguon').glob('Cặp*'))
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
pages=load(O/'page_transcriptions.json')['vi'];labels={}
for line in (B/'vi/Label.txt').read_text(encoding='utf8').splitlines():
    name,data=line.split('\t',1);labels[int(Path(name).stem.rsplit('.',1)[-1])]=(name,json.loads(data))
approvals=[]
for page in [7,8,56,57]:
    name,boxes=labels[page];assert ' '.join(b['transcription'] for b in boxes)==pages[str(page)]
    overlay=O/f'VI_{page:03}_Label_overlay.png';assert overlay.exists()
    approvals.append(dict(side='vi',pdf_page=page,image=name,image_sha256=sha(B/name),overlay_sha256=sha(overlay),
        label_payload_sha256=hashlib.sha256(json.dumps(boxes,ensure_ascii=False,sort_keys=True).encode('utf8')).hexdigest(),
        scope='Complete source-page Quốc ngữ transcription and native bounding regions',
        reviewer='AI_DIRECT_IMAGE_REVIEW; authorized by user; no independent human grade',fileState=1))
state_path=B/'vi/fileState.txt';old=state_path.read_bytes();backup=O/'fileState_VI_truoc_chot_4_trang.txt'
if not backup.exists():backup.write_bytes(old)
out=[]
for line in old.decode('utf8').splitlines():
    name,state=line.rsplit('\t',1);page=int(Path(name).stem.rsplit('.',1)[-1])
    out.append(name+'\t'+('1' if page in [7,8,56,57] else state))
state_path.write_text('\n'.join(out)+'\n',encoding='utf8')
save(O/'VI_4_trang_da_doc_va_kiem_tra.json',dict(pages=approvals,nom_page_approval=False,whole_book_approval=False))
a=load(O/'Label_dot_02.json')
for p in a['pages']:p.update(native_overlay_review='INSPECTED',fileState=1)
save(O/'Label_dot_02.json',a)
q=load(D/'03_pilot_Label/staging_summary.json');q.update(all_fileState_zero=False,quoc_ngu_pages_explicitly_completed=4,nom_pages_completed=0,quality_approved=False)
save(D/'03_pilot_Label/staging_summary.json',q)
v=load(D/'04_dong_hang_nhap/verification.json')
v.update(visual_review='NATIVE_SAVED_XLSX_ROWS_1_TO_8_INSPECTED',
    visual_review_scope='Layout and saved black/red rich-text only; not source accuracy approval.',
    visual_preview=str(O/'preview_native/preview.png'),visual_preview_sha256=sha(O/'preview_native/preview.png'),submission_ready=False)
save(D/'04_dong_hang_nhap/verification.json',v)
pending=[dict(id='Cap03.326.1_PHUDE_02',nom='塊',vi='đâu',status='NOT_CONFIRMED',consulted='https://hvdic.thivien.net/whv/%E5%A1%8A'),
         dict(id='Cap03.326.1_PHUDE_02',nom='吝',vi='lành',status='NOT_CONFIRMED',consulted='https://hvdic.thivien.net/nom/l%C3%A2n'),
         dict(id='Cap03.326.1_PHUDE_02',nom='𠚟',vi='ra',status='NOT_CONFIRMED',consulted='Web search returned no supporting entry.')]
save(O/'tu_dien_can_ra_them.json',dict(entries=pending,decision='Do not force black or add unverified dictionary readings; recheck exact source glyphs and additional dictionaries.'))
state=load(D/'tien_do.json');state.update(last_completed_batch='dot_02',last_batch_source_image_pages=[326,325,277,276,7,8,56,57],
    last_batch_edit_decisions=len(load(O/'dot_02.json')['actions']),quoc_ngu_source_pages_completed=4,nom_source_pages_completed=0,
    draft_rows_with_dictionary_candidates=v['rows_with_candidate_errors'],submission_ready=False,
    next_action='Review remaining Nôm body columns and cross-page units; synchronize full Nôm Label and adjudicate dictionary misses before final submission export.')
save(D/'tien_do.json',state)
print('Four Quốc ngữ source pages explicitly finalized; Nôm/full submission remain unapproved.')

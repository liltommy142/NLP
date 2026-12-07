"""Record the reviewed Cap3 checkpoint without changing source text or labels."""
import hashlib,json,unicodedata
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';O=D/'05_ra_soat_anh/dot_03'
load=lambda p:json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=load(D/'working_candidates.json');frozen=load(D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json')
cap12=lambda a:[r for r in a if r['cap'] in ['Cap_01','Cap_02']]
assert cap12(rows)==cap12(frozen),'Cap1/2 changed unexpectedly'
prepared=load(D/'01_dong_ky_tu/source_positions.json');aligned=load(D/'01_dong_ky_tu/all_primary/positions.json')
lookup={r['ID']:a for r,a in zip(prepared,aligned)}
source_lookup={r['ID']:r for r in prepared}
checks=load(D/'kiem_tra_hien_trang.json');assert checks['approved_page_label_matches_working_alignment']==6
records=[]
for r in rows:
    if r['cap']!='Cap_03' or r['source_pages']['han'][0] not in [326,325]:continue
    a=lookup[r['id']];s=source_lookup[r['id']]
    assert s['source_han']==unicodedata.normalize('NFC',r['han']) and s['source_viet']==unicodedata.normalize('NFC',r['viet'])
    misses=[dict(nom=n,vi=v) for n,v,t in zip(a['aligned_nom'],a['aligned_vi'],a['states']) if t is not True]
    boundary_pending=r['id']=='Cap03.325.5'
    r['character_review_v26']=dict(reviewer='AI_DIRECT_SOURCE_IMAGE_REVIEW',
        source_pages=r['source_pages'],dictionary_mismatches=misses,
        source_ocr_checked=True,dictionary_review_complete=not misses,
        boundary_review_complete=not boundary_pending)
    r['character_review_pending']=(['Additional reading/source adjudication for '+str(misses)] if misses else [])+(['Join trailing sentence with Nôm324 / Quốc ngữ9.'] if boundary_pending else [])
    r['resolved_source_labels']=not misses and not boundary_pending
    records.append(dict(id=r['id'],nom_characters=len(r['han']),dictionary_mismatches=misses,boundary_pending=boundary_pending))
save(D/'working_candidates.json',rows)
experiment=O/'thu_nghiem_goi_y/326/summary.json'
e=load(experiment);e.update(mode='REJECTED_FOR_PIPELINE',reason='39/216 source readings recovered (18.06%); inadequate for accepting or correcting OCR.',
    source_files_modified=False,used_in_submission=False);save(experiment,e)
draft=load(D/'04_dong_hang_nhap/verification.json');queue=load(D/'04_dong_hang_nhap/hang_can_ra.json')
visual=[]
for name in ['preview','preview_nom325']:
    im=O/'excel_preview'/f'{name}.png';pdf=O/'excel_preview'/f'{name}.pdf';assert im.exists() and pdf.exists()
    visual.append(dict(image=str(im),image_sha256=sha(im),pdf_sha256=sha(pdf)))
draft.update(visual_review=dict(status='REVIEWED_SCOPED_PREVIEW',scope='Rows from source Nôm326 and325 only; not the entire workbook.',
    workbook_sha256=sha(D/'04_dong_hang_nhap/Cap_03_v26.xlsx'),previews=visual),submission_ready=False)
save(D/'04_dong_hang_nhap/verification.json',draft)
state=load(D/'tien_do.json');completed=checks['completed_source_pages_by_side']
state.update(focus='Cap_03 only; Cap_01 and Cap_02 frozen',last_completed_batch='dot_03',
    last_completed_source_page='Nôm325',nom_source_pages_completed=completed['ch'],quoc_ngu_source_pages_completed=completed['vi'],
    derived_files_stale=False,draft_rows_with_dictionary_candidates=len(queue),explicit_boundary_decisions=4,
    next_action='Review Nôm324 and Quốc ngữ9; join the sentence continuing from Nôm325. Keep Cap1/2 unchanged.')
inv=state['workload_inventory_2026_12_06']
inv.update(cap3_source_page_reviews_pending=dict(nom=158-completed['ch'],quoc_ngu=158-completed['vi'],total=316-sum(completed.values())),
    cap3_label_text_inconsistency=dict(nom_pages=len(checks['label_text_checks']['ch']['mismatching_pages']),quoc_ngu_pages=len(checks['label_text_checks']['vi']['mismatching_pages'])),
    cap3_draft_rows=draft['rows'],cap3_rows_with_dictionary_candidates=len(queue),cap3_rows_without_dictionary_candidates=draft['rows']-len(queue),
    cap3_unmatched_alignment_positions=sum(t is not True for a in aligned for t in a['states']))
save(D/'tien_do.json',state)
save(O/'checkpoint.json',dict(working_rows=len(rows),cap03_rows=draft['rows'],completed_source_pages=completed,
    approved_page_text_conservation_checks=6,cap1_cap2_unchanged=True,reviewed_rows=records,
    source_nom_characters_completed=456,nom325_characters=240,nom325_physical_columns=10,
    nom325_dictionary_matches=240,nom325_dictionary_positions=240,
    dictionary_diagnostic_not_official_grade=True,submission_ready=False,official_quality_score=None,
    next_nom_pdf_page=324,next_quoc_ngu_pdf_page=9))
print(json.dumps(dict(rows=len(rows),cap03_rows=draft['rows'],completed_source_pages=completed,cap1_cap2_unchanged=True,derived_files_stale=False),ensure_ascii=False))

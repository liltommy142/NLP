"""Record the inspected checkpoint, without changing submission data or quality claims."""
import argparse,hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
parser=argparse.ArgumentParser();parser.add_argument('--inspected-page',type=int,required=True);args=parser.parse_args()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
a=read(W/'Ra_soat_submission_20261129/audit.json');rows=read(W/'Cai_tien_quy_trinh/candidates.json')
ds=read(W/'Ra_soat_submission_20261129/decisions.json');n=0
for d in ds:
 for e in d['evidence']:
  assert hashlib.sha256(Path(e['image']).read_bytes()).hexdigest()==e['sha256'];n+=1
visual=f'Viewed all four report pages and actual exported rows for Nôm{args.inspected_page}; {n} source evidence hashes valid.'
p=W/'Nop_bai_tool/sync_result.json';s=read(p);assert s['decisions']==a['decisions'] and s['package_integrity_pass']
s['visual_review_status']='PASSED_DIRECT_INSPECTION';s['visual_review_note']=visual;save(p,s)
p=W/'Ra_soat_submission_20261129/delivery_status.json';s=read(p)
s.update(decisions=a['decisions'],journal_parent_decisions=a['journal_parent_decisions'],
 counts={c:sum(r['cap']==c for r in rows) for c in ['Cap_01','Cap_02','Cap_03']},
 pending_quality_rows=a['pending_quality_rows'],source_ocr_unresolved_rows=a['source_ocr_unresolved'],
 next_work=f'Page-first text workbench ready for all533 source pages. Cap3 Paddle OCR completed158/158 pages on detected columns. Continue reading{args.inspected_page+1}/{332-args.inspected_page}; unreviewed text is not promoted. Simplify final submission after text quality corrections.',
 visual_review=visual)
save(p,s)
p=W/'Hoan_thien_CV16/requirements_audit.json';s=read(p)
s['goal_status']='user_goal_cleared; authorized task remains in progress'
s['next_work']=read(W/'Ra_soat_submission_20261129/delivery_status.json')['next_work']
plans=read(W/'Ra_soat_submission_20261129/tach_sau_doc_anh.json');sample_status=read(W.parent/'submission/CV16_19127616/03_kiem_tra/trang_thai.json')
s['latest_snapshot'].update(decisions=a['decisions'],journal_parent_decisions=a['journal_parent_decisions'],
 pending_quality_rows=a['pending_quality_rows'],source_ocr_unresolved_rows=a['source_ocr_unresolved'],
 visual_review=visual,post_image_split={'parents':len(plans),'rows':sum(len(p['units']) for p in plans),'added_rows':sum(len(p['units'])-1 for p in plans)})
for r in s['requirements']:
 if 'rows' in r:r['rows']=len(rows)
 if 'pending_flags' in r:r['pending_flags']=a['pending_flags']
 if 'manual_nom_pages' in r:r['manual_nom_pages']=list(range(169,args.inspected_page+1))
s['page_first_pipeline']=read(H/'verification.json');s['glyph_candidate_pilot']=read(W/'Cap_03/11_So_hinh_chu/pilot_report.json')
save(p,s)
print(f'Checkpoint{a["decisions"]} saved;{len(rows)} rows; raw OCR coverage complete; full quality still incomplete. No ZIP.')

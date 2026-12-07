"""Save working review checkpoint, without certifying/publishing submission."""
import json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent;R=W/'Ra_soat_submission_20261129'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
d=load(P/'current_batch.json');metas=[load(f) for f in R.glob('cap03_*_doc_tay.json')]
metas=[m for m in metas if 'columns_right_to_left' in m]
pages={m['nom_pdf_page'] for m in metas};last=168
while last+1 in pages:last+=1
log=R/f'apply_batch_{last}.log';raw=log.read_bytes();stats=json.loads(raw.decode('utf-16' if raw.startswith(b'\xff\xfe') else 'utf-8-sig'))
unknown=[]
for m in sorted(metas,key=lambda x:x['nom_pdf_page']):
    for c,col in enumerate(m['columns_right_to_left'],1):
        slots=[i for i,ch in enumerate(col,1) if ch=='□']
        if slots:unknown.append(dict(page=m['nom_pdf_page'],column=c,slots=slots))
d.update(last_read_nom_pdf=last,next_nom_pdf=last+1,next_viet_pdf=332-last,
    working_reviewed_output_rows=stats['decisions'],working_total_rows=stats['rows'],
    pending_quality_rows=stats['pending_quality_rows'],pending_submission_sync=True,
    inspected_nom_pages=len(pages),fully_resolved_nom_pages=len({m['nom_pdf_page'] for m in metas if not any('□' in col for col in m['columns_right_to_left'])}),
    unresolved_exact_positions=unknown,next_action=f'Continue from{last+1}; source pairs through{last} read, applied and conservation checked. Published checkpoint remains316.')
(P/'current_batch.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:d[k] for k in ['last_read_nom_pdf','inspected_nom_pages','fully_resolved_nom_pages','working_total_rows','working_reviewed_output_rows','pending_quality_rows','unresolved_exact_positions']},ensure_ascii=False))

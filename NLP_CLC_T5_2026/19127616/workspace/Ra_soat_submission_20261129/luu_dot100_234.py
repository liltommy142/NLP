"""Save exact batch outcomes without treating triage as final OCR approval."""
import csv,hashlib,json
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent;B=P/'dot_100_234'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
m=read(B/'manifest.json');allrows=read(W/'Cai_tien_quy_trinh/candidates.json')
by={r['id']:r for r in allrows};ds={d['id']:d for d in read(P/'decisions.json')}
assert len(m['row_ids'])==len(set(m['row_ids']))==100
result=[]
for ident in m['row_ids']:
    r=by[ident];d=ds[ident]
    for e in d['evidence']:
        assert hashlib.sha256(Path(e['image']).read_bytes()).hexdigest()==e['sha256']
    final=r['resolved_source_labels']
    assert not final or (not r.get('source_ocr_unresolved') and '□' not in r['han'] and r['label'] in [0,1] and all(f in [0,1] for f in r['flags']))
    stage='FINAL_AI_IMAGE_REVIEW' if final else ('NOM_TRANSCRIBED_GLYPHS_PENDING' if d['changes'].get('manual_nom_image_review') else 'VIET_READBACK_DONE_NOM_TRANSCRIPTION_PENDING')
    result.append(dict(id=ident,stage=stage,han=r['han'],viet=r['viet'],flags=r['flags'],label=r['label'],source_pages=r['source_pages'],note=r['note']))
for page in range(234,239):
    meta=read(P/f'cap03_{page}_doc_tay.json')
    assert ''.join(meta['columns_right_to_left'])==''.join(x['han'] for x in meta['rows'])
    assert all(by[x['id']]['han']==x['han'] for x in meta['rows'])
counts=dict(Counter(x['stage'] for x in result))
summary=dict(scope_rows=100,first_id=m['row_ids'][0],last_id=m['row_ids'][-1],stage_counts=counts,
    finalized_rows=sum(by[i]['resolved_source_labels'] for i in m['row_ids']),
    pending_rows=sum(not by[i]['resolved_source_labels'] for i in m['row_ids']),
    total_dataset_rows=len(allrows),dataset_pending=sum(not r['resolved_source_labels'] for r in allrows),
    submission_refreshed=False,batch_fully_finalized=all(by[i]['resolved_source_labels'] for i in m['row_ids']))
save(B/'results.json',result);save(B/'summary.json',summary)
m.update(status='REVIEWED_100_ROWS_FINALIZATION_INCOMPLETE',result_summary=summary)
save(B/'manifest.json',m)
headers=['Pair_ID','Chinese','Vietnamese','OMISSION','ADDITION','MISSING','Alignment_Type','Punct_Anchor_Match','Label_Target','OCR_Conf_Min','Note']
with (B/'100_dong_da_ra.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(headers)
    for x in result:
        r=by[x['id']]
        writer.writerow([r['id'],r['han'],r['viet'],*r['flags'],r.get('alignment_type'),r.get('punct_anchor'),r['label'],r.get('ocr_conf'),x['stage']+'. '+r['note']])
state=read(W/'Text_theo_trang/current_batch.json')
state.update(working_reviewed_output_rows=read(P/'audit.json')['decisions'],pending_quality_rows=read(P/'audit.json')['pending_quality_rows'],
    pending_submission_sync=True,active_batch=str(B),active_batch_summary=summary,
    last_visually_triaged_nom_pdf=249,next_action='Finish the unresolved rows in the exact 100-row batch234–249.1 before opening a new batch. Source transcription and labels remain incomplete; consult results.json.')
save(W/'Text_theo_trang/current_batch.json',state)
print(json.dumps(summary,ensure_ascii=False))

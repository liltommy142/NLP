"""Apply traceable image decisions; record source corrections separately from splitting."""
import csv,hashlib,json,shutil,re
from pathlib import Path
from tach_sau_doc_anh import collapse,expand,plans
HERE=Path(__file__).resolve().parent;WORK=HERE.parent;DATA=WORK/'Cai_tien_quy_trinh'

def text_hash(han,viet):return hashlib.sha256(json.dumps([han,viet],ensure_ascii=False).encode('utf-8')).hexdigest()

def apply_decisions(rows):
    decisions=json.loads((HERE/'decisions.json').read_text(encoding='utf-8'));byid={r['id']:r for r in rows}
    for decision in decisions:
        r=byid[decision['id']]
        for evidence in decision['evidence']:
            assert hashlib.sha256(Path(evidence['image']).read_bytes()).hexdigest()==evidence['sha256']
        if r.get('submission_image_review'):
            assert r['flags']==decision['flags'] and r['label']==decision['label']
            if r.get('source_ocr_unresolved'):
                r['resolved_source_labels']=False
                r['status']='OCR_CHUA_DAT' if r['cap']=='Cap_03' else 'AI_DOC_ANH_CHU_NGUON_CHUA_CHOT'
            continue
        assert text_hash(r['han'],r['viet'])==decision['before_text_sha256'],r['id']
        r.setdefault('pre_image_review_han',r['han']);r.setdefault('pre_image_review_viet',r['viet'])
        r.setdefault('pre_image_review_flags',r['flags']);r.setdefault('pre_image_review_label',r['label'])
        r.update(decision['changes']);r['flags']=decision['flags'];r['label']=decision['label']
        r['image_review_this_run']=True;r['submission_image_review']=True
        r['review_evidence']=decision
        r['image_review_scope']='AI_DIRECT_IMAGE_REVIEW; no independent human grade claimed'
        review_date=decision.get('reviewed_on','2026-11-29').split('-')
        r['note']+=' Rà ảnh bài nộp '+ '/'.join(reversed(review_date))+' (AI): '+decision['note']
        complete=all(v in (0,1) and type(v) is int for v in r['flags']) and r['label'] in (0,1) and not r.get('source_ocr_unresolved',False)
        r['resolved_source_labels']=complete
        r['status']=('NOM_DOC_ANH_AI' if r.get('manual_nom_image_review') and complete else 'OCR_CHUA_DAT') if r['cap']=='Cap_03' else ('AI_RA_ANH_DA_DINH_VI_LOI' if complete else 'AI_RA_ANH_CON_BAT_DINH')
    return rows

def main():
    source=DATA/'candidates.json';backup=HERE/'Truoc_sua_candidates.json'
    if not backup.exists():shutil.copy2(source,backup)
    rows=expand(apply_decisions(collapse(json.loads(source.read_text(encoding='utf-8')))))
    source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    report=json.loads((DATA/'result.json').read_text(encoding='utf-8'))
    checked=[r for r in rows if r.get('submission_image_review')]
    post=plans()
    report.update({'total_proposed':len(rows),'counts':{cap:sum(r['cap']==cap for r in rows) for cap in ['Cap_01','Cap_02','Cap_03']},
      'post_image_split_parents':len(post),'post_image_split_rows':sum(len(p['units']) for p in post),
      'post_image_added_rows':sum(len(p['units'])-1 for p in post),'pending':sum(not r['resolved_source_labels'] for r in rows),
      'latest_image_review_pairs':len(checked),'latest_review_by_cap':{cap:sum(r['cap']==cap for r in checked) for cap in ['Cap_01','Cap_02','Cap_03']},
      'image_corrected_text_rows':sum(r.get('post_review_split_verified') or r['han']!=r['pre_image_review_han'] or r['viet']!=r['pre_image_review_viet'] for r in checked),
      'content_conservation_scope':'Semantic splitting conserves baseline text before explicitly logged image corrections.',
      'quality_gate_pass':False,'target_met_with_confirmed_quality':False})
    (DATA/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (DATA/'tong_hop.csv').open('w',encoding='utf-8-sig',newline='') as f:
        fields=['cap','id','han','viet','status','score_type','score','parent_id','part','parts','source_file','source_row','note']
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    audit={'reviewer':'AI assistant','independent_human_grades':0,'decisions':len(checked),
      'journal_parent_decisions':len(json.loads((HERE/'decisions.json').read_text(encoding='utf-8'))),
      'post_image_split_parents':len(post),'post_image_split_rows':sum(len(p['units']) for p in post),
      'by_cap':{cap:sum(r['cap']==cap for r in checked) for cap in ['Cap_01','Cap_02','Cap_03']},
      'pending_quality_rows':{cap:sum(r['cap']==cap and not r['resolved_source_labels'] for r in rows) for cap in ['Cap_01','Cap_02','Cap_03']},
      'source_ocr_unresolved':{cap:sum(r['cap']==cap and (r.get('source_ocr_unresolved',False) or r['status']=='OCR_CHUA_DAT' or re.search(r'待辨|字不清|□',r['han']) is not None) for r in rows) for cap in ['Cap_01','Cap_02','Cap_03']},
      'label_only_pending':{cap:sum(r['cap']==cap and all(v is not None for v in r['flags']) and r['label'] is None for r in rows) for cap in ['Cap_01','Cap_02','Cap_03']},
      'rows':len(rows),'pending_flags':{cap:sum(r['cap']==cap and any(v is None for v in r['flags']) for r in rows) for cap in ['Cap_01','Cap_02','Cap_03']},
      'corrected_text_rows':[r['id'] for r in checked if r.get('post_review_split_verified') or r['han']!=r['pre_image_review_han'] or r['viet']!=r['pre_image_review_viet']],
      'quality_gate_pass':False,'duplicate_directory_moved_to':str(WORK/'_backup_submission/ban_lap_20261129'),
      'note':'Explicit image decisions are counted by cap above; Cap_03 includes explicitly logged manual Nôm resegmentation/transcription. Contextual judgments are identified; unresolved exact glyphs remain marked rather than silently invented.'}
    (HERE/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(audit,ensure_ascii=False))

if __name__=='__main__':main()

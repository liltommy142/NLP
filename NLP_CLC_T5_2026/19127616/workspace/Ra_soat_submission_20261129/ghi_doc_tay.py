"""Append an already-read page to the image-review journal.

This helper does not OCR, read images, infer flags, or approve a transcription.
The reviewer supplies literal source text, explicit judgments, and notes after
opening the source. It records evidence and rejects duplicate IDs or lost text.
Earlier one-time scripts remain historical; new page scripts may use this API.
"""
import hashlib,json
from pathlib import Path

HERE=Path(__file__).resolve().parent
WORK=HERE.parent

def read(path):return json.loads(path.read_text(encoding='utf-8'))

def append_page(page,columns,specs,*,column_counts,evidence_files=(),contextual=()):
    assert [len(c) for c in columns]==list(column_counts),'Recheck column positions.'
    assert len(set(s['number'] for s in specs))==len(specs)
    assert ''.join(s['han'].replace('\n','') for s in specs)==''.join(columns),'Rows must conserve the explicitly read columns in order.'
    canonical=read(WORK/'Cai_tien_quy_trinh/candidates.json')
    by={r['id']:r for r in canonical}
    baseline={(r['cap'],r['id']):r for r in read(WORK/'Cai_tien_quy_trinh/baseline.json')}
    journal_path=HERE/'decisions.json';journal=read(journal_path)
    existing={d['id'] for d in journal};additions=[];metadata_rows=[]
    for spec in specs:
        ident=f'Cap03.{page}.{spec["number"]}';r=by[ident]
        assert ident not in existing,'Use an explicit history-preserving revision for an existing decision.'
        assert r['cap']=='Cap_03' and r.get('parts',1)==1
        assert r['source_pages']=={'han':[page],'viet':[333-page]}
        assert all(k in spec for k in ['han','note','columns','flags','label','source_ocr_unresolved'])
        flags=spec['flags'];label=spec['label'];unresolved=spec['source_ocr_unresolved']
        assert len(flags)==3 and all(f in [None,0,1] for f in flags)
        assert label in [None,0,1] and isinstance(unresolved,bool)
        if label==1:
            assert not unresolved and flags==[0,0,0]
            assert not any(x in spec['han'] for x in ['□','待辨','字不清'])
        if any(f==1 for f in flags):assert label==0
        original=baseline[r['cap'],r['parent_id']]
        assert [r['han'],r['viet']]==[original['han'],original['viet']],'Unexpected preceding edit: review baseline/provenance first.'
        paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+
            [WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'{page-1:03}_c{n:02}.png' for n in spec['columns']]+
            [Path(p) if Path(p).is_absolute() else HERE/p for p in evidence_files]))
        evidence=[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]
        viet=spec.get('viet',r['viet'])
        additions.append({'id':ident,'cap':r['cap'],'reviewed_on':'2026-11-30',
          'application_basis':'Baseline source text; direct image transcription supplied by AI reviewer.',
          'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
          'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
          'changes':{'han':spec['han'],'viet':viet,'alignment_type':spec.get('alignment_type','1-1'),
            'manual_nom_image_review':True,'source_ocr_unresolved':unresolved,'score':None,
            'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
          'flags':flags,'label':label,'note':spec['note']+' Nhận định đọc ảnh AI, không phải chấm chuyên gia hay điểm tin cậy OCR.',
          'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade','evidence':evidence})
        metadata_rows.append({'id':ident,'han':spec['han'],'flags':flags,'label':label,'source_ocr_unresolved':unresolved})
    # No canonical data changes here; ap_dung.py applies journal decisions.
    metadata={'nom_pdf_page':page,'viet_pdf_page':333-page,'independent_adjudication':False,
      'columns_right_to_left':columns,'column_character_counts':list(column_counts),
      'total_character_positions':sum(column_counts),'rows':metadata_rows,
      'status':'AI_IMAGE_REVIEW_JUDGMENTS_EXPLICITLY_SUPPLIED','contextual_adjudications':list(contextual),
      'method':'Source and column reading performed by reviewer; helper only validates boundaries and records text/evidence. No OCR or semantic approval is performed by helper.'}
    target=HERE/f'cap03_{page}_doc_tay.json'
    assert not target.exists(),'Do not overwrite an earlier page transcript.'
    target.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    journal_path.write_text(json.dumps(journal+additions,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Page {page}: {len(additions)} explicit decisions recorded; total {len(journal)+len(additions)}.')

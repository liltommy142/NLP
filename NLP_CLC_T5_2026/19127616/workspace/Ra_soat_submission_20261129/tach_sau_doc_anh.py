"""Lossless splitting AFTER an explicitly logged source-image correction.

Keep the corrected parent and the original OCR snapshot separately. Never invent
per-child 'before OCR' text or automatic cosine scores. Collapse/expand is checked
on every sync, so a stale or edited child cannot silently replace its parent.
"""
import copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
REGISTRY=HERE/'tach_sau_doc_anh.json'
def text_hash(h,v):return hashlib.sha256(json.dumps([h,v],ensure_ascii=False).encode('utf-8')).hexdigest()
def plans():return json.loads(REGISTRY.read_text(encoding='utf-8')) if REGISTRY.exists() else []
def children(plan):
    parent=plan['parent'];units=plan['units'];out=[]
    assert ''.join(u['han'] for u in units)==parent['han']
    assert ''.join(u['viet'] for u in units)==parent['viet']
    assert text_hash(parent['han'],parent['viet'])==plan['corrected_parent_sha256']
    for i,unit in enumerate(units,1):
        r=copy.deepcopy(parent)
        for key in list(r):
            if key.startswith('pre_image_review_'):r.pop(key)
        r.update(id=f'{parent["id"]}_A{i:02}',han=unit['han'],viet=unit['viet'],part=i,parts=len(units),
          flags=unit['flags'],label=unit['label'],alignment_type=unit['alignment_type'],
          post_review_split_verified=True,image_review_parent_id=parent['id'],
          split_reason='Tách theo các khối/câu đã đọc đối chiếu ảnh, sau sửa OCR; bảo toàn cả hai chuỗi.',
          original_flags=parent['pre_image_review_flags'],original_label=parent['pre_image_review_label'],
          score=None,score_type='AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE')
        r['review_evidence']=copy.deepcopy(parent['review_evidence'])
        r['review_evidence'].update(id=r['id'],parent_decision_id=parent['id'],flags=unit['flags'],label=unit['label'])
        r['review_evidence']['changes'].update(han=r['han'],viet=r['viet'],alignment_type=r['alignment_type'])
        r['note']+=f' Tách sau đọc ảnh {i}/{len(units)}: '+unit['note']
        out.append(r)
    return out
def collapse(rows):
    byid={r['id']:r for r in rows};replacements={};skip=set()
    for plan in plans():
        parent=plan['parent'];ids=[r['id'] for r in children(plan)]
        if parent['id'] in byid:
            assert not any(i in byid for i in ids)
            continue
        actual=[byid[i] for i in ids]
        for got,want in zip(actual,children(plan),strict=True):
            for key in ['id','han','viet','flags','label','part','parts','parent_id','post_review_split_verified']:
                assert got[key]==want[key],(got['id'],key,'Changed split child; revise explicitly.')
        assert [r['id'] for r in rows if r['id'] in ids]==ids
        replacements[ids[0]]=copy.deepcopy(parent);skip.update(ids[1:])
    return [replacements.get(r['id'],r) for r in rows if r['id'] not in skip]
def expand(rows):
    mapping={p['parent']['id']:p for p in plans()};out=[]
    for r in rows:
        if r['id'] not in mapping:out.append(r);continue
        plan=mapping[r['id']]
        assert r['submission_image_review'] and r['resolved_source_labels']
        assert r['flags']==plan['parent']['flags'] and r['label']==plan['parent']['label'],'Parent judgment changed; review child judgments explicitly.'
        assert text_hash(r['han'],r['viet'])==plan['corrected_parent_sha256']
        out.extend(children(plan))
    return out
def validate_expanded(rows):
    rebuilt=expand(collapse(rows))
    assert [(r['id'],r['han'],r['viet'],r['flags'],r['label']) for r in rows]==[(r['id'],r['han'],r['viet'],r['flags'],r['label']) for r in rebuilt]
def register(path):
    plan=json.loads(Path(path).read_text(encoding='utf-8'));saved=plans()
    assert not any(p['parent']['id']==plan['parent_id'] for p in saved)
    rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
    parent=next(r for r in rows if r['id']==plan['parent_id'])
    assert parent['submission_image_review'] and parent['manual_nom_image_review'] and parent['resolved_source_labels']
    assert parent['parts']==1 and len(plan['units'])>1
    for u in plan['units']:
        assert u['han'].strip() and u['viet'].strip() and u['flags']==[0,0,0] and u['label']==1
        assert u['alignment_type'] in ['1-1','1-N','N-1','N-M'] and u['note'].strip()
    entry={'parent':copy.deepcopy(parent),'units':plan['units'],'method':plan['method'],
           'corrected_parent_sha256':text_hash(parent['han'],parent['viet'])}
    children(entry) # Verify both strings before writing the registry.
    REGISTRY.write_text(json.dumps(saved+[entry],ensure_ascii=False,indent=2),encoding='utf-8')
    print('Registered reviewed split:',parent['id'],len(entry['units']))
if __name__=='__main__':register(sys.argv[1])

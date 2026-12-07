"""Record explicit image judgments supplied after opening the source images."""
import copy,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
def record(specs):
    rows=load(W/'Cai_tien_quy_trinh/candidates.json');by={r['id']:r for r in rows}
    ds=load(P/'decisions.json');old={d['id']:d for d in ds};hist=load(P/'decision_history.json')
    for s in specs:
        r=by[s['id']];assert r['cap'] in ['Cap_01','Cap_02'] and not r.get('post_review_split_verified')
        assert all(v in (0,1) for v in s['flags']) and s['label'] in (0,1)
        h=s.get('han',r['han']);v=s.get('viet',r['viet'])
        assert not any(t in h for t in ['待辨','字不清','□'])
        if s['id'] in old:
            d=old[s['id']];hist.append(dict(reason='User authorized AI final image adjudication; direct image reading supplied.',previous=copy.deepcopy(d)))
            r.update(han=d['before']['han'],viet=d['before']['viet'],submission_image_review=False)
        else:
            d=dict(id=r['id'],cap=r['cap'],before={k:r.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
                before_text_sha256=hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode()).hexdigest(),changes={})
            ds.append(d)
        paths=list(dict.fromkeys(p for side in r['images'].values() for p in side))
        d.update(reviewed_on='2026-11-30',reviewer='AI_DIRECT_IMAGE_REVIEW; user-authorized adjudication',
            review_method='DIRECT_SOURCE_IMAGE_AND_PARALLEL_TEXT_READING',flags=s['flags'],label=s['label'],note=s['note'],
            evidence=[dict(image=p,sha256=hashlib.sha256(Path(p).read_bytes()).hexdigest()) for p in paths])
        d['changes'].update(han=h,viet=v,source_ocr_unresolved=False,score=None,score_type='AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE',
            judgement_confidence='AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD')
    save(P/'decisions.json',ds);save(P/'decision_history.json',hist);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
    print('Recorded',len(specs),'explicit image adjudications.')

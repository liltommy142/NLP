"""Record a literal full-page reading, preserving the previous triage decisions."""
import copy,json
from pathlib import Path
from ghi_nhan_trang import page
P=Path(__file__).resolve().parent; W=P.parent
def revise(p,c,h,labels,*,re_read=False,**kwargs):
    assert ''.join(c)==''.join(h)
    jp=P/'decisions.json';cp=W/'Cai_tien_quy_trinh/candidates.json';hp=P/'decision_history.json'
    oldj=jp.read_bytes();oldc=cp.read_bytes();oldh=hp.read_bytes()
    journal=json.loads(oldj);rows=json.loads(oldc);hist=json.loads(oldh)
    ids={f'Cap03.{p}.{n}' for n in range(1,len(h)+1)}
    ds={d['id']:d for d in journal if d['id'] in ids}
    mp=P/f'cap03_{p}_doc_tay.json';oldm=mp.read_bytes() if mp.exists() else None
    assert set(ds)==ids and (re_read or oldm is None)
    for d in ds.values():
        assert re_read or d['review_method']=='AI_VISUAL_TRIAGE_VIET_READBACK_NOM_NOT_FINAL'
        hist.append(dict(reason='Full-page source reading after preliminary Vietnamese readback.',previous=copy.deepcopy(d)))
    for r in rows:
        if r['id'] in ids:
            d=ds[r['id']];r.update(han=d['before']['han'],viet=d['before']['viet'],submission_image_review=False)
    # Keep the explicit Vietnamese corrections from the prior reading.
    kwargs.setdefault('viet',{i:ds[f'Cap03.{p}.{i}']['changes']['viet'] for i in range(1,len(h)+1)})
    try:
        if oldm is not None:mp.unlink()
        jp.write_text(json.dumps([d for d in journal if d['id'] not in ids],ensure_ascii=False,indent=2),encoding='utf8')
        cp.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
        page(p,c,h,labels,**kwargs)
        hp.write_text(json.dumps(hist,ensure_ascii=False,indent=2),encoding='utf8')
    except BaseException:
        jp.write_bytes(oldj);cp.write_bytes(oldc);hp.write_bytes(oldh)
        if oldm is not None:mp.write_bytes(oldm)
        raise

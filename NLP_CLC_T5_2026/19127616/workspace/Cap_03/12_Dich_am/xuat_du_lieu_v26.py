"""Build a review draft in v2.6 schema, preserving source and Unicode positions.

This is not a quality approval. Unchecked local-dictionary misses remain in the
review queue. Tool-suggested substitutions are never copied to the source here.
"""
import csv,json,re,unicodedata as U
from collections import Counter
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def tokens(h,v):
    ns=[];i=0
    while i<len(h):
        if h.startswith('[MASK]',i):ns.append(('[MASK]',i,i+6));i+=6;continue
        if not U.category(h[i]).startswith('P'):ns.append((h[i],i,i+1))
        i+=1
    vs=[(m.group(),m.start(),m.end()) for m in re.finditer(r'\[MASK\]|[^\W_]+',v,re.UNICODE)]
    return ns,vs
def main():
    src=load(D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json')
    if (D/'working_candidates.json').exists():src=load(D/'working_candidates.json')
    rs=[r for r in src if r['cap']=='Cap_03'];pos=load(D/'01_dong_ky_tu/all_primary/positions.json')
    assert len(rs)==len(pos) and len(rs)>0
    prepared=load(D/'01_dong_ky_tu/source_positions.json')
    assert [x['id'] for x in rs]==[x['ID'] for x in prepared], 'Stale reference alignment input'
    for r,p in zip(rs,prepared):
        assert U.normalize('NFC',r['han'])==p['source_han'] and U.normalize('NFC',r['viet'])==p['source_viet'], 'Stale alignment; rebuild after source edits'
    book=next((W/'00_Dau_vao/PDF/Cap_03_Han_Nom').glob('*.pdf')).stem
    counters=Counter();out=[];queue=[];rename=[]
    for r,a in zip(rs,pos):
        h=re.sub(r'\s+','',U.normalize('NFC',r['han']));v=' '.join(U.normalize('NFC',r['viet']).split())
        assert h and v
        ns,vs=tokens(h,v);ni=vi=0;diff=[];masked=0
        for c,word,status in zip(a['aligned_nom'],a['aligned_vi'],a['states']):
            n=ns[ni] if c!='_' else None;q=vs[vi] if word!='_' else None
            if n:assert n[0]==c;ni+=1
            if q:assert q[0]==word;vi+=1
            if c=='[MASK]' or word=='[MASK]':masked+=1;continue
            if status is True:continue
            diff.append(dict(nom_pos=[[n[1],n[2]]] if n else [],nom_sub_text=n[0] if n else '',
                vi_pos=[[q[1],q[2]]] if q else [],vi_sub_text=q[0] if q else '',type='error'))
        assert ni==len(ns) and vi==len(vs)
        page=r['source_pages']['han'][0];counters[page]+=1;img=f'{book}.{page:03}.jpg';sid=f'{book}.{page:03}.{counters[page]}'
        item=dict(img_id=img,sentence_id=sid,ch_txt=h,vi_txt=v,text_diff=diff)
        for side,text in [('nom',h),('vi',v)]:
            used=set()
            for d in diff:
                assert ''.join(text[s:e] for s,e in d[side+'_pos'])==d[side+'_sub_text']
                for s,e in d[side+'_pos']:
                    assert 0<=s<e<=len(text) and not used.intersection(range(s,e));used.update(range(s,e))
        out.append(item);rename.append(dict(old_id=r['id'],sentence_id=sid,source_pages=r['source_pages']))
        issues=[]
        if diff:issues.append('DICTIONARY_MISMATCH_REQUIRES_IMAGE_AND_ADDITIONAL_DICTIONARY_REVIEW')
        if any(c in h for c in ['□','〓']):issues.append('UNRESOLVED_SOURCE_GLYPH')
        if masked:issues.append('VERIFY_MASK_PAIRING_AND_EXCLUSION_FROM_SCORE')
        if issues:queue.append(dict(old_id=r['id'],sentence_id=sid,nom_pdf=page,viet_pdf=333-page,
            mismatch_positions=len(diff),nom_tokens=len(ns),issues=issues,source_ocr_unresolved=r.get('source_ocr_unresolved',False),source_images=r['images']))
    queue.sort(key=lambda x:(-x['mismatch_positions']/max(1,x['nom_tokens']),-x['nom_pdf']))
    target=D/'04_dong_hang_nhap';target.mkdir(exist_ok=True)
    save(target/'Cap_03_v26.json',out);save(target/'id_map.json',rename);save(target/'hang_can_ra.json',queue)
    with (target/'Cap_03_v26.csv').open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(['img_id','sentence_id','ch_txt','vi_txt','text_diff'])
        for x in out:wr.writerow([x['img_id'],x['sentence_id'],x['ch_txt'],x['vi_txt'],json.dumps(x['text_diff'],ensure_ascii=False)])
    with (target/'Cap_03_parallel.tsv').open('w',encoding='utf8',newline='') as f:
        wr=csv.writer(f,delimiter='\t',lineterminator='\n');wr.writerows([x['ch_txt'],x['vi_txt']] for x in out)
    for side,key in [('han-nom','ch_txt'),('quoc-ngu','vi_txt')]:
        (target/f'{side}.txt').write_text('\n'.join(x[key] for x in out)+'\n',encoding='utf8')
    summary=dict(rows=len(out),rows_with_candidate_errors=len(queue),unique_ids=len({x['sentence_id'] for x in out}),
        unicode_positions_validated=True,source_text_preserved_except_whitespace_normalization=True,
        actual_jpg_links_all_exist=all((D/'02_nguon'/book/'ch'/x['img_id']).is_file() for x in out),
        official_quality_score=None,submission_ready=False,
        unresolved_reasons=['Character candidates not all adjudicated','Full Label synchronization incomplete','Cross-page sentence joining incomplete'])
    save(target/'verification.json',summary);print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':main()

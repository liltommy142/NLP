"""Non-destructive Nôm-to-Quốc-ngữ MED alignment and dictionary diagnostic.

No semantic labels or cosine scores participate. Dictionary misses are provisional
review candidates, not a final finding that a source character is wrong.
"""
import argparse,csv,hashlib,json,re,unicodedata as U
from collections import Counter
from functools import lru_cache
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parents[1]
DICT=WORK.parents[2]/'Reference/Tools/NomChar_Align'
OUT=WORK/'outputs/cv16_dich_am_20261206'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def norm(s):return U.normalize('NFC',s)

def nom_tokens(text):
    result=[];i=0
    while i<len(text):
        if text.startswith('[MASK]',i):result.append(('[MASK]',i,i+6));i+=6;continue
        c=text[i]
        if not (c.isspace() or U.category(c).startswith('P')):result.append((c,i,i+1))
        i+=1
    return result
def vi_tokens(text):
    # Hyphenated names retain their source text but align by syllable, never letters.
    return [(m.group(),m.start(),m.end()) for m in re.finditer(r'\[MASK\]|[^\W_]+',text,re.UNICODE)]

class Aligner:
    def __init__(self,reading,similar):
        self.reading={norm(k).casefold():set(v) for k,v in reading.items()}
        self.similar=similar
    @lru_cache(maxsize=200000)
    def relation(self,c,v):
        if c=='[MASK]' or v=='[MASK]':return 'masked',()
        options=self.reading.get(v.casefold(),set())
        if c in options:return 'primary',()
        # Preserve the order in the provided similarity dictionary.
        suggestions=tuple(x for x in self.similar.get(c,[]) if x in options and len(x)==1)
        return ('suggestion' if suggestions else 'unmatched'),suggestions
    def align(self,han,viet):
        han=norm(han);viet=norm(viet);a=nom_tokens(han);b=vi_tokens(viet);n=len(a);m=len(b)
        dp=[[0]*(m+1) for _ in range(n+1)];trace=[bytearray(m+1) for _ in range(n+1)]
        # Exact dictionary matches cost0; a visual suggestion costs1 and is not accepted.
        # Insert/delete cost2. All ties prefer a diagonal, then deletion, then insertion.
        for i in range(1,n+1):dp[i][0]=2*i;trace[i][0]=1
        for j in range(1,m+1):dp[0][j]=2*j;trace[0][j]=2
        for i in range(1,n+1):
            for j in range(1,m+1):
                kind,_=self.relation(a[i-1][0],b[j-1][0]);cost=0 if kind in ('primary','masked') else 1 if kind=='suggestion' else 2
                vals=(dp[i-1][j-1]+cost,dp[i-1][j]+2,dp[i][j-1]+2)
                op=min(range(3),key=lambda k:vals[k]);dp[i][j]=vals[op];trace[i][j]=op
        pairs=[];i=n;j=m
        while i or j:
            op=trace[i][j]
            x=a[i-1] if i and op!=2 else None;y=b[j-1] if j and op!=1 else None
            kind,ss=self.relation(x[0],y[0]) if x and y else ('gap',())
            pairs.append(dict(nom=list(x) if x else None,vi=list(y) if y else None,kind=kind,suggestions=list(ss)))
            if op!=2:i-=1
            if op!=1:j-=1
        pairs.reverse();diff=[]
        for p in pairs:
            if p['kind'] in ('primary','masked'):continue
            x=p['nom'];y=p['vi']
            diff.append(dict(nom_pos=[[x[1],x[2]]] if x else [],nom_sub_text=x[0] if x else '',
                vi_pos=[[y[1],y[2]]] if y else [],vi_sub_text=y[0] if y else '',type='error'))
        return han,viet,pairs,diff

def validate(row):
    for side,text in [('nom',row['HanNom']),('vi',row['DichAm'])]:
        used=set()
        for d in row['text_diff']:
            assert d[f'{side}_sub_text']==''.join(text[s:e] for s,e in d[f'{side}_pos'])
            for s,e in d[f'{side}_pos']:
                assert 0<=s<e<=len(text) and not used.intersection(range(s,e));used.update(range(s,e))
    assert ''.join(p['nom'][0] for p in row['positions'] if p['nom'])==''.join(x[0] for x in nom_tokens(row['HanNom']))
    assert ''.join(p['vi'][0] for p in row['positions'] if p['vi'])==''.join(x[0] for x in vi_tokens(row['DichAm']))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--batch-only',action='store_true');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    source=WORK/'Cai_tien_quy_trinh/candidates.json';raw=source.read_bytes();allrows=json.loads(raw)
    ids=set(load(WORK/'Ra_soat_submission_20261129/dot_100_234/manifest.json')['row_ids'])
    a=Aligner(load(DICT/'QN2Nom_cleaned.json'),load(DICT/'similar.json'))
    # Meaning-translation books are not silently classified by a mismatch threshold.
    rows=[r for r in allrows if r['cap']=='Cap_03' and (not args.batch_only or r['id'] in ids)]
    results=[];counts=Counter()
    for r in rows:
        h,v,pairs,diff=a.align(r['han'],r['viet'])
        item=dict(ID=r['id'],HanNom=h,DichAm=v,text_diff=diff,positions=pairs,source_pages=r['source_pages'],
            old_semantic_status=r['status'],review_status='CHARACTER_DICTIONARY_DIAGNOSTIC_NOT_FINAL')
        validate(item);results.append(item);counts.update(p['kind'] for p in pairs)
    assert source.read_bytes()==raw,'This diagnostic must never rewrite source data.'
    # Focused, meaningful boundary checks: gaps, ExtB offsets, NFC and a hyphenated name.
    t=Aligner({'kinh':['経'],'thân':['申'],'mẫu':['母'],'phúc':['福'],'đi':['𠫾']},{'毋':['母']})
    assert t.align('経申母福。','Kinh Thân Mẫu Phúc.')[3]==[]
    assert len(t.align('経母福','Kinh Thân Mẫu Phúc')[3])==1
    assert t.align('𠫾','đi')[3]==[]
    assert t.align('毋','Mẫu')[2][0]['kind']=='suggestion'
    assert len(vi_tokens('Giê-su'))==2
    total=sum(counts.values());matched=counts['primary'];errors=total-matched-counts['masked']
    summary=dict(input_rows=len(rows),processed_rows=len(results),positions=total,primary_match_count=matched,
        masked_count=counts['masked'],similarity_suggestions=counts['suggestion'],unmatched_or_gap_count=errors,
        local_dictionary_match_rate=matched/(total-counts['masked']) if total>counts['masked'] else None,
        fallback_count=0,similarity_replacement_count=0,source_modified=False,submission_ready=False,
        official_v26_score=None,reason='Provisional dictionary alignment; online dictionary lookup, image corrections, cross-page joining and Label synchronization remain required.')
    save(OUT/'alignment.json',results)
    save(OUT/'statistic.json',dict(definitions={'local_dictionary_match_rate':'primary matches / aligned non-MASK positions; diagnostic only, not the official v2.6 score','suggestions':'ordered similar-dictionary intersections, never automatically substituted'},summary=summary,rows=[dict(ID=x['ID'],positions=len(x['positions']),errors=len(x['text_diff'])) for x in results]))
    save(OUT/'source_manifest.json',dict(source=str(source),source_sha256=hashlib.sha256(raw).hexdigest(),dictionaries=[dict(file=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [DICT/'QN2Nom_cleaned.json',DICT/'similar.json']],dated='2026-12-06'))
    print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':main()

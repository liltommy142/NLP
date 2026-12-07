"""Non-destructive bilingual review pipeline: provenance, conservative splits and quality gates.

Meaning translations use LaBSE. Phonetic Nôm rows keep their own score type.
No score grants human approval, resolves a flag, or changes an original workbook.
"""
import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
os.environ['HF_HOME'] = str(BASE / '.cache/huggingface')
os.environ['HF_HUB_OFFLINE'] = '1'

def dump(path, data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

@lru_cache(maxsize=16)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load_sources():
    from openpyxl import load_workbook
    result=[]
    for cap in ['Cap_01','Cap_02']:
        source=BASE / cap / '03_Ra_loi' / f'{cap}_Xuat_Nhap.xlsx'
        wb=load_workbook(source,read_only=True,data_only=True)
        scores={row[2]:row[3] for row in wb['Cosine_Review'].iter_rows(min_row=2,max_col=5,values_only=True) if row[2]}
        for number,row in enumerate(wb['Alignment_Dataset'].iter_rows(min_row=3,max_col=11,values_only=True),3):
            if not row[0]: continue
            pid,han,viet,*_=row
            resolved=all(type(v) is int and v in (0,1) for v in row[3:6]) and row[8] in (0,1) and '待辨' not in (han or '')
            # A score cannot establish semantic/visual correctness.
            pair={'cap':cap,'id':pid,'han':han or '', 'viet':viet or '', 'flags':list(row[3:6]),
                  'label':row[8],'note':row[10] or '', 'source_file':str(source),'source_row':number,
                  'source_sha256':sha(source),'mode':'meaning','score_type':'LaBSE_cosine',
                  'score':scores.get(pid),'status':'NHAN_CU_DAY_DU' if resolved else 'CAN_THAM_DINH',
                  'alignment_type':row[6],'punct_anchor':row[7],'ocr_conf':row[9],
                  'resolved_source_labels':resolved,'image_review_this_run':False}
            # IDs retain the original page or page range even after sentence splitting.
            page_id=pid.split('_R')[0]
            match=re.match(r'C(\d+)(?:-(\d+))?_V(\d+)(?:-(\d+))?',page_id)
            pair['source_pages']={'han':[], 'viet':[]}
            if match:
                a,b,c,d=match.groups()
                pair['source_pages']={'han':list(range(int(a),int(b or a)+1)), 'viet':list(range(int(c),int(d or c)+1))}
            pair['images']={side:[str(BASE/cap/'01_OCR/imgFromPdf'/folder/f'{n-1:03}.png') for n in pair['source_pages'][side]] for side,folder in [('han','HAN'),('viet','VIET')]}
            result.append(pair)
        wb.close()
    source=BASE / 'Cap_03/04_Dong_hang/Cap_03_parallel.json'
    for row in json.loads(source.read_text(encoding='utf-8')):
        result.append({'cap':'Cap_03','id':row['ID'],'han':row['HanNom'],'viet':row['DichAm'],
                       'flags':[None,None,None],'label':None,'note':'OCR Nôm chưa đạt; chưa duyệt ảnh hoặc ranh giới câu.',
                       'source_file':str(source),'source_row':None,'source_sha256':sha(source),
                       'mode':'phonetic','score_type':'MED_phonetic','score':None,'status':'OCR_CHUA_DAT',
                       'resolved_source_labels':False,'image_review_this_run':False,
                       'source_pages':{'han':[row['Nom_PDF']],'viet':[row['Viet_PDF']]},
                       'images':{side:[str(BASE/'Cap_03/01_OCR/imgFromPdf'/f'{page-1:03}.png')] for side,page in [('han',row['Nom_PDF']),('viet',row['Viet_PDF'])]}})
    return result

def split_sentences(text,side):
    """Only visible sentence/semicolon boundaries outside parentheses and quotations.

    The minimum length merges short pieces; it never creates artificial cuts.
    Original characters, including spaces, are kept exactly.
    """
    opening={'(':')','（':'）','[':']','「':'」','『':'』','“':'”','‘':'’'}
    stack=[]
    cuts=[]
    start=0
    terminators='。！？；' if side=='han' else '.!?;'
    def count(s):
        return len(re.findall(r'[\u3400-\u9fff\U00020000-\U000323af]',s)) if side=='han' else len(re.findall(r'[^\W\d_]+',s,re.UNICODE))
    minimum=8 if side=='han' else 6
    for i,c in enumerate(text):
        if c in opening: stack.append(opening[c])
        elif stack and c==stack[-1]: stack.pop()
        if stack or c not in terminators: continue
        # Ignore numeric decimal separators, initials and dots in ellipses.
        if c=='.' and ((i and text[i-1].isdigit() and i+1<len(text) and text[i+1].isdigit()) or (i+1<len(text) and text[i+1]=='.')): continue
        if count(text[start:i+1])>=minimum:
            cuts.append(i+1)
            start=i+1
    if not cuts or cuts[-1]!=len(text): cuts.append(len(text))
    if len(cuts)>1 and count(text[cuts[-2]:])<minimum: cuts.pop(-2)
    pieces=[text[a:b] for a,b in zip([0]+cuts,cuts)]
    assert ''.join(pieces)==text and all(s.strip() for s in pieces)
    return pieces

def audit():
    rows=load_sources()
    assert len({(r['cap'],r['id']) for r in rows})==len(rows)
    warnings=[]
    for row in rows:
        missing=[p for paths in row['images'].values() for p in paths if not Path(p).is_file()]
        if missing: warnings.append({'cap':row['cap'],'id':row['id'],'missing_images':missing})
        if not row['han'].strip() or not row['viet'].strip(): warnings.append({'cap':row['cap'],'id':row['id'],'empty_side':True})
        if not all(row['source_pages'].values()): warnings.append({'cap':row['cap'],'id':row['id'],'missing_page_trace':True})
    counts={cap:{'rows':len(selected:=[r for r in rows if r['cap']==cap]),
                 'inherited_resolved_labels':sum(r['resolved_source_labels'] for r in selected),
                 'pending':sum(not r['resolved_source_labels'] for r in selected),
                 'sentence_parts_han':sum(len(split_sentences(r['han'],'han')) for r in selected),
                 'sentence_parts_viet':sum(len(split_sentences(r['viet'],'viet')) for r in selected)} for cap in ['Cap_01','Cap_02','Cap_03']}
    report={'target':2000,'total_current_rows':len(rows),'counts':counts,'trace_warnings':warnings,
            'quality_gate_pass':False,'target_met':False,
            'reason':'Nguồn còn chờ thẩm định, OCR Cap_03 chưa đạt; nhãn cũ đầy đủ không đồng nghĩa xác nhận lại ảnh trong lần chạy này.',
            'preservation':'Không sửa file gốc, không tự điền cờ, không tạo dòng để đủ chỉ tiêu.'}
    dump(ROOT/'baseline.json',rows)
    dump(ROOT/'audit.json',report)
    print(json.dumps(report,ensure_ascii=False),flush=True)

def candidates():
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    rows=json.loads((ROOT/'baseline.json').read_text(encoding='utf-8'))
    torch.set_num_threads(6)
    model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
    groups={}
    texts=set()
    for row in rows:
        if row['mode']!='meaning': continue
        # Preserve unresolved/negative labelled rows without automatic resegmentation.
        if not row['resolved_source_labels'] or row['flags']!=[0,0,0] or row['label']!=1: continue
        hs,vs=split_sentences(row['han'],'han'),split_sentences(row['viet'],'viet')
        if len(hs)<2 or len(vs)<2: continue
        groups[row['id']]=(hs,vs)
        for parts in [hs,vs]:
            for i in range(len(parts)):
                for width in range(1,min(3,len(parts)-i)+1): texts.add(''.join(parts[i:i+width]))
        texts.add(row['han']);texts.add(row['viet'])
    ordered=sorted(texts)
    vectors=model.encode(ordered,normalize_embeddings=True,batch_size=16,show_progress_bar=True)
    embedding=dict(zip(ordered,vectors))
    output=[]
    trial=[]
    for parent in rows:
        pieces=None
        reason='Giữ nguyên cặp nguồn.'
        if parent['id'] in groups:
            hs,vs=groups[parent['id']]
            n,m=len(hs),len(vs)
            dp={(0,0):0.0}; previous={}
            for i in range(n+1):
                for j in range(m+1):
                    if (i,j) not in dp: continue
                    for a in range(1,min(3,n-i)+1):
                        for b in range(1,min(3,m-j)+1):
                            h,v=''.join(hs[i:i+a]),''.join(vs[j:j+b])
                            similarity=float(embedding[h]@embedding[v])
                            # Reward coverage, penalize weak matches and excessive merging.
                            value=dp[i,j]+(similarity-.50)*(a+b)/2-.04*(a+b-2)
                            dest=(i+a,j+b)
                            if value>dp.get(dest,-1e20):
                                dp[dest]=value
                                previous[dest]=(i,j,h,v,similarity,a,b)
            if (n,m) in previous:
                path=[]; pos=(n,m)
                while pos!=(0,0):
                    i,j,h,v,similarity,a,b=previous[pos]
                    path.append((h,v,similarity,a,b));pos=(i,j)
                path.reverse()
                parent_score=float(embedding[parent['han']]@embedding[parent['viet']])
                # Screening rules only, never a claim of semantic correctness.
                eligible=len(path)>1 and min(p[2] for p in path)>=.70 and sum(p[2] for p in path)/len(path)>=parent_score-.05
                trial.append({'cap':parent['cap'],'parent_id':parent['id'],'parts':len(path),'min_cosine':min(p[2] for p in path),'parent_cosine':parent_score,'passed_screening':eligible})
                if eligible:
                    pieces=path
                    reason='Đề xuất tách ở dấu kết câu/chấm phẩy; LaBSE sàng lọc, chưa duyệt nghĩa từng phần.'
        if pieces is None:
            pieces=[(parent['han'],parent['viet'],parent['score'],None,None)]
        assert ''.join(p[0] for p in pieces)==parent['han']
        assert ''.join(p[1] for p in pieces)==parent['viet']
        for index,(han,viet,score,a,b) in enumerate(pieces,1):
            row={**parent,'parent_id':parent['id'],'han':han,'viet':viet,'part':index,'parts':len(pieces),'split_reason':reason}
            if len(pieces)>1:
                row.update(id=f"{parent['id']}_T{index:02}",flags=[None,None,None],label=None,
                           status='DE_XUAT_TACH_CHUA_DUYET',resolved_source_labels=False,score=score)
            output.append(row)
    assert len({(r['cap'],r['id']) for r in output})==len(output)
    sha.cache_clear()
    report={'target':2000,'total_proposed':len(output),'shortfall_proposed':max(0,2000-len(output)),
            'counts':dict(Counter(r['cap'] for r in output)),
            'new_split_parents':sum(t['passed_screening'] for t in trial),
            'new_split_rows':sum(r['parts']>1 for r in output),
            'pending':sum(not r['resolved_source_labels'] for r in output),
            'content_conservation':True,'source_files_unchanged':all(sha(Path(r['source_file']))==r['source_sha256'] for r in rows),
            'quality_gate_pass':False,'target_met_with_confirmed_quality':False,
            'reason':'Các cặp mới tách chưa được đọc duyệt; Cap_03 còn OCR sai. Không tính dòng nháp như dòng đạt chất lượng.'}
    dump(ROOT/'candidates.json',output);dump(ROOT/'split_trials.json',trial);dump(ROOT/'result.json',report)
    with (ROOT/'tong_hop.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        fields=['cap','id','han','viet','status','score_type','score','parent_id','part','parts','source_file','source_row','note']
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(output)
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['audit','candidates','semantic'])
    args=parser.parse_args()
    if args.command=='audit':
        audit()
    elif args.command=='candidates':
        candidates()
    else:
        from tach_y import main as semantic_split
        semantic_split()

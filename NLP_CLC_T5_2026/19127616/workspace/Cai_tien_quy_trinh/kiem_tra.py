"""Verify exported text, flags, trace, preservation and honest quality status."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'Ra_soat_submission_20261129'))
from tach_sau_doc_anh import validate_expanded,plans
rows=json.loads((ROOT/'candidates.json').read_text(encoding='utf-8'))
baseline=json.loads((ROOT/'baseline.json').read_text(encoding='utf-8'))
result=json.loads((ROOT/'result.json').read_text(encoding='utf-8'))
assert len({(r['cap'],r['id']) for r in rows})==len(rows)
validate_expanded(rows)
review_splits={p['parent']['id']:p for p in plans()}
parents={(r['cap'],r['id']):r for r in baseline}
grouped=defaultdict(list)
for r in rows:
    grouped[r['cap'],r['parent_id']].append(r)
    assert r['han'].strip() and r['viet'].strip()
    assert all(flag is None or type(flag) is int and flag in (0,1) for flag in r['flags'])
    assert all(Path(p).is_file() for images in r['images'].values() for p in images)
    if r['parts']>1:
        if r.get('post_review_split_verified'):
            assert r['submission_image_review'] and r['manual_nom_image_review'] and r['resolved_source_labels']
            assert r['image_review_parent_id'] in review_splits and r['flags']==r['review_evidence']['flags'] and r['label']==r['review_evidence']['label']
            assert r['score'] is None and 'pre_image_review_han' not in r
        elif r.get('semantic_split_verified'):
            if r.get('submission_image_review'):
                assert r['flags']==r['review_evidence']['flags'] and r['label']==r['review_evidence']['label']
                assert r['score']==r['review_evidence']['changes'].get('score',r['score'])
                if r['score'] is None:
                    assert r['score_type']=='AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE'
            elif r['resolved_source_labels']:
                assert r['flags']==[0,0,0] and r['label']==1
                assert r['original_flags']==[0,0,0] and r['original_label']==1
            else:
                assert r['flags']==[None,None,r['original_flags'][2]] and r['label'] is None
            if not r.get('submission_image_review'):
                assert r['score'] is not None
        else:
            assert r['flags']==[None,None,None] and r['label'] is None
            assert r['status']=='DE_XUAT_TACH_CHUA_DUYET'
    if r['cap']=='Cap_03':
        if r.get('manual_nom_image_review'):
            assert r['flags']==r['review_evidence']['flags'] and r['label']==r['review_evidence']['label']
            assert not r['resolved_source_labels'] or ('□' not in r['han'] and r['status']=='NOM_DOC_ANH_AI')
        else:assert not r['resolved_source_labels'] and r['status']=='OCR_CHUA_DAT'
for key,parts in grouped.items():
    if all(r.get('post_review_split_verified') for r in parts):
        plan=review_splits[key[1]];parent=plan['parent']
        assert parent['pre_image_review_han']==parents[key]['han'] and parent['pre_image_review_viet']==parents[key]['viet']
        assert ''.join(r['han'] for r in parts)==parent['han'] and ''.join(r['viet'] for r in parts)==parent['viet']
        continue
    assert ''.join(r.get('pre_image_review_han',r['han']) for r in parts)==parents[key]['han']
    assert ''.join(r.get('pre_image_review_viet',r['viet']) for r in parts)==parents[key]['viet']
    if len(parts)==1 and not parts[0].get('submission_image_review'):
        assert parts[0]['flags']==parents[key]['flags'] and parts[0]['label']==parents[key]['label']
sources={r['source_file']:r['source_sha256'] for r in baseline}
assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in sources.items())
checks={}
template_path = ROOT.parents[3] / 'Reference' / 'Templates' / 'Sino_Vietnamese_Sentence_Alignment_Template.xlsx'
template = load_workbook(template_path, read_only=True, data_only=False)
template_headers=list(template['Alignment_Dataset'].iter_rows(min_row=1,max_row=2,values_only=True))
template.close()
output=ROOT.parent/'outputs/cv16_cai_tien_20261129'
semantic='--semantic' in sys.argv
combined_name='Tong_hop_Tach_y.xlsx' if semantic else 'Tong_hop_v2.xlsx'
targets=[(ROOT/combined_name,rows),(output/combined_name,rows)]
for cap in ['Cap_01','Cap_02','Cap_03']:
    expected=[r for r in rows if r['cap']==cap]
    checks[cap]=len(expected)
    filename=f'{cap}_Tach_y.xlsx' if semantic else f'{cap}_Theo_template.xlsx'
    targets.extend([(output/filename,expected),(ROOT.parent/cap/'06_Cai_tien'/filename,expected)])
for path,expected in targets:
    book=load_workbook(path,read_only=True,data_only=True)
    assert book.sheetnames==['Alignment_Dataset']
    sheet=book['Alignment_Dataset']
    sheet.calculate_dimension(force=True)
    assert sheet.max_column==11
    assert list(sheet.iter_rows(min_row=1,max_row=2,values_only=True))==template_headers
    actual=list(sheet.iter_rows(min_row=3,max_col=11,values_only=True))
    assert len(actual)==len(expected)
    for r,v in zip(expected,actual):
        assert list(v[:6])==[r['id'],r['han'],r['viet'],*r['flags']]
        assert v[8]==r['label']
        assert r['status'] in v[10] and r['cap'] in v[10]
    assert not any(cell.data_type in ('f','e') for line in sheet.iter_rows(min_row=3) for cell in line), 'Source text must never become formulas or Excel errors.'
    book.close()
assert not result['quality_gate_pass'] and not result['target_met_with_confirmed_quality']
report={'integrity_pass':True,'rows':len(rows),'counts':checks,'text_conservation_before_logged_image_corrections':True,
        'original_template':True,'columns':11,'header_and_description_rows_preserved':True,
        'source_files_unchanged':True,'flags_preserved_or_unreviewed':True,'image_paths_exist':True,
        'quality_gate_pass':False,'numeric_target_2000_met':len(rows)>=2000,'target_2000_achieved':False,
        'limitation':'Kiểm tra cấu trúc/bảo toàn không thay thế rà ảnh, OCR và nghĩa.'}
(ROOT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))

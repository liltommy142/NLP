"""Check saved submission artifacts without modifying source data.

Technical validity and source/quality completion are deliberately separate.
"""
import argparse,csv,hashlib,json,re,xml.etree.ElementTree as E
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from PIL import Image
from openpyxl import load_workbook
from pypdf import PdfReader
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main';t=lambda s:'{'+N+'}'+s
FIELDS=['img_id','sentence_id','ch_txt','vi_txt','text_diff']
def load(p):return json.loads(p.read_text(encoding='utf8'))
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--out',type=Path);p.add_argument('--allow-no-report',action='store_true');a=p.parse_args()
    root=(a.root or Path(__file__).resolve().parent.parent).resolve();rows_by_cap={};labels={};nulls=yellow=red=nom_scored=0;all_ids=[]
    for cap in ['Cap_01','Cap_02','Cap_03']:
        folder=root/'01_du_lieu'/cap
        with (folder/f'{cap}.csv').open(encoding='utf-8-sig',newline='') as f:
            rd=csv.DictReader(f);assert rd.fieldnames==FIELDS;rows=list(rd)
        assert len({r['sentence_id'] for r in rows})==len(rows)
        all_ids.extend((cap,r['sentence_id']) for r in rows)
        page_counts={}
        for r in rows:
            stem=Path(r['img_id']).stem;page_counts[stem]=page_counts.get(stem,0)+1
            assert r['sentence_id']==f'{stem}.{page_counts[stem]}','sentence_id must follow source image stem and sequential sentence number'
        b=load_workbook(folder/f'{cap}.xlsx',read_only=True,data_only=True);s=b['DONG_HANG']
        actual=list(s.iter_rows(values_only=True));assert list(actual[0])==FIELDS and len(actual)==len(rows)+1
        with ZipFile(folder/f'{cap}.xlsx') as z:xml=E.fromstring(z.read('xl/worksheets/sheet1.xml'))
        cells={c.get('r'):c for c in xml.iter(t('c'))}
        for n,(r,x) in enumerate(zip(rows,actual[1:]),2):
            assert list(x)==[r[k] for k in FIELDS],f'{cap} saved CSV/XLSX differ at row{n}'
            h,v=r['ch_txt'],r['vi_txt'];diff=json.loads(r['text_diff'])
            assert h and v and not any(c in h+v for c in '\n\r')
            assert not any(0xFE00<=ord(c)<=0xFE0F or 0xE0100<=ord(c)<=0xE01EF for c in h)
            assert (folder/'ch'/r['img_id']).exists()
            if cap!='Cap_03':assert diff is None
            if diff is None:nulls+=1
            colors={'nom':['000000']*len(h),'vi':['000000']*len(v)}
            for d in diff or []:
                assert set(d)=={'nom_pos','nom_sub_text','vi_pos','vi_sub_text','type'}
                assert d['type'] in ['error','warn']
                color='FF0000' if d['type']=='error' else 'D99A00'
                for side,text in [('nom',h),('vi',v)]:
                    assert ''.join(text[aa:bb] for aa,bb in d[side+'_pos'])==d[side+'_sub_text']
                    for aa,bb in d[side+'_pos']:
                        assert 0<=aa<bb<=len(text);colors[side][aa:bb]=[color]*(bb-aa)
            if cap=='Cap_03':
                yellow+=colors['nom'].count('D99A00');red+=colors['nom'].count('FF0000');nom_scored+=len(h)
            for col,side,text in [('C','nom',h),('D','vi',v)]:
                is_=cells[f'{col}{n}'].find(t('is'));assert is_ is not None
                runs=is_.findall(t('r'));saved_text=''.join(q.find(t('t')).text or '' for q in runs)
                saved_colors=[q.find(t('rPr')).find(t('color')).get('rgb')[-6:] for q in runs for _ in (q.find(t('t')).text or '')]
                assert saved_text==text and saved_colors==colors[side],f'{cap} rich text ranges differ {col}{n}'
        b.close();rows_by_cap[cap]=len(rows);labels[cap]={}
        for side in ['ch','vi']:
            lines=(folder/side/'Label.txt').read_text(encoding='utf8').splitlines();states=dict(q.rsplit('\t',1) for q in (folder/side/'fileState.txt').read_text(encoding='utf8').splitlines())
            assert set(states.values())<={'0','1'};names=[];boxes_count=0;empty=0
            for line in lines:
                name,payload=line.split('\t',1);boxes=json.loads(payload);names.append(name)
                image=folder/name;assert image.exists();ww,hh=Image.open(image).size
                assert all(len(q['points'])==4 for q in boxes)
                assert all(0<=xx<=ww and 0<=yy<=hh for q in boxes for xx,yy in q['points'])
                boxes_count+=len(boxes);empty+=not boxes
            assert len(names)==len(set(names)) and set(names)==set(states)
            expected={f'{side}/{f.name}' for f in (folder/side).glob('*.jpg')};assert set(names)==expected
            labels[cap][side]=dict(images=len(names),boxes=boxes_count,completed=sum(v=='1' for v in states.values()),pending=sum(v=='0' for v in states.values()),empty_label_pages=empty)
    total=sum(rows_by_cap.values());assert total>=2000 and len(set(all_ids))==total
    color=root/'01_du_lieu/Cap_03/Cap_03_color.xlsx'
    assert color.exists(),'Missing teacher-guide character color workbook'
    b=load_workbook(color,read_only=True,data_only=True);s=b.worksheets[0];color_rows=list(s.iter_rows(values_only=True));b.close()
    assert list(color_rows[0])==['ID','HanNom','DichAm'] and len(color_rows)==rows_by_cap['Cap_03']+1
    with (root/'01_du_lieu/Cap_03/Cap_03.csv').open(encoding='utf-8-sig',newline='') as f:ids=[r['sentence_id'] for r in csv.DictReader(f)]
    assert [r[0] for r in color_rows[1:]]==ids,'Diagnostic workbook IDs must match official sentence IDs'
    report=root/'Bao_cao_CV16.docx';verification_path=root/'03_kiem_tra/report_verification.json'
    verification=load(verification_path) if report.exists() and verification_path.exists() else None
    report_pages=verification['pages'] if verification else None
    if verification:
        import hashlib
        assert hashlib.sha256(report.read_bytes()).hexdigest()==verification['docx_sha256'],'Report changed after visual review'
    assert (a.allow_no_report and report_pages is None) or report_pages is not None and report_pages<5
    pending=sum(v['pending'] for side in labels.values() for v in side.values())
    fonts=load(root/'03_kiem_tra/font_coverage.json');font_missing=fonts['characters_without_bundled_font']
    assert not font_missing,'Some characters have no supplied rendering font'
    summary=dict(technical_checks_pass=True,rows=total,rows_by_cap=rows_by_cap,csv_xlsx_schema_and_text_equal=True,
        saved_rich_text_colors_match=True,teacher_color_workbook_ids_match=True,label_geometry_and_paths_valid=True,
        source_label_status=labels,pending_source_page_reviews=pending,report_pages=report_pages,
        null_rows=nulls,null_row_ratio=nulls/total,yellow_nom_characters=yellow,yellow_nom_ratio=yellow/nom_scored if nom_scored else None,
        dictionary_candidate_red_nom_characters=red,official_quality_score_v26=None,submission_ready=False,
        reasons=['Source page reviews incomplete','Dictionary errors/proposals not all adjudicated','No accepted full-corpus v2.6 quality score'])
    out=a.out or root/'03_kiem_tra/submission_check.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':main()

"""Verify the portable submission, synchronize its TSV views and retain honest status."""
import csv
import hashlib
import json
import math
import random
import re
import zipfile
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
import pypdfium2 as pdfium
import xml.etree.ElementTree as etree
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
ROOT=WORK.parent/'submission/CV16_19127616'
source=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
manifest=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
samples=json.loads((HERE/'samples.json').read_text(encoding='utf-8'))
assert hashlib.sha256((WORK/'Cai_tien_quy_trinh/candidates.json').read_bytes()).hexdigest()==manifest['dataset_sha256']
headers=['Pair_ID','Chinese','Vietnamese','OMISSION','ADDITION','MISSING','Alignment_Type','Punct_Anchor_Match','Label_Target','OCR_Conf_Min','Note']
grade_count=0;counts={};embedded={};ai_samples=0
for cap in ['Cap_01','Cap_02','Cap_03']:
    expected=[r for r in source if r['cap']==cap]
    folder=ROOT/'02_du_lieu'/cap
    wb=load_workbook(folder/f'{cap}.xlsx',read_only=True,data_only=True);sheet=wb['Alignment_Dataset']
    assert list(next(sheet.iter_rows(max_row=1,values_only=True)))==headers
    values=list(sheet.iter_rows(min_row=3,max_col=11,values_only=True));assert len(values)==len(expected)
    for row,record in zip(values,expected,strict=True):
        assert list(row[:6])==[record['id'],record['han'],record['viet'],*record['flags']]
        assert row[8]==record['label']
        assert row[10] and len(row)==11
    # The final compact Note is part of the submitted view; regenerate TSV from
    # actual exported values, rather than leaving the pre-layout copy stale.
    with (folder/f'{cap}.tsv').open('w',encoding='utf-8',newline='') as stream:
        writer=csv.writer(stream,delimiter='\t',lineterminator='\n');writer.writerow(headers);writer.writerows(values)
    with (folder/f'{cap}.tsv').open(encoding='utf-8',newline='') as stream:
        tabs=list(csv.reader(stream,delimiter='\t'))
    assert tabs[1:]==[['' if x is None else str(x) for x in r] for r in values]
    assert len((folder/'han.txt').read_text(encoding='utf-8').splitlines())==len(values)
    assert len((folder/'viet.txt').read_text(encoding='utf-8').splitlines())==len(values)
    with (folder/'truy_vet.tsv').open(encoding='utf-8-sig',newline='') as stream:traces=list(csv.DictReader(stream,delimiter='\t'))
    assert len(traces)==len(values)
    for trace,record in zip(traces,expected,strict=True):
        assert trace['Pair_ID']==record['id'] and trace['Parent_ID']==record['parent_id']
        for key in ['Han_Images','Viet_Images']:
            for relative in trace[key].split(';'):
                assert (ROOT/relative).is_file()
    wb.close();counts[cap]=len(values)
    test=ROOT/f'03_kiem_tra/Tham_dinh_{cap}.xlsx'
    wb=load_workbook(test,read_only=True,data_only=False);ma=wb['MAU'];chosen=[r for r in samples if r['cap']==cap]
    actual=list(ma.iter_rows(min_row=2,max_col=16,values_only=True));assert len(actual)==max(30,math.ceil(.1*len(values)))
    indices=sorted(random.Random(2026).sample(range(len(values)),len(actual)))
    assert [r[1] for r in actual]==[expected[i]['id'] for i in indices]
    for row,sample in zip(actual,chosen,strict=True):
        assert row[1]==sample['id'] and row[2]==sample['excel_row']
        record=next(r for r in expected if r['id']==sample['id'])
        if record.get('submission_image_review'):
            assert list(row[7:10])==record['flags'] and row[10] is None
            assert row[11]==('DUNG' if record['label']==1 else 'LOI' if record['label']==0 else 'CHUA_XAC_DINH')
            assert row[12]=='AI (đối chiếu ảnh)';ai_samples+=1
        else:
            for cell in row[7:13]:assert cell is None,'Do not invent an unperformed review.'
        for formula in row[14:16]:
            ref=re.search(r'HYPERLINK\("([^"]+)"',formula).group(1)
            target=(test.parent/ref).resolve();assert target.is_relative_to(ROOT.resolve()) and target.is_file()
    with zipfile.ZipFile(test) as archive:
        n=0
        for name in archive.namelist():
            if name.startswith('xl/drawings/') and name.endswith('.xml'):
                tree=etree.fromstring(archive.read(name));n+=len(tree.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}pic'))
        assert n==2*len(actual),(cap,n,len(actual))
        embedded[cap]=n
    wb.close();grade_count+=len(actual)
combined=load_workbook(ROOT/'02_du_lieu/Tong_hop.xlsx',read_only=True,data_only=True)
all_rows=list(combined['Alignment_Dataset'].iter_rows(min_row=3,max_col=11,values_only=True));assert len(all_rows)==len(source)
assert len({r[0] for r in all_rows})==len(all_rows)
for row,record in zip(all_rows,source,strict=True):assert list(row[:6])==[record['id'],record['han'],record['viet'],*record['flags']]
combined.close()
pdf=pdfium.PdfDocument(ROOT/'Bao_cao_CV16.pdf');assert len(pdf)==4 and len(pdf)<5
text='\n'.join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
for number,title in [(1,'Giới thiệu'),(2,'Dữ liệu'),(3,'Quy trình'),(4,'Kết quả'),(5,'Đánh giá'),(6,'Kết luận')]:assert f'{number} {title}' in text
assert len(list((ROOT/'04_anh_nguon').rglob('*.jpg')))==manifest['source_images']==533
assert not manifest['quality_gate_pass'] and manifest['target_met']==(len(source)>=2000)
report={'package_integrity_pass':True,'counts':counts,'total':len(source),'samples':grade_count,'embedded_sample_images':embedded,
        'report_pages':len(pdf),'template_columns':11,'source_images':533,'tsv_xlsx_equal':True,
        'new_human_grades':0,'explicit_ai_review_samples':ai_samples,'quality_gate_pass':False,'numeric_target_2000_met':len(source)>=2000,'target_2000_met_with_confirmed_quality':False,
        'note':'Kiểm tra cấu trúc, truy vết và trình bày đã đạt; không thay thế kiểm định OCR/ngữ nghĩa.'}
(ROOT/'03_kiem_tra/kiem_goi.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))

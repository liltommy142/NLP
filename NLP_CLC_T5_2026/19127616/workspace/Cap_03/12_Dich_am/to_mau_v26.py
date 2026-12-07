"""Apply exact draft text_diff ranges as XLSX rich text and check saved colors."""
import json,xml.etree.ElementTree as E
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
P=Path(__file__).resolve().parent;D=P.parents[1]/'Sua_v2_20261206';O=D/'04_dong_hang_nhap'
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main';E.register_namespace('',N)
def t(s):return '{'+N+'}'+s
rows=json.loads((O/'Cap_03_v26.json').read_text(encoding='utf8'));file=O/'Cap_03_v26.xlsx'
with ZipFile(file) as z:parts={n:z.read(n) for n in z.namelist()}
sheet=E.fromstring(parts['xl/worksheets/sheet1.xml']);cells={c.get('r'):c for c in sheet.iter(t('c'))}
expected={}
for n,row in enumerate(rows,2):
    for col,side,key in [('C','nom','ch_txt'),('D','vi','vi_txt')]:
        text=row[key];colors=['000000']*len(text)
        for diff in row['text_diff']:
            color='FF0000' if diff['type']=='error' else 'D99A00'
            for a,b in diff[side+'_pos']:colors[a:b]=[color]*(b-a)
        c=cells[f'{col}{n}'];c.set('t','inlineStr')
        for child in list(c):c.remove(child)
        inline=E.SubElement(c,t('is'));chunks=[]
        for char,color in zip(text,colors):
            if chunks and chunks[-1][1]==color:chunks[-1]=(chunks[-1][0]+char,color)
            else:chunks.append((char,color))
        for textpart,color in chunks:
            rr=E.SubElement(inline,t('r'));pr=E.SubElement(rr,t('rPr'))
            E.SubElement(pr,t('rFont'),{'val':'Nom Na Tong'});E.SubElement(pr,t('sz'),{'val':'11'});E.SubElement(pr,t('color'),{'rgb':'FF'+color})
            E.SubElement(rr,t('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=textpart
        expected[f'{col}{n}']=chunks
parts['xl/worksheets/sheet1.xml']=E.tostring(sheet,encoding='utf-8',xml_declaration=True)
book=E.fromstring(parts['xl/workbook.xml']);calc=book.find(t('calcPr'))
if calc is None:calc=E.SubElement(book,t('calcPr'))
calc.attrib.update(calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001')
parts['xl/workbook.xml']=E.tostring(book,encoding='utf-8',xml_declaration=True)
tmp=file.with_suffix('.tmp.xlsx')
with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
    for name,data in parts.items():z.writestr(name,data)
tmp.replace(file)
with ZipFile(file) as z:
    saved=E.fromstring(z.read('xl/worksheets/sheet1.xml'))
    for c in saved.iter(t('c')):
        if c.get('r') not in expected:continue
        got=[(r.find(t('t')).text or '',r.find(t('rPr')).find(t('color')).get('rgb')[2:]) for r in c.find(t('is')).findall(t('r'))]
        assert got==expected[c.get('r')]
p=O/'verification.json';v=json.loads(p.read_text(encoding='utf8'));v.update(saved_color_positions_match=True,saved_rows=len(rows),visual_review='PENDING_NATIVE_RENDER');p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
print('Saved per-character colors agree with draft text_diff for',len(rows),'rows.')

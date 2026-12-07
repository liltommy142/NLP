"""Temporary print-area copy for visual verification of actual saved rich text."""
import xml.etree.ElementTree as E
import sys
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
P=Path(__file__).resolve().parent;W=P.parents[1];O=W/'outputs/cv16_dich_am_20261206'
v26='--v26' in sys.argv
if v26:O=W/'Sua_v2_20261206/04_dong_hang_nhap'
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main';E.register_namespace('',N)
def t(s):return '{'+N+'}'+s
with ZipFile(O/('Cap_03_v26.xlsx' if v26 else 'Cap_03_color.xlsx')) as z:parts={n:z.read(n) for n in z.namelist()}
r=E.fromstring(parts['xl/workbook.xml']);names=r.find(t('definedNames'))
if names is None:
    names=E.Element(t('definedNames'));pos=list(r).index(r.find(t('sheets')))+1;r.insert(pos,names)
last=len(json.loads((O/'Cap_03_v26.json').read_text(encoding='utf8')))+1 if v26 else 5
area="'DONG_HANG'!$B$1:$D$8" if v26 and any(a in sys.argv for a in ['--review-batch2','--first-page']) else (f"'DONG_HANG'!$B${last-2}:$D${last}" if v26 else "'DONG_HANG'!$A$1:$C$5")
if v26 and '--nom325' in sys.argv:
    records=json.loads((O/'Cap_03_v26.json').read_text(encoding='utf8'))
    selected=[i+2 for i,r in enumerate(records) if '.325.' in r['sentence_id']]
    assert selected
    area=f"'DONG_HANG'!$B${min(selected)}:$D${max(selected)}"
E.SubElement(names,t('definedName'),{'name':'_xlnm.Print_Area','localSheetId':'0'}).text=area
parts['xl/workbook.xml']=E.tostring(r,encoding='utf-8',xml_declaration=True)
r=E.fromstring(parts['xl/worksheets/sheet1.xml'])
for x in ['pageMargins','pageSetup']:
    old=r.find(t(x))
    if old is not None:r.remove(old)
E.SubElement(r,t('pageMargins'),dict(left='0.2',right='0.2',top='0.2',bottom='0.2',header='0',footer='0'))
E.SubElement(r,t('pageSetup'),dict(paperSize='8',orientation='landscape',fitToWidth='1',fitToHeight='1'))
parts['xl/worksheets/sheet1.xml']=E.tostring(r,encoding='utf-8',xml_declaration=True)
tmp=O/'tmp';tmp.mkdir(exist_ok=True)
with ZipFile(tmp/('preview_nom325.xlsx' if '--nom325' in sys.argv else 'preview.xlsx'),'w',ZIP_DEFLATED) as z:
    for name,data in parts.items():z.writestr(name,data)

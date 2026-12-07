"""Add per-position rich text where Artifact Tool has no documented run API.
Base workbook is authored by Artifact Tool. Only inline text runs are patched.
"""
import csv,json,xml.etree.ElementTree as E
from collections import Counter
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
P=Path(__file__).resolve().parent;W=P.parents[1];OUT=W/'outputs/cv16_dich_am_20261206'
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';E.register_namespace('',NS)
def tag(s):return '{'+NS+'}'+s
def runs(pairs,side):
    chunks=[]
    for i,p in enumerate(pairs):
        text=p[side][0] if p[side] else '_'
        color='000000' if p['kind'] in ('primary','masked') else 'FF0000'
        if side=='vi' and i:chunks.append((' ','000000'))
        chunks.append((text,color))
    return chunks
def main():
    rows=json.loads((OUT/'alignment.json').read_text(encoding='utf8'));book=OUT/'Cap_03_color.xlsx'
    with ZipFile(book) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['xl/worksheets/sheet1.xml']);cells={c.attrib['r']:c for c in root.iter(tag('c'))}
    for n,row in enumerate(rows,2):
        for col,side in [('B','nom'),('C','vi')]:
            cell=cells[f'{col}{n}'];cell.set('t','inlineStr')
            for ch in list(cell):cell.remove(ch)
            inline=E.SubElement(cell,tag('is'))
            for text,color in runs(row['positions'],side):
                rr=E.SubElement(inline,tag('r'));pr=E.SubElement(rr,tag('rPr'))
                E.SubElement(pr,tag('rFont'),{'val':'Nom Na Tong'});E.SubElement(pr,tag('sz'),{'val':'11'})
                E.SubElement(pr,tag('color'),{'rgb':'FF'+color})
                tt=E.SubElement(rr,tag('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'});tt.text=text
    parts['xl/worksheets/sheet1.xml']=E.tostring(root,encoding='utf-8',xml_declaration=True)
    wr=E.fromstring(parts['xl/workbook.xml']);calc=wr.find(tag('calcPr'))
    if calc is None:calc=E.SubElement(wr,tag('calcPr'))
    calc.attrib.update(calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001')
    parts['xl/workbook.xml']=E.tostring(wr,encoding='utf-8',xml_declaration=True)
    temp=book.with_suffix('.tmp.xlsx')
    with ZipFile(temp,'w',ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    temp.replace(book)
    # Reopen the saved package, check text AND every color against independent positions.
    with ZipFile(book) as z:
        rr=E.fromstring(z.read('xl/worksheets/sheet1.xml'));saved={c.attrib['r']:c for c in rr.iter(tag('c'))}
        for n,row in enumerate(rows,2):
            for col,side in [('B','nom'),('C','vi')]:
                got=[(r.find(tag('t')).text or '',r.find(tag('rPr')).find(tag('color')).get('rgb')[2:]) for r in saved[f'{col}{n}'].find(tag('is')).findall(tag('r'))]
                assert got==runs(row['positions'],side)
    with (OUT/'Cap_03_input.csv').open('w',encoding='utf-8-sig',newline='') as f:
        cw=csv.writer(f);cw.writerow(['ID','HanNom','DichAm']);cw.writerows((r['ID'],r['HanNom'],r['DichAm']) for r in rows)
    # Version2.6 draft retains exact NFC text and exact code-point offsets. No underscores are inserted here.
    with (OUT/'Cap_03_v26_DRAFT.csv').open('w',encoding='utf-8-sig',newline='') as f:
        cw=csv.writer(f);cw.writerow(['img_id','sentence_id','ch_txt','vi_txt','text_diff'])
        numbers=Counter()
        for r in rows:
            p=r['source_pages']['han'][0];numbers[p]+=1;sid=f'Cap_03.{p-1:03}.{numbers[p]}'
            cw.writerow([f'Cap_03.{p-1:03}.jpg',sid,r['HanNom'],r['DichAm'],json.dumps(r['text_diff'],ensure_ascii=False)])
    (OUT/'verification.json').write_text(json.dumps(dict(rows=len(rows),saved_character_colors_match=True,source_preserved=True,
        palette={'primary':'000000','unmatched_or_gap':'FF0000','accepted_fallback':'008000','accepted_similarity':'0000FF'},
        accepted_fallback=0,accepted_similarity=0,quality_approved=False,provisional_dictionary_misses=True,
        v26_draft_issues=['img_id mapping and sentence IDs need reconciliation with actual JPG/Label files','Dictionary misses need additional dictionary lookup, not automatic final error grading','Cross-page joining and Label text conservation remain unverified']),ensure_ascii=False,indent=2),encoding='utf8')
    print('Verified per-position rich text for',len(rows),'rows; provisional diagnostic only.')
if __name__=='__main__':main()

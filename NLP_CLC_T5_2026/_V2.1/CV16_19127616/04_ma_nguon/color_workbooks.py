"""Apply exact v2.6 character colors to Artifact-authored workbooks.
Use available public Unicode fonts per run when the primary font lacks a glyph.
"""
import argparse,json,struct,xml.etree.ElementTree as E
from collections import Counter
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main';E.register_namespace('',N)
t=lambda s:'{'+N+'}'+s
def cmap(file):
    b=file.read_bytes();u16=lambda o:struct.unpack_from('>H',b,o)[0];u32=lambda o:struct.unpack_from('>I',b,o)[0]
    tables={b[12+i*16:16+i*16]:u32(20+i*16) for i in range(u16(4))};o=tables[b'cmap'];out=set()
    for i in range(u16(o+2)):
        q=o+u32(o+4+8*i+4);fmt=u16(q)
        if fmt==12:
            for j in range(u32(q+12)):
                a,z,g=struct.unpack_from('>III',b,q+16+j*12)
                if g:out.update(range(a,z+1))
        elif fmt==4:
            count=u16(q+6)//2;end=q+14;start=end+2*count+2;delta=start+2*count;roff=delta+2*count
            for j in range(count):
                aa,zz,dd,rr=u16(start+2*j),u16(end+2*j),u16(delta+2*j),u16(roff+2*j)
                for cp in range(aa,min(zz,65534)+1):
                    g=u16(roff+2*j+rr+2*(cp-aa)) if rr else cp
                    if rr and not g:continue
                    if (g+dd)&65535:out.add(cp)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);a=p.parse_args();root=(a.root or Path(__file__).resolve().parent.parent).resolve()
    fonts=root/'04_ma_nguon/fonts';available=[]
    for name,file in [('Nom Na Tong','NomNaTong.ttf'),('HAN NOM A','HAN NOM A.ttf'),('HAN NOM B','HAN NOM B.ttf')]:
        if (fonts/file).exists():available.append((name,cmap(fonts/file)))
    assert available;missing=set();usage=Counter();data=json.loads((root/'04_ma_nguon/input_rows.json').read_text(encoding='utf8'))
    for cap in ['Cap_01','Cap_02','Cap_03']:
        rows=[r for r in data if r['cap']==cap];file=root/f'01_du_lieu/{cap}/{cap}.xlsx'
        with ZipFile(file) as z:parts={n:z.read(n) for n in z.namelist()}
        sheet=E.fromstring(parts['xl/worksheets/sheet1.xml']);cells={c.get('r'):c for c in sheet.iter(t('c'))}
        for i,r in enumerate(rows,2):
            for col,side,key in [('C','nom','ch_txt'),('D','vi','vi_txt')]:
                text=r[key];colors=['000000']*len(text)
                for diff in r['text_diff'] or []:
                    color='FF0000' if diff['type']=='error' else 'D99A00'
                    for aa,bb in diff[side+'_pos']:colors[aa:bb]=[color]*(bb-aa)
                chunks=[]
                for c,color in zip(text,colors):
                    font=next((n for n,cps in available if ord(c) in cps),available[0][0])
                    if not any(ord(c) in cps for _,cps in available) and not c.isspace():missing.add(c)
                    usage[font]+=1
                    if chunks and chunks[-1][1:]==(color,font):chunks[-1]=(chunks[-1][0]+c,color,font)
                    else:chunks.append((c,color,font))
                cell=cells[f'{col}{i}'];cell.set('t','inlineStr')
                for child in list(cell):cell.remove(child)
                inline=E.SubElement(cell,t('is'))
                for textpart,color,font in chunks:
                    run=E.SubElement(inline,t('r'));pr=E.SubElement(run,t('rPr'))
                    E.SubElement(pr,t('rFont'),{'val':font});E.SubElement(pr,t('sz'),{'val':'11'});E.SubElement(pr,t('color'),{'rgb':'FF'+color})
                    E.SubElement(run,t('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=textpart
        parts['xl/worksheets/sheet1.xml']=E.tostring(sheet,encoding='utf-8',xml_declaration=True)
        wb=E.fromstring(parts['xl/workbook.xml']);calc=wb.find(t('calcPr'))
        if calc is None:calc=E.SubElement(wb,t('calcPr'))
        calc.attrib.update(calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001')
        parts['xl/workbook.xml']=E.tostring(wb,encoding='utf-8',xml_declaration=True)
        tmp=file.with_suffix('.tmp.xlsx')
        with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
            for name,value in parts.items():z.writestr(name,value)
        tmp.replace(file)
    report=dict(font_usage=dict(usage),characters_without_bundled_font=[dict(char=c,unicode=f'U+{ord(c):04X}') for c in sorted(missing,key=ord)])
    (root/'03_kiem_tra/font_coverage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()

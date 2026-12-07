"""Freeze _v2 and prepare reference-tool inputs without modifying the originals."""
import csv,hashlib,importlib.metadata,json,re,shutil,unicodedata as U,zipfile
from pathlib import Path
import yaml
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
V=W.parents[1]/'_v2/CV16_19127616'
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert V.is_dir(),V
    frozen=D/'00_dau_vao_v2';frozen.mkdir(parents=True,exist_ok=True)
    wanted=['manifest.json','checksums.json','05_phu_luc/kiem_tra/snapshot_candidates.json']
    source=[]
    for name in wanted:
        p=V/name;t=frozen/name;t.parent.mkdir(parents=True,exist_ok=True)
        if t.exists():assert sha(p)==sha(t),'Frozen source changed; make an explicit new revision.'
        else:shutil.copy2(p,t)
        source.append(dict(path=str(p),sha256=sha(p)))
    rows=load(frozen/wanted[-1]);assert len(rows)==2058
    if (D/'working_candidates.json').exists():rows=load(D/'working_candidates.json')
    save(frozen/'source_manifest.json',dict(source_directory=str(V),files=source,modified=False))
    dd=P/'tu_dien_duoc_cap';z=zipfile.ZipFile(dd/'dict.zip')
    for name in ['QuocNgu_SinoNom_TongHop3.csv','SinoNom_Similar_Dic_v2.csv']:
        (dd/name).write_bytes(z.read(name))
    # Prepare token views only. Source strings are retained with Unicode offsets.
    prepared=[]
    for r in rows:
        if r['cap']!='Cap_03':continue
        h=U.normalize('NFC',r['han']);v=U.normalize('NFC',r['viet'])
        hh=[];i=0;hn=[]
        while i<len(h):
            if h.startswith('[MASK]',i):hh.append('[MASK]');hn.append([i,i+6]);i+=6;continue
            c=h[i]
            if not (c.isspace() or U.category(c).startswith('P') or 0xFE00<=ord(c)<=0xFE0F or 0xE0100<=ord(c)<=0xE01EF):hh.append(c);hn.append([i,i+1])
            i+=1
        vv=list(re.finditer(r'\[MASK\]|[^\W_]+',v,re.UNICODE))
        prepared.append(dict(ID=r['id'],HanNom=''.join(hh),DichAm=' '.join(m.group() for m in vv),
            source_han=h,source_viet=v,nom_spans=hn,vi_spans=[[m.start(),m.end()] for m in vv],source_pages=r['source_pages']))
    dest=D/'01_dong_ky_tu';dest.mkdir(parents=True,exist_ok=True)
    # Preserve the teacher's base CSV; add reviewed public-Unicode readings in a
    # derived primary dictionary with an explicit provenance manifest.
    primary=dd/'QuocNgu_SinoNom_TongHop3.csv'
    extras=P/'tu_dien_bo_sung/entries.json'
    if extras.exists():
        with primary.open(encoding='utf-8-sig',newline='') as f:dictionary=list(csv.reader(f))
        known={tuple(x) for x in dictionary[1:]};accepted=[]
        for e in load(extras)['entries']:
            if not e.get('accepted'):continue
            assert len(e['nom'])==1 and e['sources']
            cp=ord(e['nom']);assert not (0xE000<=cp<=0xF8FF or 0xF0000<=cp<=0xFFFFD or 0x100000<=cp<=0x10FFFD)
            pair=(e['quoc_ngu'],e['nom'])
            if pair not in known:dictionary.append(list(pair));known.add(pair);accepted.append(e)
        combined=dest/'tu_dien_chinh_bo_sung.csv'
        with combined.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(dictionary)
        save(dest/'tu_dien_bo_sung_manifest.json',dict(base_path=str(primary),base_sha256=sha(primary),derived_path=str(combined),additions=accepted))
        primary=combined
    save(dest/'source_positions.json',prepared)
    for label,selected in [('all',prepared),('pilot',[r for r in prepared if r['source_pages']['han']==[169]])]:
        inp=dest/f'{label}_input.csv'
        with inp.open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f);wr.writerow(['ID','HanNom','DichAm']);wr.writerows([r['ID'],r['HanNom'],r['DichAm']] for r in selected)
        for mode in ['primary','suggestions']:
            config=load_yaml=yaml.safe_load((P/'SN-QN-alignment/configs/alignment_configs/sample-config.yaml').read_text(encoding='utf8'))
            config['dataset'].update(name=f'CV16_Cap03_v2_{label}_{mode}',input_file=str(inp.resolve()))
            config['dataset']['columns']['fallback_column']=None
            config['dictionary']['translation_dict']=str(primary.resolve())
            if mode=='suggestions':config['dictionary']['similarity_dict']=str((dd/'SinoNom_Similar_Dic_v2.csv').resolve())
            else:config['dictionary'].pop('similarity_dict',None)
            config['output'].update(directory=str((dest/f'{label}_{mode}').resolve()),filename='Cap_03_parallel.tsv')
            config['processing'].update(verbose=False,show_progress=False)
            (dest/f'{label}_{mode}.yaml').write_text(yaml.safe_dump(config,allow_unicode=True,sort_keys=False),encoding='utf8')
    pinned=['pandas','numpy','PyYAML','XlsxWriter','Pillow','pypdfium2','pypdf','openpyxl']
    (D/'requirements-lock.txt').write_text('\n'.join(f'{n}=={importlib.metadata.version(n)}' for n in pinned)+'\n',encoding='utf8')
    # Inventory known full PDFs and image ranges; naming uses PDF page1, never the internal 000 index.
    pdfs=list((W/'00_Dau_vao/PDF').rglob('*.pdf'))
    save(D/'02_nguon/kiem_ke.json',dict(pdfs=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p)) for p in pdfs],
        cap03_images=len(list((W/'Cap_03/01_OCR/imgFromPdf').glob('*.png'))),name_rule='Keep original PDF stem; delivered JPG numbers are PDF1-based; internal PNG index0 maps to PDF page1.',
        unresolved='Cap1/2 original files are named HAN.pdf in separate folders. Check supplied registration filenames before final book-directory naming.'))
    state=load(D/'tien_do.json') if (D/'tien_do.json').exists() else {}
    state.update(dict(phase='REFERENCE_ALIGNMENT_INPUT_READY',source_v2=str(V),rows=len(rows),cap03_rows=len(prepared),
        dictionary_source='Exact dict.zip hyperlink from teacher DOCX',reference_commit=load(P/'SN-QN-alignment/download_manifest.json')['commit'],
        submission_ready=False,remaining=['Restore and classify source JPG/PDF','Repair and verify both-side Label boxes/transcriptions','Join cross-page sentences','Adjudicate character proposals','Export final v2.6 and validate','Update report and submission']))
    save(D/'tien_do.json',state)
    print(json.dumps({'working_rows':len(rows),'prepared_cap03_rows':len(prepared),'pilot_rows':sum(r['source_pages']['han']==[169] for r in prepared),'directory':str(D)},ensure_ascii=False))
if __name__=='__main__':main()

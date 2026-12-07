"""Reproduce dictionary alignment from the corrected, supplied canonical CSV.

This does not redo image transcription and never overwrites the supplied data.
"""
import argparse,csv,json,re,subprocess,sys,unicodedata
from pathlib import Path
import yaml
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--mode',choices=['primary','suggestions'],default='primary');a=p.parse_args()
    here=Path(__file__).resolve().parent;root=(a.root or here.parent).resolve()
    code=root/'04_ma_nguon';out=(a.out or code/'reproduced'/a.mode).resolve();out.mkdir(parents=True,exist_ok=True)
    assert not out.is_relative_to(root/'01_du_lieu'),'Do not overwrite supplied data'
    with (root/'01_du_lieu/Cap_03/Cap_03.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    input_file=out/'input.csv'
    with input_file.open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(['ID','HanNom','DichAm'])
        for r in rows:
            h=unicodedata.normalize('NFC',r['ch_txt']);v=unicodedata.normalize('NFC',r['vi_txt'])
            h=''.join(c for c in h if not (c.isspace() or unicodedata.category(c).startswith('P') or 0xFE00<=ord(c)<=0xFE0F or 0xE0100<=ord(c)<=0xE01EF))
            wr.writerow([r['sentence_id'],h,' '.join(re.findall(r'\[MASK\]|[^\W_]+',v,re.UNICODE))])
    cfg=yaml.safe_load((code/'SN-QN-alignment/configs/alignment_configs/sample-config.yaml').read_text(encoding='utf8'))
    cfg['dataset'].update(name='CV16_Cap03_'+a.mode,input_file=str(input_file))
    cfg['dataset']['columns']['fallback_column']=None
    cfg['dictionary']['translation_dict']=str(code/'dictionaries/translation.csv')
    if a.mode=='suggestions':cfg['dictionary']['similarity_dict']=str(code/'dictionaries/similarity.csv')
    else:cfg['dictionary'].pop('similarity_dict',None)
    cfg['output'].update(directory=str(out),filename='Cap_03.tsv')
    cfg['processing'].update(verbose=False,show_progress=False)
    config=out/'config.yaml';config.write_text(yaml.safe_dump(cfg,allow_unicode=True,sort_keys=False),encoding='utf8')
    subprocess.run([sys.executable,str(code/'chay_cong_cu_duoc_cap.py'),str(config)],check=True,cwd=code)
    print(json.dumps(dict(rows=len(rows),output=str(out),mode=a.mode,source_data_modified=False),ensure_ascii=False))
if __name__=='__main__':main()

"""Refresh the submission folder and checks; never create a ZIP or assert semantic quality.

Run with workspace/.venv/Scripts/python.exe. Inspect rendered report pages afterwards.
--skip-export is safe only when existing working Excel files match candidates.json;
the verification step checks that invariant before packaging.
"""
import argparse,concurrent.futures,hashlib,json,os,shutil,subprocess,sys
from datetime import datetime
from pathlib import Path

BUILD=Path(__file__).resolve().parent
WORK=BUILD.parent
PROJECT=WORK.parent
SUB=PROJECT/'submission/CV16_19127616'
RUNTIME=Path(r'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies')
PYTHON=WORK/'.venv/Scripts/python.exe'
NODE=RUNTIME/'node/bin/node.exe'
DOC_PYTHON=RUNTIME/'python/python.exe'
RENDERER=Path(r'C:/Users/pqt01/.codex/plugins/cache/openai-primary-runtime/documents/26.1123.11515/skills/documents/render_docx.py')

def run(name,args,env=None):
    result=subprocess.run([str(a) for a in args],cwd=PROJECT,env=env,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
    (BUILD/f'sync_{name}.log').write_text(result.stdout,encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'{name} failed ({result.returncode}); see {BUILD / ("sync_"+name+".log")}\n{result.stdout[-1500:]}')
    print(name+': passed',flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-export',action='store_true')
    options=parser.parse_args()
    for f in [PYTHON,NODE,DOC_PYTHON,RENDERER]:assert f.is_file(),f
    py=[PYTHON,'-X','utf8']
    run('apply_decisions',py+[WORK/'Ra_soat_submission_20261129/ap_dung.py'])
    rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
    queue=WORK/'Ra_soat_submission_20261129/hang_con_ton_dong.json'
    pending={r['id'] for r in rows if not r['resolved_source_labels']}
    filtered=[]
    fields=['cap','id','han','viet','flags','label','status','source_pages','images','note']
    for r in rows:
        if r['id'] not in pending:continue
        item={k:r.get(k) for k in fields}
        item['reason']='SOURCE_GLYPH_UNRESOLVED' if r.get('source_ocr_unresolved') or r['status']=='OCR_CHUA_DAT' or '待辨' in r['han'] else 'LABEL_REVIEW_REQUIRED'
        filtered.append(item)
    queue.write_text(json.dumps(filtered,ensure_ascii=False,indent=2),encoding='utf-8')
    if not options.skip_export:
        run('working_excel',[NODE,WORK/'Cai_tien_quy_trinh/xuat_excel.mjs','--semantic'])
    run('working_integrity',py+[WORK/'Cai_tien_quy_trinh/kiem_tra.py','--semantic'])
    run('prepare',py+[WORK/'dong_goi_nop.py','prepare'])
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[pool.submit(run,'excel_'+cap,[NODE,BUILD/'tao_ho_so.mjs','--only',cap])
              for cap in ['Cap_01','Cap_02','Cap_03','Tong_hop']]
        for job in jobs:job.result()
    run('report',[DOC_PYTHON,'-X','utf8',BUILD/'bao_cao.py'])
    review=json.loads((WORK/'Ra_soat_submission_20261129/audit.json').read_text(encoding='utf-8'))
    render=BUILD/f'render_review{review["decisions"]}'
    env=os.environ.copy()
    env['PATH']=str(Path(r'C:/Program Files/LibreOffice/program'))+os.pathsep+str(RUNTIME/'native/poppler/Library/bin')+os.pathsep+env.get('PATH','')
    env['TEMP']=env['TMP']=str(BUILD/'tmp')
    (BUILD/'tmp').mkdir(exist_ok=True)
    run('render',[DOC_PYTHON,'-X','utf8',RENDERER,BUILD/'Bao_cao_CV16.docx','--output_dir',render,'--emit_pdf'],env)
    shutil.copy2(render/'Bao_cao_CV16.pdf',SUB/'Bao_cao_CV16.pdf')
    run('package_integrity',py+[BUILD/'kiem_goi.py'])
    run('finalize',py+[WORK/'dong_goi_nop.py','finalize'])
    checks=[{'file':p.relative_to(SUB).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(SUB.rglob('*')) if p.is_file() and p.name!='checksums.json']
    (SUB/'checksums.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    run('portable_check',py+[SUB/'05_ma_nguon/kiem_tra_du_lieu.py'])
    assert not list(SUB.parent.glob('*.zip')),'Unexpected archive in submission; no archive is created by this script.'
    result={'updated_local':datetime.now().isoformat(timespec='seconds'),'decisions':review['decisions'],
        'pending_quality_rows':review['pending_quality_rows'],'source_ocr_unresolved_rows':review['source_ocr_unresolved'],
        'package_integrity_pass':True,'quality_gate_pass':False,'zip_created':False,
        'render_directory':str(render),'visual_review_status':'REQUIRES_DIRECT_INSPECTION'}
    (BUILD/'sync_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':main()

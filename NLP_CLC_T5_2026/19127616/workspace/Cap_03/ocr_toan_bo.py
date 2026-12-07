"""Resume column preparation and Paddle OCR for every body page; raw only."""
import argparse,concurrent.futures,json,os,subprocess,sys
from pathlib import Path
from cot_doc import prepare
H=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cpu',action='store_true');args=parser.parse_args()
ready=[];failed=[]
for p in range(169,327):
 target=H/f'07_OCR_GPU/Cot_doc_v2/{p-1:03}.json'
 try:
  if not target.exists():prepare(p)
  data=json.loads(target.read_text(encoding='utf-8'))
  assert 4<=len(data['boxes'])<=12
  ready.append(p)
 except Exception as e:failed.append({'pdf_page':p,'error':str(e)})
(H/'07_OCR_GPU/batch_layout.json').write_text(json.dumps({'ready':ready,'failed':failed,'reviewed':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('Geometry prepared:',len(ready),'failed:',len(failed),flush=True)
pending=[p for p in ready if not (H/f'07_OCR_GPU/Paddle_Cot_v2/{p-1:03}.json').exists()]
def worker(k):
 pages=pending[k::4]
 if not pages:return
 env=os.environ.copy();env['CV16_OCR_THREADS']='4';env['OMP_NUM_THREADS']='4'
 with (H/f'07_OCR_GPU/batch_worker_{k}.log').open('w',encoding='utf-8') as log:
  subprocess.run([sys.executable,'-X','utf8',str(H/'ocr_cot_cpu.py'),'--engine','paddle','--pages',','.join(map(str,pages))],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
gpu_python=H.parent/'.gpu_cap02/Scripts/python.exe'
if not args.cpu and gpu_python.exists():
 with (H/'07_OCR_GPU/batch_gpu.log').open('w',encoding='utf-8') as log:
  subprocess.run([str(gpu_python),'-X','utf8',str(H/'ocr_cot_cpu.py'),'--engine','paddle','--device','gpu:0','--pages',','.join(map(str,ready))],stdout=log,stderr=subprocess.STDOUT,check=True)
else:
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(worker,range(4)))
done=[p for p in ready if (H/f'07_OCR_GPU/Paddle_Cot_v2/{p-1:03}.json').exists()]
assert len(done)==len(ready)
print('Finished Paddle OCR:',len(done),'raw pages. No automatic promotion.',flush=True)

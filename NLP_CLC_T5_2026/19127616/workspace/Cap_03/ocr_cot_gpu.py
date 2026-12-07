"""Qwen OCR on independently detected single vertical columns, without translation input."""
import argparse
import json
import os
import time
from pathlib import Path
HERE=Path(__file__).resolve().parent
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
PROMPT='Read every visible character in this single vertical text column from top to bottom. Transcribe the original characters exactly. Do not translate or modernize them. Return only the text, with no explanation and no coordinates. Write □ for a character you cannot read.'

def main():
    p=argparse.ArgumentParser();p.add_argument('--pages',default='326,325,324');a=p.parse_args()
    import torch
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    from PIL import Image
    cache=Path('D:/Study/NLP/NLP/Assignment/lab01/workspace/cache/hf')
    processor=AutoProcessor.from_pretrained('Qwen/Qwen2.5-VL-3B-Instruct',cache_dir=cache,local_files_only=True,use_fast=False,max_pixels=1280*28*28)
    model=Qwen2_5_VLForConditionalGeneration.from_pretrained('Qwen/Qwen2.5-VL-3B-Instruct',cache_dir=cache,local_files_only=True,
        torch_dtype=torch.float16,device_map={'':'cuda'}).eval()
    prompt=processor.apply_chat_template([{'role':'user','content':[{'type':'image'},{'type':'text','text':PROMPT}]}],tokenize=False,add_generation_prompt=True)
    out=HERE/'07_OCR_GPU/Qwen25_Cot_v2';out.mkdir(parents=True,exist_ok=True)
    for page in map(int,a.pages.split(',')):
        source=json.loads((HERE/f'07_OCR_GPU/Cot_doc_v2/{page-1:03}.json').read_text(encoding='utf-8'))
        target=out/f'{page-1:03}.json'
        done=json.loads(target.read_text(encoding='utf-8'))['boxes'] if target.exists() else []
        for i,box in enumerate(source['boxes']):
            if i<len(done):continue
            with Image.open(box['image']) as im:inputs=processor(text=[prompt],images=[im.convert('RGB')],return_tensors='pt').to('cuda')
            start=time.perf_counter()
            with torch.inference_mode():result=model.generate(**inputs,max_new_tokens=192,do_sample=False)
            ids=result[0,inputs.input_ids.shape[1]:]
            text=processor.decode(ids,skip_special_tokens=True)
            done.append({**box,'transcription':text,'seconds':round(time.perf_counter()-start,2),'tokens':len(ids),'truncated':len(ids)>=192,'confidence':None})
            target.write_text(json.dumps({'pdf_page':page,'engine':'Qwen2.5-VL-3B single column','prompt':PROMPT,
              'status':'OCR_THO_CHUA_RA_ANH','translation_provided_to_model':False,'boxes':done},ensure_ascii=False,indent=2),encoding='utf-8')
            print(f'Nom {page} col {i+1}/{len(source["boxes"])}: {text}',flush=True)
    print('Single-column GPU trial finished.',flush=True)
if __name__=='__main__':main()

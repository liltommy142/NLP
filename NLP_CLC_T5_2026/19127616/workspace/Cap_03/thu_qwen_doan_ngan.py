"""Fixed six-column pilot: crop at ink gaps, then OCR short strips without Vietnamese."""
import argparse,hashlib,json,os,time
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent;OUT=HERE/'10_Qwen_doan_ngan'
PROMPT=('This image contains one vertical strip of historical Vietnamese Chu Nom logographs. '
 'Read from top to bottom. Copy the exact original glyphs, including rare characters. '
 'Do not translate, modernize, complete a sentence, or replace unfamiliar glyphs with common Chinese words. '
 'Write □ for an unreadable glyph. Return only the transcription. If the strip is blank, return an empty string.')

def regions(im):
    width,height=im.size
    gray=np.asarray(im.convert('L'));center=gray[:,int(width*.15):int(width*.85)]
    mass=(center<140).sum(axis=1)
    active=np.flatnonzero(mass>max(2,center.shape[1]*.04))
    if not len(active):return []
    top=max(0,int(active[0])-5);bottom=min(height,int(active[-1])+6)
    # Keep roughly six square glyph heights per strip. Search only pixels for
    # a low-ink boundary; neither the old transcript nor reference informs cuts.
    count=max(1,round((bottom-top)/(width*6)))
    bounds=[top]
    smooth=np.convolve(mass,np.ones(5)/5,mode='same')
    for i in range(1,count):
        mid=top+(bottom-top)*i//count;radius=max(10,width//2)
        lo=max(bounds[-1]+1,mid-radius);hi=min(bottom,mid+radius)
        bounds.append(min(range(lo,hi),key=lambda y:(smooth[y],abs(y-mid))))
    bounds.append(bottom)
    return [(a,b,im.crop((0,a,width,b))) for a,b in zip(bounds,bounds[1:])]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare',action='store_true');args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    refs=json.loads((HERE/'08_Tham_dinh/tham_chieu_cot.json').read_text(encoding='utf-8'))
    plans=[]
    for ref in refs:
        with Image.open(ref['image']) as im:
            pieces=[]
            for i,(top,bottom,crop) in enumerate(regions(im),1):
                name=f'{ref["pdf_page"]-1:03}_c{ref["column"]:02}_s{i:02}.png'
                crop.save(OUT/name);pieces.append({'image':name,'top':top,'bottom':bottom})
        plans.append({'pdf_page':ref['pdf_page'],'column':ref['column'],'source_image':ref['image'],
            'source_image_sha256':hashlib.sha256(Path(ref['image']).read_bytes()).hexdigest(),'pieces':pieces})
    (OUT/'crop_plan.json').write_text(json.dumps(plans,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.prepare:
        print('Crops prepared:',sum(len(x['pieces']) for x in plans));return
    import torch
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    cache=Path('D:/Study/NLP/NLP/Assignment/lab01/workspace/cache/hf')
    processor=AutoProcessor.from_pretrained('Qwen/Qwen2.5-VL-3B-Instruct',cache_dir=cache,local_files_only=True,use_fast=False,max_pixels=1280*28*28)
    model=Qwen2_5_VLForConditionalGeneration.from_pretrained('Qwen/Qwen2.5-VL-3B-Instruct',cache_dir=cache,local_files_only=True,torch_dtype=torch.float16,device_map={'':'cuda'}).eval()
    prompt=processor.apply_chat_template([{'role':'user','content':[{'type':'image'},{'type':'text','text':PROMPT}]}],tokenize=False,add_generation_prompt=True)
    for plan in plans:
        target=OUT/f'{plan["pdf_page"]-1:03}_c{plan["column"]:02}.json'
        if target.exists():continue
        for piece in plan['pieces']:
            with Image.open(OUT/piece['image']) as im:inputs=processor(text=[prompt],images=[im.convert('RGB')],return_tensors='pt').to('cuda')
            start=time.perf_counter()
            with torch.inference_mode():result=model.generate(**inputs,max_new_tokens=128,do_sample=False)
            ids=result[0,inputs.input_ids.shape[1]:]
            piece.update(transcription=processor.decode(ids,skip_special_tokens=True),seconds=round(time.perf_counter()-start,2),truncated=len(ids)>=128)
        plan.update(engine='Qwen2.5-VL-3B short strip',prompt=PROMPT,translation_provided_to_model=False,
            transcription=''.join(x['transcription'] for x in plan['pieces']),status='EXPERIMENT_NOT_ACCEPTED',confidence=None)
        target.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
        print(plan['pdf_page'],plan['column'],plan['transcription'],flush=True)

if __name__=='__main__':main()

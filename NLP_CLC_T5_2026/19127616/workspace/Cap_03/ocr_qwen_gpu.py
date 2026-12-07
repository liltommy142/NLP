"""Independent local GPU OCR; output is raw evidence, never automatically accepted."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
CACHE=Path('D:/Study/NLP/NLP/Assignment/lab01/workspace/cache/hf')
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
PROMPT=(
 'Transcribe the historical Sino-Nom text in this image exactly as printed. '
 'It is vertical text: read each column from TOP to BOTTOM, and read columns from RIGHT to LEFT. '
 'Include only the main text inside the ruled frame. Exclude page numbers, decorative borders, and marginal running titles. '
 'Preserve original traditional Chinese and Vietnamese Nom characters. '
 'Do not translate, modernize, paraphrase, or infer text from context. Use □ for an unreadable character. '
 'Return only the transcription, one physical column per line, in reading order.'
)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages',default='326,325,324,270,210,169')
    parser.add_argument('--max-tokens',type=int,default=1536)
    args=parser.parse_args()
    pages=[int(x) for x in args.pages.split(',')]
    if any(not 169<=n<=326 for n in pages):raise ValueError('Body Nom pages: 169..326')
    import torch
    from PIL import Image
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable in GPU worker')
    folder=HERE/'07_OCR_GPU/Qwen25';folder.mkdir(parents=True,exist_ok=True)
    model_id='Qwen/Qwen2.5-VL-3B-Instruct'
    processor=AutoProcessor.from_pretrained(model_id,cache_dir=CACHE,local_files_only=True,max_pixels=1280*28*28)
    model=Qwen2_5_VLForConditionalGeneration.from_pretrained(model_id,cache_dir=CACHE,local_files_only=True,
             torch_dtype=torch.float16,device_map={'':'cuda'}).eval()
    messages=[{'role':'user','content':[{'type':'image'},{'type':'text','text':PROMPT}]}]
    prompt=processor.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
    eos=model.generation_config.eos_token_id
    stop_ids=set(eos if isinstance(eos,list) else [eos])
    for n in pages:
        target=folder/f'{n-1:03}.json'
        if target.exists():
            old=json.loads(target.read_text(encoding='utf-8'))
            if old.get('prompt')==PROMPT and not old.get('truncated'):
                print(f'Nom {n}: cached',flush=True);continue
        source=HERE/f'01_OCR/imgFromPdf/{n-1:03}.png'
        with Image.open(source) as image:
            w,h=image.size
            bounds=(int(.21*w),int(.12*h),int(.79*w),int(.88*h))
            crop=image.convert('RGB').crop(bounds)
        crop.save(folder/f'{n-1:03}_input.png')
        start=time.perf_counter()
        inputs=processor(text=[prompt],images=[crop],return_tensors='pt').to('cuda')
        with torch.inference_mode():
            generated=model.generate(**inputs,max_new_tokens=args.max_tokens,do_sample=False)
        ids=generated[0,inputs.input_ids.shape[1]:].tolist()
        text=processor.decode(ids,skip_special_tokens=True)
        truncated=len(ids)>=args.max_tokens and stop_ids.isdisjoint(ids)
        data={'pdf_page':n,'viet_pdf':333-n,'engine':model_id,'gpu':torch.cuda.get_device_name(0),
              'torch':torch.__version__,'prompt':PROMPT,'region':bounds,'bbox_scope':'Main-page region, not sentence boxes',
              'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'raw_text':text,
              'tokens':len(ids),'truncated':truncated,'seconds':round(time.perf_counter()-start,2),
              'status':'OCR_THO_CHUA_RA_ANH','translation_provided_to_model':False}
        target.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'Nom {n}: {len(text)} chars, {len(ids)} tokens, {data["seconds"]}s, truncated={truncated}',flush=True)
        del inputs,generated
    print('GPU OCR run complete; results remain unreviewed.',flush=True)
if __name__=='__main__':main()

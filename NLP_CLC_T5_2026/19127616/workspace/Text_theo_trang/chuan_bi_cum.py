"""Prepare compact review aids. Never change dataset text, flags or review status."""
import argparse,csv,hashlib,json
from pathlib import Path
from collections import defaultdict

W=Path(__file__).resolve().parent.parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--start',type=int,required=True)
    ap.add_argument('--end',type=int,required=True)
    args=ap.parse_args();assert 169<=args.start<=args.end<=326
    rows=read(W/'Cai_tien_quy_trinh/candidates.json')
    dest=W/'Text_theo_trang/04_Cum_doi_chieu'/f'{args.start:03}_{args.end:03}'
    dest.mkdir(parents=True,exist_ok=True)
    queue=[];summary=[]
    for page in range(args.start,args.end+1):
        candidate=W/f'Cap_03/11_So_hinh_chu/page_{page:03}/candidates.json'
        pr=[r for r in rows if r['cap']=='Cap_03' and page in r['source_pages']['han']]
        lines=[f'Nôm PDF {page} — Việt PDF {333-page}',
               'GỢI Ý TỰ ĐỘNG, CHƯA ĐƯỢC XÁC NHẬN. Phải xem cả hai trang, kể cả vùng không bị báo nghi vấn.',
               'Điểm so hình không phải độ đúng OCR, không dùng để tự gắn nhãn.', '']
        suspects=0
        if candidate.exists():
            data=read(candidate);cols=defaultdict(list)
            for item in data['items']:cols[item['column']].append(item)
            for col,items in sorted(cols.items()):
                items.sort(key=lambda x:x['grid_slot'])
                lines.append(f'Cột {col}: '+''.join(x['candidates'][0]['character'] for x in items))
                for item in items:
                    if item['passes_candidate_threshold']:continue
                    suspects+=1
                    cs=item['candidates'];score=cs[0]['image_cosine']
                    q={'page':page,'viet_page':333-page,'column':col,'slot':item['grid_slot'],
                       'reason':'LOW_IMAGE_SIMILARITY_OR_SMALL_MARGIN',
                       'candidate_text':' / '.join(x['character'] for x in cs),
                       'image_cosine':round(score,4),'margin':round(score-cs[1]['image_cosine'],4),
                       'source_image':item['source_image'],'reviewed':False}
                    queue.append(q)
                lines.append('Cần đọc kỹ vị trí: '+', '.join(str(x['grid_slot']) for x in items if not x['passes_candidate_threshold']))
        else:lines.append('Chưa có gợi ý so hình. Mở ảnh gốc và OCR hiện có; không tự suy ra đã đạt.')
        lines+=['','CẶP HIỆN CÓ — có thể sai OCR hoặc ranh giới:']
        for r in pr:
            lines += [r['id'],r['han'],r['viet'],'']
        (dest/f'{page:03}.txt').write_text('\n'.join(lines),encoding='utf-8')
        images={s:W/f'Cap_03/01_OCR/imgFromPdf/{n-1:03}.png' for s,n in [('nom',page),('viet',333-page)]}
        summary.append({'nom_pdf':page,'viet_pdf':333-page,'existing_rows':len(pr),
                        'suspect_glyph_slots':suspects if candidate.exists() else None,
                        'candidate_available':candidate.exists(),
                        'images':{s:str(p) for s,p in images.items()},
                        'source_sha256':{s:hashlib.sha256(p.read_bytes()).hexdigest() for s,p in images.items()},
                        'whole_page_review_required':True})
    (dest/'manifest.json').write_text(json.dumps({'pages':summary,'dataset_modified':False,
        'automatic_approval':False},ensure_ascii=False,indent=2),encoding='utf-8')
    (dest/'nghi_van.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2),encoding='utf-8')
    if queue:
        with (dest/'nghi_van.csv').open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.DictWriter(f,fieldnames=list(queue[0]));wr.writeheader();wr.writerows(queue)
    print(json.dumps({'pages':len(summary),'suspect_slots':len(queue),'dataset_modified':False,'folder':str(dest)}))
if __name__=='__main__':main()

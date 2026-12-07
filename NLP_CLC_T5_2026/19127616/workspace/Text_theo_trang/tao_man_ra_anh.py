"""Local page viewer: image, untouched OCR and reviewed working text side by side."""
import json
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
items=json.loads((H/'index.json').read_text(encoding='utf-8'))
for x in items:
 x['image_url']=Path(x['source_image']).relative_to(W).as_posix()
 x['image_url']='../'+x['image_url']
 x['text']=Path(x['text_file']).read_text(encoding='utf-8')
 x['raw']={k:Path(H/f'01_ocr_tho/{x["cap"]}/{x["side"]}/{x["pdf_page"]:03}_{k}.txt').read_text(encoding='utf-8') for k in x['raw_sources']}
payload=json.dumps(items,ensure_ascii=False).replace('<','\\u003c')
html='''<!doctype html><html lang="vi"><meta charset="utf-8"><title>CV16 — Rà text theo trang</title>
<style>body{font:15px system-ui;margin:18px;background:#f4f6f8;color:#172b40}header{display:flex;gap:12px;align-items:center}select,button{padding:9px}main{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1fr);gap:10px;margin-top:12px}section{background:white;padding:12px;overflow:auto;height:80vh;box-sizing:border-box}img{width:100%;height:auto}pre{white-space:pre-wrap;font:20px/1.8 'SimSun-ExtG','MingLiU-ExtB',serif}#status{padding:10px;color:#8a4300}h3{font-size:15px}.small{font-size:12px;color:#516173}</style>
<header><b>CV16 · Rà ảnh → sửa text → dóng hàng</b><select id="page"></select><button id="prev">←</button><button id="next">→</button></header>
<div id="status"></div><div class="small">Bản đọc AI có thể còn sai; phán đoán ngữ cảnh nằm trong nhật ký. Trang OCR thô chưa được coi là text sạch. File text sửa trong 02_ra_anh; trang này chỉ để đọc đối chiếu.</div>
<main><section><h3>Ảnh gốc</h3><img id="image"></section><section><h3>Bản text làm việc</h3><pre id="text"></pre></section><section><h3>Các bản OCR thô</h3><div id="raw"></div></section></main>
<script>const pages=PAYLOAD;const sel=document.getElementById('page');pages.forEach((x,i)=>sel.add(new Option(`${x.cap} · ${x.side} · PDF ${x.pdf_page}`,i)));function show(){let x=pages[+sel.value];document.getElementById('status').textContent=x.status;document.getElementById('image').src=x.image_url;document.getElementById('text').textContent=x.text;let r=document.getElementById('raw');r.replaceChildren();Object.entries(x.raw).forEach(([k,v])=>{let h=document.createElement('h3'),p=document.createElement('pre');h.textContent=k;p.textContent=v;r.append(h,p)})}sel.onchange=show;document.getElementById('prev').onclick=()=>{sel.selectedIndex=Math.max(0,sel.selectedIndex-1);show()};document.getElementById('next').onclick=()=>{sel.selectedIndex=Math.min(pages.length-1,sel.selectedIndex+1);show()};show();</script></html>'''.replace('PAYLOAD',payload)
(H/'ra_anh.html').write_text(html,encoding='utf-8')
print('Created local viewer:',H/'ra_anh.html','pages:',len(items))

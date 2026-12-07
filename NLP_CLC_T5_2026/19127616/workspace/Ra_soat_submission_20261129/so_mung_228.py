from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
P=Path(__file__).resolve().parent;W=P.parent;sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[(212,6,1),(222,3,4),(222,4,3),(223,4,13),(223,8,4),(224,4,1)]
out=Image.new('RGB',(1150,850),'white');d=ImageDraw.Draw(out)
for i,(page,col,slot) in enumerate(cases):
    p=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{page-1:03}_c{col:02}.png';im=Image.open(p);o,s=lattice(mask_without_rules(p))
    crop=im.crop((0,round(o+(slot-1)*s),im.width,round(o+slot*s)));crop.thumbnail((140,120));out.paste(crop,(140,i*125));d.text((0,i*125+35),f'{page} C{col}:{slot}',fill='black')
for j,font in enumerate(['C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']):
    d.text((330,30+j*140),'𢜠 㥊 𢝙 𢚷 𢘽',font=ImageFont.truetype(font,76),fill='black')
out.save(P/'mung_source_compare_228.png')

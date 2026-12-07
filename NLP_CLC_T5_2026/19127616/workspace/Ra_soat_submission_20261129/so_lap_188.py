from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
H=Path(__file__).resolve().parent;W=H.parent;sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[((173,9,8),(187,1,15),'𢝙慪'),((175,1,16),(188,6,17),'𠳒祕'),((175,1,18),(186,2,6),'𠄩台'),((175,6,22),(187,5,20),'嗔噴'),((175,6,12),(188,7,5),'禮𥚄'),((182,6,15),(186,2,1),'𠊚㐌')]
out=Image.new('RGB',(1600,len(cases)*180),'white');dr=ImageDraw.Draw(out)
for i,(a,b,s) in enumerate(cases):
 for j,(p,c,n) in enumerate([a,b]):
  path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{p-1:03}_c{c:02}.png';im=Image.open(path);o,step=lattice(mask_without_rules(path));y0=round(o+(n-1)*step);y1=round(o+n*step)
  crop=im.crop((0,y0,im.width,y1));crop.thumbnail((180,145));out.paste(crop,(170+j*360,i*180+25));dr.text((10+j*360,i*180+5),f'P{p} C{c}:{n}',fill='black')
 for j,f in enumerate(['C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']):
  dr.text((800+j*380,i*180+30),s,font=ImageFont.truetype(f,70),fill='black')
out.save(H/'188_repeat_compare.png')

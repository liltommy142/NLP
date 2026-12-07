from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
H=Path(__file__).resolve().parent;W=H.parent;sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[(185,5,9,'咄𠴗'),(172,4,10,'咄𠴗'),(181,3,13,'木本'),(185,9,10,'木本')]
out=Image.new('RGB',(1450,145*len(cases)),'white');dr=ImageDraw.Draw(out)
for i,(p,c,n,s) in enumerate(cases):
 path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{p-1:03}_c{c:02}.png';im=Image.open(path);o,step=lattice(mask_without_rules(path));y0=round(o+(n-1)*step);y1=round(o+n*step)
 crop=im.crop((0,y0,im.width,y1));crop.thumbnail((150,130));out.paste(crop,(140,i*145+5));dr.text((0,i*145+20),f'P{p} C{c}:{n}',fill='black')
 for j,f in enumerate(['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']):
  dr.text((300+j*360,i*145+15),s,font=ImageFont.truetype(f,64),fill='black')
out.save(H/'185_font_compare.png')

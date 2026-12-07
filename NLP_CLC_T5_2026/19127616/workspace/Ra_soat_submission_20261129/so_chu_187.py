from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
H=Path(__file__).resolve().parent;W=H.parent;sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[(1,16,'𢜠惘'),(1,17,'𥚄祇禮'),(3,21,'崗𡶀'),(5,7,'搏懷'),(8,6,'搏懷'),(6,18,'𤼸𤯩'),(8,1,'𢘮𢘵')]
out=Image.new('RGB',(1450,145*len(cases)),'white');dr=ImageDraw.Draw(out)
for i,(c,n,s) in enumerate(cases):
 path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/186_c{c:02}.png';im=Image.open(path);o,step=lattice(mask_without_rules(path));y0=round(o+(n-1)*step);y1=round(o+n*step)
 crop=im.crop((0,y0,im.width,y1));crop.thumbnail((150,130));out.paste(crop,(140,i*145+5));dr.text((0,i*145+20),f'C{c}:{n}',fill='black')
 for j,f in enumerate(['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']):
  dr.text((300+j*360,i*145+15),s,font=ImageFont.truetype(f,64),fill='black')
out.save(H/'187_font_compare.png')

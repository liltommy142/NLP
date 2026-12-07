from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
H=Path(__file__).resolve().parent;W=H.parent;sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[(1,16,'否罷'),(1,22,'寔實'),(4,4,'縿繆'),(7,2,'篭箟'),(7,9,'呌叫'),(7,10,'𠺺𠹚呅'),(7,14,'泑渤'),(10,12,'夭天'),(10,17,'畧暑署')]
out=Image.new('RGB',(1400,145*len(cases)),'white');dr=ImageDraw.Draw(out)
for i,(c,n,s) in enumerate(cases):
 path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/182_c{c:02}.png';im=Image.open(path);o,p=lattice(mask_without_rules(path));y0=round(o+(n-1)*p);y1=round(o+n*p)
 crop=im.crop((0,y0,im.width,y1));crop.thumbnail((150,130));out.paste(crop,(100,i*145+5));dr.text((0,i*145+20),f'C{c}:{n}',fill='black')
 for j,f in enumerate(['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']):
  dr.text((300+j*350,i*145+15),s,font=ImageFont.truetype(f,64),fill='black')
out.save(H/'183_font_compare.png')

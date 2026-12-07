from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import sys
H=Path(__file__).resolve().parent;W=H.parent
sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
cases=[(1,17,'𠱝𠸦曋'),(3,2,'𢗼'),(3,3,'𢠯惘惆'),(3,14,'𤈠焠𤍌'),(3,15,'𤎜𤍎'),(4,15,'𣈜'),(4,16,'歆'),(5,2,'𣠲禮'),(6,6,'袩祜𫀅'),(6,7,'𧡊覽'),(6,16,'𤐝爛'),(7,3,'𨷑𢲫'),(7,4,'𡗉'),(7,5,'揲擛'),(8,4,'別'),(9,3,'𦒹'),(9,4,'𨒒𨑮'),(9,5,'没沒')]
if '--second' in sys.argv:cases=[(1,17,'𠱝'),(3,14,'煒'),(3,15,'綱'),(3,19,'悁'),(3,22,'慄'),(4,15,'𥪞'),(4,16,'𣈜'),(4,17,'歆'),(6,6,'袩𫀅祜'),(6,9,'袩𫀅祜'),(5,2,'𣠲')]
out=Image.new('RGB',(1400,len(cases)*145),'white');dr=ImageDraw.Draw(out)
fonts=['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']
for i,(c,n,s) in enumerate(cases):
 path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/181_c{c:02}.png';im=Image.open(path)
 if c<9:
  mask=mask_without_rules(path);o,p=lattice(mask);y0=round(o+(n-1)*p);y1=round(o+n*p)
 else:
  # Centered title does not use the body lattice; open full column beside fonts.
  y0,y1={3:(900,1100),4:(1080,1290),5:(1280,1490)}[n]
 crop=im.crop((0,y0,im.width,y1));crop.thumbnail((150,130));out.paste(crop,(100,i*145+5));dr.text((0,i*145+20),f'C{c}:{n}',fill='black')
 for j,f in enumerate(fonts):dr.text((300+j*350,i*145+15),s,font=ImageFont.truetype(f,64),fill='black')
out.save(H/('182_font_compare2.png' if '--second' in sys.argv else '182_font_compare.png'))

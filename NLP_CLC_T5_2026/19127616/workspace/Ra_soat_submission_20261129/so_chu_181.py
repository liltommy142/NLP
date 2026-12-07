from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
cases=[(1,21,'𥾽'),(1,11,'聲声'),(1,12,'靈灵'),(2,10,'陷'),(2,12,'壳殻殼'),(2,13,'𦧘䏦'),(3,7,'𪭨聆'),(3,24,'蒭𦹵𦹯'),(4,3,'坩'),(4,4,'飲'),(4,18,'箟'),(4,19,'擬'),(4,20,'宜'),(5,16,'吏更'),(6,6,'台'),(6,21,'繞𦀊'),(7,14,'旹昉'),(7,19,'𢬂𤋾'),(8,6,'與'),(8,10,'䘊䘋'),(8,22,'牢'),(9,20,'暱昵'),(10,17,'𡂳𠨪'),(10,18,'趄')]
import sys
if '--second' in sys.argv:
 cases=[(1,21,'紇紞綞𥾽'),(3,7,'聆'),(3,24,'𦹵'),(6,21,'航舡'),(7,14,'昉'),(7,19,'彍𢌊𢌌'),(8,10,'𧝞𧛹𧙼'),(9,20,'𤽶'),(10,17,'催崔傕')]
if '--third' in sys.argv:
 cases=[(1,21,'紑𥾽'),(8,10,'裊'),(7,20,'待'),(7,23,'𥙩'),(3,13,'木'),(4,8,'丕'),(6,21,'航'),(10,17,'崔催')]
sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
out=Image.new('RGB',(1300,len(cases)*150),'white');draw=ImageDraw.Draw(out)
fonts=['C:/Windows/Fonts/simsun.ttc','C:/Windows/Fonts/mingliub.ttc','D:/Study/NLP/NLP/Data/Nom_Font/NomNaTong-Regular.ttf']
for i,(c,n,s) in enumerate(cases):
 path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/180_c{c:02}.png'; mask=mask_without_rules(path);o,p=lattice(mask)
 im=Image.open(path); y0=round(o+(n-1)*p);y1=round(o+n*p)
 crop=im.crop((0,y0,im.width,y1));crop.thumbnail((150,130));out.paste(crop,(120,i*150+10))
 draw.text((0,i*150+20),f'C{c}:{n}',fill='black')
 for j,f in enumerate(fonts):
  font=ImageFont.truetype(f,66);draw.text((300+j*320,i*150+20),s,font=font,fill='black')
out.save(H/('181_font_compare3.png' if '--third' in sys.argv else '181_font_compare2.png' if '--second' in sys.argv else '181_font_compare.png'))

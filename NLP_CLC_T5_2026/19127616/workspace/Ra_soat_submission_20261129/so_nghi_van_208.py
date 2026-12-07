from pathlib import Path
import sys,json
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parent;W=P.parent
sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice
positions=[(194,5,8,'nguoi'),(194,5,10,'gian'),(195,1,23,'ngay'),(199,10,3,'ta'),
 (205,6,16,'dong'),(207,1,4,'run'),(207,1,12,'guong'),(207,4,16,'dong'),(207,7,23,'do'),(208,7,7,'vieng')]
out=Image.new('RGB',(1000,660),'white');d=ImageDraw.Draw(out)
for i,(page,col,pos,label) in enumerate(positions):
    path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{page-1:03}_c{col:02}.png'
    m=mask_without_rules(path);origin,pitch=lattice(m)
    y0=max(0,round(origin+(pos-1)*pitch));y1=round(origin+pos*pitch)
    im=Image.open(path).convert('RGB');src=im.crop((0,y0,im.width,y1))
    src.thumbnail((150,160));x=(i%5)*200;y=(i//5)*300
    out.paste(src,(x+30,y+40));d.text((x+5,y+10),f'P{page} C{col}:{pos} {label}',fill='black')
out.save(P/'nghi_van_208.png')

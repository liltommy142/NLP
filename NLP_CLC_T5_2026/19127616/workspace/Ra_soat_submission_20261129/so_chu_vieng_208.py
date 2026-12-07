from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent;W=P.parent
sys.path.insert(0,str(W/'Cap_03'))
from so_hinh_chu import mask_without_rules,lattice,character
positions=[(201,3,14),(205,9,18),(208,6,1),(208,7,6)]
out=Image.new('RGB',(850,540),'white');d=ImageDraw.Draw(out)
for i,(page,col,pos) in enumerate(positions):
    path=W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{page-1:03}_c{col:02}.png'
    m=mask_without_rules(path);origin,pitch=lattice(m)
    y0=max(0,round(origin+(pos-1)*pitch));y1=round(origin+pos*pitch)
    src=Image.open(path).convert('RGB').crop((0,y0,Image.open(path).width,y1))
    src.thumbnail((160,110));out.paste(src,(i*210+20,30))
    d.text((i*210+10,8),f'P{page} C{col}:{pos}',fill='black')
font=ImageFont.truetype('C:/Windows/Fonts/simsun.ttc',95)
for i,ch in enumerate(['咏','永','哂','嗓','𠾕']):
    f=font if ord(ch)<65536 else ImageFont.truetype('C:/Windows/Fonts/mingliub.ttc',95)
    d.text((i*165+10,200),ch,font=f,fill='black')
    d.text((i*165+10,325),f'U+{ord(ch):X}',fill='black')
d.text((10,420),'Source crops above. Font candidates below are aids, not proof.',fill='black')
out.save(P/'vieng_compare_208.png')

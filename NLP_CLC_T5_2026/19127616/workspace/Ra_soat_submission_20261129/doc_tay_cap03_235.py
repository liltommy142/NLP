from ghi_nhan_trang import page
c=[
'支秋段吏悶推仍益罷事𠂎麻𪡔𱺵体𱜢罷爲德主支秋𠹾困',
'𠹾𣩂時𠊚㐌破濫各罪磊天下㐌垠特𢬣公□德主吒㐌濫朱',
'各魔鬼沛醜虎㐌特陣共事𣩂㐌濫朱𡗉𠊚特蓮天堂台位仍',
'兜天神僞㐌沛秩欺昆推旦仍益重𠂎謳𱺵事𢗼𢞂昆仕呂年',
'事𢝙𢜠吏欺昆汝浪罷恩德主支秋㐌贖罪天下濫𱜢吏濫朱',
'德主𡗶𠀧兜吧慄聖德妃瑪移亞共聖衣計移加於蓮𡗶貝聖',
'衣計移加𠁀世間特𢜠𢽙每塘時𢚸昆強特添𢝙𢜠欣女或𱺵',
'欺昆推吟仍事傷庫德主支秋麻固意悶朱特生𪡔𢚸咹𡅧恄',
'罪時沛推浪德主支秋㐌𠹾仍事傷庫羕𠂎時𠊚固没意朱昆',
'特别恄命吧恄仍性迷涅醜昆一𱺵性迷𱜢咍濫朱昆犯𡗉罪']
h=[''.join(c[:3])+c[3][:7],c[3][7:]+c[4][:3],c[4][3:]+c[5]+c[6][:22],c[6][22:]+''.join(c[7:])]
from ghi_nhan_trang import W
import json
rs={r['id']:r for r in json.loads((W/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf8'))}
v={1:rs['Cap03.235.1']['viet'].replace('thay vị','thay vì').replace('thần nguy','thần ngụy'),4:rs['Cap03.235.4']['viet'].replace('phái suy','phải suy')}
page(235,c,h,[None,1,1,1],viet=v,note='Chữ sau 公 (thẳng) chưa chắc, để □; các câu khác phục hồi theo ảnh. Tên I-ghê-rê-gia ứng 衣計移加, bản Việt chú thích riêng, không trộn chú giải vào câu.')

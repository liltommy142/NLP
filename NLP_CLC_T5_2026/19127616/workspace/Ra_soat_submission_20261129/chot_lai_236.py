import json
from pathlib import Path
from revise_triaged_page import revise
P=Path(__file__).resolve().parent
m=json.loads((P/'cap03_236_doc_tay.json').read_text(encoding='utf8'))
c=m['columns_right_to_left']
assert c[3].count('□')==1 and c[6].count('□')==1
c[3]=c[3].replace('□','𢝆');c[6]=c[6].replace('□','忌籠')
h=[''.join(c[:2])+c[2][:6],c[2][6:]+c[3][:9],c[3][9:]+c[4]+c[5],''.join(c[6:9])+c[9][:12],c[9][12:]]
revise(236,c,h,[1]*5,re_read=True,note='Đọc lại cột4 và7, đối hình phông Nôm: chuộng là 𢝆 (tâm+trọng); cậy trông gồm hai chữ 忌籠. Phục hồi đủ hai vị trí, không thay một ô mờ bằng một âm suy đoán.')

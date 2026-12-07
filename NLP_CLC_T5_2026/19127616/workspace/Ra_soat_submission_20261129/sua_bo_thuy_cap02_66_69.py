from ghi_chot_cap12 import record,load,W
by={r['id']:r for r in load(W/'Cai_tien_quy_trinh/candidates.json')}
spec=[]
for id in ['C066_V366_R224_S01_Y03','C068-069_V368_R234_S01_Y01']:
 r=by[id];spec.append(dict(id=id,han=r['han'].replace('磊','灅'),flags=r['flags'],label=r['label'],note=r['note']+' Đọc lại bộ bên trái chữ suối: có 氵 ngoài 磊, sửa thành 灅 theo ảnh, không giữ OCR rơi bộ thủy.'))
record(spec)

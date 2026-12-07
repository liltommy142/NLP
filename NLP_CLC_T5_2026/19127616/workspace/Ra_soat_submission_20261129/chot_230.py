import json
from chinh_doc_tay import revise_page,P
m=json.loads((P/'cap03_230_doc_tay.json').read_text(encoding='utf8'));c=m['columns_right_to_left']
c=[s.replace('鏡','饒').replace('𠳒','𠂎') for s in c]
c[2]=c[2].replace('□','𥗾',1).replace('□','貳',1)
c[3]=c[3].replace('□','𤴵')
c[8]=c[8].replace('□','𨁪')
notes={r['id']:dict(label=1,flags=[0,0,0],note='Tự đọc toàn trang Nôm 230/Việt 103 và từng cột. Đọc lại các chữ với ảnh phóng và bảng chữ NomNaTong: nặng 𥗾 (石+囊), nhẹ 貳, nhức 𤴵 (疒+戈), dấu 𨁪 (足+西); 饒 là nhiêu, không phải 鏡; chữ ấy 𠂎 không có bộ khẩu, không chép thành 𠳒. Bảng QN2Nom địa phương chỉ gợi ý âm, quyết định dựa hình nguồn. Nội dung hai vế đủ, ba cờ 0 và nhãn 1 là phán đoán đọc ảnh AI được người dùng uỷ quyền, không phải điểm chính xác đo độc lập.') for r in m['rows']}
revise_page(230,c,notes,evidence=[P/'cap03_230_font.png',P/'cap03_230_nang_nhe.png'])

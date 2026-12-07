from ghi_nhan_trang import page,W
import json
c=[
'𱒢平昆悶用閉饒理𠂎咍𱺵理恪如𱜢朱特生𢚸敬勉德主',
'支秋時沛𪡔飭推𠫾推吏朱特别訴𠊚㐌𠹾困庫羕𠂎爲𠊚夭',
'酉昆過澄過倍爲烝昆強推別𢚸𠊚傷夭𱺵垠𱜢時昆強特生',
'𢚸敬□招勉𠊚𱺵垠𠂎丕欺昆㐌曉透恩德主支秋傷夭昆',
'過飭濫𱜢時庄固理𱜢麻昆庄逐𢚸咹𡅧罪爲㐌𪡔無法濫𡗉',
'事怪𢤫秩𢚸主㐌澄命𠹾𣩂朱特塡罪昆羕𠂎',
'段昆仕逐𢚸□德主支秋爲𠊚𱺵主慄郎慄重無窮㐌下命',
'笘𠹾𣩂蓮核拘捽固没意朱特破魄罪磊世間吧救昆朱塊𢬣',
'魔鬼共浽靈魂昆朱濫吧濫朱昆吏特義共德主吒共勸𠰺昆',
'欺沛少寸調之時唉𧼋旦共𠊚或𱺵欺昆㐌推吟事傷庫德主']
h=[''.join(c[:2])+c[2][:6],c[2][6:]+c[3][:9],c[3][9:]+c[4]+c[5],''.join(c[6:9])+c[9][:12],c[9][12:]]
rs={r['id']:r for r in json.loads((W/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf8'))};v={i:rs[f'Cap03.236.{i}']['viet'] for i in range(1,6)}
v[1]=v[1][v[1].index('Ví bằng'):];v[3]+=' con dường ấy.';v[4]=v[4].replace('con dường ấy. ','',1).replace('tội lôi','tội lỗi')
page(236,c,h,[1,None,1,None,1],viet=v,note='Loại rác đầu trang Việt, nối con dường ấy về đúng câu trước và sửa lỗi OCR tội lỗi. Hai chữ chuộng/cậy trông chưa chốt hình, giữ □. Những cặp không có □ khớp nội dung hai ảnh.')

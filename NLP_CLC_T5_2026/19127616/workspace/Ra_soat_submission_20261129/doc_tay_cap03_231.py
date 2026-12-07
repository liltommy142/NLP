from ghi_doc_tay import append_page
columns=[
'濫朱德主支秋𢗼𢞂極𢚸朱平欺𠊚𫀅𧡊仍几罪磊沙地獄爲',
'奴庄特咹𡅧呂吏共𠊚女没沛離𠊚代代麻渚',
'裊麻欺昆推吟仍事困極靈魂德主支秋㐌沛𠹾濫丕麻昆動',
'𢚸傷𠊚慘切時昆唉推没理尼女𱺵𠊚㐌沛𠹾困難過飭庄仍',
'𱺵爲罪昆㐌犯麻吏爲罪昆庄犯女爲烝寔𠊚㐌覩歇泖𫥨底',
'麻救昆朱𢜝仍罪昆㐌犯初𫢩吏底朱昆特洳功業𠂎麻佇命',
'矯犯罪恪女丕昆唉信寔裊昆悶推吟時庄合少理麻逐𢚸昆',
'傷德主支秋㐌𠹾㨂釘連核拘捽吏昆沛別自造天立地朱旦',
'盡世係𱺵唉唉沛事之困庫如欺沛𠊚些濫事醜虎辱牙咳責',
'欺沛感𠴗欺沛疾病瘖𤴬欺秩𧵑改咍𱺵欺陷命𠹾庫格𱜢時',
]
# Source order retained; repair the old split between Đức and Chúa.
h=[columns[0]+columns[1],columns[2]+columns[3]+columns[4][:14],columns[4][14:]+columns[5]+columns[6][:5],columns[6][5:]+columns[7][:13],columns[7][13:]+columns[8][:2],columns[8][2:]+columns[9]]
v=[
'làm cho Đức Chúa Giê-su lo buồn cực lòng cho bằng khi Người xem thấy những kẻ tội lỗi sa địa ngục vì nó chẳng được ăn năn trở lại cùng Người nữa, một phải lìa Người đời đời mà chớ.',
'Nếu mà khi con suy ngắm những sự khốn cực linh hồn Đức Chúa Giê-su đã phải chịu làm vậy mà con động lòng thương Người thảm thiết thì con hãy suy một lẽ này nữa, là Người đã phải chịu khốn nạn quá sức, chẳng những là vì tội con đã phạm, mà lại vì tội con chẳng phạm nữa.',
'Vì chưng, thật Người đã đổ hết máu ra để mà cứu con cho khỏi những tội con đã phạm xưa nay, lại để cho con được nhờ công nghiệp ấy mà giữ mình kẻo phạm tội khác nữa.',
'Vậy con hãy tin thật, nếu con muốn suy ngắm thì chẳng hề thiếu lẽ mà giục lòng con thương Đức Chúa Giê-su đã chịu đóng đinh trên cây Câu-rút.',
'Lại con phải biết, từ tạo thiên lập địa cho đến tận thế;',
'hễ là ai ai phải sự gì khốn khó như khi phải người ta làm sự xấu hổ nhục nhã chê trách, khi phải cám dỗ, khi phải tật bệnh ốm đau, khi mất của cải hay là khi hãm mình chịu khó cách nào, thì',
]
cs=[[1,2],[3,4,5],[5,6,7],[7,8],[8,9],[9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,note='Tự đọc toàn ảnh Nôm 231/Việt 102 và đủ từng cột. Sửa OCR Việt lìa/trở/kẻo/đinh theo chữ in, không gắn các lỗi công cụ thành lỗi bản dịch. Nối lại Đức Chúa ở câu trước, tách đoạn Lại con phải biết tại dấu chấm phẩy theo nghĩa. Tra bảng QN2Nom và so font chỉ để kiểm chứng chữ đã đọc: 𫀅, 𡅧, 覩, 泖, 𫢩, 洳, 佇, 𠴗, 瘖, 𧵑. Các vế tương ứng đủ; nhãn là nhận định AI theo uỷ quyền, không phải điểm đo chính xác.') for i,t in enumerate(h,1)]
print([len(c) for c in columns])
append_page(231,columns,specs,column_counts=[24,18]+[24]*8,evidence_files=['cap03_231_font.png'])

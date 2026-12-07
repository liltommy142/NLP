from ghi_doc_tay import append_page
columns=[
'些稱禍告奸共濫朱抶𠳒卒昆昆唉付壳昆底默飭軍與濫困',
'昆油奴𱺵几慄𢤞暴虐体𱜢默𢚸時唉忍奴爲吒固意用奴底',
'麻此昆渚之昆別特欺昆蹺意吒麻於忍辱濫丕時昆濫朱吒',
'□𢘽𱺵羕𱜢雙固理之麻昆庄夭事氏乎唉𥄩仍跡命吒㐌𠹾',
'固意𥙩泖聖吒麻謨福德吒悶頒朱靈魂昆特年卒苓爲吒固',
'𢚸夭憧靈魂昆欣事𤯩吒氏爲𢚸傷昆朱年吒㐌甘𠹾仍事困',
'極羕氏因牢昆庄悶𠹾没台事庫貳麻安慰𢚸吒㐌沛𡗉事庫',
'慄𦼣濫丕因牢庄𪡔飭治仍跡靈魂吒㐌𠹾罷昆庄咍忍爲烝',
'事昆庄悶𠹾庫時濫極𢚸吒欣仍跡吒㐌沛於坭壳倍分',
'次𠄼昆沛察几㐌吶𨳒饒𠳒共昆𱺵埃寔𱺵德主支秋基移吹',
]
h=[columns[0][:12],columns[0][12:]+columns[1][:1],columns[1][1:]+columns[2][:3],
columns[2][3:]+columns[3][:5],columns[3][5:16],columns[3][16:]+columns[4]+columns[5][:10],
columns[5][10:]+columns[6][:3],columns[6][3:]+columns[7][:4],columns[7][4:22],columns[7][22:]+columns[8],columns[9]]
v=[
'ta bỏ vạ cáo gian cùng làm cho mất tiếng tốt con.',
'Con hãy phó xác con để mặc sức quân dữ làm khốn con.',
'Dù nó là kẻ rất hèn bạo ngược thể nào mặc lòng, thì hãy nhịn nó vì Cha có ý dùng nó để mà thử con.',
'Chớ gì con biết được khi con theo ý Cha mà ở nhịn nhục làm vậy thì con làm cho Cha mừng rỡ là dường nào.',
'Song có lẽ gì mà con chẳng yêu sự ấy ru?',
'Hãy xem những dấu mình Cha đã chịu có ý lấy Máu Thánh Cha mà mua phúc đức Cha muốn ban cho linh hồn con được nên tốt lành, vì Cha có lòng yêu chuộng linh hồn con hơn sự sống Cha.',
'Ấy vì lòng thương con cho nên Cha đã cam chịu những sự khốn cực dường ấy.',
'Nhân sao con chẳng muốn chịu một hai sự khó nhẹ mà an ủi lòng Cha đã phải nhiều sự khó rất nặng làm vậy.',
'Nhân sao chẳng ra sức chữa những dấu linh hồn Cha đã chịu bởi con chẳng hay nhịn.',
'Vì chưng, sự con chẳng muốn chịu khó thì làm cực lòng Cha hơn những dấu Cha đã phải ở nơi xác bội phần.',
'Thứ năm, con phải xét kẻ đã nói bấy nhiêu lời cùng con là ai, thật là Đức Chúa Giê-su Ki-ri-xi-',
]
cs=[[1],[1,2],[2,3],[3,4],[4],[4,5,6],[6,7],[7,8],[8],[8,9],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
note='Đọc cả ảnh224/109; sửa OCR và cắt đúng cặp theo nội dung. '+('Mã chữ mừng còn cần rà lại.' if '□' in t else '')+('Giữ phần câu nối trang.' if i in (1,11) else '')) for i,t in enumerate(h,1)]
append_page(224,columns,specs,column_counts=[24]*8+[22,24])

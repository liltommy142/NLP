from ghi_doc_tay import append_page
columns=[
'窮𠊚頒朱些時事些𤼸𪡔如空丕朱年些沛約泑渚之些特仍',
'貼禮一各等聖於蓮𡗶吧𠁑坦㐌𤼸初𠉞底麻𤼸各貼禮氏濫',
'没朱𢗼𢚸𠊚',
'或𱺵些悶𠹾禮固意𥙩飭朱特陣共几讎靈魂些祝氏自最歆',
'畧𣈜𠹾禮咍𱺵𣈜欣女強卒時些沛推吟德主支秋約泑用法',
'牟申尼麻御𠓨𢚸些朱特合濫没共些吧執飭朱些特陣共性',
'迷涅醜麻𢚸𠊚約泑事氏𱺵体𱜢時智類𠊚些推庄旦雙離朱',
'特曉事氏没乙丕時些唉扲𢚸扒智麻推台理尼没𱺵主創朗',
'無窮㐌𪡔代濫𠊚爲𢚸悶於共些凜麻𠊚𥙩事氏濫𢝙尾倍分',
'台𱺵𠊚咍恄罪重無窮爲事罪分時咍濫垠阻矯𠊚特合濫没',
]
h=[columns[0]+columns[1]+columns[2],columns[3][:18],
columns[3][18:]+columns[4]+columns[5]+columns[6][:3],
columns[6][3:]+columns[7][:16],columns[7][16:]+columns[8],columns[9]]
v=[
'cùng Người ban cho ta, thì sự ta dâng ra như không vậy, cho nên ta phải ước ao chớ gì ta được những của lễ, nhất các Đấng Thánh ở trên trời và dưới đất đã dâng xưa nay để mà dâng các của lễ ấy làm một cho đẹp lòng Người.',
'Hoặc là ta muốn chịu lễ có ý lấy sức cho được trận cùng kẻ thù linh hồn ta.',
'Chốc ấy, từ tối hôm trước ngày chịu lễ hay là sớm hơn nữa càng tốt, thì ta phải suy ngắm Đức Chúa Giê-su ước ao dùng phép mầu nhiệm này mà ngự vào lòng ta, cho được hợp làm một cùng ta, và giúp sức cho ta được trận cùng tính mê nết xấu.',
'Mà lòng Người ước ao sự ấy là thể nào, thì trí loài người ta suy chẳng đến, song le cho được hiểu sự ấy một ít vậy, thì ta hãy cầm lòng bắt trí mà suy',
'hai lẽ này: Một là Chúa sáng láng vô cùng đã ra đời làm người, vì lòng muốn ở cùng ta lắm, mà Người lấy sự ấy làm vui vẻ bội phần.',
'Hai là Người hay ghét tội trọng vô cùng, vì sự tội phần thì hay làm ngăn trở kéo Người được hợp làm một',
]
cs=[[1,2,3],[4],[4,5,6,7],[7,8],[8,9],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đối chiếu cả ảnh217/116; sửa OCR, phục hồi hết chữ cột ngắn và ranh giới. '+('Cần ghép phần dẫn suy với hai lẽ này khi tách câu cuối.' if i in (4,5) else '')+('Giữ phần nối trang.' if i in (1,6) else '')) for i,t in enumerate(h,1)]
append_page(217,columns,specs,column_counts=[24,24,5,24,24,24,24,24,24,24])

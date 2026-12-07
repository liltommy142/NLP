from ghi_doc_tay import append_page
columns=[
'吏特𢶢把各几讎係包除昆揲特性迷𱜢咍𱺵濫役苓𱜢時沛',
'用揲氏麻迍𢚸昆朱昆德主𡗶御治爲𠊚恒嗓事氏連庄固欺',
'仃未昆沛呌𠹚𠊚朱煒焵嗔𠊚旦□昆如柴藥旦助昆如官柴',
'兵域昆底自尼𧗱𢖖庄群事之埂阻矯𠊚該治𢚸昆女拱没秩',
'氏昆沛汝恩𠊚㐌頒朱昆欺𠹾禮實各𢖖歇吧𥙩𢚸煒勉麻嘆',
'咀浪𥚄主碎包除碎吏特連主碎包除吏𧡊旦𣈜固福禄羕氏',
'裊昆悶𠹾禮声灵朱煒焵欣女時沛迍命自朝最吧係欺昆陷',
'命咍𱺵濫役苓𱜢時沛指没事迍命連德主支秋格声灵尼朱',
'年𣈜枚欺買式𧻭時沛𪡔飭扲智麻推事𠹾禮年濫益𱺵体𱜢',
'爲罷帝靈魂吏特仍福德㐌秩吧仕年洒洎如欺畧麻當汲仍']
h=[columns[0][:7],columns[0][7:]+columns[1]+columns[2][:1],columns[2][1:]+columns[3][:21],
columns[3][21:]+columns[4]+columns[5],columns[6]+columns[7]+columns[8][:1],columns[8][1:],columns[9]]
assert list(map(len,h))==[7,42,44,51,49,23,24]
v=[None,
'Hễ bao giờ con dẹp được tính mê nào hay là làm việc lành nào thì phải dùng dịp ấy mà dọn lòng con cho con Đức Chúa Trời ngự trị, vì Người hằng đòi sự ấy liên chẳng có khi đừng.',None,
'Cũng một trật ấy, con phải nhớ ơn Người đã ban cho con khi chịu lễ thật lần sau hết và lấy lòng sốt mến mà than thở rằng: Lạy Chúa tôi, bao giờ tôi lại được rước Chúa tôi, bao giờ lại thấy đến ngày có phúc lộc dường ấy.',
'Nếu con muốn chịu lễ thiêng liêng cho sốt sắng hơn nữa, thì phải dọn mình từ chiều tối, và hễ khi con hãm mình hay là làm việc lành nào thì phải chỉ một sự dọn mình rước Đức Chúa Giê-su cách thiêng liêng này cho nên.',
'Sớm mai khi mới thức dậy thì phải ra sức cầm trí mà suy sự chịu lễ nên làm ích là thể nào.',None]
notes=['Đủ lại được chống trả các kẻ thù; tiếp câu trước, loại số trang.',
'Sửa dẹp lược/lùng/lừng→dẹp được/dùng/đừng theo ảnh Việt; giữ liên trong bản in. Đủ dọn lòng và ngự trị.',
'Đủ kêu van, thầy thuốc chữa, quan thầy bênh vực và không ngăn cai trị. Cột3 vị trí14/viếng chưa chắc mã chữ: giữ □, chưa chốt nguồn.',
'Sửa ho→cho và khôi phục đủ bao giờ tôi lại được rước/bao giờ lại thấy đến ngày có phúc lộc.',
'Sửa khiêng/nình/hệ thành thiêng/mình/hễ; đủ dọn từ chiều tối, hãm mình/làm việc lành và chỉ một sự dọn mình rước.',
'Sửa ầm trí→cầm trí; dậy 𧻭 (走曳), sớm mai 𣈜枚 theo ảnh. Đủ suy sự chịu lễ nên làm ích.',
'Đủ phúc đức đã mất, sạch sẽ như khi trước và đáng nhờ những; câu tiếp sự thương khó ở trang200. Giữ 洒洎/sạch sẽ theo dạng in/ngữ cảnh.']
cs=[[1],[1,2,3],[3,4],[4,5,6],[7,8,9],[9],[10]]
specs=[]
for i,t in enumerate(h,1):
    s=dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False)
    if v[i-1] is not None:s['viet']=v[i-1]
    specs.append(s)
specs[2].update(label=None,source_ocr_unresolved=True)
append_page(201,columns,specs,column_counts=[24]*10,contextual=['C3:14/viếng held unresolved. Literal 嗓/đòi, 洒洎/sạch sẽ contextual; no independent gold.'])

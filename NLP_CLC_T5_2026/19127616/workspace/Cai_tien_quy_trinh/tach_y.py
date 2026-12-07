"""Split long bilingual rows at explicitly read, corresponding semantic anchors.

No punctuation or characters are added. An inherited error is not propagated
as if its location in every child were known. OCR uncertainty remains pending.
"""
import csv
import hashlib
import json
import os
import shutil
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
os.environ['HF_HOME']=str(BASE/'.cache/huggingface')
os.environ['HF_HUB_OFFLINE']='1'

# Each tuple is the START of a new corresponding unit (Chinese, Vietnamese).
# Read against both strings, including quotations and the associated route notes.
CUTS={
 'C001-002_V299-300_R010_S01':[('故一時人物','cho nên nhân vật'),('嗚呼','Ôi như thế!')],
 'C003_V301_R015_S01':[('有位鮮','người có chức vị'),('遇事則','gặp có việc'),('號為名儒者','dầu người gọi'),('士習之壞','tập tục sĩ phu')],
 'C004_V301_R017_S03':[('設山林','họ đặt các khoa'),('稍有名稱者','lúc ấy người')],
 'C010_V306_R044_S01':[('宜入據','nay cần'),('順則撫之','nếu họ thuận'),('收其士馬','thu lấy nhân mã')],
 'C011_V306-307_R047_S01':[('後守化州','sau trấn thủ'),('贈司空','được tặng'),('程舜俞','Trình Thuấn Du')],
 'C012_V307_R051_S01':[('不稱他將','câu thơ ấy'),('贈太尉','Sau được tặng')],
 'C013_V308-309_R057_S01':[('有句云','trong ấy có câu rằng')],
 'C018-019_V313_R083_S01':[('延寧間','khoảng niên hiệu Diên Ninh'),('聖宗時','lúc Thánh Tông'),('後命詞臣','sau khi lên ngôi')],
 'C021_V315_R092_S01':[('仁宗臨幸','khi Trần Nhân Tông'),('本朝復有','Bản triều')],
 'C021_V315_R093_S01':[('老夫於','"Già này'),('非諸子所及','các sĩ tử')],
 'C023-024_V317_R103_S01':[('乃述先代','thuật lại công việc'),('有凡例','có 13 điều')],
 'C025-026_V319_R111_S01':[('阮淦以','Nguyễn Kim lấy'),('迎立天子','rước lập thiên tử')],
 'C028_V321_R119_S01':[('其獻賀','đến như'),('豈非','Như thế')],
 'C040_V329-330_R174_S01':[('自注云','lại tự chua rằng')],
 'C042_V332_R184_S01':[('乃奉改除','sau phụng mệnh'),('七年而進','bảy năm')],
 'C042-043_V332_R185_S01':[('乃奉改除','sau phụng mệnh'),('皆非常之遇也','Đặng Thế Khoa và')],
 'C005_V333_R006_S01':[('下會','các xã Hạ Hội'),('艾棣社','xã Mật Cầu')],
 'C005-006_V333-334_R007_S01':[('端雄','Đoan Hùng'),('臨洮','Lâm Thao')],
 'C008_V335_R019_S01':[('山上有寺','trên núi có chùa'),('下有天福寺','bên dưới có chùa Thiên Phúc')],
 'C009_V335-336_R022_S03':[('山下有池','dưới núi có ao'),('五六月','khoảng tháng 5'),('上有天福寺','trên có chùa Thiên Phúc')],
 'C016-017_V339-340_R047_S01':[('即此','Tức là chỉ vào núi này')],
 'C017-018_V340_R051_S01':[('鷺頸山','núi Cổ Cò')],
 'C018_V340-341_R052_S01':[('分一支','chia một chi'),('歷山中最高頂','ngọn này là ngọn cao nhất'),('山上花菓','hoa quả trên núi')],
 'C019-020_V341_R056_S01':[('山前復起','đằng trước núi'),('俗傳舜種處','Tục truyền là chỗ')],
 'C020-021_V342_R060_S01':[('至桃江源頭','khi đến xứ Dã Năng'),('後始率眾','sau mới đem quân')],
 'C025-026_V344_R073_S01':[('經幽上幽下','chảy qua các động U thượng'),('左邊名念','về phía bên trái')],
 'C026-027_V344-345_R074_S01':[('左支自南蠻國下','chi bên trái'),('下流過念幽念湄','hạ lưu chảy qua Nậm U'),('鎮寧府之水','nước ở phủ Trấn Ninh')],
 'C027_V345_R075_S01':[('左邊那河','về bên trái là sông Na'),('下瓊崖州','chảy xuống các động Phù Tây'),('下經右邊順州','chảy qua các xứ Vạn Mỏ')],
 'C031_V347_R091_S01':[('下至興化處','chảy xuống xứ Hưng Hóa'),('行經那矜','chảy qua Na Căng')],
 'C031-032_V347_R092_S01':[('下流左岸','hạ lưu, về bờ bên trái'),('右岸為','về bờ bên phải'),('至果敢玉燭','đến Quả Cảm')],
 'C032_V347-348_R093_S01':[('東南流下','do mặt đông nam'),('經平夷庯隘','chảy qua phố Ai'),('以下平均','chảy xuống Bình Quân')],
 'C032-033_V348_R094_S01':[('下經河陽屯','hạ lưu chảy qua đồn Hà Giang'),('又下經平綱','lại chảy xuống Bình Hành')],
 'C033_V348_R096_S01':[('以下宣光鎮所','rồi chảy vào trấn sở'),('下流左合小溪','Về hạ lưu'),('以下溪排社','xuống xã Khê Bài')],
 'C035_V349_R101_S02':[('下經觀光砦','chảy xuống qua trại Quan Quang'),('經安富樂農','chảy qua Yên Phú'),('過上林翠螺','chảy qua các xã Thượng Lâm')],
 'C035-036_V349_R102_S02':[('其左下一支溪','ở phía dưới về bên trái'),('其上左一支溪','ở phía trên, về phía bên trái')],
 'C036-037_V350_R104_S01':[('兩邊石山壁立','hai bên núi'),('經安遠崑崙','qua các xã Yên Viễn')],
 'C037-038_V350_R109_S01':[('江水至此','nước sông chảy đến đây')],
 'C038_V351_R111_S01':[('戎狄要荒','nhung địch ở xa khơi'),('而其進征方略','mà phương lược tiến đánh')],
 'C042_V354_R133_S01':[('見病人痛處','nếu thấy chỗ bệnh nhân'),('巫語爾既噬彼當赦','thầy mo nói')],
 'C043_V354_R135_S01':[('嘉興安西府','nhân dân phủ Gia Hưng'),('至戊子己丑年','đến năm Mậu Tý'),('始改順州','mới đổi động Tuần Giáo')],
 'C045_V355_R145_S01':[('前年逆質','năm trước nghịch Chất'),('甲午年','năm Giáp Ngọ'),('丁酉年','năm Đinh Dậu')],
 'C046-047_V356_R149_S01':[('此七里芒呈','bảy làng Trình mường này'),('在馬江上流','ở thượng lưu sông Mã')],
 'C048-049_V357_R154_S01':[('自庚寅至乙未','từ năm Canh Dần'),('丙申丁酉二年','hai năm Bính Thân'),('戊戌年冬','đến mùa đông năm Mậu Tuất')],
 'C049_V357_R155_S01':[('如置此三但','nếu đem 3 đãn ấy'),('因其土俗','dựa vào tập tục địa phương')],
 'C053_V360_R173_S01':[('又一處名魚谷','lại có một xứ'),('有蝎螉礦','lại có mỏ Yết Ong')],
 'C057-058_V362_R194_S01':[('倫州十九日程','- Luân Châu'),('山谷中有名','trong núi có con chồn')],
 'C059_V363_R202_S01':[('謙州土呼','châu Khiêm'),('並淪入內地','đều bị mất vào Trung Quốc')],
 'C059-060_V363_R203_S01':[('委差瓊武','"Ủy sai Quỳnh Vũ'),('其綏阜州','thì Đèo Chính Ban')],
 'C060_V363_R204_S01':[('（瓊武計','(Quỳnh Vũ kê khai'),('綏阜州土音','châu Tuy Phụ thổ âm'),('嵩陵州土音','châu Tung Lăng thổ âm')],
 'C062-063_V364-365_R215_S01':[('一次水尾州','1/ Động Hoa Quán')],
 'C065_V365-366_R221_S01':[('至泰和冊','đến sách Thái Hoà'),('上淡牢','lên Đạm Lau')],
 'C065-066_V366_R223_S01':[('又過[橋名待辨]','lại qua cầu Táo'),('直涉溪和','lội dọc khe Hòa'),('又行踰岩橕柱山','lại đi vượt đèo'),('又上橕瓦上','lại lên Chống ngòi Thượng')],
 'C066_V366_R224_S01':[('又行過顏爭','đi qua Nhan Tranh'),('又過磊攬','lại qua suối Lãm'),('又登橕仕村山','lại lên núi Chống Sẻ')],
 'C068-069_V368_R234_S01':[('上松嶺','lên đỉnh Tùng'),('過岸椿','qua ngàn Thung')],
 'C069_V368_R235_S01':[('過塲[字待辨]','qua bãi Sói'),('過峒林','qua núi Bân')],
 'C069-070_V369_R237_S01':[('踰[字待辨]峒喝','vượt dãy núi Hát'),('過同安','Qua Đồng An')],
 'C070_V369_R239_S01':[('繞山行岩','quanh núi đi đèo'),('穿林行上枚山州','đi xuyên rừng lên châu Mai Sơn'),('行上山羅州','Đi lên châu Sơn La')],
 'C070-071_V369-370_R240_S01':[('又行過岸所','Lại đi qua ngàn Sở')],
 'C071_V370_R243_S01':[('行至芒[字待辨]','đi lên Mường Khẳng'),('行過岸叱','Đi qua ngàn Ngọt'),('又行入芒乖','lại đi vào Mường Quay')],
 'C074_V371-372_R252_S01':[('行過顏蔘','đi qua đồi Sâm'),('過岸邦','qua ngàn Bang')],
 'C075_V372-373_R257_S01':[('涉磊花','Lội suối Hoa'),('自几符入岩弊','từ kẻ Phù vào đèo Tệ'),('行下岩橕','đi xuống đèo Chống Voi')],
 'C078_V374_R266_S01':[('至泑牢三更半','Đến ngòi Lao')],
 'C078_V374-375_R267_S01':[('又下至','Lại xuống đến cửa Nhị Tiện')],
 'C078-079_V375_R268_S01':[('環山穿林','Đi quanh núi')],
 'C079_V375_R270_S01':[('行入岩筆','Đi vào đèo Bút')],
 'C080_V376_R274_S01':[('過磊[字待辨]','Qua suối Vú')],
 'C081-082_V377_R279_S01':[('過磊磊','Qua suối Đá')],
 'C082_V377_R282_S01':[('過嶽[字待辨]','Qua non Dộng')],
 'C082-083_V377-378_R283_S01':[('下本羅','Xuống bản La')],
 'C084_V379_R290_S01':[('經石廩冊','Qua sách Thạch Lâm')],
 'C084-085_V379_R291_S01':[('過金田上村','Qua thôn Thượng')],
 'C086_V380_R297_S01':[('過磊傑','Qua suối Kiệt')],
 'C087_V380-381_R302_S01':[('上岩金龜','Lên đèo Kim Quy')],
 'C088_V381_R305_S01':[('上執謁','Lên Chấp Yết')],
 'C088_V381_R306_S01':[('過吉江','Qua sông Cát')],
 'C091_V383_R318_S01':[('併自安場','Tính từ Yên Trường')],
 'C091-092_V383_R320_S01':[('左行由屯涌','Đi đường bên trái')],
 'C092_V383-384_R321_S01':[('上几亞','lên kẻ Á')],
}

def cut(text,anchors):
    positions=[0]
    for anchor in anchors:
        assert text.count(anchor)==1, f'Missing/ambiguous {anchor!r}'
        at=text.index(anchor)
        assert at>positions[-1], f'Out-of-order {anchor!r}'
        positions.append(at)
    positions.append(len(text))
    parts=[text[a:b] for a,b in zip(positions,positions[1:])]
    assert ''.join(parts)==text and all(p.strip() for p in parts)
    return parts,positions

def main():
    source=json.loads((ROOT/'baseline.json').read_text(encoding='utf-8'))
    for extra in sorted(ROOT.glob('moc_tach_bo_sung*.json')):
        additional=json.loads(extra.read_text(encoding='utf-8'))
        assert not (set(additional)&set(CUTS)), 'Do not silently replace reviewed anchors.'
        CUTS.update(additional)
    ids={r['id'] for r in source}
    assert set(CUTS)<=ids, set(CUTS)-ids
    for filename in ['candidates.json','result.json']:
        backup=ROOT/f'Truoc_tach_y_{filename}'
        if not backup.exists():shutil.copy2(ROOT/filename,backup)
    output=[];audit=[]
    for parent in source:
        anchors=CUTS.get(parent['id'])
        if not anchors:
            output.append({**parent,'parent_id':parent['id'],'part':1,'parts':1,'split_reason':'Giữ cặp nguồn.'})
            continue
        hans,hpos=cut(parent['han'],[h for h,v in anchors])
        viets,vpos=cut(parent['viet'],[v for h,v in anchors])
        clean=parent['resolved_source_labels'] and parent['flags']==[0,0,0] and parent['label']==1
        for i,(han,viet) in enumerate(zip(hans,viets,strict=True),1):
            row={**parent,'id':f"{parent['id']}_Y{i:02}",'parent_id':parent['id'],'han':han,'viet':viet,
                 'part':i,'parts':len(hans),'score':None,'alignment_type':'1-1','punct_anchor':None,
                 'semantic_split_verified':True,'original_flags':parent['flags'],'original_label':parent['label'],
                 'split_reason':f'Tách theo ý Hán–Việt đã đối chiếu nội dung, phần {i}/{len(hans)}; giữ nguyên chữ và dấu câu. Không phải lượt rà ảnh mới.',
                 'flags':[0,0,0] if clean else [None,None,parent['flags'][2]],'label':1 if clean else None,
                 'resolved_source_labels':bool(clean),'status':'TACH_Y_DOI_CHIEU_NOI_DUNG' if clean else 'TACH_Y_CAN_THAM_DINH_LOI_GOC'}
            if not clean:
                row['note']+=f" Cờ cặp gốc D/E/F={parent['flags']}, Label={parent['label']}; chưa xác định vị trí lỗi trên từng phần, không tự dàn cờ lỗi cho mọi phần."
            output.append(row)
            audit.append({'cap':parent['cap'],'parent_id':parent['id'],'id':row['id'],'part':i,
                          'parts':len(hans),'han_span':[hpos[i-1],hpos[i]],'viet_span':[vpos[i-1],vpos[i]],
                          'han':han,'viet':viet,'source_flags':parent['flags'],'source_label':parent['label']})
    # Scores are recalculated for changed pairs, never inherited from the long parent.
    import torch
    import numpy as np
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(6)
    changed=[r for r in output if r.get('semantic_split_verified')]
    model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
    vectors=model.encode([s for r in changed for s in (r['han'],r['viet'])],normalize_embeddings=True,batch_size=16,show_progress_bar=True)
    for r,score in zip(changed,np.einsum('ij,ij->i',vectors[::2],vectors[1::2]),strict=True):r['score']=float(score)
    from ra_anh_bo_sung import apply_checks
    apply_checks(output)
    import sys
    sys.path.insert(0,str(BASE))
    from Ra_soat_submission_20261129.ap_dung import apply_decisions
    apply_decisions(output)
    assert len({r['id'] for r in output})==len(output)
    for parent in source:
        parts=[r for r in output if r['parent_id']==parent['id']]
        assert ''.join(r.get('pre_image_review_han',r['han']) for r in parts)==parent['han']
        assert ''.join(r.get('pre_image_review_viet',r['viet']) for r in parts)==parent['viet']
    paths={r['source_file']:r['source_sha256'] for r in source}
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in paths.items())
    report={'target':2000,'total_proposed':len(output),'shortfall_proposed':max(0,2000-len(output)),
            'counts':dict(Counter(r['cap'] for r in output)),'new_split_parents':len(CUTS),
            'new_split_rows':len(changed),'added_rows':len(output)-len(source),
            'pending':sum(not r['resolved_source_labels'] for r in output),
            'content_conservation':True,'source_files_unchanged':True,
            'quality_gate_pass':False,'target_met_with_confirmed_quality':False,
            'reason':'Đã đối chiếu ý cho các mốc tách Hán–Việt. Không coi là rà ảnh mới; bất định/lỗi nguồn và OCR Cap_03 còn chờ thẩm định.'}
    reviewed=[r for r in output if r.get('submission_image_review')]
    report.update({'latest_image_review_pairs':len(reviewed),'image_corrected_text_rows':sum(r['han']!=r['pre_image_review_han'] or r['viet']!=r['pre_image_review_viet'] for r in reviewed),'content_conservation_scope':'Semantic splitting conserves baseline text before explicitly logged image corrections.'})
    for filename,data in [('candidates.json',output),('tach_y_audit.json',audit),('result.json',report)]:
        (ROOT/filename).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    with (ROOT/'tong_hop.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        fields=['cap','id','han','viet','status','score_type','score','parent_id','part','parts','source_file','source_row','note']
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(output)
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':main()

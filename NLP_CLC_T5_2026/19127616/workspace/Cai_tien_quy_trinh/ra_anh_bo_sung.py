"""Persist explicit AI image checks; do not treat these as independent human grades."""
import json
from pathlib import Path
CHECKS={
 'C001_V298_R003_S01_Y01':('Cap_01',[0,0,0],1,'Hán trang 1, Việt trang 298: 安乞斬佞臣/疏動朝野 tương ứng Chu An dâng sớ xin chém nịnh thần/làm rung động triều ngoài quận.'),
 'C001_V298_R003_S01_Y02':('Cap_01',[0,0,0],1,'Hán trang 1, Việt trang 298: 掛冠徑歸/不受縻紲 tương ứng cáo quan về nhà/không chịu tước lộc bó buộc.'),
 'C001_V298_R003_S01_Y03':('Cap_01',[0,0,0],1,'Hán trang 1, Việt trang 298: 君上敬禮/公卿欽服/其上也 tương ứng vua chúa tôn trọng/công khanh kính phục/bậc thanh cao nhất.'),
 'C084_V378_R287_S01':('Cap_02',[None,1,0],0,'Hán trang 84 chuyển từ Trình Na/cộng một ngày sang 下站歌; Việt trang 378 có thêm nguyên đoạn Qua Lai Châu…xuống Luân Châu…. Xác nhận lại ADDITION=1; không tự kết luận OMISSION khi chữ Nôm chưa rõ.')
}

def apply_checks(rows):
    seen=set()
    for row in rows:
        if row['id'] not in CHECKS:continue
        cap,flags,label,note=CHECKS[row['id']];assert row['cap']==cap
        # These checks confirm existing flags; no hidden text replacement.
        assert row['flags']==flags and row['label']==label
        seen.add(row['id']);row['image_review_this_run']=True
        row['image_review_scope']='AI_DIRECT_IMAGE_CHECK_20261129; NOT_INDEPENDENT_HUMAN_GRADE'
        row['image_review_note']=note
        marker=' Rà ảnh bổ sung 29/11/2026 (AI, không phải người kiểm độc lập): '
        if marker not in row['note']:row['note']+=marker+note
    assert seen==set(CHECKS)
    return rows

if __name__=='__main__':
    folder=Path(__file__).resolve().parent;path=folder/'candidates.json'
    rows=apply_checks(json.loads(path.read_text(encoding='utf-8')))
    path.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    (folder/'ra_anh_20261129.json').write_text(json.dumps([{'id':r['id'],'cap':r['cap'],'flags':r['flags'],'label':r['label'],'note':r['image_review_note'],'scope':r['image_review_scope'],'images':r['images']} for r in rows if r['id'] in CHECKS],ensure_ascii=False,indent=2),encoding='utf-8')
    print('Confirmed 4 pairs from 4 displayed page images; no new independent human grades.')

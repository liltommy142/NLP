"""Direct reading of the remaining first three aligned spans on Nôm PDF 170.

This is a one-time explicit journal update, not a phonetic-to-Nôm generator.
The source column images were opened before selecting glyphs. Contextual
adjudications are identified and must not be described as independent gold.
"""
import copy,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows=json.loads(source.read_text(encoding='utf-8'));byid={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
specs=[
 ('Cap03.170.1','苓無窮德主支秋吧汝仍𠳒慄聖德妑翁聖樞槎共各聖求保朱蚤麻催',
  'Đọc cột 1 và 4 chữ cột 2 Nôm 170, đủ 28 vị trí từ lành đến thôi. Giữ 支秋 và 樞槎 theo phán đoán hình chữ của tên phiên âm, không tự đổi tên sang Hán ngữ hiện đại. Cặp tên được nhận diện theo toàn bộ lời cầu nguyện Giê-su/Giu-se và vị trí tương ứng; chưa có thẩm định tên độc lập. Các chữ 苓/lành, 慄/rất, 𠳒/lời, 妑/bà, 蚤/tao và 催/thôi được đối chiếu hình/cấu tạo và bảng âm. Việt 163 đủ nội dung, D/E/F=0/0/0, nhãn 1 theo AI có phán đoán ngữ cảnh.',
  [1,2]),
 ('Cap03.170.2','或𱺵欺昆𧡊仍事𨔍氏袩𪡔如㐌固𡗉𨁪訴詳麻斷浪事氏罷德主𡗶麻𪡔時昆拱渚倍信即時共渚𢜝補仍事氏濫之',
  'Đọc cột 3 và 22 chữ đầu cột 4 Nôm 170: 46 vị trí. Lạ có 辶 bao dạng giản của 羅: 𨔍; ra có 口 và 罒/廾: 𪡔. Nhiều được phán đoán 𡗉 theo khối 堯/多 trên ảnh; dấu là 足+酉 (𨁪), sợ là 忄+事 (𢜝), không chép thành 慄 hay 懼. Cũng/chớ/vội/tin/tức thì, cùng/chớ/sợ/bỏ/những/sự/ấy/làm/chi đủ theo đúng thứ tự. Nhãn 1 và ba cờ 0 là kết quả đọc ảnh AI, không phải chứng nhận từng âm bởi chuyên gia.',
  [3,4]),
 ('Cap03.170.3','爲烝罷昆推別命𱺵儿𢤞下困難麻補事氏濫丕時庄沛𢗼矯秩𢚸德主𡗶裊固沛寔恩𠊚濫朱昆袩𧡊仍事氏乙𱺵𠊚㐌固法𤐝創朱昆別矯林',
  'Đọc 2 chữ cuối cột 4, cột 5–6 và 6 chữ đầu cột 7 Nôm 170: 56 vị trí. Hèn là 忄+賢 (𢤞), lo là 忄+户 (𢗼), kẻo là 矯 (矢+喬, không phải 繑), mất là 秩 (禾+失, không phải 抹), soi là 火+雷 (𤐝). Giữ chữ số 9 theo ảnh là 儿 dạng hai nét, không ép thành 几 vì từ điển; đọc kẻ ở vị trí ấy là phán đoán theo ngữ cảnh và dạng chữ in. Việt 163 đủ mạch khiêm hạ, bỏ điều lạ, không lo mất lòng, nếu là ơn thật thì được soi sáng tránh lầm. D/E/F=0/0/0, nhãn 1 theo AI; ghi rõ chỗ phán đoán chữ/âm.',
  [4,5,6,7])
]
assert [len(s[1]) for s in specs]==[28,46,56]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
hp=HERE/'decision_history.json';history=json.loads(hp.read_text(encoding='utf-8'))
for id,han,note,numbers in specs:
 r=byid[id];prior=next((d for d in journal if d['id']==id),None)
 if prior:
  assert prior['label'] is None and r.get('source_ocr_unresolved'),id
  history.append({'superseded':copy.deepcopy(prior),'reason':'Full direct reading of Nôm columns replaces the prior Việt-only correction.'})
  journal.remove(prior)
 original=baseline[r['cap'],r['parent_id']]
 paths=list(dict.fromkeys([Path(p) for ar in r['images'].values() for p in ar]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'169_c{n:02}.png' for n in numbers]+[HERE/'170_remaining_glyphs.png',HERE/'170_so_mat_comparison.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30',
  'application_basis':'Baseline source text; previous revisions retained in decision_history.json.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':r['viet'],'alignment_type':'1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,
      'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note,'review_method':'AI_MANUAL_NOM_COLUMN_READING',
  'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
 # Reset only the application text, preserving derived row identity and the original audit basis.
 r['han']=original['han'];r['viet']=original['viet'];r['submission_image_review']=False
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
hp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('Three Nôm spans added/revised; journal:',len(journal))

"""Correct a missed 木 radical after directly comparing the two source glyphs."""
import copy,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows=json.loads(source.read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
hp=HERE/'decision_history.json';history=json.loads(hp.read_text(encoding='utf-8'))
for id in ['Cap03.169.2','Cap03.170.7']:
 r=by[id];d=next(x for x in journal if x['id']==id)
 history.append({'superseded':copy.deepcopy(d),'reason':'Side-by-side source comparison reveals 木 radical omitted in prior 噐 reading; Unicode U+3192F matches the complete glyph.'})
 if id=='Cap03.169.2':
  assert r['han'].count('噐')==1
  han=r['han'].replace('噐','𱤯')
 else:
  chars=list(r['han']);assert len(chars)==24 and chars[18]=='□'
  chars[18]='𱤯';han=''.join(chars)
 d['changes'].update(han=han,viet=r['viet'])
 d['note']+=' Đối chiếu trực tiếp Nôm 169 cột 3 chữ 11 với Nôm 170 cột 10 chữ 19: cả hai đều có 木 bên trái và 噐 bên phải. Lần đọc trước bỏ sót 木; sửa thành 𱤯 U+3192F, không phải 噐/器 đơn. Mục từ Nôm Foundation mô tả mộc 木⿰噐 khí; bảng Unicode cho nguồn VN-F0CEF. Phông SimSunExtG thể hiện đúng dạng đối chiếu. Cột 10 chỉ còn vị trí 9 chưa chốt, không tự lấy chữ từ âm Việt.'
 for name in ['169_170_khi_source_compare.png','170_khi_ext_h.png']:
  p=HERE/name;d['evidence'].append({'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 original=baseline[r['cap'],r['parent_id']]
 d['before_text_sha256']=hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest()
 d['before']={k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']}
 r['han']=original['han'];r['viet']=original['viet'];r['submission_image_review']=False
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
hp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
p=HERE/'cap03_169_doc_tay.json';m=json.loads(p.read_text(encoding='utf-8'))
m['columns_right_to_left'][2]=m['columns_right_to_left'][2].replace('噐','𱤯')
m['glyph_adjudication_notes']=[('Khí: source has 木+噐, corrected to 𱤯 U+3192F after direct cross-page image comparison; previous omission retained in decision history.' if n.startswith('Khí:') else n) for n in m['glyph_adjudication_notes']]
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
p=HERE/'cap03_170_doc_tay.json';m=json.loads(p.read_text(encoding='utf-8'))
for row in m['rows']:
 if row['id']=='Cap03.170.7':row['han']=next(d for d in journal if d['id']==row['id'])['changes']['han']
col=list(m['columns_right_to_left'][9]);col[18]='𱤯';m['columns_right_to_left'][9]=''.join(col);m['column_10_right_to_left']=''.join(col)
m['unresolved']=[v for v in m['unresolved'] if v['position']!=19];m['remaining_unknown_positions']=1
m['status']='AI_TRANSCRIBED_ALL_COLUMNS_ONE_GLYPH_UNRESOLVED'
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
reference={'character':'𱤯','codepoint':'U+3192F','ids':'⿰木噐','reading':'khí',
 'source_positions':[{'nom_pdf_page':169,'column':3,'position':11},{'nom_pdf_page':170,'column':10,'position':19}],
 'primary_references':['https://nomfoundation.org/nom-tools/Tu-Dien-Chu-Nom-Dan_Giai?nom=%F0%B1%A4%AF&radicalNum=75&strokeCt=15&uiLang=en','https://www.unicode.org/charts/PDF/Unicode-16.0/U160-31350.pdf'],
 'reference_access_note':'Foundation full page fetch returned cache miss; indexed primary-source text supplies 木⿰噐/khí and an example. Encoding source VN-F0CEF is listed in Unicode charts. Local SimSunExtG comparison and the actual PDF images determine the manuscript glyph.',
 'not_independent_gold':True}
(HERE/'glyph_3192f_reference.json').write_text(json.dumps(reference,ensure_ascii=False,indent=2),encoding='utf-8')
print('Corrected complete 木+噐 glyph in two spans; one glyph remains unresolved on Nôm 170.')

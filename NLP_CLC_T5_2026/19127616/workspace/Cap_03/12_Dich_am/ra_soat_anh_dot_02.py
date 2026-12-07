"""Apply explicit image-reading decisions, retaining before/after and image hashes.

This batch is not a whole-book OCR or label approval. Existing unreviewed Nôm
characters remain unresolved. It must never rebuild from the immutable baseline.
"""
import copy, hashlib, json
from pathlib import Path

P = Path(__file__).resolve().parent
W = P.parents[1]
D = W / 'Sua_v2_20261206'
O = D / '05_ra_soat_anh'

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def save(p, value):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')

def main():
    journal = O / 'dot_02.json'
    if journal.exists():
        raise SystemExit('Batch already applied; inspect dot_02.json rather than replaying it.')
    target = D / 'working_candidates.json'
    original_bytes = target.read_bytes()
    rows = read(target)
    original = copy.deepcopy(rows)
    by = {r['id']: r for r in rows}
    actions = []

    def edit(key, field, value, reason, scope='partial'):
        r = by[key]
        before = r[field]
        assert before != value, (key, field)
        r[field] = value
        r['v26_review_batch'] = 'dot_02'
        r['v26_review_scope'] = scope
        # Reviewing a boundary or a few glyphs cannot approve the rest of a row.
        r['resolved_source_labels'] = False
        actions.append(dict(operation='edit', id=key, field=field,
                            before=before, after=value, reason=reason))

    # 326: the title and two italic subtitle sentences are distinct units.
    r = by['Cap03.326.1']
    old = copy.deepcopy(r)
    marker = '固親喲'
    assert r['han'].count(marker) == 1
    body_h = r['han'][r['han'].index(marker):]
    body_v = r['viet'][r['viet'].index('Có nhiều kẻ'):]
    units = [
        ('TIEUDE', '段次台𨒒𠃩', 'ĐOẠN THỨ HAI MƯƠI CHÍN'),
        ('PHUDE_01', '吶𧗱仍斫魔鬼排達濫垠阻仍几別𢜝罪磊命麻固意悶除改',
         'Nói về những chước ma quỷ bày đặt làm ngăn trở những kẻ biết sợ tội lỗi mình mà có ý muốn chừa cải.'),
        ('PHUDE_02', '吏割義罷塊麻事吝仍几𱍸㐌約泑時常𠚟無益',
         'Lại cắt nghĩa bởi đâu mà sự lành những kẻ ấy đã ước ao thì thường ra vô ích.'),
        ('NOIDUNG', body_h, body_v),
    ]
    replacements = []
    for suffix, h, v in units:
        x = copy.deepcopy(old)
        x.update(id=old['id'] + '_' + suffix, han=h, viet=v,
                 boundary_source_ids=[old['id']], v26_review_batch='dot_02',
                 v26_review_scope='title/subtitle source reading; body Nôm remains unresolved',
                 resolved_source_labels=False)
        x['character_review_pending'] = (
            ['Confirm exact historical ra glyph against an additional dictionary/font']
            if suffix == 'PHUDE_02' else []
        )
        replacements.append(x)
    i = rows.index(r)
    rows[i:i+1] = replacements
    actions.append(dict(operation='restore_and_split', source_id=old['id'],
                        before=dict(han=old['han'], viet=old['viet']),
                        after=[dict(id=x['id'], han=x['han'], viet=x['viet']) for x in replacements],
                        reason='Read PDF326/7: separate heading, both italic subtitle sentences, and body; replace mangled title/subtitle OCR.'))

    # Missing phrase occupies the lower part of Nôm column7 and upper column8.
    edit('Cap03.326.3', 'han',
         '𱍸𦉼斫魔鬼排達麻固饒𠊚㐌默沛斫𱍸初𫢩吧恒𣈜群固饒几拱默沛奴如丕女',
         'Read the two source columns, comparing historical glyph forms to NomNaTong; restore the entire phrase instead of keeping the ten-character OCR fragment.')
    by['Cap03.326.3']['character_review_pending'] = [
        'Final glyph/dictionary adjudication remains separate from visual transcription.'
    ]
    # Running book title/page number is outside the body border/reading stream.
    r = by['Cap03.326.4']
    suffix = '」打器霧靈一百卉一'
    assert r['han'].endswith(suffix)
    edit(r['id'], 'han', r['han'][:-len(suffix)],
         'Exclude running title and page number recognized from the outer margin.')

    # Quốc ngữ corrections on the four pages opened in this batch.
    edit('Cap03.325.1', 'viet', 'việc rỗi linh hồn mình mà chớ.',
         'PDF8 first line: restore diacritics in rỗi and hồn.', 'Quốc ngữ only')
    r = by['Cap03.325.3']
    assert 'hồn ru 2' in r['viet']
    edit(r['id'], 'viet', r['viet'].replace('hồn ru 2', 'hồn ru ?'),
         'PDF8: the mark after ru is a question mark, not digit2.', 'Quốc ngữ only')
    edit('Cap03.277.1', 'viet', by['Cap03.277.1']['viet'].replace('bông chốc', 'bỗng chốc'),
         'PDF56 first line reads bỗng chốc.', 'Quốc ngữ only')
    edit('Cap03.276.5', 'viet', by['Cap03.276.5']['viet'].replace('kề ấy', 'kẻ ấy'),
         'PDF57 line8: kẻ ấy.', 'Quốc ngữ only')
    r = by['Cap03.276.8']
    assert r['viet'].endswith(' ^>=')
    edit(r['id'], 'viet', r['viet'][:-len(' ^>=')].rstrip(),
         'PDF57 ends at nữa.; remove OCR from the decoration/bleed-through below.', 'Quốc ngữ only')

    # A misplaced first word belongs to the previous sentence on the same page.
    a, b = by['Cap03.277.6'], by['Cap03.277.7']
    assert a['viet'].endswith('thể .') and b['viet'].startswith('ấy. ')
    assert b['han'].startswith('藤')
    edit(a['id'], 'viet', a['viet'][:-len('thể .')] + 'thể ấy.',
         'PDF56: thể ấy closes this sentence; the former period after thể was spurious.')
    edit(a['id'], 'han', a['han'] + '𱍸',
         'Move the first glyph of the next record to complete thể ấy; resolve the source ấy glyph rather than the OCR 藤.')
    edit(b['id'], 'viet', b['viet'][len('ấy. '):], 'Move ấy. to the preceding sentence.')
    edit(b['id'], 'han', b['han'][1:], 'Move the source ấy glyph to the preceding sentence.')

    # 277->276 / QN56->57: a continuous sentence, not a new sentence at Trời.
    ghost, tail = by['Cap03.276.1'], by['Cap03.276.2']
    assert ghost['han'] == '至' and ghost['viet'] == 'II... \\N„Ð<IÊKUe 7/7.'
    assert b['viet'].endswith("Chúa '")
    new_tail_h = '至共𠳐蹺聖意𠊚㐌悶濫丕女'
    new_tail_v = 'Trời cùng vâng theo Thánh ý Người đã muốn làm vậy nữa.'
    before_merge = [copy.deepcopy(x) for x in [b, ghost, tail]]
    b['source_page_text'] = dict(
        han={'277': b['han'], '276': new_tail_h},
        viet={'56': b['viet'][:-2].rstrip(), '57': new_tail_v})
    b['han'] += new_tail_h
    b['viet'] = b['viet'][:-2].rstrip() + ' ' + new_tail_v
    for side in ['han', 'viet']:
        b['source_pages'][side] = list(dict.fromkeys(b['source_pages'][side] + tail['source_pages'][side]))
        b['images'][side] = list(dict.fromkeys(b['images'][side] + tail['images'][side]))
    b['boundary_source_ids'] = [x['id'] for x in before_merge]
    rows.remove(ghost)
    rows.remove(tail)
    actions.append(dict(operation='cross_page_merge_and_remove_ghost',
                        sources=[x['id'] for x in before_merge],
                        before=[dict(id=x['id'], han=x['han'], viet=x['viet']) for x in before_merge],
                        after=dict(id=b['id'], han=b['han'], viet=b['viet']),
                        reason='Read both page pairs: Chúa / Trời is one sentence. Preserve 至, repair the actual Nôm continuation, remove only false header OCR and spurious colon/apostrophe.'))

    assert len({x['id'] for x in rows}) == len(rows)
    assert all(r['han'].strip() and r['viet'].strip() for r in rows)
    # None of this batch changes Cap1/Cap2.
    for cap in ['Cap_01', 'Cap_02']:
        assert [x for x in rows if x['cap'] == cap] == [x for x in original if x['cap'] == cap]
    sources = []
    for page in [326, 325, 277, 276, 7, 8, 56, 57]:
        p = W / f'Cap_03/01_OCR/imgFromPdf/{page-1:03}.png'
        sources.append(dict(pdf_page=page, path=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    # Keep a recoverable exact input and complete decisions before touching input.
    (O / 'working_candidates_truoc_dot_02.json').write_bytes(original_bytes)
    save(journal, dict(reviewer='AI_DIRECT_IMAGE_REVIEW',
                       full_book_or_label_approval=False, source_images_opened=sources,
                       input_sha256=hashlib.sha256(original_bytes).hexdigest(),
                       before_rows=len(original), after_rows=len(rows), actions=actions,
                       remaining='Many Nôm body strings and all final character labels remain unapproved.'))
    save(target, rows)
    print(json.dumps(dict(actions=len(actions), rows=len(rows), cap03_rows=sum(x['cap']=='Cap_03' for x in rows)), ensure_ascii=False))

if __name__ == '__main__':
    main()

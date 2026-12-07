"""Build draft sentence pairs using the supplied dictionary and MED alignment.

OCR punctuation in Nôm is sparse. We first align each mapped page's character
stream to Quốc ngữ syllables, then project complete Quốc ngữ sentence boundaries
onto that edit path. All cleaned characters remain in the proposed output.
"""
import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

from ocr_nom_align.config import NomAlignConfig
from ocr_nom_align.diff import classify, pair_cost
from ocr_nom_align.lev import edit_script
from ocr_nom_align.readings import ReadingTable
from ocr_nom_align.rows import fill_text_diff
from ocr_nom_align.align import Row
from ocr_nom_align.suggest import SimilarTable, Suggester
from ocr_nom_align.tableio import write_csv, read_csv
from ocr_nom_align.tokens import is_nom_char, nom_tokens, vi_tokens
from ocr_nom_align.validate import similarity

HERE = Path(__file__).resolve().parent


def clean_page(side, number, exclusions):
    path = HERE / '01_OCR/ocr_tho' / side / f'{number - 1:03}.json'
    page = json.loads(path.read_text(encoding='utf-8'))
    boxes = []
    for box in page['boxes']:
        text = unicodedata.normalize('NFC', box['transcription'])
        if side == 'NOM':
            han = sum(is_nom_char(c) for c in text)
            letters = sum(c.isalnum() for c in text)
            if han < 4 or han / max(1, letters) < .6:
                exclusions.append({'pdf_page': number, 'side': side, 'reason': 'Dòng ngắn hoặc chủ yếu ký tự rác từ khung kẻ, cần rà ảnh.', **box})
                continue
            cleaned = ''.join(c for c in text if is_nom_char(c) or c in '。，、；：！？「」『』（）[]MASK')
        else:
            cleaned = ' '.join(text.split())
        if cleaned:
            boxes.append({**box, 'transcription': cleaned})
    text = ('' if side == 'NOM' else ' ').join(b['transcription'] for b in boxes)
    return text, boxes


def boundaries(viet, minimum=6):
    """Keep short headings with the next sentence and never cut inside a bracket."""
    depth, result, last = 0, [], 0
    for i, character in enumerate(viet):
        if character in '([':
            depth += 1
        elif character in ')]':
            depth = max(0, depth - 1)
        elif character in '.!?' and depth == 0:
            if i + 1 < len(viet) and viet[i + 1] in '.!?':
                continue
            if len(vi_tokens(viet[last:i + 1])) >= minimum:
                result.append(i + 1)
                last = i + 1
    if not result or result[-1] != len(viet):
        result.append(len(viet))
    if len(result) > 1 and len(vi_tokens(viet[result[-2]:])) < minimum:
        result.pop(-2)
    return result


def project(han, viet, table, cfg):
    nt, vt = nom_tokens(han), vi_tokens(viet)
    if not nt or not vt:
        raise ValueError('Trang không còn chữ sau làm sạch, cần rà OCR trước khi dóng hàng.')
    _, operations = edit_script(nt, vt, lambda a, b: pair_cost(classify(a, b, table), cfg), cfg.gap_cost)
    # After each consumed Vietnamese syllable, record the consumed Nom prefix.
    consumed, projected = 0, {}
    for _, i, j in operations:
        if i is not None:
            consumed = max(consumed, nt[i].end)
        if j is not None:
            projected[j] = consumed
    pairs = []
    hstart = vstart = 0
    for vend in boundaries(viet):
        token_index = max((j for j, token in enumerate(vt) if token.end <= vend), default=-1)
        hend = len(han) if vend == len(viet) else projected.get(token_index, hstart)
        if hend <= hstart:
            continue
        pairs.append((han[hstart:hend], viet[vstart:vend]))
        hstart, vstart = hend, vend
    if hstart < len(han) or vstart < len(viet):
        if not pairs:
            pairs.append((han, viet))
        else:
            h, v = pairs[-1]
            pairs[-1] = (h + han[hstart:], v + viet[vstart:])
    assert ''.join(h for h, _ in pairs) == han
    assert ''.join(v for _, v in pairs) == viet
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=158, help='Number of mapped pages to process')
    args = parser.parse_args()
    folder = HERE / '04_Dong_hang'
    folder.mkdir(exist_ok=True)
    table = ReadingTable.from_paths([HERE / '02_Doi_chieu/dict/nom_readings.json'])
    cfg = NomAlignConfig(mode='phonetic')
    suggest = Suggester(table, SimilarTable.load(HERE / '02_Doi_chieu/dict/similar.csv'))
    proposed, links, exclusions, page_stats = [], [], [], []
    labels = {'NOM': [], 'VIET': []}
    clean_text = {'NOM': [], 'VIET': []}
    for vi_page in range(7, min(165, 7 + args.limit)):
        nom_page = 333 - vi_page
        han, hb = clean_page('NOM', nom_page, exclusions)
        viet, vb = clean_page('VIET', vi_page, exclusions)
        for side, number, boxes, text in [('NOM', nom_page, hb, han), ('VIET', vi_page, vb, viet)]:
            labels[side].append(f'Cap03.{number:03}.jpg\t' + json.dumps(boxes, ensure_ascii=False))
            clean_text[side].append(text)
        pairs = project(han, viet, table, cfg)
        page_stats.append({'nom_pdf': nom_page, 'viet_pdf': vi_page, 'pairs': len(pairs), 'nom_chars': len(han), 'viet_syllables': len(vi_tokens(viet))})
        for index, (h, v) in enumerate(pairs, 1):
            img = f'Cap03.{nom_page:03}.jpg'
            sid = f'Cap03.{nom_page:03}.{index}'
            # Original strings remain intact in the trace. Tool CSV has a single line per cell.
            proposed.append(Row(img, sid, h, v.strip(), None, '1-1'))
            links.append({'ID': sid, 'Nom_PDF': nom_page, 'Viet_PDF': vi_page,
                          'HanNom': h, 'DichAm': v.strip(), 'Bbox': hb, 'Viet_Bbox': vb,
                          'BBox_Scope': 'Toàn trang nguồn. Chưa xác định bbox riêng của câu.',
                          'status': 'NHAP_CHUA_RA_ANH'})
        print(f'QN {vi_page} / NOM {nom_page}: {len(pairs)} pairs', flush=True)
    rows, report = fill_text_diff(proposed, table, cfg, suggester=suggest)
    output = folder / 'Cap_03.csv'
    write_csv(rows, output)
    stats = similarity(read_csv(output))
    for row, link in zip(rows, links):
        link['text_diff'] = row.text_diff
    for side in labels:
        (HERE / '03_Text_sach' / f'{side}_Label.txt').write_text('\n'.join(labels[side]) + '\n', encoding='utf-8')
        (HERE / '03_Text_sach' / f'{side}.txt').write_text('\n'.join(clean_text[side]) + '\n', encoding='utf-8')
    report.update({'status': 'NHAP_CHUA_RA_ANH', 'source': 'Sách Dạy Về Sự Đánh Giặc Thiêng Liêng, tập 2',
                   'page_pairs': len(page_stats), 'output_pairs': len(rows), 'dictionary_chars': len(table),
                   'statistics': stats, 'pages': page_stats, 'excluded_ocr_lines': len(exclusions),
                   'segmentation': 'Dóng MED theo âm trên từng cặp trang, chiếu ranh giới câu Quốc ngữ sang Nôm. Cần rà câu vắt trang và OCR.'})
    (folder / 'Cap_03_align_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    (folder / 'Cap_03_parallel.json').write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding='utf-8')
    (HERE / '05_Ra_loi/ocr_lines_can_ra.json').write_text(json.dumps(exclusions, ensure_ascii=False, indent=2), encoding='utf-8')
    with (folder / 'Cap_03_parallel.tsv').open('w', encoding='utf-8', newline='') as stream:
        for row in rows:
            assert '\t' not in row.ch_txt + row.vi_txt and '\n' not in row.ch_txt + row.vi_txt
            stream.write(f'{row.ch_txt}\t{row.vi_txt}\n')
    print(json.dumps({'pairs': len(rows), 'pages': len(page_stats), 'stats': stats}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

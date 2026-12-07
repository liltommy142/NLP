"""Prepare Cap_03 images, dictionaries and ordered PPOCRLabel OCR inputs."""
import argparse
import csv
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
SOURCE = next((WORKSPACE / '00_Dau_vao/PDF/Cap_03_Han_Nom').glob('*.pdf'))
DICT_SOURCE = Path('D:/Study/NLP/NLP/Reference/Tools/NomChar_Align')


def dictionaries():
    folder = HERE / '02_Doi_chieu/dict'
    folder.mkdir(parents=True, exist_ok=True)
    qn = json.loads((DICT_SOURCE / 'QN2Nom_cleaned.json').read_text(encoding='utf-8-sig'))
    inverted = {}
    for reading, characters in qn.items():
        for character in characters:
            if len(character) == 1:
                inverted.setdefault(character, set()).add(reading)
    with (folder / 'nom_readings.json').open('w', encoding='utf-8') as stream:
        json.dump({c: sorted(v) for c, v in sorted(inverted.items())}, stream, ensure_ascii=False, indent=2)
    (folder / 'similar.json').write_bytes((DICT_SOURCE / 'similar.json').read_bytes())
    similar = json.loads((DICT_SOURCE / 'similar.json').read_text(encoding='utf-8-sig'))
    with (folder / 'similar.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['Input Character', 'Top 20 Similar Characters'])
        for character, candidates in similar.items():
            writer.writerow([character, repr(candidates)])
    (folder / 'nguon.json').write_text(json.dumps({
        'source': str(DICT_SOURCE), 'source_readings': len(qn), 'characters': len(inverted),
        'conversion': 'Đảo Quốc ngữ -> tập chữ Nôm thành chữ Nôm -> tập âm, giữ dấu thanh và mã chữ.'
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Dictionary', len(inverted), 'characters', flush=True)


def render():
    from PIL import Image
    import pypdfium2 as pdfium
    document = pdfium.PdfDocument(SOURCE)
    folder = HERE / '01_OCR/imgFromPdf'
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for number in range(1, len(document) + 1):
        target = folder / f'{number - 1:03}.png'
        if not target.exists():
            document[number - 1].render(scale=1.8).to_pil().convert('L').save(target)
        side = 'VIET' if 7 <= number <= 164 else ('NOM' if 169 <= number <= 326 else 'PHU')
        if side != 'PHU':
            aliases = HERE / '01_OCR/images_for_tool'
            aliases.mkdir(exist_ok=True)
            alias = aliases / f'Cap03.{number:03}.jpg'
            if not alias.exists():
                with Image.open(target) as source_image:
                    source_image.save(alias, quality=95)
        manifest.append({'pdf_page': number, 'image': target.name, 'side': side})
        if number % 25 == 0:
            print('Rendered', number, flush=True)
    (HERE / '00_Pham_vi/manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    mapping = {'pairs': [{'ch': [f'Cap03.{333 - n:03}.jpg'], 'vi': [f'Cap03.{n:03}.jpg'],
                          'note': 'Mốc số trang in trong ngoặc của Quốc ngữ tương ứng số trang Nôm.'}
                         for n in range(7, 165)]}
    (HERE / '02_Doi_chieu/Cap03_image_map.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Images', len(manifest), 'mapped pairs', len(mapping['pairs']), flush=True)


def ocr_page(task):
    from PIL import Image
    from tesserocr import PyTessBaseAPI, PSM, RIL, iterate_level
    side, number = task
    target = HERE / '01_OCR/ocr_tho' / side / f'{number - 1:03}.json'
    if target.exists():
        cached = json.loads(target.read_text(encoding='utf-8'))
        if side == 'VIET' or cached.get('preprocess_version') == 3:
            return side, number, 'cached'
    language = 'vie' if side == 'VIET' else 'chi_tra_vert'
    mode = PSM.AUTO if side == 'VIET' else PSM.SINGLE_BLOCK_VERT_TEXT
    with Image.open(HERE / '01_OCR/imgFromPdf' / f'{number - 1:03}.png') as image:
        width, height = image.size
        # Remove running page numbers and marginal frame from the OCR input.
        box = (int(width * .075), int(height * .11), int(width * .89), int(height * .93))
        crop = image.crop(box)
        if side == 'NOM':
            import cv2
            import numpy as np
            pixels = np.array(crop)
            ink = cv2.threshold(pixels, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
            vertical = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(60, crop.height // 4))))
            horizontal = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(80, crop.width // 3), 1)))
            rules = cv2.dilate(vertical | horizontal, np.ones((2, 2), dtype=np.uint8))
            pixels[rules > 0] = 255
            crop = Image.fromarray(pixels)
        with PyTessBaseAPI(path=str(WORKSPACE / '.cache/tessdata'), lang=language, psm=mode) as api:
            api.SetImage(crop)
            api.Recognize()
            iterator = api.GetIterator()
            lines = []
            if iterator is not None:
                for line in iterate_level(iterator, RIL.TEXTLINE):
                    text = (line.GetUTF8Text(RIL.TEXTLINE) or '').strip()
                    bounds = line.BoundingBox(RIL.TEXTLINE)
                    if text and bounds:
                        x0, y0, x1, y1 = bounds
                        lines.append({'transcription': text, 'confidence': line.Confidence(RIL.TEXTLINE) / 100,
                                      'points': [[x0 + box[0], y0 + box[1]], [x1 + box[0], y0 + box[1]],
                                                 [x1 + box[0], y1 + box[1]], [x0 + box[0], y1 + box[1]]],
                                      'difficult': False})
    if side == 'NOM':
        lines.sort(key=lambda line: (-sum(p[0] for p in line['points']) / 4, line['points'][0][1]))
    else:
        lines.sort(key=lambda line: (line['points'][0][1], line['points'][0][0]))
    target.write_text(json.dumps({'pdf_page': number, 'side': side, 'engine': 'tesseract', 'preprocess_version': 3,
                                 'status': 'OCR_THO_CHUA_RA_ANH', 'boxes': lines}, ensure_ascii=False, indent=2), encoding='utf-8')
    return side, number, len(lines)


def assemble():
    for side in ['NOM', 'VIET']:
        folder = HERE / '01_OCR/ocr_tho' / side
        files = sorted(folder.glob('*.json'), reverse=side == 'NOM')
        labels, texts = [], []
        for file in files:
            data = json.loads(file.read_text(encoding='utf-8'))
            labels.append(f"Cap03.{data['pdf_page']:03}.jpg\t" + json.dumps(data['boxes'], ensure_ascii=False))
            texts.extend(b['transcription'] for b in data['boxes'])
            texts.append('---')
        (folder / 'Label.txt').write_text('\n'.join(labels) + '\n', encoding='utf-8')
        (HERE / '03_Text_sach' / f'{side}_ocr_nhap.txt').write_text('\n'.join(texts), encoding='utf-8')
        print(side, len(files), 'pages assembled', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'ocr', 'assemble'])
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    for folder in ['00_Pham_vi', '01_OCR/ocr_tho/VIET', '01_OCR/ocr_tho/NOM', '02_Doi_chieu', '03_Text_sach', '04_Dong_hang', '05_Ra_loi']:
        (HERE / folder).mkdir(parents=True, exist_ok=True)
    if args.command == 'prepare':
        dictionaries()
        render()
    elif args.command == 'ocr':
        os.environ['OMP_THREAD_LIMIT'] = '1'
        tasks = [('VIET', n) for n in range(7, 165)] + [('NOM', n) for n in range(326, 168, -1)]
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            for index, result in enumerate(executor.map(ocr_page, tasks), 1):
                if index % 10 == 0 or index == len(tasks):
                    print(index, '/', len(tasks), result, flush=True)
        assemble()
    else:
        assemble()


if __name__ == '__main__':
    main()

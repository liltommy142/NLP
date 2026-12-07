"""Verify draft integrity and retain the tool's submission-gate findings."""
import json
import subprocess
import sys
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
rows = json.loads((ROOT / '04_Dong_hang/Cap_03_parallel.json').read_text(encoding='utf-8'))
assert len(rows) == len({r['ID'] for r in rows}) == 1037
book = load_workbook(ROOT / '04_Dong_hang/Cap_03_parallel.xlsx', read_only=True, data_only=True)
actual = list(book['DONG_HANG'].iter_rows(min_row=2, values_only=True))
assert len(actual) == len(rows)
for expected, values in zip(rows, actual):
    assert tuple(values[:5]) == (expected['HanNom'], expected['DichAm'], expected['ID'], expected['Nom_PDF'], expected['Viet_PDF'])
    assert expected['Nom_PDF'] + expected['Viet_PDF'] == 333
    assert values[0] and values[1]
book.close()
tsv = (ROOT / '04_Dong_hang/Cap_03_parallel.tsv').read_text(encoding='utf-8').splitlines()
assert len(tsv) == len(rows)
assert all(line.split('\t') == [row['HanNom'], row['DichAm']] for line, row in zip(tsv, rows))
assert len(list((ROOT / '01_OCR/imgFromPdf').glob('*.png'))) == 341
assert len(list((ROOT / '01_OCR/images_for_tool').glob('*.jpg'))) == 316
csv = str(ROOT / '04_Dong_hang/Cap_03.csv')
checks = {}
for name, args in [('check', ['check', csv]), ('check_diff', ['check-diff', csv]), ('submission_gate', ['check-diff', csv, '--final'])]:
    result = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'ocr_nom_align', *args], capture_output=True, encoding='utf-8')
    log = result.stdout + result.stderr
    (ROOT / f'05_Ra_loi/{name}.log').write_text(log, encoding='utf-8')
    checks[name] = {'exit_code': result.returncode, 'warnings': log.count('[warning]'), 'errors': log.count('[error]')}
assert checks['check']['exit_code'] == 0
assert checks['check_diff']['exit_code'] == 0
assert checks['submission_gate']['exit_code'] != 0, 'Unreviewed draft must not pass final gate.'
report = {'status': 'NHAP_CHUA_RA_ANH', 'rows': len(rows), 'mapped_pages': len({r['Viet_PDF'] for r in rows}),
          'xlsx_json_tsv_equal': True, 'unique_ids': True, 'nonempty_parallel_text': True,
          'images': 341, 'tool_images': 316, 'checks': checks,
          'limitation': 'Integrity checks pass; OCR and alignment accuracy still require image review. Final submission gate intentionally remains failed.'}
(ROOT / '05_Ra_loi/verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))

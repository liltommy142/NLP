"""One-time safe reorganization; preserve working data and evidence."""
from pathlib import Path
import shutil, json, hashlib, ast

W = Path(__file__).resolve().parent
R = W.parent
ARCH = W/'99_Luu_tru'
INPUT = W/'00_Dau_vao'
assert R == Path('D:/Study/NLP/NLP_CLC_T5_2026/19127616')
events = []

def move(src, dst):
    src, dst = src.resolve(), dst.resolve()
    assert src.is_relative_to(R) and dst.is_relative_to(R)
    if not src.exists(): return
    assert not dst.exists(), dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)
    events.append({'from': str(src.relative_to(R)), 'to': str(dst.relative_to(R))})

# Check originals byte-for-byte after moving, without printing contents.
sources = [p for d in ['Cap_01','Cap_02','Cap_03_Han_Nom'] for p in (R/d).glob('*.pdf')]
hashes = {str(p.relative_to(R)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
for name in ['Cap_01','Cap_02','Cap_03_Han_Nom']:
    move(R/name, INPUT/'PDF'/name)
for name in ['Hướng dẫn dóng hàng - dịch âm.docx','Hướng dẫn sử dụng công cụ.pdf','tools.zip']:
    move(R/name, INPUT/'Huong_dan_va_tools'/name)
move(R/'Nop_bai', ARCH/'Nop_bai_cu')
for name in ['_backup_submission','_luu_tru_20261114_214644','Hoan_thien_CV16','outputs']:
    move(W/name, ARCH/name.lstrip('_'))

# Update executable source locations; historical evidence is immutable.
edits = {
 W/'dong_goi_nop.py': [("BASE.parent/'Cap_", "BASE/'00_Dau_vao/PDF/Cap_")],
 W/'Cap_03/chuan_bi.py': [("WORKSPACE.parent / 'Cap_03_Han_Nom'", "WORKSPACE / '00_Dau_vao/PDF/Cap_03_Han_Nom'")],
}
for cap in ['Cap_01','Cap_02']:
    edits[W/cap/'01_OCR/tach_anh_pdf.py'] = [(f'HERE.parents[2] / "{cap}"', f'HERE.parents[1] / "00_Dau_vao" / "PDF" / "{cap}"')]
for path, replacements in edits.items():
    text = path.read_text(encoding='utf-8')
    original = text
    for old, new in replacements:
        assert old in text, (path, old)
        text = text.replace(old, new)
    ast.parse(text)
    backup = ARCH/'Code_truoc_sap_xep'/path.relative_to(W)
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text(original, encoding='utf-8')
    path.write_text(text, encoding='utf-8')

# Only disposable bytecode caches are removed, never environments, OCR or evidence.
cache = W/'__pycache__'
if cache.exists():
    assert cache.resolve().is_relative_to(W)
    shutil.rmtree(cache)
    events.append({'deleted': 'workspace/__pycache__', 'reason':'regenerable Python bytecode'})
for old, digest in hashes.items():
    target = INPUT/'PDF'/old
    assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
assert {p.name for p in R.iterdir()} == {'workspace','submission'}
log = {'moves': events, 'source_pdf_sha256': hashes, 'source_hashes_verified':True,
       'root_folders':['workspace','submission'], 'zip_created':False}
(W/'sap_xep_manifest.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'moves':len(events),'source_pdfs_verified':len(hashes),'root_ok':True},ensure_ascii=False))

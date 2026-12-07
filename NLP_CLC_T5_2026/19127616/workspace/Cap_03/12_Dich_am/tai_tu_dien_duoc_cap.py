"""Download only the dictionary explicitly linked by the supplied DOCX."""
import hashlib,json,urllib.request,zipfile
from pathlib import Path
P=Path(__file__).resolve().parent;D=P/'tu_dien_duoc_cap';D.mkdir(exist_ok=True)
url='https://drive.usercontent.google.com/download?id=1LxObNhBszuq7elJtu8p4olpdZaJVrt-C&export=download&confirm=t'
dest=D/'dict.zip'
if not dest.exists():
    with urllib.request.urlopen(url,timeout=60) as response,dest.with_suffix('.part').open('wb') as f:
        count=0
        while chunk:=response.read(1024*1024):
            count+=len(chunk);assert count<300*1024*1024,'Unexpected dictionary download size.';f.write(chunk)
    dest.with_suffix('.part').replace(dest)
assert zipfile.is_zipfile(dest),'Download is not a ZIP; do not treat a login/HTML page as a dictionary.'
with zipfile.ZipFile(dest) as z:
    items=z.namelist();print(json.dumps({'bytes':dest.stat().st_size,'files':items},ensure_ascii=False))
(D/'nguon.json').write_text(json.dumps({'url':url,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'files':items},ensure_ascii=False,indent=2),encoding='utf8')

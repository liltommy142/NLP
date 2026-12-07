"""Download the guide's public reference tool; never execute downloaded code here."""
import hashlib,json,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
DEST=P/'SN-QN-alignment';DEST.mkdir(exist_ok=True)
BASE='https://api.github.com/repos/VongHaiYen11/SN-QN-alignment'
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'CV16-reproducible-research'})
    return urllib.request.urlopen(req,timeout=45).read()
sha=json.loads(get(BASE+'/commits/main'))['sha']
tree=json.loads(get(BASE+'/git/trees/'+sha+'?recursive=1'))['tree']
files=[]
for item in tree:
    name=item['path']
    if item['type']!='blob' or not (name in ['align_texts.py','README.md','requirements.txt'] or name.startswith('configs/') and name.endswith('.yaml') or name.startswith('data/') and name.endswith('.csv')):continue
    target=(DEST/name).resolve();assert target.is_relative_to(DEST.resolve())
    content=get('https://raw.githubusercontent.com/VongHaiYen11/SN-QN-alignment/'+sha+'/'+name)
    target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content)
    files.append({'path':name,'sha256':hashlib.sha256(content).hexdigest()})
(DEST/'download_manifest.json').write_text(json.dumps({'repository':BASE,'commit':sha,'files':files},indent=2),encoding='utf8')
print(json.dumps({'commit':sha,'downloaded':len(files),'destination':str(DEST)}))

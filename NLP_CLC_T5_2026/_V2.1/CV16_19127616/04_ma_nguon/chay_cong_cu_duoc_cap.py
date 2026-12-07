"""Run pinned reference tool; proposed replacements NEVER update source or Label."""
import importlib.util,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('reference_aligner',P/'SN-QN-alignment/align_texts.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# Upstream uses a set intersection then takes matches[0]. Preserve ranked dictionary
# order instead, as required by the teacher's guide; the vendor file stays unmodified.
def ordered_similar(c,v,t,s):
    allowed=set(t.get(v.strip().lower(),[]))
    for candidate in s.get(c,[c]):
        if candidate in allowed:return True,candidate
    return False,None
m.is_similarity_compatible=ordered_similar
config=m.load_config(sys.argv[1]);out=Path(config['output']['directory']);out.mkdir(parents=True,exist_ok=True)
calls=[];original=m.levenshtein_align
def capture(*args,**kw):
    a,b,info=original(*args,**kw)
    calls.append(dict(input_nom=args[0],input_vi=args[1],aligned_nom=a,aligned_vi=b,states=info))
    return a,b,info
m.levenshtein_align=capture;m.process_alignment(config)
(out/'positions.json').write_text(json.dumps(calls,ensure_ascii=False,indent=2),encoding='utf8')
(out/'NOT_FINAL.txt').write_text('Reference-tool diagnostic only. Similarity replacements are proposals, not image-approved source changes. No Label or original _v2 file was modified. This match rate is not the v2.6 acceptance score.\n',encoding='utf8')
print('Reference alignment saved; source and Label remain unchanged.')

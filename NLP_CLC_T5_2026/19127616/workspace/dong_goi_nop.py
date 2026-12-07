"""Assemble a portable, versioned CV16 submission snapshot; never assert quality from formatting."""
import argparse
import csv
import hashlib
import json
import math
import random
import re
import shutil
import zipfile
from collections import Counter
from pathlib import Path
from PIL import Image,ImageDraw
BASE=Path(__file__).resolve().parent
OUT=BASE.parent/'submission/CV16_19127616'
BUILD=BASE/'Nop_bai_tool'

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')

def image_path(row,side,page):
    kind=('NOM' if row['cap']=='Cap_03' else 'HAN') if side=='han' else 'VIET'
    return Path('04_anh_nguon')/row['cap']/kind/f'{page:03}.jpg'

def prepare():
    rows=json.loads((BASE/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
    BUILD.mkdir(exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    for folder in ['01_nguon','02_du_lieu','03_kiem_tra','04_anh_nguon','05_ma_nguon','06_thu_nghiem_ocr']:(OUT/folder).mkdir(exist_ok=True)
    snapshots=BASE/'outputs/cv16_cai_tien_20261129'
    shutil.copy2(snapshots/'Tong_hop_Tach_y.xlsx',OUT/'02_du_lieu/Tong_hop.xlsx')
    images={};sample=[]
    for cap in ['Cap_01','Cap_02','Cap_03']:
        selected=[r for r in rows if r['cap']==cap]
        folder=OUT/'02_du_lieu'/cap;folder.mkdir(exist_ok=True)
        shutil.copy2(snapshots/f'{cap}_Tach_y.xlsx',folder/f'{cap}.xlsx')
        with (folder/f'{cap}.tsv').open('w',encoding='utf-8',newline='') as stream:
            writer=csv.writer(stream,delimiter='\t',lineterminator='\n');writer.writerow(['Pair_ID','Chinese','Vietnamese','OMISSION','ADDITION','MISSING','Alignment_Type','Punct_Anchor_Match','Label_Target','OCR_Conf_Min','Note'])
            from openpyxl import load_workbook
            book=load_workbook(folder/f'{cap}.xlsx',read_only=True,data_only=True)
            for r in book['Alignment_Dataset'].iter_rows(min_row=3,max_col=11,values_only=True):writer.writerow(['' if v is None else v for v in r])
            book.close()
        for key,name in [('han','han.txt'),('viet','viet.txt')]:
            # Plain text views use one physical line per pair; the master TSV/XLSX
            # preserve the original line breaks in three quoted-poetry cells.
            (folder/name).write_text('\n'.join(' '.join(r[key].split()) for r in selected)+'\n',encoding='utf-8')
        with (folder/'truy_vet.tsv').open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.writer(stream,delimiter='\t');writer.writerow(['Pair_ID','Parent_ID','Part','Parts','Han_PDF','Viet_PDF','Han_Images','Viet_Images','Status','Source_Flags','Source_Label','Score_Type','Score','Note_day_du'])
            for r in selected:
                paths={}
                for side in ['han','viet']:
                    paths[side]=[image_path(r,side,n).as_posix() for n in r['source_pages'][side]]
                    for n,source in zip(r['source_pages'][side],r['images'][side],strict=True):images[image_path(r,side,n)]=source
                writer.writerow([r['id'],r['parent_id'],r['part'],r['parts'],','.join(map(str,r['source_pages']['han'])),','.join(map(str,r['source_pages']['viet'])),
                    ';'.join(paths['han']),';'.join(paths['viet']),r['status'],json.dumps(r.get('original_flags',r['flags'])),r.get('original_label',r['label']),r['score_type'],r['score'],r['note']+' '+r['split_reason']])
        take=min(len(selected),max(30,math.ceil(.1*len(selected))))
        indices=sorted(random.Random(2026).sample(range(len(selected)),take))
        for ordinal,i in enumerate(indices,1):
            r=selected[i]
            sample.append({'cap':cap,'stt':ordinal,'id':r['id'],'excel_row':i+3,'han':r['han'],'viet':r['viet'],
                'pages':r['source_pages'],'image_scope':'Toàn trang nguồn; chưa phải bbox riêng của câu.',
                'han_images':[image_path(r,'han',n).as_posix() for n in r['source_pages']['han']],
                'viet_images':[image_path(r,'viet',n).as_posix() for n in r['source_pages']['viet']],
                'review_verdict':None,'reviewer':None,'grade_flags':[None,None,None,None]})
    for relative,source in images.items():
        target=OUT/relative;target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():
            with Image.open(source) as im:
                im=im.convert('L');im.thumbnail((1800,1800));im.save(target,quality=80,optimize=True)
    # Contact thumbnails for embedded sample images, kept outside the submission.
    for row in sample:
        for side in ['han','viet']:
            paths=row[f'{side}_images'];canvas=Image.new('RGB',(170*len(paths),265),'white');draw=ImageDraw.Draw(canvas)
            for i,name in enumerate(paths):
                with Image.open(OUT/name) as im:
                    im=im.convert('RGB');im.thumbnail((165,240));canvas.paste(im,(170*i+(165-im.width)//2,22))
                draw.text((170*i+3,3),f"PDF {row['pages'][side][i]}",fill='black')
            target=BUILD/f"{row['cap']}_{row['stt']:03}_{side}.jpg";canvas.save(target,quality=80)
            row[f'{side}_thumbnail']=str(target)
    source_specs=[('Cap_01_HAN.pdf',BASE/'00_Dau_vao/PDF/Cap_01/HAN.pdf'),('Cap_02_HAN.pdf',BASE/'00_Dau_vao/PDF/Cap_02/HAN.pdf'),
                  ('VIET_chung.pdf',BASE/'00_Dau_vao/PDF/Cap_01/VIET.pdf'),('Cap_03_Nom_Quoc_ngu.pdf',next((BASE/'00_Dau_vao/PDF/Cap_03_Han_Nom').glob('*.pdf')))]
    assert digest(BASE/'00_Dau_vao/PDF/Cap_01/VIET.pdf')==digest(BASE/'00_Dau_vao/PDF/Cap_02/VIET.pdf'),'Vietnamese source PDFs differ; revise source packaging.'
    sources=[]
    for filename,path in source_specs:
        target=OUT/'01_nguon'/filename
        if not target.exists() or target.stat().st_size!=path.stat().st_size:shutil.copy2(path,target)
        sources.append({'file':f'01_nguon/{filename}','original_filename':path.name,'sha256':digest(path)})
    dump(OUT/'01_nguon/nguon.json',sources)
    dump(BUILD/'samples.json',sample)
    dump(OUT/'03_kiem_tra/trang_thai.json',{'sample_seed':2026,'sample_rule':'min(N,max(30,ceil(0.1*N)))','sample_counts':dict(Counter(r['cap'] for r in sample)),
          'completed_new_human_grades':0,'quality_gate_pass':False,'note':'Các ô chấm mới để trống, không lấy nhãn cũ/cosine làm kết quả thẩm định độc lập.'})
    counts=dict(Counter(r['cap'] for r in rows))
    manifest={'project':'CV16','members':['19127616'],'deadline_local':'2026-11-30 23:59 Asia/Saigon','counts':counts,
      'total_pairs':len(rows),'target_pairs':2000,'target_met':len(rows)>=2000,'numeric_target_met':len(rows)>=2000,'target_met_with_confirmed_quality':False,'quality_gate_pass':False,
      'data_status':'BAN_HIEN_TRANG_CHUA_DAT_KIEM_DINH','template_columns':11,'source_images':len(images),
      'dataset_sha256':digest(BASE/'Cai_tien_quy_trinh/candidates.json'),
      'note':'Tổng hợp là bản lặp để tiện xem, không cộng thêm vào số cặp. Cap_03 còn OCR chưa đạt; mẫu mới chưa được người kiểm chấm.'}
    dump(OUT/'manifest.json',manifest)
    readme=(
      'CV16 - MSSV 19127616\nBẢN HIỆN TRẠNG CHƯA ĐẠT KIỂM ĐỊNH CHẤT LƯỢNG\n\n'
      f'Tổng dữ liệu: {len(rows)} cặp. Cap_01: {counts["Cap_01"]}; Cap_02: {counts["Cap_02"]}; Cap_03: {counts["Cap_03"]}. Mục tiêu: 2.000 cặp.\n'
      'Cap_03 còn OCR sai; bộ mẫu mới chưa có kết luận người kiểm. Không coi ô nhãn cũ đầy đủ hoặc điểm tương đồng là bằng chứng đã thẩm định lại.\n\n'
      '01_nguon: bốn PDF gốc; bản Việt dùng chung cho Cap_01/02 chỉ lưu một lần; nguon.json có SHA256.\n'
      '02_du_lieu: mỗi Cap có Excel đúng template 11 cột, TSV UTF-8 có tiêu đề cùng 11 cột, văn bản Hán/Việt và TSV truy vết. Tong_hop.xlsx chỉ ghép ba bộ, không phải dữ liệu bổ sung.\n'
      'Excel/TSV giữ xuống dòng trong ô thơ; TSV dùng quy tắc trích dẫn của CSV khi ô có xuống dòng. han.txt/viet.txt là bản xem một dòng mỗi cặp, chỉ chuẩn hoá khoảng trắng.\n'
      '03_kiem_tra: mẫu ngẫu nhiên có ảnh nguồn và cột người kiểm; trạng thái, kiểm định cấu trúc và các dòng cần rà. Ô chưa chấm phải giữ trống.\n'
      '04_anh_nguon: JPEG thang xám, cạnh dài tối đa 1.800 px; tên ảnh là số trang PDF bắt đầu từ 001. Ảnh PNG OCR gốc được đánh số từ 000 ở workspace, không trộn hai cách đánh số.\n'
      '05_ma_nguon: mã xử lý và thông tin môi trường; không kèm venv, cache hay trọng số mô hình.\n'
      '06_thu_nghiem_ocr: kết quả thử độc lập trên các trang đại diện, chưa tự thay dữ liệu chính.\n'
      'Bao_cao_CV16.pdf: báo cáo ngắn theo sáu mục yêu cầu, dưới năm trang.\n\n'
      'Mở 02_du_lieu/Tong_hop.xlsx để xem dữ liệu. Mở các file mẫu trong 03_kiem_tra để thẩm định; ảnh nhỏ chỉ là toàn trang tham khảo, liên kết mở ảnh lớn nằm trong cùng gói.\n'
      'Ba cờ OMISSION/ADDITION/MISSING dành cho sai lệch nội dung cặp; OCR_SAI_CHU chấm riêng trong hồ sơ mẫu. Không sửa lời bản dịch để khớp điểm từ điển.\n'
      'Hạn nộp được thông báo: 23h59 ngày 30/11/2026. Gói này được chuẩn bị trên máy, chưa tải lên Drive.\n')
    (OUT/'README.txt').write_text(readme,encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False),flush=True)

def finalize():
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    manifest['numeric_target_met']=manifest['total_pairs']>=2000
    manifest['target_met_with_confirmed_quality']=False
    current=json.loads((BASE/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
    manifest['ai_image_checked_pairs_total']=sum(bool(r.get('image_review_this_run')) for r in current)
    manifest['ai_image_checked_pairs_this_revision']=sum(bool(r.get('submission_image_review')) for r in current)
    manifest['source_ocr_unresolved_rows']={cap:sum(r['cap']==cap and (r.get('source_ocr_unresolved',False) or r['status']=='OCR_CHUA_DAT' or re.search(r'待辨|字不清|□',r['han']) is not None) for r in current) for cap in ['Cap_01','Cap_02','Cap_03']}
    manifest['manual_nom_rows']=sum(bool(r.get('manual_nom_image_review')) for r in current)
    manifest['pending_label_rows']={cap:sum(r['cap']==cap and r['label'] is None for r in current) for cap in ['Cap_01','Cap_02','Cap_03']}
    manifest['unresolved_rows']={cap:sum(r['cap']==cap and not r['resolved_source_labels'] for r in current) for cap in ['Cap_01','Cap_02','Cap_03']}
    manifest['pending_flag_rows']={cap:sum(r['cap']==cap and any(v is None for v in r['flags']) for r in current) for cap in ['Cap_01','Cap_02','Cap_03']}
    manifest['note']='Tổng hợp lặp ba bộ để tiện xem, không cộng số cặp. Có rà ảnh AI theo nhật ký; Cap_03 OCR chưa đạt, chưa có kiểm định độc lập đầy đủ.'
    status_path=OUT/'03_kiem_tra/trang_thai.json'
    status=json.loads(status_path.read_text(encoding='utf-8'))
    selected=json.loads((BUILD/'samples.json').read_text(encoding='utf-8'))
    reviewed={r['id'] for r in current if r.get('submission_image_review')}
    status['explicit_ai_review_samples']=sum(r['id'] in reviewed for r in selected)
    status['note']='Mẫu trùng nhật ký đã ghi rõ kết quả AI; các ô chưa chấm hoặc chưa chắc giữ trống. Không coi nhãn cũ/cosine hoặc rà AI là kiểm định độc lập.'
    dump(status_path,status)

    dump(OUT/'manifest.json',manifest)
    for filename in ['verification.json','tach_y_audit.json','result.json','ra_anh_20261129.json']:
        shutil.copy2(BASE/'Cai_tien_quy_trinh'/filename,OUT/'03_kiem_tra'/filename)
    shutil.copy2(BASE/'Cai_tien_quy_trinh/candidates.json',BUILD/'data_snapshot.json')
    risk=[{'cap':r['cap'],'id':r['id'],'status':r['status'],'han_pages':r['source_pages']['han'],'viet_pages':r['source_pages']['viet'],'note':r['note']}
          for r in json.loads((BUILD/'data_snapshot.json').read_text(encoding='utf-8')) if not r['resolved_source_labels']]
    dump(OUT/'03_kiem_tra/can_tham_dinh.json',risk)
    for relative in ['Cap_03/ocr_qwen_gpu.py','Cap_03/ocr_cot_gpu.py','Cap_03/ocr_cot_cpu.py','Cap_03/cot_doc.py','Cap_03/ocr_lab.py',
                     'Cap_03/dong_hang.py','Cap_03/so_hinh_chu.py','Cap_03/chuan_bi.py','Cap_03/ra_ocr_gpu.py','Cap_03/danh_gia_cer.py','Cai_tien_quy_trinh/tach_y.py','Cai_tien_quy_trinh/ra_anh_bo_sung.py','Cai_tien_quy_trinh/pipeline.py',
                     'Cai_tien_quy_trinh/xuat_excel.mjs','Cai_tien_quy_trinh/kiem_tra.py','Nop_bai_tool/bao_cao.py','Nop_bai_tool/tao_ho_so.mjs',
                     'Nop_bai_tool/kiem_goi.py','Nop_bai_tool/sync_submission.py','dong_goi_nop.py']:
        target=OUT/'05_ma_nguon'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(BASE/relative,target)
    for path in (BASE/'Cai_tien_quy_trinh').glob('moc_tach_bo_sung*.json'):
        shutil.copy2(path,OUT/'05_ma_nguon/Cai_tien_quy_trinh'/path.name)
    shutil.copy2(BASE/'Cai_tien_quy_trinh/baseline.json',OUT/'05_ma_nguon/Cai_tien_quy_trinh/baseline.json')
    evidence=OUT/'03_kiem_tra/Ra_soat_bai_nop';evidence.mkdir(exist_ok=True)
    for name in ['decisions.json','audit.json','hang_con_ton_dong.json','decision_history.json','cap03_169_doc_tay.json','cap03_170_doc_tay.json','glyph_3192f_reference.json','cap03_171_doc_tay.json']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,evidence/name)
    detail=evidence/'Anh_chu_kho';detail.mkdir(exist_ok=True)
    for name in ['Cap02_007_tu.png','Cap02_007_shen.png','Cap02_012_zi_chen.png','Cap02_019_tucdanh_full.png','Cap02_020_area.png','Cap02_017_nguoi.png','Cap02_006_lua_full.png','Cap02_006_non_zoom.png','Cap02_030_truc_phe_full.png','Cap02_031_troi.png','Cap02_031_song_chay.png','Cap02_031_ngoi_bang_full.png','Cap02_028_got_nung_full.png','Cap02_028_ngoi_names.png','Cap02_029_song_ngau.png','Cap02_030_four_ngoi.png','Cap02_030_co.png','Cap02_031_shore.png','Cap02_031_ngoi_vung.png','Cap02_031_right_shore.png','Cap02_032_song_ca.png','Cap02_032_troi_full.png']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129/Anh_goc'/name,detail/name)
    dump(detail/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_02_HAN.pdf','native_image_pixels':[2432,4702],
        'crops':{'Cap02_007_tu.png':7,'Cap02_007_shen.png':7,'Cap02_012_zi_chen.png':12,'Cap02_019_tucdanh_full.png':19,'Cap02_020_area.png':20,'Cap02_017_nguoi.png':17,'Cap02_006_lua_full.png':6,'Cap02_006_non_zoom.png':6,'Cap02_030_truc_phe_full.png':30,'Cap02_031_troi.png':31,'Cap02_031_song_chay.png':31,'Cap02_031_ngoi_bang_full.png':31,'Cap02_028_got_nung_full.png':28,'Cap02_028_ngoi_names.png':28,'Cap02_029_song_ngau.png':29,'Cap02_030_four_ngoi.png':30,'Cap02_030_co.png':30,'Cap02_031_shore.png':31,'Cap02_031_ngoi_vung.png':31,'Cap02_031_right_shore.png':31,'Cap02_032_song_ca.png':32,'Cap02_032_troi_full.png':32},
        'note':'Crop from native embedded PDF image pixels, without inventing strokes. Use these closeups together with the full PDF page and the journal decisions.'})
    nom_detail=evidence/'Anh_doc_tay_Nom170';nom_detail.mkdir(exist_ok=True)
    for number in range(1,11):
        shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'169_c{number:02}.png',nom_detail/f'cot_{number:02}.png')
    for name in ['169_170_khi_source_compare.png','170_khi_ext_h.png']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,nom_detail/name)
    dump(nom_detail/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':170,'viet_pdf_page':163,'columns_right_to_left':list(range(1,11)),'note':'Direct reading evidence. Not extra pages in the six-page OCR benchmark.'})
    review_root=BASE/'Ra_soat_submission_20261129'
    for transcript in sorted(review_root.glob('cap03_*_doc_tay.json')):
        matched=re.fullmatch(r'cap03_(\d+)_doc_tay.json',transcript.name)
        if not matched or int(matched[1])<177:continue
        page=int(matched[1]);meta=json.loads(transcript.read_text(encoding='utf-8'))
        destination=evidence/f'Anh_doc_tay_Nom{page}';destination.mkdir(exist_ok=True)
        for number in range(1,len(meta['columns_right_to_left'])+1):
            shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'{page-1:03}_c{number:02}.png',destination/f'cot_{number:02}.png')
        shutil.copy2(transcript,evidence/transcript.name)
        decisions=json.loads((review_root/'decisions.json').read_text(encoding='utf-8'))
        extra={Path(e['image']) for d in decisions if d['id'].startswith(f'Cap03.{page}.') for e in d['evidence']
               if Path(e['image']).parent==review_root and Path(e['image']).name.startswith(f'{page}_')}
        for item in sorted(extra):shutil.copy2(item,destination/item.name)
        dump(destination/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':page,'viet_pdf_page':333-page,'note':'Explicit source-image decisions and boundary checks; no independent gold claim.'})
    for page,column_count,details in [(175,9,['175_candidates.png','175_viet_detail.png']),(176,10,['176_candidates.png','176_giu_sam_compare.png'])]:
        destination=evidence/f'Anh_doc_tay_Nom{page}';destination.mkdir(exist_ok=True)
        for number in range(1,column_count+1):
            shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'{page-1:03}_c{number:02}.png',destination/f'cot_{number:02}.png')
        for name in details:
            shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,destination/name)
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/f'cap03_{page}_doc_tay.json',evidence/f'cap03_{page}_doc_tay.json')
        dump(destination/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':page,'viet_pdf_page':333-page,'note':'Direct image transcription; contextual readings logged. Not independent gold or additional pages in the fixed OCR benchmark.'})
    nom174=evidence/'Anh_doc_tay_Nom174';nom174.mkdir(exist_ok=True)
    for number in range(1,11):
        shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'173_c{number:02}.png',nom174/f'cot_{number:02}.png')
    shutil.copy2(BASE/'Ra_soat_submission_20261129/174_candidates.png',nom174/'174_candidates.png')
    shutil.copy2(BASE/'Ra_soat_submission_20261129/cap03_174_doc_tay.json',evidence/'cap03_174_doc_tay.json')
    dump(nom174/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':174,'viet_pdf_page':159,'reviewed_rows':[1,2,3,4],'note':'Direct image review, title/subtitle restored; contextual judgments in journal. Not independent gold.'})
    nom173=evidence/'Anh_doc_tay_Nom173';nom173.mkdir(exist_ok=True)
    for number in range(1,11):
        shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'172_c{number:02}.png',nom173/f'cot_{number:02}.png')
    shutil.copy2(BASE/'Ra_soat_submission_20261129/cap03_173_doc_tay_dot1.json',evidence/'cap03_173_doc_tay_dot1.json')
    shutil.copy2(BASE/'Ra_soat_submission_20261129/cap03_173_doc_tay.json',evidence/'cap03_173_doc_tay.json')
    for name in ['173_candidates.png','173_candidates2.png','173_xem_fonts.png','173_xem_cross_page.png']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,nom173/name)
    dump(nom173/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':173,'viet_pdf_page':160,'reviewed_rows':list(range(1,10)),'status':'AI_IMAGE_REVIEW_WITH_EXPLICIT_CONTEXTUAL_JUDGMENTS','note':'All nine pairs read from source. The dot1 metadata preserves the earlier partial checkpoint; current complete transcription is cap03_173_doc_tay.json. Not independent gold.'})
    nom172=evidence/'Anh_doc_tay_Nom172';nom172.mkdir(exist_ok=True)
    for number in range(1,11):
        shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'171_c{number:02}.png',nom172/f'cot_{number:02}.png')
    for name in ['172_font_board.png','172_detail.png']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,nom172/name)
    shutil.copy2(BASE/'Ra_soat_submission_20261129/cap03_172_doc_tay.json',evidence/'cap03_172_doc_tay.json')
    dump(nom172/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':172,'viet_pdf_page':161,'columns_right_to_left':list(range(1,11)),'note':'Direct image reading; contextual judgments recorded. Not independent gold or an addition to the fixed six-page benchmark.'})
    nom171=evidence/'Anh_doc_tay_Nom171';nom171.mkdir(exist_ok=True)
    for number in range(1,11):
        shutil.copy2(BASE/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'170_c{number:02}.png',nom171/f'cot_{number:02}.png')
    shutil.copy2(BASE/'Ra_soat_submission_20261129/170_171_quen_compare.png',nom171/'doi_chieu_quen.png')
    dump(nom171/'nguon_anh.json',{'source_pdf':'01_nguon/Cap_03_Nom_Quoc_ngu.pdf','nom_pdf_page':171,'viet_pdf_page':162,'columns_right_to_left':list(range(1,11)),'note':'Direct reading evidence, not extra pages in the fixed six-page OCR benchmark.'})
    code=OUT/'05_ma_nguon/Ra_soat_submission_20261129';code.mkdir(exist_ok=True)
    for name in ['ap_dung.py','decisions.json','lap_quyet_dinh.py','bo_sung_cap02.py','bo_sung_cap02_25_42.py','bo_sung_cap02_46_69.py','bo_sung_cap02_69_91.py','boundary_fixes.json','thu_doc_chu_kho_luot2.json','chot_ten_cap02.py','doc_anh_goc_cap02.py','doc_anh_goc_dot2.py','doc_anh_goc_dot3.py','doc_tay_cap03_169.py','doc_tay_cap03_170.py','doc_tay_cap03_170_tiep.py','chot_khi_3192f.py','doc_tay_cap03_171.py','decision_history.json','cap03_169_doc_tay.json','cap03_170_doc_tay.json','glyph_3192f_reference.json','cap03_171_doc_tay.json']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,code/name)
    for name in ['doc_tay_cap03_172.py','cap03_172_doc_tay.json','doc_tay_cap03_173_dot1.py','cap03_173_doc_tay_dot1.json','doc_tay_cap03_173_dot2.py','cap03_173_doc_tay.json','chot_xem_173.py','doc_tay_cap03_174.py','cap03_174_doc_tay.json','doc_tay_cap03_175.py','cap03_175_doc_tay.json','doc_tay_cap03_176.py','cap03_176_doc_tay.json']:
        shutil.copy2(BASE/'Ra_soat_submission_20261129'/name,code/name)
    shutil.copy2(review_root/'ghi_doc_tay.py',code/'ghi_doc_tay.py')
    for name in ['tach_sau_doc_anh.py','tach_sau_doc_anh.json']:
        shutil.copy2(review_root/name,code/name)
    shutil.copy2(review_root/'tach_sau_doc_anh.json',evidence/'tach_sau_doc_anh.json')
    for plan_file in review_root.glob('cap03_*_ke_hoach_tach.json'):
        shutil.copy2(plan_file,code/plan_file.name)
    for transcript in sorted(review_root.glob('cap03_*_doc_tay.json')):
        matched=re.fullmatch(r'cap03_(\d+)_doc_tay.json',transcript.name)
        if not matched or int(matched[1])<177:continue
        shutil.copy2(transcript,code/transcript.name)
        for page_script in review_root.glob(f'*_{matched[1]}.py'):
            shutil.copy2(page_script,code/page_script.name)
    for name in ['thu_nomna.py','thu_nomna_cot_ngan.py','cham_thu_cot_ngan.py','thu_qwen_doan_ngan.py','cham_qwen_doan_ngan.py']:
        shutil.copy2(BASE/'Cap_03'/name,OUT/'05_ma_nguon/Cap_03'/name)
    short_qwen=OUT/'06_thu_nghiem_ocr/Qwen_doan_ngan';short_qwen.mkdir(exist_ok=True)
    for path in (BASE/'Cap_03/10_Qwen_doan_ngan').iterdir():
        if path.suffix=='.json':
            payload=json.loads(path.read_text(encoding='utf-8'))
            for item in (payload if isinstance(payload,list) else [payload]):
                if 'source_image' in item:item['source_image']='06_thu_nghiem_ocr/Cot_doc_v2/'+Path(item['source_image']).name
            dump(short_qwen/path.name,payload)
        elif path.suffix=='.png':shutil.copy2(path,short_qwen/path.name)
    trial=OUT/'06_thu_nghiem_ocr/NomNa_cot_ngan';trial.mkdir(exist_ok=True)
    for path in (BASE/'Cap_03/09_Thu_cot_ngan').glob('*.json'):
        payload=json.loads(path.read_text(encoding='utf-8'))
        for box in payload.get('boxes',[]):
            box['image']='06_thu_nghiem_ocr/Cot_doc_v2/'+Path(box['image']).name
        dump(trial/path.name,payload)
    for path in (BASE/'Cap_03/09_Thu_cot_ngan').glob('*.png'):
        shutil.copy2(path,trial/path.name)
    shutil.copy2(BASE/'.deps/nomnasite/provenance.json',trial/'asset_provenance.json')
    review=OUT/'06_thu_nghiem_ocr/Tham_dinh';review.mkdir(exist_ok=True)
    for path in (BASE/'Cap_03/08_Tham_dinh').glob('*.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data,list):
            for record in data:
                if 'image' in record:record['image']='06_thu_nghiem_ocr/Cot_doc_v2/'+Path(record['image']).name
        dump(review/path.name,data)
    for folder_name in ['Qwen25','Qwen25_Cot_v2','Tesseract_Cot_v2','Paddle_Cot_v2','Cot_doc_v2']:
        source=BASE/'Cap_03/07_OCR_GPU'/folder_name
        target=OUT/'06_thu_nghiem_ocr'/folder_name;target.mkdir(parents=True,exist_ok=True)
        for path in source.glob('*.json'):
            data=json.loads(path.read_text(encoding='utf-8'))
            if 'boxes' in data:
                for box in data['boxes']:
                    if 'image' in box:box['image']='06_thu_nghiem_ocr/Cot_doc_v2/'+Path(box['image']).name
                data['coordinate_space']='Original page PNG rendered at scale 1.8, before compression of 04_anh_nguon; bbox is a column/region, not a sentence.'
            dump(target/path.name,data)
        if folder_name=='Cot_doc_v2':
            for path in source.glob('*.png'):shutil.copy2(path,target/path.name)
    for filename in ['pilot_report.json','voting_columns.json']:
        path=BASE/'Cap_03/07_OCR_GPU'/filename
        if path.exists():shutil.copy2(path,OUT/'06_thu_nghiem_ocr'/filename)
    for path in OUT.rglob('*.inspect.ndjson'):
        assert path.resolve().is_relative_to(OUT.resolve())
        path.unlink()
    dump(OUT/'01_nguon/phan_loai_pham_vi.json',{
      'Cap_01_HAN':{'body_pages':[1,43],'excluded_pages':[44,54],'reason':'Phần sau thân Hán văn gồm trang trắng và giấy ghi chép; đã xem tổng quan ảnh.'},
      'Cap_02_HAN':{'body_pages':[5,92],'excluded_within_body':[22],'reason':'Trang 22: mặt giấy bên phải trắng; chữ ở mép trái là trang bên cạnh. Đã xem ảnh.'},
      'Cap_03':{'viet_body':[7,164],'nom_body_reading_order':[326,169],'nom_plus_viet_pdf':333,
         'outside_body':'Bìa, trang đầu, phần ghi chú, tiêu đề bản Nôm và mục lục không trộn vào cặp thân sách.'},
      'warning':'Kiểm phạm vi trang không chứng minh mọi chữ trên từng trang đã được trích đúng hoặc đủ.'})
    glyph_source=BASE/'Cap_03/11_So_hinh_chu'
    glyph_target=OUT/'06_thu_nghiem_ocr/So_hinh_chu';glyph_target.mkdir(exist_ok=True)
    for name in ['glyph_bank.npz','glyph_bank.json','cross_page_candidates.json','pilot_report.json','audit_board.png']:
        shutil.copy2(glyph_source/name,glyph_target/name)
    grids=json.loads((glyph_source/'column_grids.json').read_text(encoding='utf-8'))
    for item in grids:
        number=item['page'];col=item['column']
        item['image']=(f'06_thu_nghiem_ocr/Cot_doc_v2/168_c{col:02}.png' if number==169 else f'03_kiem_tra/Ra_soat_bai_nop/Anh_doc_tay_Nom{number}/cot_{col:02}.png')
        assert (OUT/item['image']).is_file()
    dump(glyph_target/'column_grids.json',grids)
    dump(glyph_target/'README.json',{'purpose':'Image candidate retrieval only; built from provisional AI-read source columns.','reference_pages':json.loads((glyph_source/'pilot_report.json').read_text(encoding='utf-8')).get('reference_pages',[]),'dataset_modified':False,'automatic_labeling':False,'independent_ocr_accuracy_claim':False,'note':'Internal cross-page agreement is not CER or independent accuracy. Open actual source and candidate images before changing a transcription. Unread-page query boards remain in workspace until reviewed.'})
    print('Copied source code, review queue and current pilot evidence.',flush=True)

def archive():
    assert (OUT/'Bao_cao_CV16.pdf').is_file(),'Report must exist before packaging.'
    for cap in ['Cap_01','Cap_02','Cap_03']:assert (OUT/f'03_kiem_tra/Tham_dinh_{cap}.xlsx').is_file()
    checks=[]
    for path in sorted(OUT.rglob('*')):
        if path.is_file() and path.name!='checksums.json':
            assert not any(part in ('.venv','.venv_gpu','.cache','node_modules','__pycache__') for part in path.relative_to(OUT).parts)
            checks.append({'file':path.relative_to(OUT).as_posix(),'bytes':path.stat().st_size,'sha256':digest(path)})
    dump(OUT/'checksums.json',checks)
    dest=OUT.parent/'CV16_19127616.zip'
    temporary=dest.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zipped:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():zipped.write(path,Path(OUT.name)/path.relative_to(OUT))
    with zipfile.ZipFile(temporary) as zipped:assert zipped.testzip() is None
    temporary.replace(dest)
    (dest.parent/(dest.name+'.sha256')).write_text(digest(dest)+'  '+dest.name+'\n',encoding='utf-8')
    print(json.dumps({'zip':str(dest),'bytes':dest.stat().st_size,'files':len(checks)+1,'sha256':digest(dest),'quality_status':'CHUA_DAT_KIEM_DINH'},ensure_ascii=False),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','finalize','zip']);a=p.parse_args()
    {'prepare':prepare,'finalize':finalize,'zip':archive}[a.command]()

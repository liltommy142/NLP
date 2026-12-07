// Author clean submission sheets and image-backed review workbooks.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const runtime=createRequire(process.execPath);
const {Workbook,SpreadsheetFile,FileBlob}=await import(pathToFileURL(runtime.resolve('@oai/artifact-tool')).href);
const build=path.dirname(fileURLToPath(import.meta.url));
const base=path.dirname(build);
const out=path.join(base,'..','submission','CV16_19127616');
const data=JSON.parse(await fs.readFile(path.join(base,'Cai_tien_quy_trinh/candidates.json'),'utf8'));
const byId=new Map(data.map(r=>[r.id,r]));
const samples=JSON.parse(await fs.readFile(path.join(build,'samples.json'),'utf8'));
function shortNote(r){
  const pages=`${r.cap}; Hán/Nôm PDF ${r.source_pages.han.join(',')}; Việt PDF ${r.source_pages.viet.join(',')}.`;
  const part=r.parts>1?` Phần ${r.part}/${r.parts}.`:'';
  let status=r.cap==='Cap_03'?' OCR Nôm chưa đạt; chưa duyệt.':r.resolved_source_labels?' Nhãn kế thừa hồ sơ trước.':' Còn chờ thẩm định.';
  if(r.submission_image_review)status=r.cap==='Cap_03'?' Đã sửa OCR Việt theo ảnh; Nôm chưa đạt.':r.resolved_source_labels?' Đã định vị cờ theo ảnh (AI).':' Đã rà ảnh (AI); còn chữ/nghĩa chưa chốt.';
  if(r.manual_nom_image_review)status=r.resolved_source_labels?' Đã chép/dóng lại theo ảnh (AI).':' Đã chép/dóng lại theo ảnh (AI); còn chữ □.';
  if(r.source_ocr_unresolved && r.cap!=='Cap_03')status=' Đã phán đoán cờ theo ảnh; chữ nguồn còn chưa rõ.';
  if(r.parts>1&&!r.resolved_source_labels)status+=` Cờ gốc ${r.original_flags.join('/')}; cần định vị lỗi.`;
  return pages+part+status+' Chi tiết: truy_vet.tsv.';
}
async function cleanMaster(name,selected,preview){
  const source=name==='Tong_hop'?path.join(base,'outputs/cv16_cai_tien_20261129/Tong_hop_Tach_y.xlsx'):path.join(base,`outputs/cv16_cai_tien_20261129/${name}_Tach_y.xlsx`);
  const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(source));
  const s=wb.worksheets.getItem('Alignment_Dataset');const last=selected.length+2;
  s.getRange(`K3:K${last}`).values=selected.map(r=>[shortNote(r)]);
  for(let i=0;i<selected.length;i++){
    const r=selected[i];const lines=Math.max(Math.ceil(r.id.length/14),Math.ceil(r.han.length/14),Math.ceil(r.viet.length/37),Math.ceil(shortNote(r).length/37));
    s.getRange(`A${i+3}:K${i+3}`).format.rowHeight=Math.min(409,Math.max(56,(lines+1)*15));
  }
  wb.recalculate();
  const target=name==='Tong_hop'?path.join(out,'02_du_lieu/Tong_hop.xlsx'):path.join(out,`02_du_lieu/${name}/${name}.xlsx`);
  await(await SpreadsheetFile.exportXlsx(wb)).save(target);
  if(name==='Cap_03'){const pic=await wb.render({sheetName:'Alignment_Dataset',range:`A${selected.length}:K${selected.length+2}`,scale:1});await fs.writeFile(path.join(build,'nom_doc_tay_preview.png'),new Uint8Array(await pic.arrayBuffer()));}
  if(preview){const pic=await wb.render({sheetName:'Alignment_Dataset',range:'A1:K5',scale:1});await fs.writeFile(path.join(build,'du_lieu_preview.png'),new Uint8Array(await pic.arrayBuffer()));}
}
const only=process.argv.includes('--only')?process.argv[process.argv.indexOf('--only')+1]:null;
const caps=only?[only]:['Cap_01','Cap_02','Cap_03'];
if(!process.argv.includes('--samples-only')){
  for(const cap of caps)await cleanMaster(cap,cap==='Tong_hop'?data:data.filter(r=>r.cap===cap),cap==='Cap_01');
  if(!only)await cleanMaster('Tong_hop',data,false);
}

for(const cap of caps.filter(c=>c!=='Tong_hop'&&!process.argv.includes('--masters-only'))){
  const chosen=samples.filter(r=>r.cap===cap);const wb=Workbook.create();const s=wb.worksheets.add('MAU');s.showGridLines=false;
  const headers=['STT','Pair_ID','Dong_Excel','Chinese','Vietnamese','Anh_Han_Nom','Anh_Viet','OMISSION','ADDITION','MISSING','OCR_SAI_CHU','Ket_luan','Nguoi_kiem','Ghi_chu','Mo_anh_Han','Mo_anh_Viet'];
  s.getRange('A1:P1').values=[headers];
  const rows=chosen.map(r=>{
    const item=byId.get(r.id),reviewed=!!item.submission_image_review;
    const verdict=!reviewed?null:item.label===1?'DUNG':item.label===0?'LOI':'CHUA_XAC_DINH';
    return [r.stt,r.id,r.excel_row,r.han,r.viet,null,null,...(reviewed?item.flags:[null,null,null]),null,verdict,reviewed?'AI (đối chiếu ảnh)':null,reviewed?item.review_evidence.note:'Ảnh toàn trang, không phải cắt riêng câu. Mở ảnh lớn để xác minh.',null,null];
  });
  const last=rows.length+1;s.getRange(`A2:P${last}`).values=rows.map(row=>row.map(v=>typeof v==='string'&&v.startsWith('=')?`'${v}`:v));
  s.getRange(`A1:P${last}`).format.font={name:'Arial',size:11};s.getRange(`A1:P${last}`).format.wrapText=true;
  s.getRange('A1:P1').format={fill:'#1F4E78',font:{bold:true,color:'#FFFFFF'},rowHeight:42};
  const widths=[7,35,13,36,62,46,46,13,13,13,16,24,24,45,20,20];
  widths.forEach((w,i)=>s.getRangeByIndexes(0,i,last,1).format.columnWidth=w);
  s.getRange(`A2:P${last}`).format.rowHeight=215;
  s.getRange(`A2:P${last}`).format.verticalAlignment='center';
  s.getRange(`H2:K${last}`).dataValidation={rule:{type:'list',values:['0','1']}};
  s.getRange(`L2:L${last}`).dataValidation={rule:{type:'list',values:['DUNG','LOI','CHUA_XAC_DINH']}};
  s.freezePanes.freezeRows(1);
  for(let i=0;i<chosen.length;i++){
    const r=chosen[i];
    for(const [side,col] of [['han',5],['viet',6]]){
      const bytes=await fs.readFile(r[`${side}_thumbnail`]);
      const originalWidth=170*r[`${side}_images`].length;
      const width=Math.min(310,originalWidth),height=265*width/originalWidth;
      s.images.add({dataUrl:'data:image/jpeg;base64,'+bytes.toString('base64'),anchor:{from:{row:i+1,col},extent:{widthPx:width,heightPx:height}}});
      const reference='../'+r[`${side}_images`][0];
      s.getRange(`${side==='han'?'O':'P'}${i+2}`).formulas=[[`=HYPERLINK("${reference}","Mở ảnh lớn")`]];
    }
    if((i+1)%20===0)console.log(`${cap}: embedded ${i+1}/${chosen.length} sample pairs`);
  }
  const guide=wb.worksheets.add('HUONG_DAN');guide.showGridLines=false;
  const instructions=[['Mục','Hướng dẫn'],['Bộ dữ liệu',cap],['Cỡ mẫu',chosen.length],['Cách chọn','Ngẫu nhiên max(30, ceil(10% số cặp)), giới hạn bằng N; seed 2026. Chọn sau phiên bản tách ý.'],
    ['Ảnh','Ảnh thu nhỏ là toàn bộ trang nguồn; nhiều trang được đặt cạnh nhau. O/P mở ảnh lớn trong gói. Xem truy_vet.tsv để mở mọi trang nếu cặp vắt trang.'],
    ['Cách chấm','Đọc ảnh Hán/Nôm và Việt; kiểm chữ OCR, nội dung, ranh giới cặp. H–J là ba lỗi nội dung; K là lỗi OCR, chấm riêng.'],
    ['Giá trị','1 = có lỗi; 0 = không có lỗi sau khi đã kiểm. Chưa kiểm hoặc chưa chắc: để trống, không tự điền 0.'],
    ['Kết luận','DUNG/LOI/CHUA_XAC_DINH; ghi bên kiểm và bằng chứng. Các dòng đã có quyết định rà ảnh được ghi rõ AI; dòng chưa kiểm để trống. Không dùng cosine thay kết luận.'],
    ['Trạng thái','Có một số kết quả AI theo nhật ký rà ảnh; chưa có kết luận người kiểm độc lập. Ô OCR_SAI_CHU chưa xác nhận vẫn để trống.']];
  guide.getRange(`A1:B${instructions.length}`).values=instructions;
  guide.getRange(`A1:B${instructions.length}`).format.wrapText=true;guide.getRange('A:A').format.columnWidth=24;guide.getRange('B:B').format.columnWidth=100;
  guide.getRange(`A1:B${instructions.length}`).format.rowHeight=50;guide.getRange('A1:B1').format={fill:'#1F4E78',font:{bold:true,color:'#FFFFFF'}};
  console.log(`${cap}: calculating and exporting review workbook`);
  wb.recalculate();await(await SpreadsheetFile.exportXlsx(wb)).save(path.join(out,`03_kiem_tra/Tham_dinh_${cap}.xlsx`));
  if(cap==='Cap_01'){const pic=await wb.render({sheetName:'MAU',range:'A1:G2',scale:1});await fs.writeFile(path.join(build,'mau_preview.png'),new Uint8Array(await pic.arrayBuffer()));}
  console.log(`${cap}: ${chosen.length} image-backed samples; ${chosen.filter(r=>byId.get(r.id).submission_image_review).length} explicit AI review records.`);
}

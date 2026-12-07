import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const runtime = createRequire(process.execPath);
const {Workbook, SpreadsheetFile} = await import(pathToFileURL(runtime.resolve('@oai/artifact-tool')).href);
const root = path.dirname(fileURLToPath(import.meta.url));
const rows = JSON.parse(await fs.readFile(path.join(root,'04_Dong_hang/Cap_03_parallel.json'),'utf8'));
const report = JSON.parse(await fs.readFile(path.join(root,'04_Dong_hang/Cap_03_align_report.json'),'utf8'));
function diffs(row) {return typeof row.text_diff === 'string' ? JSON.parse(row.text_diff) : row.text_diff ?? [];}
function table(wb, name, headers, body, widths) {
  const sheet = wb.worksheets.add(name);
  sheet.showGridLines = false;
  sheet.getRangeByIndexes(0,0,1,headers.length).values = [headers];
  if (body.length) sheet.getRangeByIndexes(1,0,body.length,headers.length).values = body.map(row=>row.map(v=>typeof v==='string'&&v.startsWith('=')?`'${v}`:v));
  const all = sheet.getRangeByIndexes(0,0,body.length+1,headers.length);
  all.format.font = {name:'Arial',size:11};
  all.format.wrapText = true;
  all.format.rowHeight = 84;
  sheet.getRangeByIndexes(0,0,1,headers.length).format = {fill:'#1F4E78',font:{bold:true,color:'#FFFFFF'},rowHeight:32};
  widths.forEach((width, i) => sheet.getRangeByIndexes(0,i,body.length+1,1).format.columnWidth = width);
  sheet.freezePanes.freezeRows(1);
  return sheet;
}
const workbook = Workbook.create();
const main = rows.map(row => {
  const ds = diffs(row);
  return [row.HanNom,row.DichAm,row.ID,row.Nom_PDF,row.Viet_PDF,row.status,ds.filter(d=>d.type==='error').length,ds.filter(d=>d.type==='warn').length];
});
const sheet = table(workbook,'DONG_HANG',['HanNom','DichAm','ID','Nom_PDF','Viet_PDF','Trang_thai','So_doan_error','So_doan_warn'],main,[47,90,26,12,12,27,17,17]);
for (let i=0;i<rows.length;i++) {
  const lines = Math.max(Math.ceil(rows[i].HanNom.length/24),Math.ceil(rows[i].DichAm.length/76));
  sheet.getRange(`A${i+2}:H${i+2}`).format.rowHeight = Math.min(409, Math.max(56,(lines+1)*17));
}
table(workbook,'HUONG_DAN',['Muc','Noi_dung'],[
  ['Trạng thái','BẢN NHÁP CHƯA RÀ ẢNH. Chưa đủ chất lượng nộp.'],
  ['Phạm vi','158 cặp trang: Quốc ngữ PDF 7–164; Nôm PDF 326–169 theo chiều ngược. Nom_PDF = 333 - Viet_PDF.'],
  ['Đầu vào','Ảnh từng trang trong 01_OCR/imgFromPdf; tên ảnh bằng số trang PDF trừ 1, từ 000.png. Bản JPG đúng tên công cụ trong images_for_tool.'],
  ['Phương pháp','OCR Tesseract; dóng MED theo âm đọc bằng ocr-nom-align. Chiếu ranh giới câu Quốc ngữ sang Nôm trên từng cặp trang.'],
  ['Từ điển','D:/Study/NLP/NLP/Reference/Tools/NomChar_Align/QN2Nom_cleaned.json; chuyển chiều thành chữ → âm, không tự sửa âm.'],
  ['Tỷ lệ khớp âm',report.statistics.similarity/100],
  ['Giới hạn điểm','Điểm khớp âm của công cụ, không phải độ chính xác OCR hoặc cosine similarity.'],
  ['Rà lỗi','Error/warn là tín hiệu máy. Chưa quy thành lỗi bản dịch hoặc ba cờ OMISSION/ADDITION/MISSING.'],
  ['Phân câu','Các cặp là đề xuất tự động. Cần rà lại ranh giới, tiêu đề và câu vắt trang.'],
  ['Bbox','Trong JSON truy vết là bbox toàn trang nguồn, chưa phải bbox riêng của từng câu.'],
  ['Màu chữ','Excel này chưa tô màu từng ký tự. Xem vị trí và gợi ý trong CSV text_diff và notes.xlsx.'],
],[28,110]);
workbook.recalculate();
console.log((await workbook.inspect({kind:'table',range:'DONG_HANG!A1:H3',tableMaxRows:3,tableMaxCols:8,tableMaxCellChars:90,maxChars:1600})).ndjson);
await (await SpreadsheetFile.exportXlsx(workbook)).save(path.join(root,'04_Dong_hang/Cap_03_parallel.xlsx'));
const preview = await workbook.render({sheetName:'DONG_HANG',range:'A1:F3',scale:1});
await fs.writeFile(path.join(root,'05_Ra_loi/excel_preview.png'),new Uint8Array(await preview.arrayBuffer()));
const notes = Workbook.create();
const items = rows.map(row=>{
  const ds=diffs(row);
  return [row.ID,row.Nom_PDF,row.Viet_PDF,'CHUA_RA_ANH',ds.filter(d=>d.type==='error').length,ds.filter(d=>d.type==='warn').length,
    ds.filter(d=>d.suggest).map(d=>`${d.nom_sub_text} → ${d.suggest} (${d.vi_sub_text})`).join('; '),
    'Đối chiếu ảnh trước khi sửa OCR/dóng hàng. Gợi ý máy chưa áp dụng; chưa kết luận lỗi bản gốc.',JSON.stringify(ds)];
});
table(notes,'CAN_RA',['ID','Nom_PDF','Viet_PDF','Trang_thai','So_error','So_warn','Goi_y_chua_duyet','Huong_xu_ly','text_diff'],items,[26,12,12,21,12,12,65,80,100]);
notes.recalculate();
await (await SpreadsheetFile.exportXlsx(notes)).save(path.join(root,'05_Ra_loi/notes.xlsx'));
console.log(`Exported ${rows.length} draft pairs and review notes.`);

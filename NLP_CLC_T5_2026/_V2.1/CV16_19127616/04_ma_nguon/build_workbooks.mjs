import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
const require=createRequire(process.execPath);
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const here=path.dirname(fileURLToPath(import.meta.url));
const root=process.argv[2]?path.resolve(process.argv[2]):path.resolve(here,'..');
const rows=JSON.parse(await fs.readFile(path.join(root,'04_ma_nguon/input_rows.json'),'utf8'));
const fields=['img_id','sentence_id','ch_txt','vi_txt','text_diff'];
for(const cap of ['Cap_01','Cap_02','Cap_03']){
 const data=rows.filter(r=>r.cap===cap),w=Workbook.create(),s=w.worksheets.add('DONG_HANG');
 s.getRange('A1:E1').values=[fields];
 s.getRange(`A2:E${data.length+1}`).values=data.map(r=>fields.map(k=>k==='text_diff'?JSON.stringify(r[k]):r[k]));
 s.getRange(`A1:E${data.length+1}`).format.font={name:'Nom Na Tong',size:11,color:'#000000'};
 s.getRange('A1:E1').format.font.bold=true;s.getRange('A1:E1').format.fill='#F2F2F2';
 for(const [col,width] of [['A',30],['B',34],['C',66],['D',100],['E',48]])s.getRange(`${col}1:${col}${data.length+1}`).format.columnWidth=width;
 s.getRange(`A2:D${data.length+1}`).format.wrapText=true;s.getRange(`A1:E${data.length+1}`).format.verticalAlignment='center';
 for(let i=0;i<data.length;i++){
  const n=Math.max(Math.ceil(Array.from(data[i].ch_txt).length/40),Math.ceil(data[i].vi_txt.length/90),Math.ceil(data[i].sentence_id.length/30));
  s.getRange(`A${i+2}:E${i+2}`).format.rowHeight=Math.min(409,Math.max(30,17*(n+1)));
 }
 s.freezePanes.freezeRows(1);w.recalculate();
 const file=path.join(root,'01_du_lieu',cap,`${cap}.xlsx`);
 console.log((await w.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?',options:{useRegex:true,maxResults:10},maxChars:300})).ndjson);
 await(await SpreadsheetFile.exportXlsx(w)).save(file);
 console.log(JSON.stringify({cap,rows:data.length,file}));
}

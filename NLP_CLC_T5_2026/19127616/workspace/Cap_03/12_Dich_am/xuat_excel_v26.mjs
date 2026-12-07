import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
const require=createRequire(process.execPath);
const {Workbook,SpreadsheetFile,FileBlob}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const here=path.dirname(fileURLToPath(import.meta.url)),out=path.resolve(here,'../../Sua_v2_20261206/04_dong_hang_nhap');
const rows=JSON.parse(await fs.readFile(path.join(out,'Cap_03_v26.json'),'utf8'));
const file=path.join(out,'Cap_03_v26.xlsx');
if(process.argv.includes('--preview')){
 const w=await SpreadsheetFile.importXlsx(await FileBlob.load(file));
 const start=rows.length-1;
 await fs.writeFile(path.join(out,'preview_layout.png'),new Uint8Array(await(await w.render({sheetName:'DONG_HANG',range:`B${start}:D${rows.length+1}`,scale:1})).arrayBuffer()));
 process.exit(0);
}
const w=Workbook.create(),s=w.worksheets.add('DONG_HANG');
s.getRange('A1:E1').values=[['img_id','sentence_id','ch_txt','vi_txt','text_diff']];
s.getRange(`A2:E${rows.length+1}`).values=rows.map(r=>[r.img_id,r.sentence_id,r.ch_txt,r.vi_txt,JSON.stringify(r.text_diff)]);
s.getRange(`A1:E${rows.length+1}`).format.font={name:'Nom Na Tong',size:11,color:'#000000'};
s.getRange('A1:E1').format.font.bold=true;s.getRange('A1:E1').format.fill='#F2F2F2';
for(const [col,width] of [['A',30],['B',34],['C',66],['D',100],['E',48]])s.getRange(`${col}1:${col}${rows.length+1}`).format.columnWidth=width;
s.getRange(`A2:D${rows.length+1}`).format.wrapText=true;s.getRange(`A1:E${rows.length+1}`).format.verticalAlignment='center';
for(let i=0;i<rows.length;i++){
 const n=Math.max(Math.ceil(Array.from(rows[i].ch_txt).length/40),Math.ceil(rows[i].vi_txt.length/90),Math.ceil(rows[i].sentence_id.length/30));
 s.getRange(`A${i+2}:E${i+2}`).format.rowHeight=Math.min(409,Math.max(30,17*(n+1)));
}
s.freezePanes.freezeRows(1);w.recalculate();
console.log((await w.inspect({kind:'table',range:'DONG_HANG!A1:E2',maxChars:700,tableMaxCellChars:50})).ndjson);
console.log((await w.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?',options:{useRegex:true,maxResults:10},maxChars:400})).ndjson);
await(await SpreadsheetFile.exportXlsx(w)).save(file);

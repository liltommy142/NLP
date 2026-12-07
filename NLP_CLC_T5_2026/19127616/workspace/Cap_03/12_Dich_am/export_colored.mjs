import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
const require=createRequire(process.execPath);
const {Workbook,SpreadsheetFile,FileBlob}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const dir=path.dirname(fileURLToPath(import.meta.url));
const out=path.resolve(dir,'../../outputs/cv16_dich_am_20261206');
const wb=Workbook.create();
if(process.argv.includes('--preview')){
 const book=await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(out,'Cap_03_color.xlsx')));
 const p=await book.render({sheetName:'DONG_HANG',range:'A1:C5',scale:1});
 await fs.writeFile(path.join(out,'preview.png'),new Uint8Array(await p.arrayBuffer()));process.exit(0);
}
if(process.argv.includes('--help-rich')){console.log(wb.help('range',{search:'richText|rich text|textRuns|characters',include:'index,examples,notes',maxChars:3500}).ndjson);process.exit(0);}
const rows=JSON.parse(await fs.readFile(path.join(out,'alignment.json'),'utf8'));
const s=wb.worksheets.add('DONG_HANG');
s.getRange('A1:C1').values=[['ID','HanNom','DichAm']];
s.getRange(`A2:C${rows.length+1}`).values=rows.map(r=>[r.ID,r.positions.map(p=>p.nom?p.nom[0]:'_').join(''),r.positions.map(p=>p.vi?p.vi[0]:'_').join(' ')]);
s.getRange(`A1:C${rows.length+1}`).format.font={name:'Nom Na Tong',size:11,color:'#000000'};
s.getRange('A1:C1').format.font.bold=true;
s.getRange('A1:C1').format.fill='#F2F2F2';
s.getRange('A:A').format.columnWidth=23;s.getRange('B:B').format.columnWidth=66;s.getRange('C:C').format.columnWidth=100;
s.getRange(`A2:C${rows.length+1}`).format.wrapText=true;
s.getRange(`A1:C${rows.length+1}`).format.verticalAlignment='center';
for(let i=0;i<rows.length;i++)s.getRange(`A${i+2}:C${i+2}`).format.rowHeight=Math.min(400,Math.max(24,16*Math.max(Math.ceil(Array.from(rows[i].HanNom).length/40),Math.ceil(rows[i].DichAm.length/90))));
s.freezePanes.freezeRows(1);
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'DONG_HANG!A1:C3',maxChars:900,tableMaxRows:3,tableMaxCellChars:100})).ndjson);
await(await SpreadsheetFile.exportXlsx(wb)).save(path.join(out,'Cap_03_color.xlsx'));

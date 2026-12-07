// Export the existing data using the original CV16 workbook, without extra columns.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const runtime=createRequire(process.execPath);
const {FileBlob,SpreadsheetFile}=await import(pathToFileURL(runtime.resolve('@oai/artifact-tool')).href);
const root=path.dirname(fileURLToPath(import.meta.url));
const base=path.dirname(root);
const template='D:/Study/NLP/Sino_Vietnamese_Sentence_Alignment_Template.xlsx';
const rows=JSON.parse(await fs.readFile(path.join(root,'candidates.json'),'utf8'));
const output=path.join(base,'outputs','cv16_cai_tien_20261129');
const semantic=process.argv.includes('--semantic');
const combinedName=semantic?'Tong_hop_Tach_y.xlsx':'Tong_hop_v2.xlsx';
const capName=cap=>semantic?`${cap}_Tach_y.xlsx`:`${cap}_Theo_template.xlsx`;
await fs.mkdir(output,{recursive:true});
const headers=['Pair_ID','Chinese','Vietnamese','OMISSION','ADDITION','MISSING','Alignment_Type','Punct_Anchor_Match','Label_Target','OCR_Conf_Min','Note'];
const literal=value=>typeof value==='string'&&value.startsWith('=')?`'${value}`:value;
function values(r){
  const trace=`${r.cap} | ${r.status}. Hán/Nôm PDF ${r.source_pages.han.join(', ')}, Việt PDF ${r.source_pages.viet.join(', ')}.`;
  const score=r.score_type==='LaBSE_cosine'&&r.score!=null?` Cosine LaBSE: ${r.score.toFixed(4)}.`:'';
  const note=`${trace}${score} ${r.note}${r.parts>1?' '+r.split_reason:''}`;
  return [r.id,r.han,r.viet,...r.flags,r.alignment_type??null,r.punct_anchor??null,r.label,r.ocr_conf??null,note].map(literal);
}
async function build(selected,destinations,previewName){
  const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(template));
  const sheet=wb.worksheets.getItem('Alignment_Dataset');
  if(JSON.stringify(sheet.getRange('A1:K1').values[0])!==JSON.stringify(headers))throw new Error('Unexpected original template headers');
  // Clear demonstration content, including its automatic label formula.
  sheet.getRange('A3:K7').clear({applyTo:'contents'});
  const last=selected.length+2;
  for(let n=4;n<=last;n++)sheet.getRange(`A${n}:K${n}`).copyFrom(sheet.getRange('A3:K3'),'all');
  const body=selected.map(values);
  sheet.getRange(`A3:K${last}`).values=body;
  sheet.getRange(`A3:K${last}`).format.wrapText=true;
  sheet.getRange(`A3:K${last}`).format.verticalAlignment='center';
  // Retain the original widths, colours, header descriptions and column order.
  for(let i=0;i<body.length;i++){
    const r=body[i];
    const lines=Math.max(Math.ceil(r[0].length/14),Math.ceil(r[1].length/14),Math.ceil(r[2].length/37),Math.ceil(r[10].length/37));
    sheet.getRange(`A${i+3}:K${i+3}`).format.rowHeight=Math.min(409,Math.max(36,(lines+1)*15));
  }
  sheet.getRange(`D3:F${last}`).dataValidation={rule:{type:'list',values:['0','1']}};
  sheet.getRange(`G3:G${last}`).dataValidation={rule:{type:'list',values:['1-1','1-2','2-1','1-N','N-1','N-M','1-0','0-1']}};
  sheet.freezePanes.freezeRows(2);
  wb.recalculate();
  console.log((await wb.inspect({kind:'table',range:'Alignment_Dataset!A1:K3',tableMaxRows:3,tableMaxCols:11,tableMaxCellChars:45,maxChars:1200})).ndjson);
  for(const destination of destinations){
    await fs.mkdir(path.dirname(destination),{recursive:true});
    await(await SpreadsheetFile.exportXlsx(wb)).save(destination);
  }
  if(previewName){
    const preview=await wb.render({sheetName:'Alignment_Dataset',range:'A1:K4',scale:1});
    await fs.writeFile(path.join(root,previewName),new Uint8Array(await preview.arrayBuffer()));
  }
}
if(new Set(rows.map(r=>r.id)).size!==rows.length)throw new Error('Duplicate IDs in the combined dataset');
await build(rows,[path.join(root,combinedName),path.join(output,combinedName)],semantic?'tach_y_preview.png':'template_preview.png');
for(const cap of ['Cap_01','Cap_02','Cap_03']){
  await build(rows.filter(r=>r.cap===cap),[
    path.join(base,cap,'06_Cai_tien',capName(cap)),
    path.join(output,capName(cap)),
  ],cap==='Cap_03'?'cap03_template_preview.png':null);
}
console.log(`Original CV16 template: ${rows.length} rows, 11 columns, one Alignment_Dataset sheet per workbook.`);

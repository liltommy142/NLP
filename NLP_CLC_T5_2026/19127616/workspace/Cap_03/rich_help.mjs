import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const r=createRequire(process.execPath);
const {Workbook}=await import(pathToFileURL(r.resolve('@oai/artifact-tool')).href);
const w=Workbook.create();w.worksheets.add('align');
console.log(w.help('*',{search:'richText|RichText|TextRun',include:'index,examples,notes',maxChars:4500}).ndjson);


import fs from "node:fs/promises";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const requireRuntime = createRequire(process.execPath);
const { FileBlob, SpreadsheetFile } = await import(
  pathToFileURL(requireRuntime.resolve("@oai/artifact-tool")).href
);
const local = (path) => fileURLToPath(new URL(path, import.meta.url));
const headers = ["Pair_ID", "Chinese", "Vietnamese", "OMISSION", "ADDITION", "MISSING",
  "Alignment_Type", "Punct_Anchor_Match", "Label_Target", "OCR_Conf_Min", "Note"];
const reviewHeaders = ["Source_Row", "Excel_Row", "Pair_ID", "Cosine_Similarity", "Review"];
const flags = ["OMISSION", "ADDITION", "MISSING"];

async function readCsv(path, required) {
  const input = (await fs.readFile(local(path), "utf8")).replace(/^\uFEFF/, "");
  const rows = [];
  let row = [];
  for (const [, quoted, plain, delimiter] of input.matchAll(/(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r?\n|$)/g)) {
    row.push(quoted === undefined ? plain : quoted.replaceAll('""', '"'));
    if (delimiter !== ",") {
      if (row.length > 1 || row[0] !== "") rows.push(row);
      row = [];
    }
  }
  const columns = rows.shift() ?? [];
  if (!required.every((column) => columns.includes(column)) ||
      rows.some((values) => values.length !== columns.length)) {
    throw new Error(`Cấu trúc CSV không hợp lệ: ${path}`);
  }
  return rows.map((values) => Object.fromEntries(columns.map((key, i) => [key, values[i]])));
}

function numeric(value, column, min, max, binary = false) {
  if (value.trim() === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number) || number < min || number > max ||
      (binary && number !== 0 && number !== 1)) {
    throw new Error(`Giá trị không hợp lệ trong ${column}: ${value}`);
  }
  return number;
}

const proposals = await readCsv("../02_Doi_chieu/Cap_01_De_xuat.csv", headers);
const review = await readCsv("Cosine/Cap_01_De_xuat_Cosine.csv",
  ["Source_Row", "Pair_ID", "Cosine_Similarity", "Review", "Chinese", "Vietnamese"]);
if (!proposals.length) throw new Error("CSV dóng hàng chưa có dữ liệu.");
const sourceRows = new Set();
const reviewRows = review.map((item) => {
  const source = Number(item.Source_Row);
  const pair = proposals[source - 2];
  if (!Number.isInteger(source) || !pair || sourceRows.has(source) ||
      ["Pair_ID", "Chinese", "Vietnamese"].some((key) => pair[key] !== item[key])) {
    throw new Error(`CSV cosine lệch nguồn ở dòng ${item.Source_Row}. Chạy lại bước 3.`);
  }
  sourceRows.add(source);
  return [source, source + 1, item.Pair_ID,
    numeric(item.Cosine_Similarity, "Cosine_Similarity", -1, 1), item.Review];
});
if (sourceRows.size !== proposals.length) throw new Error("CSV cosine chưa có đủ các hàng từ bước 2.");

const book = await SpreadsheetFile.importXlsx(await FileBlob.load(
  local("../../../../../Sino_Vietnamese_Sentence_Alignment_Template.xlsx")
));
const sheet = book.worksheets.getItem("Alignment_Dataset");
const last = proposals.length + 2;
const rows = proposals.map((item) => {
  const missingSide = !item.Chinese.trim() || !item.Vietnamese.trim();
  const filledAutomatically = flags.some((flag) => !item[flag].trim());
  const reviewNote = missingSide
    ? "Cờ nháp: MISSING=1 vì kết quả dóng có vế trống. Kiểm tra PDF trước khi xác nhận."
    : "Cờ nháp: các ô chưa chấm mặc định 0. Cần đối chiếu ảnh để xác nhận thiếu hoặc thừa ý.";
  return headers.map((column) => {
    if (flags.includes(column)) {
      return numeric(item[column], column, 0, 1, true) ?? Number(column === "MISSING" && missingSide);
    }
    if (column === "Punct_Anchor_Match" || column === "Label_Target") {
      return numeric(item[column], column, 0, 1, true);
    }
    if (column === "OCR_Conf_Min") return numeric(item[column], column, 0, 1);
    if (column === "Note" && filledAutomatically) return [item.Note, reviewNote].filter(Boolean).join(" ");
    return item[column] || null;
  });
});
sheet.getRange(`A3:K${last}`).values = rows;
sheet.getRange(`A3:K${last}`).format.wrapText = true;
sheet.getRange(`A3:K${last}`).format.verticalAlignment = "center";
sheet.getRange("A:A").format.columnWidth = 24;
sheet.getRange("B:B").format.columnWidth = 43;
sheet.getRange("C:C").format.columnWidth = 64;
sheet.getRange("K:K").format.columnWidth = 48;
sheet.freezePanes.freezeRows(2);
sheet.getRange(`D3:F${last}`).dataValidation = { rule: { type: "list", values: ["0", "1"] } };
sheet.getRange(`G3:G${last}`).dataValidation = {
  rule: { type: "list", values: ["1-1", "1-2", "2-1", "1-N", "N-1", "N-M", "1-0", "0-1"] },
};
for (const [index, row] of rows.entries()) {
  const lineCount = Math.max(Math.ceil((row[1]?.length ?? 0) / 20),
    Math.ceil((row[2]?.length ?? 0) / 60), Math.ceil((row[10]?.length ?? 0) / 46));
  sheet.getRange(`A${index + 3}:K${index + 3}`).format.rowHeight = Math.max(36, 17 * (lineCount + 1));
}

const reviewSheet = book.worksheets.add("Cosine_Review");
reviewSheet.getRange("A1:E1").values = [reviewHeaders];
reviewSheet.getRange("A1:E1").format.fill = "#205177";
reviewSheet.getRange("A1:E1").format.font.color = "#FFFFFF";
reviewSheet.getRange("A1:E1").format.font.bold = true;
reviewSheet.getRange(`A2:E${last - 1}`).values = reviewRows;
reviewSheet.getRange(`D2:D${last - 1}`).setNumberFormat("0.0000");
reviewSheet.getRange("A:B").format.columnWidth = 14;
reviewSheet.getRange("C:D").format.columnWidth = 24;
reviewSheet.getRange("E:E").format.columnWidth = 38;
reviewSheet.freezePanes.freezeRows(1);

book.recalculate();
const output = local("Cap_01_Xuat_Nhap.xlsx");
await (await SpreadsheetFile.exportXlsx(book)).save(output);
if (process.argv.includes("--preview")) {
  const preview = await book.render({ sheetName: "Alignment_Dataset", range: "A1:K6", scale: 0.75 });
  await fs.writeFile(local(".xuat_excel_preview.png"), new Uint8Array(await preview.arrayBuffer()));
}
console.log(`Đã xuất ${rows.length} hàng: ${output}`);

from pathlib import Path

import pypdfium2 as pdfium


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "00_Dau_vao" / "PDF" / "Cap_01"
OUTPUT = HERE / "imgFromPdf"
RENDER_SCALE = 2  # 144 DPI


def export_pages(pdf_path):
    with pdfium.PdfDocument(pdf_path) as document:
        destination = OUTPUT / pdf_path.stem
        destination.mkdir(parents=True, exist_ok=True)
        for index in range(len(document)):
            page = document[index]
            try:
                bitmap = page.render(scale=RENDER_SCALE)
                try:
                    with bitmap.to_pil() as image:
                        image.save(destination / f"{index:03d}.png")
                finally:
                    bitmap.close()
            finally:
                page.close()
        print(f"{pdf_path.name}: {len(document)} ảnh trong {destination}", flush=True)


if __name__ == "__main__":
    for filename in ("HAN.pdf", "VIET.pdf"):
        export_pages(SOURCE / filename)

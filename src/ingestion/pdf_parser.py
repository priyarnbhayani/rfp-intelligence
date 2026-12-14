from pathlib import Path
import pymupdf as fitz
from src.core.schemas import DocumentPage


def parse_pdf(source, filename=None):
    raw = Path(source).read_bytes() if filename is None else source
    name = filename or Path(source).name
    if len(raw) > 10 * 1024**2 or not raw.startswith(b"%PDF-"):
        raise ValueError("Select a PDF up to 10 MB.")
    try:
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            if pdf.needs_pass or len(pdf) > 200:
                raise ValueError("Use an unlocked PDF with up to 200 pages.")
            pages, size = [], 0
            for i, page in enumerate(pdf, 1):
                text = page.get_text("text", sort=True).strip()
                size += len(text)
                if size > 1_000_000:
                    raise ValueError("Split large files into smaller sections.")
                pages.append(DocumentPage(filename=name, page_number=i, text=text))
    except (RuntimeError, fitz.FileDataError) as error:
        raise ValueError("The PDF could not be read.") from error
    if not any(p.text for p in pages):
        raise ValueError("No searchable text. Run OCR before uploading.")
    return pages

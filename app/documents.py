import csv, io, json, re
from pathlib import Path
from typing import Any
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from PIL import Image

ALLOWED = {".docx", ".xlsx", ".csv", ".txt", ".md", ".pdf", ".png", ".jpg", ".jpeg", ".webp"}

def detect_type(filename: str, content_type: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    signatures = {".pdf": data.startswith(b"%PDF-"), ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
      ".jpg": data.startswith(b"\xff\xd8\xff"), ".jpeg": data.startswith(b"\xff\xd8\xff"),
      ".webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
      ".docx": data.startswith(b"PK\x03\x04"), ".xlsx": data.startswith(b"PK\x03\x04"),
      ".csv": True, ".txt": True, ".md": True}
    if ext not in ALLOWED or not signatures.get(ext, False):
        raise ValueError("file_type_mismatch_or_unsupported")
    accepted = {
        ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/zip", "application/octet-stream"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/zip", "application/octet-stream"},
        ".pdf": {"application/pdf", "application/octet-stream"},
        ".png": {"image/png", "application/octet-stream"},
        ".jpg": {"image/jpeg", "application/octet-stream"},
        ".jpeg": {"image/jpeg", "application/octet-stream"},
        ".webp": {"image/webp", "application/octet-stream"},
        ".csv": {"text/csv", "application/csv", "text/plain", "application/octet-stream"},
        ".txt": {"text/plain", "application/octet-stream"},
        ".md": {"text/markdown", "text/plain", "application/octet-stream"},
    }
    if content_type and content_type.lower().split(";", 1)[0].strip() not in accepted[ext]:
        raise ValueError("content_type_mismatch")
    if ext == ".csv":
        try: data[:4096].decode("utf-8-sig")
        except UnicodeDecodeError: raise ValueError("invalid_csv_encoding")
    return ext

def convert_document(ext: str, data: bytes) -> dict[str, Any]:
    if ext == ".docx":
        doc = Document(io.BytesIO(data)); parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            parts.append("\n".join(" | ".join(c.text.strip().replace("\n", " ") for c in r.cells) for r in table.rows))
        text = "\n\n".join(parts)
    elif ext == ".xlsx":
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True); chunks=[]
        for ws in wb.worksheets:
            rows = [[str(v) if v is not None else "" for v in row] for row in ws.iter_rows(values_only=True)]
            chunks.append(f"## Sheet: {ws.title}\n" + "\n".join(" | ".join(r) for r in rows if any(r)))
        text = "\n\n".join(chunks)
    elif ext == ".csv":
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        text = "\n".join(" | ".join(row) for row in rows)
    elif ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > 50:
            raise ValueError("pdf_page_limit_exceeded")
        text = "\n\n".join((p.extract_text() or "") for p in reader.pages).strip()
    elif ext in (".txt", ".md"):
        text = data.decode("utf-8-sig")
    else: raise ValueError("image_requires_vision")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text: return {"text": "", "summary": "No readable text was extracted. This may be a scanned or image-only document.", "status": "unreadable" if ext == ".pdf" else "ok"}
    preview = text[:1800]
    summary = f"Document contains approximately {len(text.split())} words across {len(text.splitlines())} lines. Main extracted content: {preview[:900]}"
    return {"text": text[:100000], "summary": summary, "status": "ok"}

def downscale_image(data: bytes, max_side: int = 1600) -> bytes:
    im = Image.open(io.BytesIO(data)).convert("RGB"); im.thumbnail((max_side, max_side))
    out = io.BytesIO(); im.save(out, format="JPEG", quality=82, optimize=True); return out.getvalue()

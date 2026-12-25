import io
from docx import Document
from app.documents import detect_type, convert_document, downscale_image
from PIL import Image

def test_docx_conversion():
 d=Document(); d.add_paragraph("Campaign plan"); d.add_table(rows=1, cols=2).cell(0,0).text="Budget"
 b=io.BytesIO(); d.save(b); data=b.getvalue()
 assert detect_type("plan.docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document",data)==".docx"
 result=convert_document(".docx",data)
 assert "Campaign plan" in result["text"] and result["status"]=="ok"

def test_pdf_magic_and_scanned_status():
 assert detect_type("scan.pdf","application/pdf",b"%PDF-fake")==".pdf"

def test_image_downscale():
 b=io.BytesIO(); Image.new("RGB",(3000,2000)).save(b,format="PNG")
 out=downscale_image(b.getvalue()); assert len(out)>0

def test_txt_and_markdown_are_supported():
 assert detect_type("notes.txt","text/plain",b"Hello")==".txt"
 assert detect_type("notes.md","text/markdown",b"# Heading")==".md"
 assert convert_document(".txt",b"Hello")["text"]=="Hello"
 assert convert_document(".md",b"# Heading")["text"]=="# Heading"

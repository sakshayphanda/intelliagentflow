from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from starlette.concurrency import run_in_threadpool


MAX_PDF_BYTES = 5_000_000
MAX_PDF_PAGES = 40
MAX_PDF_TEXT = 60_000
router = APIRouter()


class PdfPage(BaseModel):
    page: int = Field(ge=1, le=MAX_PDF_PAGES)
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_PDF_TEXT)]


class PdfDocument(BaseModel):
    pages: list[PdfPage]
    page_count: int


def extract_pdf(data: BytesIO) -> PdfDocument:
    if data.read(5) != b"%PDF-":
        raise HTTPException(422, "Choose a valid PDF file.")
    data.seek(0)
    try:
        reader = PdfReader(data)
        if reader.is_encrypted:
            raise HTTPException(422, "Unlock the PDF before uploading it.")
        page_count = len(reader.pages)
        if page_count > MAX_PDF_PAGES:
            raise HTTPException(413, f"Choose a PDF with no more than {MAX_PDF_PAGES} pages.")
        pages = []
        text_length = 0
        for number, page in enumerate(reader.pages, 1):
            text = page.extract_text().strip()
            if text:
                text_length += len(text)
                if text_length > MAX_PDF_TEXT:
                    raise HTTPException(413, "This PDF has too much text. Split it into smaller files.")
                pages.append(PdfPage(page=number, text=text))
    except (PyPdfError, OSError, ValueError, TypeError, KeyError, IndexError, RecursionError) as error:
        raise HTTPException(422, "The PDF could not be read. Try exporting it as a new PDF.") from error
    if not pages:
        raise HTTPException(422, "This PDF has no selectable text. Run OCR on scanned pages before uploading.")
    return PdfDocument(pages=pages, page_count=page_count)


@router.post("/api/pdf/extract")
async def upload_pdf(request: Request) -> PdfDocument:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/pdf":
        raise HTTPException(415, "Upload a PDF file.")
    data = BytesIO()
    async for chunk in request.stream():
        if data.tell() + len(chunk) > MAX_PDF_BYTES:
            raise HTTPException(413, "Choose a PDF no larger than 5 MB.")
        data.write(chunk)
    data.seek(0)
    return await run_in_threadpool(extract_pdf, data)

from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.pdf_documents import MAX_PDF_PAGES, MAX_PDF_TEXT


# The Builder joins extracted pages with two newlines before sending the text.
MAX_WORKFLOW_INPUT = MAX_PDF_TEXT + 2 * (MAX_PDF_PAGES - 1)
SINGLE_CALL_TEXT_LIMIT = 10_000
document_splitter = RecursiveCharacterTextSplitter(chunk_size=6_000, chunk_overlap=400)

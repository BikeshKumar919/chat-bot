
from io import BytesIO
from pathlib import Path

import pymupdf
from docx import Document


def _extract_pdf_document(pdf) -> str:
    text = [page.get_text("text") for page in pdf]
    return "\n".join(text).strip()


def _extract_docx_document(document: Document) -> str:
    text = []

    # Extract paragraphs
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            text.append(paragraph.text.strip())

    # Extract tables (many resumes use tables)
    for table in document.tables:
        for row in table.rows:
            row_text = [
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            ]

            if row_text:
                text.append(" | ".join(row_text))

    return "\n".join(text).strip()


def extract_pdf_text(file_path: Path) -> str:
    """
    Extract text from a PDF resume.
    """
    with pymupdf.open(file_path) as pdf:
        return _extract_pdf_document(pdf)


def extract_docx_text(file_path: Path) -> str:
    """
    Extract text from a DOCX resume.
    """
    document = Document(file_path)
    return _extract_docx_document(document)


def extract_resume_text(file_path: Path) -> str:
    """
    Identify file type and extract resume text.
    """
    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf_text(file_path)
    if extension == ".docx":
        return extract_docx_text(file_path)
    raise ValueError(f"Unsupported file format: {extension}")


def extract_resume_text_from_bytes(content: bytes, filename: str) -> str:
    """
    Extract text from in-memory PDF or DOCX resume bytes.
    """
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            return _extract_pdf_document(pdf)
    if extension == ".docx":
        document = Document(BytesIO(content))
        return _extract_docx_document(document)
    raise ValueError(f"Unsupported file format: {extension}")

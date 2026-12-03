from io import BytesIO


def extract_text(uploaded_file):
    """Extract text from a PDF, DOCX or TXT CV upload."""
    name = uploaded_file.name.lower()
    raw = uploaded_file.getvalue()

    if name.endswith(".txt"):
        return raw.decode("utf-8", errors="ignore")

    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(raw))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            raise ValueError(f"Could not read PDF: {exc}") from exc

    if name.endswith(".docx"):
        try:
            from docx import Document
            document = Document(BytesIO(raw))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        except Exception as exc:
            raise ValueError(f"Could not read DOCX: {exc}") from exc

    raise ValueError("Unsupported file type. Use PDF, DOCX or TXT.")

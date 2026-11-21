import io
from pypdf import PdfReader


def extract_text_from_pdf(file_input) -> str:
    """
    Extracts plain text from a PDF file.
    file_input can be a filepath (str) or a file-like object / UploadedFile (bytes/io.BytesIO).
    """
    try:
        if isinstance(file_input, (str, bytes)):
            reader = PdfReader(io.BytesIO(file_input) if isinstance(file_input, bytes) else file_input)
        else:
            # Handles Streamlit's UploadedFile directly
            reader = PdfReader(file_input)

        text_content = []
        for page_idx, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                text_content.append(page_text.strip())

        return "\n\n".join(text_content).strip()
    except Exception as e:
        return f"Error reading PDF: {str(e)}"

"""Render PDF pages to images, ask the model for fields, keep the source page of each value."""
import base64
import io
import os

import pypdfium2 as pdfium
from pydantic import BaseModel, model_validator

# "provider:model" for any LangChain chat provider, e.g. ollama:kimi-k3:cloud or google_genai:gemini-helium.
MODEL = os.environ.get("MODEL", "google_genai:gemini-helium")
# shortcut: every page goes in one request (20 MB inline limit); batch the pages when documents get longer.
MAX_PAGES = 20

PROMPT = """You are reading a scanned document. Its pages follow, each one after its page number.

Extract these fields: {names}

For each field return:
- name: exactly as written above
- value: exactly as printed in the document. Do not translate, reformat or correct it.
- page: the number of the page where the value is printed
- quote: the printed text around the value, a few words

If a field is not in the document, return null for value, page and quote. Do not guess."""


class Field(BaseModel):
    name: str
    value: str | None
    page: int | None
    quote: str | None


class Extraction(BaseModel):
    fields: list[Field]

    @model_validator(mode="before")
    @classmethod
    def wrap_bare_list(cls, data):
        # Not every provider enforces the schema: Ollama cloud models return the rows without the wrapper.
        return {"fields": data} if isinstance(data, list) else data


def render_pages(pdf_bytes: bytes) -> list[bytes]:
    """One JPEG per page. Raises pdfium.PdfiumError for a file that is not a PDF."""
    pdf = pdfium.PdfDocument(pdf_bytes)
    if len(pdf) > MAX_PAGES:
        raise ValueError(f"The document has {len(pdf)} pages. The limit is {MAX_PAGES}.")
    pages = []
    for page in pdf:
        buf = io.BytesIO()
        page.render(scale=2).to_pil().convert("RGB").save(buf, "JPEG", quality=85)
        pages.append(buf.getvalue())
    return pages


def ask_model(pages: list[bytes], names: list[str]) -> Extraction:
    from langchain.chat_models import init_chat_model

    content = [{"type": "text", "text": PROMPT.format(names="; ".join(names))}]
    for number, jpeg in enumerate(pages, 1):
        content.append({"type": "text", "text": f"Page {number}:"})
        content.append({"type": "image", "base64": base64.b64encode(jpeg).decode(), "mime_type": "image/jpeg"})
    # The provider comes from MODEL alone; its API key is read from that provider's usual environment variable.
    model = init_chat_model(MODEL).with_structured_output(Extraction)
    return model.invoke([{"role": "user", "content": content}])


def extract_fields(pages: list[bytes], names: list[str]) -> list[Field]:
    """One row per requested name, in the order asked. Never trusts a page number it cannot show."""
    found = {f.name: f for f in ask_model(pages, names).fields}
    rows = []
    for name in names:
        row = found.get(name) or Field(name=name, value=None, page=None, quote=None)
        if row.value is None:
            row.page = row.quote = None
        elif row.page is not None and not 1 <= row.page <= len(pages):
            row.page = None
        rows.append(row)
    return rows

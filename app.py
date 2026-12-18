"""Upload a scanned PDF, name the fields you want, get each value with the page it came from."""
import base64
import logging
from pathlib import Path

import pypdfium2 as pdfium
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

import extract as ex

MAX_BYTES = 20 * 1024 * 1024
log = logging.getLogger("uvicorn.error")
app = FastAPI(title="PDF field extraction demo")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/extract")
def extract(file: UploadFile = File(...), fields: str = Form(...)):
    names = list(dict.fromkeys(n.strip() for n in fields.split(",") if n.strip()))
    if not names or len(names) > 30 or any(len(n) > 80 for n in names):
        raise HTTPException(400, "Give 1 to 30 field names, separated by commas, each up to 80 characters.")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB.")
    try:
        pages = ex.render_pages(data)
    except pdfium.PdfiumError:
        raise HTTPException(400, "This file is not a readable PDF.")
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        rows = ex.extract_fields(pages, names)
    except Exception:
        log.exception("extraction failed")
        raise HTTPException(502, f"The model call to {ex.MODEL} failed. Check its API key or server, and the log.")
    # Pages go back in the response, so nothing the user uploads is stored on the server.
    return {"fields": [r.model_dump() for r in rows], "pages": [base64.b64encode(p).decode() for p in pages]}

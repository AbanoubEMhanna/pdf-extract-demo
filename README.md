# PDF field extraction demo

Upload a scanned PDF in Arabic or English, name the fields you need, and get each value back with the page it was read from. A reviewer selects the page number and checks the value against the scan.

All sample documents are made up. No real company or person appears in them.

## How it works

1. **Page render.** `pypdfium2` turns each PDF page into an image. Scans have no text layer, so nothing is read from the PDF itself.
2. **Vision extraction.** The pages go to a Gemini model with the list of fields. The answer must match a Pydantic schema: `name`, `value`, `page`, `quote`.
3. **Citation check.** A page number that does not exist in the document is dropped. A field the model did not find comes back as `null`, never as a guess.
4. **Review.** The web page shows the fields next to the scan. The upload is not stored on the server.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export GEMINI_API_KEY=your-key
.venv/bin/uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000 and try a file from `samples/`.

With Docker:

```bash
docker build -t pdf-extract-demo .
docker run -p 8000:8000 -e GEMINI_API_KEY=your-key pdf-extract-demo
```

The model defaults to `gemini-helium`. Set `GEMINI_MODEL` to use another one.

## API

`POST /extract` as multipart form data: `file` (the PDF) and `fields` (names separated by commas).

```json
{
  "fields": [
    {"name": "Total amount", "value": "4,275.50", "page": 2, "quote": "Total amount (USD) 4,275.50"},
    {"name": "IBAN", "value": null, "page": null, "quote": null}
  ],
  "pages": ["<base64 JPEG of page 1>", "<base64 JPEG of page 2>"]
}
```

Interactive docs are at `/docs`.

## Measure accuracy

`samples/gold.json` holds the expected value and page for every field in the sample scans, including one field that is missing on purpose.

```bash
.venv/bin/python eval.py
```

It prints each field as `ok` or `MISS` and the total, and exits with an error if any field is wrong. Run it after changing the prompt or the model.

## Tests

```bash
.venv/bin/python -m pytest -q
```

The tests replace the model with a stub, so they need no API key.

## Rebuild the samples

```bash
.venv/bin/python make_samples.py
```

This needs Google Chrome on macOS. It prints two HTML documents to PDF, then tilts and adds noise to each page so the result has no text layer.

## Limits

- Up to 20 pages and 20 MB per file. All pages go to the model in one request.
- No login and no rate limit. Put it behind your own auth before exposing it.
- Accuracy depends on the model and the scan quality. Use `eval.py` with your own labelled samples before relying on it.

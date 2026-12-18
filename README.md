# PDF field extraction demo

Upload a scanned PDF in Arabic or English, name the fields you need, and get each value back with the page it was read from. A reviewer selects the page number and checks the value against the scan.

The model provider is one setting. The same code runs on Gemini, on an Ollama cloud model, or on a model that runs fully on your own machine.

![An Arabic invoice scan with six requested fields, each value shown next to the page it was read from](docs/arabic-invoice-page-1.jpg)

All sample documents are made up. No real company or person appears in them.

## What it looks like

Every screenshot here is a real run on `ollama:kimi-k3:cloud` against the files in `samples/`, taken on 2026-12-18. Nothing is mocked.

**Arabic invoice.** Six fields were requested. Five were found, and the purchase order number, which the invoice does not contain, comes back as "Not found" instead of a guess. Selecting a page number shows that page of the scan, so the total on page 2 can be checked against the printed table.

![The same invoice with page 2 selected, showing the totals table next to the extracted total and due date](docs/arabic-invoice-page-2.jpg)

**English purchase order.** Same code, same model, different language. The IBAN is not in the document.

![An English purchase order scan with five fields found and the IBAN reported as not found](docs/english-purchase-order.jpg)

**A file that is not a PDF** gets a plain message, and the previous result is cleared.

![The form showing the message "This file is not a readable PDF."](docs/error-not-a-pdf.jpg)

**On a phone** the form and the table stack in one column.

<img src="docs/mobile.jpg" alt="The Arabic invoice result on a 375-pixel-wide screen" width="320">

**The API** has interactive docs at `/docs`.

![The Swagger page for POST /extract with its file and fields inputs](docs/api-docs.jpg)

## How it works

1. **Page render.** `pypdfium2` turns each PDF page into an image. Scans have no text layer, so nothing is read from the PDF itself.
2. **Vision extraction.** The pages go to a vision model with the list of fields. The answer must match a Pydantic schema: `name`, `value`, `page`, `quote`.
3. **Citation check.** A page number that does not exist in the document is dropped. A field the model did not find comes back as `null`, never as a guess.
4. **Review.** The web page shows the fields next to the scan. The upload is not stored on the server.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
MODEL=ollama:kimi-k3:cloud .venv/bin/uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000 and try a file from `samples/`.

## Switch the model or the provider

Set `MODEL` to `provider:model`. No code changes. The call goes through LangChain's `init_chat_model`, so any LangChain chat provider with vision and structured output works once its package is installed.

| `MODEL` | Runs on | What it needs |
|---|---|---|
| `google_genai:gemini-helium` (default) | Google Gemini API | `GOOGLE_API_KEY` or `GEMINI_API_KEY` |
| `ollama:kimi-k3:cloud` | Ollama cloud | Ollama installed and `ollama signin` |
| `ollama:glm-5.3-flash:cloud` | Ollama cloud | Ollama installed and `ollama signin` |
| `ollama:gemma4:26b` | Your own machine, offline | Ollama and `ollama pull gemma4:26b` |

The local option matters when documents must not leave the building.

With Docker:

```bash
docker build -t pdf-extract-demo .
docker run -p 8000:8000 -e MODEL=google_genai:gemini-helium -e GOOGLE_API_KEY=your-key pdf-extract-demo
```

To reach an Ollama server from inside the container, also set `OLLAMA_HOST`, for example `-e OLLAMA_HOST=http://host.docker.internal:11434`.

## Measure accuracy

`samples/gold.json` holds the expected value and page for every field in the sample scans, including one field that is missing on purpose.

```bash
MODEL=ollama:kimi-k3:cloud .venv/bin/python eval.py
```

It prints each field as `ok` or `MISS` and the total, and exits with an error if any field is wrong. Run it after changing the prompt or the model. Real output:

```text
invoice-ar.pdf
  ok   رقم الفاتورة: got 'INV-2026-0147' p.1, expected 'INV-2026-0147' p.1
  ok   تاريخ الفاتورة: got '2026-11-03' p.1, expected '2026-11-03' p.1
  ok   اسم العميل: got 'مؤسسة الأفق للتجارة' p.1, expected 'مؤسسة الأفق للتجارة' p.1
  ok   الإجمالي شامل الضريبة: got '21,160.00' p.2, expected '21,160.00' p.2
  ok   تاريخ الاستحقاق: got '2026-12-03' p.2, expected '2026-12-03' p.2
  ok   رقم أمر الشراء: got None p.None, expected None p.None
purchase-order-en.pdf
  ok   PO number: got 'PO-88213' p.1, expected 'PO-88213' p.1
  ok   Order date: got '2026-10-19' p.1, expected '2026-10-19' p.1
  ok   Vendor name: got 'Cedar Office Supplies' p.1, expected 'Cedar Office Supplies' p.1
  ok   Total amount: got '4,275.50' p.2, expected '4,275.50' p.2
  ok   Payment terms: got 'Net 30' p.2, expected 'Net 30' p.2
11/11 fields correct (value and page) with ollama:kimi-k3:cloud
```

Results on the two sample scans (11 fields, value and page both correct), measured on 2026-12-18:

| `MODEL` | Correct |
|---|---|
| `ollama:kimi-k3:cloud` | 11 / 11 |
| `ollama:glm-5.3-flash:cloud` | 11 / 11 |
| `ollama:gemma4:26b` (local) | 11 / 11 |
| `google_genai:gemini-helium` | not measured yet |

Two clean samples are a smoke test, not a benchmark. Measure on your own labelled documents before relying on a model.

## API

`POST /extract` as multipart form data: `file` (the PDF) and `fields` (names separated by commas).

```bash
curl -F file=@samples/purchase-order-en.pdf --form-string "fields=PO number, Total amount, IBAN" http://127.0.0.1:8000/extract
```

A real response for that request (page images shortened):

```json
{
  "fields": [
    {"name": "PO number", "value": "PO-88213", "page": 1, "quote": "PO number PO-88213"},
    {"name": "Total amount", "value": "4,275.50", "page": 2, "quote": "Total amount (USD) 4,275.50"},
    {"name": "IBAN", "value": null, "page": null, "quote": null}
  ],
  "pages": ["<base64 JPEG of page 1>", "<base64 JPEG of page 2>"]
}
```

| Status | When |
|---|---|
| 400 | The file is not a readable PDF, it has more than 20 pages, or the field list is empty, longer than 30 names, or has a name over 80 characters |
| 413 | The file is larger than 20 MB |
| 502 | The model call failed |

Interactive docs are at `/docs`.

## Tests

```bash
.venv/bin/python -m pytest -q
```

The tests replace the model with a stub, so they need no API key and no Ollama.

## Rebuild the samples

```bash
.venv/bin/python make_samples.py
```

This needs Google Chrome on macOS. It prints two HTML documents to PDF, then tilts and adds noise to each page so the result has no text layer.

## Limits

- Up to 20 pages and 20 MB per file. All pages go to the model in one request.
- No login and no rate limit. Put it behind your own auth before exposing it.
- Not every provider enforces the output schema. The answer is validated after the call, and a wrong shape is an error, not a silent wrong value.
- Accuracy depends on the model and the scan quality.

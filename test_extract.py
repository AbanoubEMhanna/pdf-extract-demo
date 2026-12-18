import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import extract as ex
from app import app


def pdf(pages: int) -> bytes:
    buf = io.BytesIO()
    blank = [Image.new("RGB", (200, 280), "white") for _ in range(pages)]
    blank[0].save(buf, "PDF", save_all=True, append_images=blank[1:])
    return buf.getvalue()


@pytest.fixture
def model(monkeypatch):
    """Stands in for the model: returns whatever rows the test sets."""
    answer = {"fields": []}
    monkeypatch.setattr(ex, "ask_model", lambda pages, names: ex.Extraction.model_validate(answer))
    return answer


def test_rows_follow_the_request_and_bad_citations_are_dropped(model):
    model["fields"] = [
        {"name": "Extra", "value": "not asked for", "page": 1, "quote": "x"},
        {"name": "Total", "value": "4,275.50", "page": 2, "quote": "Total amount 4,275.50"},
        {"name": "Date", "value": "2026-10-19", "page": 9, "quote": "Order date"},
        {"name": "IBAN", "value": None, "page": 1, "quote": "guess"},
    ]
    rows = ex.extract_fields(ex.render_pages(pdf(2)), ["Date", "Total", "IBAN", "Missing"])

    assert [r.name for r in rows] == ["Date", "Total", "IBAN", "Missing"]
    assert (rows[0].value, rows[0].page) == ("2026-10-19", None)  # page 9 does not exist
    assert (rows[1].value, rows[1].page) == ("4,275.50", 2)
    assert (rows[2].value, rows[2].page, rows[2].quote) == (None, None, None)
    assert rows[3].value is None  # the model skipped it


def test_rows_without_the_fields_wrapper_are_accepted():
    rows = [{"name": "Total", "value": "10", "page": 1, "quote": "Total 10"}]
    assert ex.Extraction.model_validate(rows) == ex.Extraction.model_validate({"fields": rows})


def test_api_returns_fields_and_page_images(model):
    model["fields"] = [{"name": "Total", "value": "10", "page": 1, "quote": "Total 10"}]
    res = TestClient(app).post("/extract", files={"file": ("a.pdf", pdf(1))}, data={"fields": "Total, Total"})

    assert res.status_code == 200
    assert res.json()["fields"] == [{"name": "Total", "value": "10", "page": 1, "quote": "Total 10"}]
    assert len(res.json()["pages"]) == 1


@pytest.mark.parametrize("content,fields,status", [
    (b"not a pdf", "Total", 400),
    (pdf(1), " , ", 400),
    (pdf(ex.MAX_PAGES + 1), "Total", 400),
])
def test_api_rejects_bad_input(model, content, fields, status):
    res = TestClient(app).post("/extract", files={"file": ("a.pdf", content)}, data={"fields": fields})
    assert res.status_code == status


def test_model_failure_is_a_502_not_a_crash(monkeypatch):
    monkeypatch.setattr(ex, "ask_model", lambda pages, names: None)  # what LangChain returns for unparseable output
    res = TestClient(app).post("/extract", files={"file": ("a.pdf", pdf(1))}, data={"fields": "Total"})
    assert res.status_code == 502

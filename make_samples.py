"""Build the sample scans in samples/ and their expected answers (gold.json).

Every company, person and number here is made up. The pages are printed with headless Chrome,
then turned into tilted, noisy images so the PDFs have no text layer, like a real scan.
"""
import json
import subprocess
import tempfile
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OUT = Path(__file__).parent / "samples"

CSS = """<meta charset="utf-8"><style>
@page { size: A4; margin: 22mm; }
body { font: 15px/1.7 "Geeza Pro", "Helvetica Neue", Arial, sans-serif; color: #111; }
section { page-break-after: always; } section:last-child { page-break-after: auto; }
h1 { font-size: 26px; border-bottom: 3px solid #111; padding-bottom: 6px; }
table { width: 100%; border-collapse: collapse; margin: 18px 0; }
td, th { border: 1px solid #555; padding: 8px 10px; text-align: start; }
th { background: #eee; } .meta td:first-child { width: 38%; font-weight: bold; background: #f5f5f5; }
.note { margin-top: 28px; font-size: 13px; color: #333; }
</style>"""

SAMPLES = {
    "invoice-ar.pdf": {
        "html": """<html lang="ar" dir="rtl">%s<body>
<section>
  <h1>فاتورة ضريبية</h1>
  <p>شركة النخيل للتوريدات المكتبية<br>الرياض، المملكة العربية السعودية</p>
  <table class="meta">
    <tr><td>رقم الفاتورة</td><td>INV-2026-0147</td></tr>
    <tr><td>تاريخ الفاتورة</td><td>2026-11-03</td></tr>
    <tr><td>اسم العميل</td><td>مؤسسة الأفق للتجارة</td></tr>
    <tr><td>عنوان العميل</td><td>جدة، حي الروضة، شارع الأمير سلطان</td></tr>
  </table>
  <table>
    <tr><th>الصنف</th><th>الكمية</th><th>سعر الوحدة</th><th>المبلغ</th></tr>
    <tr><td>مكتب خشبي 160 سم</td><td>8</td><td>1,250.00</td><td>10,000.00</td></tr>
    <tr><td>كرسي مكتبي دوّار</td><td>12</td><td>450.00</td><td>5,400.00</td></tr>
    <tr><td>خزانة ملفات معدنية</td><td>6</td><td>500.00</td><td>3,000.00</td></tr>
  </table>
  <p class="note">يتبع في الصفحة التالية: الإجماليات وبيانات السداد.</p>
</section>
<section>
  <h1>الإجماليات وبيانات السداد</h1>
  <table class="meta">
    <tr><td>الإجمالي قبل الضريبة (ريال سعودي)</td><td>18,400.00</td></tr>
    <tr><td>ضريبة القيمة المضافة 15%% (ريال سعودي)</td><td>2,760.00</td></tr>
    <tr><td>الإجمالي شامل الضريبة (ريال سعودي)</td><td>21,160.00</td></tr>
    <tr><td>تاريخ الاستحقاق</td><td>2026-12-03</td></tr>
    <tr><td>طريقة السداد</td><td>تحويل بنكي</td></tr>
  </table>
  <p class="note">هذه فاتورة تجريبية لأغراض العرض فقط، وجميع بياناتها غير حقيقية.</p>
</section></body></html>""",
        "gold": {
            "رقم الفاتورة": {"value": "INV-2026-0147", "page": 1},
            "تاريخ الفاتورة": {"value": "2026-11-03", "page": 1},
            "اسم العميل": {"value": "مؤسسة الأفق للتجارة", "page": 1},
            "الإجمالي شامل الضريبة": {"value": "21,160.00", "page": 2},
            "تاريخ الاستحقاق": {"value": "2026-12-03", "page": 2},
            "رقم أمر الشراء": {"value": None, "page": None},  # not in the document on purpose
        },
    },
    "purchase-order-en.pdf": {
        "html": """<html lang="en">%s<body>
<section>
  <h1>Purchase Order</h1>
  <p>Northwind Trading LLC<br>Dubai, United Arab Emirates</p>
  <table class="meta">
    <tr><td>PO number</td><td>PO-88213</td></tr>
    <tr><td>Order date</td><td>2026-10-19</td></tr>
    <tr><td>Vendor name</td><td>Cedar Office Supplies</td></tr>
    <tr><td>Ship to</td><td>Warehouse 4, Jebel Ali Free Zone</td></tr>
  </table>
  <table>
    <tr><th>Item</th><th>Qty</th><th>Unit price</th><th>Amount</th></tr>
    <tr><td>A4 copy paper, 80 gsm, box of 5 reams</td><td>120</td><td>18.50</td><td>2,220.00</td></tr>
    <tr><td>Laser toner cartridge, black</td><td>25</td><td>64.00</td><td>1,600.00</td></tr>
    <tr><td>Whiteboard markers, pack of 10</td><td>41</td><td>11.11</td><td>455.50</td></tr>
  </table>
  <p class="note">Totals and terms continue on the next page.</p>
</section>
<section>
  <h1>Totals and terms</h1>
  <table class="meta">
    <tr><td>Total amount (USD)</td><td>4,275.50</td></tr>
    <tr><td>Delivery date</td><td>2026-11-02</td></tr>
    <tr><td>Payment terms</td><td>Net 30</td></tr>
  </table>
  <p class="note">This is a sample document for demonstration. All details are fictional.</p>
</section></body></html>""",
        "gold": {
            "PO number": {"value": "PO-88213", "page": 1},
            "Order date": {"value": "2026-10-19", "page": 1},
            "Vendor name": {"value": "Cedar Office Supplies", "page": 1},
            "Total amount": {"value": "4,275.50", "page": 2},
            "Payment terms": {"value": "Net 30", "page": 2},
        },
    },
}


def scan(page) -> Image.Image:
    img = page.render(scale=2).to_pil().convert("L").rotate(0.7, resample=Image.BICUBIC, fillcolor=255)
    return Image.blend(img, Image.effect_noise(img.size, 60), 0.12)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, sample in SAMPLES.items():
            html, printed = Path(tmp, "page.html"), Path(tmp, "printed.pdf")
            html.write_text(sample["html"] % CSS, encoding="utf-8")
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--print-to-pdf={printed}", html.as_uri()], check=True, capture_output=True)
            images = [scan(p) for p in pdfium.PdfDocument(printed)]
            images[0].save(OUT / name, "PDF", save_all=True, append_images=images[1:], resolution=144)
            print(name, len(images), "pages")
    gold = {name: sample["gold"] for name, sample in SAMPLES.items()}
    (OUT / "gold.json").write_text(json.dumps(gold, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

"""Run the samples through the model and compare with samples/gold.json. Needs GEMINI_API_KEY."""
import json
import re
import sys
from pathlib import Path

import extract as ex

SAMPLES = Path(__file__).parent / "samples"


def norm(value: str | None) -> str | None:
    """Spacing, commas and letter case do not count as a difference."""
    return None if value is None else re.sub(r"[\s,]", "", value).casefold()


if __name__ == "__main__":
    gold = json.loads((SAMPLES / "gold.json").read_text(encoding="utf-8"))
    right = total = 0
    for filename, expected in gold.items():
        pages = ex.render_pages((SAMPLES / filename).read_bytes())
        print(f"\n{filename}")
        for row in ex.extract_fields(pages, list(expected)):
            want = expected[row.name]
            ok = norm(row.value) == norm(want["value"]) and row.page == want["page"]
            right, total = right + ok, total + 1
            print(f"  {'ok  ' if ok else 'MISS'} {row.name}: got {row.value!r} p.{row.page}, "
                  f"expected {want['value']!r} p.{want['page']}")
    print(f"\n{right}/{total} fields correct (value and page) with {ex.MODEL}")
    sys.exit(right != total)

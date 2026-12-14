from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "sources"
SOURCES.mkdir(parents=True, exist_ok=True)
URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC4653184/"


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            values = dict(attrs)
            if values.get("href"):
                self.links.append({"href": values["href"] or "", "id": values.get("id") or ""})


request = Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; Q0Q1-source-inventory/1.0)"})
retrieved_at = datetime.now(timezone.utc).isoformat()
with urlopen(request, timeout=60) as response:
    payload = response.read()
    final_url = response.geturl()
    content_type = response.headers.get("Content-Type")
    status = response.status

path = SOURCES / "zabransky-2015-pmc4653184.html"
path.write_bytes(payload)
record = {
    "url": URL,
    "final_url": final_url,
    "retrieved_at": retrieved_at,
    "http_status": status,
    "content_type": content_type,
    "bytes": len(payload),
    "sha256": hashlib.sha256(payload).hexdigest(),
    "path": str(path.relative_to(ROOT)),
}
(SOURCES / "article-download-receipt.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
parser = LinkParser()
parser.feed(payload.decode("utf-8"))
selected = sorted({link["href"] for link in parser.links if any(token in link["href"].lower() for token in ("sapp", "supp", ".pdf", "license", "copyright"))})
print(json.dumps({"download": record, "selected_links": selected}, indent=2))

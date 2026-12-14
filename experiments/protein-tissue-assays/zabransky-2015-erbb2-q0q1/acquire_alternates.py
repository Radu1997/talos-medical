from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "sources"
ITEMS = [
    ("europepmc_full_text_xml", "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC4653184/fullTextXML", "europepmc-PMC4653184-fulltext.xml"),
    ("europepmc_article_metadata", "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:26508629&format=json", "europepmc-26508629-metadata.json"),
    ("europepmc_supplement", "https://europepmc.org/articles/PMC4653184/bin/pnas.1516853112.sapp.pdf", "europepmc-pnas.1516853112.sapp.pdf"),
    ("europepmc_article_pdf", "https://europepmc.org/backend/ptpmcrender.fcgi?accid=PMC4653184&blobtype=pdf", "europepmc-pnas.201516853.pdf"),
]
receipts = []
for index, (source_id, url, filename) in enumerate(ITEMS):
    if index:
        time.sleep(0.5)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; Q0Q1-source-inventory/1.0)"})
    try:
        with urlopen(request, timeout=120) as response:
            payload = response.read()
            status = response.status
            final_url = response.geturl()
            content_type = response.headers.get("Content-Type")
            error = None
    except HTTPError as exc:
        payload = exc.read()
        status = exc.code
        final_url = exc.geturl()
        content_type = exc.headers.get("Content-Type")
        error = str(exc)
    path = SOURCES / filename
    path.write_bytes(payload)
    receipt = {
        "source_id": source_id,
        "url": url,
        "final_url": final_url,
        "retrieved_at": retrieved_at,
        "http_status": status,
        "content_type": content_type,
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "path": str(path.relative_to(ROOT)),
        "error": error,
        "pdf_magic": payload.startswith(b"%PDF-"),
    }
    receipts.append(receipt)
    print(json.dumps(receipt))
(SOURCES / "alternate-download-receipts.json").write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")

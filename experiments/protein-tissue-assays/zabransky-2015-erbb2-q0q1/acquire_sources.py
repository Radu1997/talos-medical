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
SOURCES.mkdir(parents=True, exist_ok=True)
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
ITEMS = [
    ("zabransky_supplement", "https://pmc.ncbi.nlm.nih.gov/articles/instance/4653184/bin/pnas.1516853112.sapp.pdf", "pnas.1516853112.sapp.pdf"),
    ("zabransky_article_pdf", "https://pmc.ncbi.nlm.nih.gov/articles/PMC4653184/pdf/pnas.201516853.pdf", "pnas.201516853.pdf"),
    ("pmc_oa_lookup", "https://pmc.ncbi.nlm.nih.gov/utils/oa/oa.fcgi?id=PMC4653184", "pmc4653184-oa-response.xml"),
    ("pmc_oa_lookup_legacy", "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi?id=PMC4653184", "pmc4653184-oa-response-legacy.xml"),
    ("pmc_copyright", "https://pmc.ncbi.nlm.nih.gov/about/copyright/", "pmc-copyright.html"),
    ("ncbi_policies", "https://www.ncbi.nlm.nih.gov/home/about/policies/", "ncbi-data-use-policies.html"),
    ("pnas_article", "https://www.pnas.org/doi/10.1073/pnas.1516853112", "pnas-article-landing.html"),
    ("nm_004448_3_fasta", f"{EFETCH}?db=nuccore&id=NM_004448.3&rettype=fasta&retmode=text", "NM_004448.3.fasta"),
    ("nm_004448_3_genbank", f"{EFETCH}?db=nuccore&id=NM_004448.3&rettype=gb&retmode=text", "NM_004448.3.gb"),
    ("nm_004448_4_fasta", f"{EFETCH}?db=nuccore&id=NM_004448.4&rettype=fasta&retmode=text", "NM_004448.4.fasta"),
    ("nm_004448_4_genbank", f"{EFETCH}?db=nuccore&id=NM_004448.4&rettype=gb&retmode=text", "NM_004448.4.gb"),
    ("np_004439_2_fasta", f"{EFETCH}?db=protein&id=NP_004439.2&rettype=fasta&retmode=text", "NP_004439.2.fasta"),
    ("np_004439_2_genbank", f"{EFETCH}?db=protein&id=NP_004439.2&rettype=gb&retmode=text", "NP_004439.2.gb"),
]

receipts = []
for index, (source_id, url, filename) in enumerate(ITEMS):
    if index:
        time.sleep(0.4)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; Q0Q1-source-inventory/1.0)"})
    status = None
    final_url = None
    content_type = None
    error = None
    try:
        with urlopen(request, timeout=90) as response:
            payload = response.read()
            status = response.status
            final_url = response.geturl()
            content_type = response.headers.get("Content-Type")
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
(SOURCES / "download-receipts.json").write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")

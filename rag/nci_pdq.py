"""Small, source-preserving retriever for current NCI clinician PDQ pages."""

from __future__ import annotations

from datetime import date
from html.parser import HTMLParser
import re
import requests


PDQ = {
    "breast": {
        "id": "NCI-BREAST-PDQ",
        "title": "Breast Cancer Treatment (PDQ®)–Health Professional Version",
        "url": "https://www.cancer.gov/types/breast/hp/breast-treatment-pdq",
    },
    "prostate": {
        "id": "NCI-PROSTATE-PDQ",
        "title": "Prostate Cancer Treatment (PDQ®)–Health Professional Version",
        "url": "https://www.cancer.gov/types/prostate/hp/prostate-treatment-pdq",
    },
    "peritoneal": {
        "id": "NCI-OVARIAN-PERITONEAL-PDQ",
        "title": "Ovarian Epithelial, Fallopian Tube, and Primary Peritoneal Cancer Treatment (PDQ®)–Health Professional Version",
        "url": "https://www.cancer.gov/types/ovarian/hp/ovarian-epithelial-treatment-pdq",
    },
}


class _Blocks(HTMLParser):
    BLOCKS = {"p", "li"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.active = False
        self.items = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCKS:
            self.active = True
            self.parts = []

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.active and tag in self.BLOCKS:
            value = re.sub(r"\s+", " ", " ".join(self.parts)).strip()
            if len(value) >= 80:
                self.items.append(value)
            self.parts = []
            self.active = False


def retrieve_pdq(family: str, *, timeout: float = 25.0, max_passages: int = 24) -> dict:
    """Fetch and rank exact treatment passages from the official NCI PDQ page.

    These passages support conditional discussion only. Their retrieval does
    not establish patient-specific eligibility or constitute a guideline order.
    """
    family = str(family).casefold()
    source = PDQ.get(family)
    if source is None:
        return {"source": None, "passages": [], "retrieved": date.today().isoformat()}
    response = requests.get(
        source["url"],
        timeout=timeout,
        headers={"User-Agent": "OnkoRAG research prototype (source retrieval)"},
    )
    response.raise_for_status()
    parser = _Blocks()
    parser.feed(response.text)
    candidates = []
    for text in parser.items:
        low = text.casefold()
        if not any(
            term in low
            for term in (
                "treatment",
                "therapy",
                "surgery",
                "chemotherapy",
                "radiation",
                "radiotherapy",
                "surveillance",
            )
        ):
            continue
        if low.endswith(("include:", "as follows:", "are as follows:")):
            continue
        score = 0
        if re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|μg|g|mg/m2|mg/m²|gy|units?)\b", low):
            score += 10
        if any(
            term in low
            for term in ("dose", "dosage", "every 3 weeks", "every 21 days", "per cycle", "cycles")
        ):
            score += 6
        if any(
            term in low
            for term in (
                "carboplatin",
                "cisplatin",
                "paclitaxel",
                "docetaxel",
                "doxorubicin",
                "tamoxifen",
                "trastuzumab",
                "letrozole",
                "abiraterone",
                "enzalutamide",
                "leuprolide",
            )
        ):
            score += 4
        if re.search(r"treatment options? (?:for|include)", low):
            score += 3
        if any(
            term in low
            for term in (
                "stage",
                "histolog",
                "biomarker",
                "receptor",
                "risk",
                "prior treatment",
                "node-positive",
            )
        ):
            score += 2
        if len(text) > 1000:
            score -= 2
        if len(text) > 1600:
            continue
        candidates.append((score, text))
    # Keep dose-bearing evidence first, then broader conditional options.
    ranked = sorted(candidates, key=lambda x: (-x[0], -len(x[1])))
    passages, seen = [], set()
    for _, text in ranked:
        normalized = text.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        passages.append(
            {
                "id": f"{source['id']}-{len(passages) + 1:02d}",
                "passage": text,
                "source_id": source["id"],
                "title": source["title"],
                "url": source["url"],
                "source_type": "NCI clinician PDQ",
                "retrieved": date.today().isoformat(),
            }
        )
        if len(passages) >= max_passages:
            break
    if not passages:
        raise ValueError(f"No treatment passages could be extracted from {source['url']}")
    return {"source": source, "passages": passages, "retrieved": date.today().isoformat()}

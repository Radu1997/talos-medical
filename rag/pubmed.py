"""Frozen PubMed XML snapshots: reproducible disease/variant retrieval without live crawling."""
from pathlib import Path
import xml.etree.ElementTree as ET

from onkorag.rag.corpus import Chunk
from onkorag.rag.retriever import BM25Retriever
from onkorag.agent.tools import Evidence

DISEASES = {"C18": "colon cancer", "C19": "colorectal cancer", "C20": "rectal cancer",
            "C34": "lung cancer", "C50": "breast cancer", "C43": "melanoma",
            "C56": "ovarian cancer", "C61": "prostate cancer", "C25": "pancreatic cancer",
            "C16": "gastric cancer", "C64": "kidney cancer", "C71": "brain tumor"}

MESH_ENTITIES = {"breast neoplasms": "C50", "prostatic neoplasms": "C61",
                 "ovarian neoplasms": "C56", "lung neoplasms": "C34",
                 "colorectal neoplasms": "C18", "colon neoplasms": "C18",
                 "rectal neoplasms": "C20", "pancreatic neoplasms": "C25",
                 "gastric neoplasms": "C16", "brain neoplasms": "C71",
                 "kidney neoplasms": "C64", "melanoma": "C43"}


def load_pubmed_xml(path):
    root = ET.fromstring(Path(path).read_bytes())
    chunks, seen = [], set()
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext("./MedlineCitation/PMID", "").strip()
        title = article.find("./MedlineCitation/Article/ArticleTitle")
        abstract = article.findall("./MedlineCitation/Article/Abstract/AbstractText")
        if not pmid.isdigit() or title is None or not abstract:
            continue
        if pmid in seen:
            raise ValueError("Duplicate PMID in PubMed snapshot")
        seen.add(pmid)
        title = "".join(title.itertext()).strip()
        text = "\n".join("".join(part.itertext()).strip() for part in abstract)
        if title and text:
            pubdate = article.findtext("./MedlineCitation/Article/Journal/JournalIssue/PubDate/Year")
            if not pubdate:
                pubdate = article.findtext("./PubmedData/History/PubMedPubDate[@PubStatus='pubmed']/Year")
            publication_types={" ".join(x.itertext()).strip().casefold() for x in
                article.findall("./MedlineCitation/Article/PublicationTypeList/PublicationType")}
            source_type="guideline" if any("guideline" in x for x in publication_types) else "clinical_study"
            mesh={" ".join(x.itertext()).strip().casefold() for x in
                article.findall("./MedlineCitation/MeshHeadingList/MeshHeading/DescriptorName")}
            entities={MESH_ENTITIES[x] for x in mesh if x in MESH_ENTITIES}
            entity=next(iter(entities)) if len(entities)==1 else "*"
            chunks.append(Chunk("pubmed:" + pmid, f"{title}; https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                                title + "\n" + text, entity=entity, source_type=source_type,
                                publication_date=pubdate, population_match="unknown"))
    if not chunks:
        raise ValueError("PubMed XML must contain articles with PMIDs, titles and abstracts")
    return chunks


def automatic_queries(case):
    disease = DISEASES.get(case.entity, case.icd10 or "cancer")
    variants = sorted({f"{v.gene} {v.hgvs_p or v.hgvs_c or ''}".strip() for v in case.variants})
    return [f"{disease} {variant}" for variant in variants] or [disease]


class PubMedPrefetch:
    def __init__(self, chunks, overrides=None, k=3):
        self.retriever, self.overrides, self.k = BM25Retriever(chunks), overrides or {}, k

    def __call__(self, case):
        queries = [self.overrides[case.pseudonym]] if case.pseudonym in self.overrides else automatic_queries(case)
        evidence = {}
        for query in queries:
            for chunk, score in self.retriever.search(query, k=self.k):
                if score > 0:
                    evidence[chunk.id] = Evidence(chunk.id, chunk.source, chunk.text, chunk.therapy_codes,
                        chunk.source_type, chunk.publication_date, chunk.evidence_level,
                        chunk.population_match, chunk.entity, chunk.histology, chunk.stages, chunk.biomarkers)
        return queries, list(evidence.values())

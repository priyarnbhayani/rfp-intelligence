import hashlib
from pathlib import Path
import re
import yaml
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from src.ingestion.pdf_parser import parse_pdf
from src.ingestion.chunker import build_chunks
from src.retrieval.hybrid_retriever import HybridRetriever
from src.extraction.requirement_extractor import extract_requirements
from src.analysis.risk_engine import assess_risks
from src.core.schemas import RiskItem
from src.utils.text_utils import split_sentences

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = yaml.safe_load((ROOT / "configs/settings.yaml").read_text())
STOP = ENGLISH_STOP_WORDS | set("document tender bid please tell says state required describe must need needs list rfp".split())


def terms(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP


class Document:
    def __init__(self, name, raw, backend="lexical"):
        self.id = hashlib.sha256(raw).hexdigest()
        self.name = Path(name.replace("\\", "/")).name
        self.raw = raw
        self.pages = parse_pdf(raw, self.name)
        self.chunks = build_chunks(self.pages, SETTINGS["chunk_size_words"], SETTINGS["chunk_overlap_words"])
        for c in self.chunks:
            c.chunk_id = f"{self.id}:p{c.page_number}:c{c.chunk_id.rsplit('-c',1)[1]}"
        self.index = HybridRetriever(self.chunks, {**SETTINGS, "embedding_backend": backend})
        self.extraction = extract_requirements(self.chunks)
        self.risks = assess_risks(self.extraction)
        if any(not p.text for p in self.pages):
            self.risks.append(RiskItem(category="unreadable_pages", severity="high",
                                      message="Some pages have no searchable text. Check the original."))
        for key in ["submission_deadline", "estimated_value", "contract_duration"]:
            hits = self.extraction.evidence_map[key]
            if len(hits) > 1:
                self.risks.append(RiskItem(category="multiple_values", severity="high",
                    message=f"Check multiple passages for {key.replace('_',' ')}.", citations=hits))

    def search(self, question, rerank=True):
        return self.index.retrieve(question, SETTINGS["top_k_keyword"], SETTINGS["top_k_vector"],
                                   SETTINGS["top_k_final"], rerank)

    def answer(self, question, rerank=True):
        query = terms(question)
        matches = []
        for hit in self.search(question, rerank):
            c = hit.chunk
            for sentence in split_sentences(c.text):
                overlap = query & terms(sentence)
                if not query or len(overlap) / len(query) < 0.65:
                    continue
                if any(m["quote"] == sentence for m in matches):
                    continue
                matches.append(dict(page=c.page_number, chunk_id=c.chunk_id, quote=sentence,
                                    overlap=len(overlap)))
        return sorted(matches, key=lambda x: -x["overlap"])[:SETTINGS["max_evidence_items"]]


def replace(workspace, doc):
    """Replacing a filename drops all derived state, including conversations."""
    for key in list(workspace):
        if workspace[key]["doc"].name == doc.name:
            del workspace[key]
    workspace[doc.id] = dict(doc=doc, chat=[], experiments=[], summaries={})

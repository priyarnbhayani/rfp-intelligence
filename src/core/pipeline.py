from __future__ import annotations
from pathlib import Path
from typing import Iterable

from src.core.schemas import QAResponse, Citation, CorpusStats
from src.ingestion.pdf_parser import parse_pdf
from src.ingestion.chunker import build_chunks
from src.retrieval.hybrid_retriever import HybridRetriever
from src.extraction.requirement_extractor import extract_requirements
from src.analysis.risk_engine import assess_risks
from src.analysis.llm_client import grounded_answer
from src.reporting.exporter import export_artifacts
from src.utils.io import load_yaml
from src.utils.text_utils import truncate


def _score_sentence(sentence: str, question: str) -> int:
    q_terms = {x.lower() for x in question.split() if len(x) > 3}
    return sum(1 for t in q_terms if t in sentence.lower())


def synthesize_answer(question: str, retrieved, use_llm: bool = True, model: str = "gpt-4o-mini", max_evidence_items: int = 5) -> QAResponse:
    if not retrieved:
        return QAResponse(
            question=question,
            answer="I could not find enough supporting evidence in the uploaded tender documents.",
            citations=[],
            confidence="low",
            evidence=[],
            answer_type="insufficient_evidence",
        )

    evidence_sentences = []
    citations = []
    for hit in retrieved[:max_evidence_items]:
        sentences = [s.strip() for s in hit.chunk.text.split(". ") if s.strip()]
        best = sorted(sentences, key=lambda s: _score_sentence(s, question), reverse=True)[0] if sentences else hit.chunk.text
        evidence_sentences.append(truncate(best, 240))
        citations.append(
            Citation(
                filename=hit.chunk.filename,
                page=hit.chunk.page_number,
                chunk_id=hit.chunk.chunk_id,
                section_title=hit.chunk.section_title,
            )
        )

    if use_llm:
        llm_result = grounded_answer(question, evidence_sentences, [c.model_dump() for c in citations], model=model)
        if llm_result and "answer" in llm_result:
            return QAResponse(
                question=question,
                answer=llm_result.get("answer", "No answer."),
                citations=citations,
                confidence=llm_result.get("confidence", "medium"),
                evidence=evidence_sentences,
                answer_type=llm_result.get("answer_type", "grounded_llm"),
            )

    answer = (
        "Based on the retrieved tender evidence, the answer appears in the cited material below. "
        "The key supporting snippets have been prioritized by relevance to the question."
    )
    confidence = "high" if len(evidence_sentences) >= 3 else "medium"
    return QAResponse(
        question=question,
        answer=answer,
        citations=citations,
        confidence=confidence,
        evidence=evidence_sentences,
        answer_type="evidence_synthesis",
    )


class RFPPipeline:
    def __init__(self, settings_path: str | Path = "configs/settings.yaml"):
        self.settings = load_yaml(settings_path)

    def process_documents(self, pdf_paths: Iterable[str | Path]):
        all_pages, all_chunks = [], []
        for path in pdf_paths:
            pages = parse_pdf(path)
            chunks = build_chunks(
                pages,
                chunk_size_words=self.settings["chunk_size_words"],
                chunk_overlap_words=self.settings["chunk_overlap_words"],
            )
            all_pages.extend(pages)
            all_chunks.extend(chunks)

        retriever = HybridRetriever(all_chunks, settings=self.settings)
        extraction = extract_requirements(all_chunks)
        risks = assess_risks(extraction)

        doc_count = len({p.filename for p in all_pages})
        stats = CorpusStats(
            document_count=doc_count,
            total_pages=len(all_pages),
            total_chunks=len(all_chunks),
            average_chunks_per_document=round(len(all_chunks) / max(doc_count, 1), 2),
        )

        return {
            "pages": all_pages,
            "chunks": all_chunks,
            "retriever": retriever,
            "extraction": extraction,
            "risks": risks,
            "stats": stats,
        }

    def answer_question(self, retriever: HybridRetriever, question: str) -> QAResponse:
        hits = retriever.retrieve(
            query=question,
            top_k_keyword=self.settings["top_k_keyword"],
            top_k_vector=self.settings["top_k_vector"],
            top_k_final=self.settings["top_k_final"],
            use_reranking=self.settings.get("use_reranking", True),
        )
        return synthesize_answer(
            question=question,
            retrieved=hits,
            use_llm=self.settings.get("use_llm_answering", True),
            model=self.settings.get("chat_model", "gpt-4o-mini"),
            max_evidence_items=self.settings.get("max_evidence_items", 5),
        )

    def export(self, qa_response, extraction, risks, corpus_summary=None):
        return export_artifacts(
            output_dir=self.settings["output_dir"],
            qa_response=qa_response,
            extraction=extraction,
            risks=risks,
            corpus_summary=corpus_summary,
        )

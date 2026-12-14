from __future__ import annotations
from typing import List
import re

from src.core.schemas import RetrievedChunk


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9]+", text.lower()))


def heuristic_rerank(query: str, hits: List[RetrievedChunk], top_k: int = 5) -> List[RetrievedChunk]:
    q_terms = _tokenize(query)
    reranked = []
    for hit in hits:
        c_terms = _tokenize(hit.chunk.text)
        overlap = len(q_terms & c_terms)
        bonus = 0.0
        if "deadline" in query.lower() and any(x in hit.chunk.text.lower() for x in ["deadline", "closing date", "submission date"]):
            bonus += 5.0
        if "evaluation" in query.lower() and "award criteria" in hit.chunk.text.lower():
            bonus += 5.0
        if "eligibility" in query.lower() and any(x in hit.chunk.text.lower() for x in ["eligibility", "conditions of participation"]):
            bonus += 5.0
        hit.combined_score = hit.combined_score + overlap + bonus
        reranked.append(hit)
    reranked.sort(key=lambda x: x.combined_score, reverse=True)
    return reranked[:top_k]

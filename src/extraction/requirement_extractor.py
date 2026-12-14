from __future__ import annotations
from typing import Dict, Any, List
import re

from src.core.schemas import Chunk, ExtractionResult
from src.utils.text_utils import find_lines_with_keywords, truncate

FIELD_KEYWORDS = {
    "submission_deadline": ["tender submission deadline", "submission deadline", "closing date", "responses by"],
    "submission_method": ["submitted electronically", "submitted via", "procurement portal", "submission address", "portal"],
    "evaluation_criteria": ["award criteria", "weighting", "quality", "price", "social value"],
    "eligibility_criteria": ["conditions of participation", "legal and financial capacity", "technical ability", "particular suitability"],
    "mandatory_certifications": ["ISO", "certification", "accreditation", "cyber essentials", "security clearance"],
    "contact_details": ["email", "telephone", "contact", "clarification", "support@"],
    "contract_duration": ["contract dates", "possible extension", "years", "months", "initial period"],
    "estimated_value": ["total value (estimated)", "excluding VAT", "including VAT", "estimated value"],
    "deliverables": ["deliver", "delivery", "scope", "services", "works", "outputs", "report"],
    "penalties_or_compliance_clauses": ["must", "shall", "mandatory", "non-compliance", "disqualification", "failure"],
    "clarification_window": ["enquiry deadline", "questions by", "clarification deadline"],
}

DATE_PATTERN = r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}(?:,\s*\d{1,2}:\d{2}(?:am|pm))?|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b"
EMAIL_PATTERN = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
URL_PATTERN = r"https?://[^\s)]+"
MONEY_LINE_PATTERN = r"[£$€]\s?[\d,]+(?:\.\d+)?[^\n]{0,40}(?:VAT)?"
DURATION_LINE_PATTERN = r"\b(?:\d+\s+years?(?:,\s*\d+\s+months?)?(?:,\s*\d+\s+days?)?|possible extension[^\n]{0,100}|initial period[^\n]{0,100})\b"

def _first_sentence(chunks: List[Chunk], keywords: List[str]) -> tuple[str | None, list[dict]]:
    matches = []
    for c in chunks:
        hits = find_lines_with_keywords(c.text, keywords)
        for hit in hits[:2]:
            matches.append((hit, {"page": c.page_number, "chunk_id": c.chunk_id, "filename": c.filename}))
    if not matches:
        return None, []
    matches.sort(key=lambda x: len(x[0]))
    return " | ".join(x[0] for x in matches[:3]), [x[1] for x in matches[:3]]

def _find_regex(text: str, pattern: str) -> str | None:
    m = re.search(pattern, text, flags=re.I)
    return m.group(0).strip() if m else None

def _extract_field_specific(chunks: List[Chunk], field: str) -> tuple[str | None, list[dict]]:
    text = "\n".join(c.text for c in chunks)
    if field in ("submission_deadline", "clarification_window"):
        sent, cites = _first_sentence(chunks, FIELD_KEYWORDS[field])
        if sent:
            return truncate(sent, 220), cites
    if field == "portal_or_email":
        val = _find_regex(text, EMAIL_PATTERN) or _find_regex(text, URL_PATTERN)
        return val, []
    if field == "estimated_value":
        sent, cites = _first_sentence(chunks, FIELD_KEYWORDS[field])
        if sent:
            return truncate(sent, 220), cites
        val = _find_regex(text, MONEY_LINE_PATTERN)
        return val, []
    if field == "contract_duration":
        sent, cites = _first_sentence(chunks, FIELD_KEYWORDS[field])
        if sent:
            return truncate(sent, 220), cites
        val = _find_regex(text, DURATION_LINE_PATTERN)
        return val, []
    if field in FIELD_KEYWORDS:
        return _first_sentence(chunks, FIELD_KEYWORDS[field])
    return None, []

def extract_requirements(chunks: List[Chunk]) -> ExtractionResult:
    fields: Dict[str, Any] = {
        "tender_title": chunks[0].section_title if chunks else None,
        "issuing_authority": None,
        "submission_deadline": None,
        "submission_method": None,
        "portal_or_email": None,
        "contract_duration": None,
        "estimated_value": None,
        "contact_details": None,
        "scope_summary": None,
        "evaluation_criteria": None,
        "eligibility_criteria": None,
        "mandatory_certifications": None,
        "deliverables": None,
        "penalties_or_compliance_clauses": None,
        "clarification_window": None,
    }
    evidence_map: Dict[str, list] = {}

    # Title and authority
    if chunks:
        title_text = chunks[0].text
        fields["scope_summary"] = truncate(title_text, 260)

    authority, cites = _first_sentence(chunks, ["contracting authority", "authority", "organisation", "university", "archives", "house of lords"])
    if authority:
        fields["issuing_authority"] = truncate(authority, 220)
        evidence_map["issuing_authority"] = cites

    for field in [k for k in fields.keys() if k not in ("tender_title", "issuing_authority", "scope_summary")]:
        val, cites = _extract_field_specific(chunks, field)
        if val:
            fields[field] = truncate(val, 260)
            if cites:
                evidence_map[field] = cites

    # Better scope
    scope, cites = _first_sentence(chunks, ["description", "require a supplier", "provide", "services", "evaluation"])
    if scope:
        fields["scope_summary"] = truncate(scope, 260)
        evidence_map["scope_summary"] = cites

    filled = sum(1 for v in fields.values() if v not in [None, "", "null"])
    completeness_score = round(filled / len(fields), 3)
    return ExtractionResult(fields=fields, evidence_map=evidence_map, completeness_score=completeness_score)

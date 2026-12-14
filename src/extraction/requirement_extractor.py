"""Literal evidence spans. Absence of a match means unknown."""
import re
from src.core.schemas import ExtractionResult
from src.utils.text_utils import split_sentences

RULES = {
    "tender_title": r"tender title|project title|contract title|request for proposals?",
    "reference": r"(?:tender|procurement|contract|notice) (?:reference|id|number)|reference no",
    "issuing_authority": r"issuing authority|contracting authority|issued by|purchaser|procuring entity",
    "scope_summary": r"scope|description of services|project description",
    "submission_deadline": r"submission deadline|closing date|responses by|submit(?:ted)? (?:no later than|by)|deadline for (?:receipt|submission)|bid deadline",
    "submission_method": r"submit(?:ted)? (?:via|electronically|through)|submission (?:method|address)|procurement portal",
    "portal_or_email": r"https?://\S+|\S+@\S+\.\S+|portal address",
    "clarification_window": r"enquiry deadline|questions by|clarification (?:deadline|window)",
    "contact_details": r"contact|telephone|email",
    "contract_duration": r"contract (?:duration|period|term)|initial period|term of contract|possible extension",
    "estimated_value": r"estimated (?:contract )?(?:value|cost)|total value|budget ceiling|contract value",
    "financial_qualifications": r"turnover|financial (?:capacity|qualification|standing)|liability insurance",
    "eligibility_criteria": r"eligibility|conditions of participation|eligible bidders|prior experience|minimum experience",
    "mandatory_certifications": r"certification|accreditation|ISO \d+|security clearance",
    "mandatory_documentation": r"mandatory (?:documents?|documentation)|required documents?|must (?:include|attach|provide|enclose)",
    "evaluation_criteria": r"award criteria|evaluation criteria|scoring|weighting|quality \d+%",
    "technical_specifications": r"technical (?:specifications?|requirements?|standards?)|performance requirements?",
    "deliverables": r"deliverables?|outputs|must deliver",
    "penalties_or_compliance_clauses": r"compliance|penalt(?:y|ies)|disqualif\w*|exclusion|shall comply|liquidated damages",
    "environmental_requirements": r"environmental|carbon|emissions|sustainability|biodiversity",
    "amendment": r"addendum|amendment|supersedes|corrigendum|replaces clause",
    "quality_assurance": r"quality assurance|quality control|audit plan",
    "food_safety": r"food safety|HACCP|food hygiene",
}


def extract_requirements(chunks):
    evidence = {k: [] for k in RULES}
    for c in chunks:
        for sentence in split_sentences(c.text):
            for field, regex in RULES.items():
                if not re.search(r"\b(?:" + regex + r")(?=\W|$)", sentence, re.I):
                    continue
                hits = evidence[field]
                if not any(h["quote"] == sentence for h in hits):
                    hits.append(dict(quote=sentence, page=c.page_number,
                                     chunk_id=c.chunk_id, filename=c.filename))
    fields = {k: " | ".join(x["quote"] for x in hits) or None for k, hits in evidence.items()}
    return ExtractionResult(fields=fields, evidence_map=evidence,
                            completeness_score=sum(map(bool, fields.values())) / len(fields))


def reference(doc):
    value = doc.extraction.fields["reference"] or ""
    match = re.search(r"(?:reference|id|number)(?: no)?[. :#]+([a-z0-9][a-z0-9/-]{3,})", value, re.I)
    return match[1].upper() if match else None


def deadline_review(documents):
    """Compare only within one explicit procurement reference."""
    groups = {}
    for doc in documents:
        group = reference(doc) or doc.id
        for item in doc.extraction.evidence_map["submission_deadline"]:
            groups.setdefault(group, []).append({**item, "id": doc.id,
                "amended": bool(doc.extraction.fields["amendment"])})
    return {k: v for k, v in groups.items() if len({x["quote"] for x in v}) > 1}

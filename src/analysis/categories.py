# Topics correspond to the academic application's nine review categories.
CATEGORIES = {
    "Risk": ["penalties_or_compliance_clauses", "submission_deadline", "amendment"],
    "Food safety": ["food_safety"],
    "Compliance": ["mandatory_documentation", "mandatory_certifications", "penalties_or_compliance_clauses"],
    "Cost": ["estimated_value", "financial_qualifications"],
    "Timeline": ["submission_deadline", "clarification_window", "contract_duration"],
    "Vendor": ["eligibility_criteria", "financial_qualifications", "mandatory_documentation"],
    "Technical": ["technical_specifications", "deliverables"],
    "Quality": ["quality_assurance", "evaluation_criteria"],
    "Environment": ["environmental_requirements"],
}
OVERVIEW = ["scope_summary", "issuing_authority", "estimated_value", "submission_deadline",
            "contract_duration", "evaluation_criteria", "deliverables", "amendment"]


def passages(doc, keys):
    return [hit for k in keys for hit in doc.extraction.evidence_map[k]][:20]

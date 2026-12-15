"""Generate original, fictional PDFs with stable page breaks."""
from pathlib import Path
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]


def create(filename, title, pages):
    dest = ROOT / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open() as pdf:
        for i, (heading, *lines) in enumerate(pages, 1):
            p = pdf.new_page(width=595, height=842)
            navy, teal = (0.06, 0.18, 0.26), (0.02, 0.4, 0.35)
            p.draw_rect((0, 0, 595, 10), color=teal, fill=teal)
            p.insert_text((48, 62), "SYNTHETIC PROCUREMENT NOTICE.", fontsize=10, color=teal, fontname="hebo")
            p.insert_text((48, 112), title + ".", fontsize=23, color=navy, fontname="hebo")
            p.insert_text((48, 159), heading + ".", fontsize=16, color=teal, fontname="hebo")
            for j, line in enumerate(lines):
                y = 200 + j * 72
                p.draw_line((48, y - 9), (547, y - 9), color=(0.8, 0.86, 0.88))
                assert p.insert_textbox((48, y, 547, y+62), line, fontsize=12, color=navy) >= 0
            p.insert_text((48, 800), f"Training material only.    /    {i:02} of {len(pages):02}.", color=teal)
        pdf.save(dest, no_new_id=True, deflate=True)


if __name__ == "__main__":
    create("examples/01-River-crossings.pdf", "River crossings programme", [
        ["01   Invitation to tender", "Tender reference RC-2041.",
         "Contracting authority: Northbank Regional Works Agency.",
         "Scope: inspect 18 river crossings and design repairs for six priority sites.",
         "Estimated contract value: EUR 2,400,000 excluding VAT.",
         "Contract duration: 24 months from the notice to proceed.",
         "Submission deadline: 14 May 2027 at 12:00 UTC.",
         "Submit via the procurement portal https://bids.example.org/rc2041.",
         "Clarification deadline: 28 April 2027 at 16:00 UTC."],
        ["02   Conditions of participation", "Eligibility: two comparable bridge inspections within five years.",
         "Financial capacity: minimum annual turnover of EUR 1,200,000.",
         "Mandatory documents: signed bid form, insurance schedule and references.",
         "Bidders must provide ISO 9001 certification or equivalent evidence.",
         "Award criteria: technical quality 55%, price 35%, carbon plan 10%.",
         "Compliance: failure to sign the declaration leads to disqualification."],
        ["03   Service specification", "Technical requirements: survey accuracy within 5 mm at each bearing.",
         "Deliverables: inspection register, six repair designs and a cost schedule.",
         "Environmental requirements: prevent sediment runoff and report carbon emissions monthly.",
         "Quality assurance: independent review before each design is accepted.",
         "Contact: procurement desk via the portal."]])
    create("examples/02-Wetland-restoration.pdf", "Wetland restoration advisory", [
        ["01   Invitation to tender", "Tender reference WL-3020.",
         "Issuing authority: Marshlands Catchment Office.",
         "Scope: assess habitat recovery across four wetlands and advise on restoration.",
         "Estimated value: EUR 385,000 excluding VAT.", "Contract duration: 15 months.",
         "Submission deadline: 9 June 2027 at 15:00 UTC.",
         "Submit via the procurement portal https://bids.example.org/wl3020."],
        ["02   Selection", "Eligibility: a lead ecologist with seven years of prior experience.",
         "Mandatory documents: work plan and signed independence declaration.",
         "Liability insurance of EUR 500,000 is required.",
         "Evaluation criteria: method 45%, team 30%, price 25%.",
         "Compliance: declare all potential conflicts of interest."],
        ["03   Monitoring", "Technical specifications: monthly water samples at 12 monitoring points.",
         "Environmental requirements: avoid disturbance during the nesting season.",
         "Deliverables: baseline maps and a final biodiversity report."]])
    create("examples/03-Deadline-amendment.pdf", "River crossings programme", [
        ["Amendment 01", "Tender reference RC-2041.",
         "Contracting authority: Northbank Regional Works Agency.",
         "This addendum replaces clause 1.6 of the invitation issued in March.",
         "Revised submission deadline: 28 May 2027 at 12:00 UTC.",
         "Other provisions remain unchanged."]])
    create("evaluation/heldout/library.pdf", "Mobile library service", [
        ["Invitation", "Tender reference ML-8700.", "Issued by East Hills Library Board.",
         "Budget ceiling of EUR 740,000.", "Closing date is 19 July 2028 at 09:00 UTC."],
        ["Selection", "Conditions of participation include three vehicle leases.",
         "Minimum turnover of EUR 320,000 per year.", "Scoring allocates 40% to price and 60% to reliability."],
        ["Operations", "Outputs include quarterly route maps.", "Contract period is 36 months.",
         "The fleet needs wheelchair lifts on every vehicle."],
        ["Reporting", "Monthly attendance figures are due on day five."]])
    create("evaluation/heldout/lab.pdf", "Water testing laboratory", [
        ["Invitation", "Tender reference WS-9080.", "Purchaser is Cedar County Water Office.",
         "Responses by 3 August 2028.", "Total value of EUR 180,000."],
        ["Supplies", "Required documents include an equipment register.", "Accreditation under ISO 17025 is compulsory."],
        ["Samples", "Performance requirements include duplicate arsenic tests.",
         "The sampling plan covers eight wells."],
        ["Reporting", "Outputs include a signed laboratory register.", "Contract term is 18 months."]])
    create("evaluation/heldout/revision.pdf", "Mobile library service", [
        ["Corrigendum", "Tender reference ML-8700.", "Closing date is 2 August 2028 at 09:00 UTC."]])

"""Produce a scoped, in-memory review package."""
import io
import json
import zipfile
import pandas as pd


def safe(value):
    s = str(value)
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def bundle(entry, conflicts):
    d = entry["doc"]
    findings = [{"field": key, "quote": safe(e["quote"]), "page": e["page"], "chunk": e["chunk_id"]}
                for key, hits in d.extraction.evidence_map.items()
                for e in hits or [dict(quote="Unverified", page="", chunk_id="")]]
    tables = {"requirements": pd.DataFrame(findings),
              "risks": pd.DataFrame([{"severity": r.severity, "message": r.message} for r in d.risks]),
              "questions": pd.DataFrame([{"question": safe(t["question"]), "answer": safe(t["answer"])}
                                         for t in entry["chat"]])}
    stream, workbook = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z, pd.ExcelWriter(workbook, engine="openpyxl") as writer:
        payload = dict(name=d.name, sha256=d.id, pages=len(d.pages), chunks=len(d.chunks),
                       extraction=d.extraction.model_dump(), risks=[r.model_dump() for r in d.risks],
                       related_deadline_evidence=conflicts, conversation=entry["chat"],
                       summaries=entry["summaries"], experiments=entry["experiments"])
        z.writestr("review.json", json.dumps(payload, indent=2))
        for name, table in tables.items():
            z.writestr(name + ".csv", table.to_csv(index=False))
            table.to_excel(writer, sheet_name=name, index=False)
        z.writestr("summary.md", "# Evidence review\n\n" + "\n".join(
            f"- {r['field']} (p. {r['page']}) " + str(r["quote"]).replace("<", "&lt;").replace("!", "\\!")
            for r in findings))
    # Add the completed workbook only after the spreadsheet writer has closed.
    with zipfile.ZipFile(stream, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr("review.xlsx", workbook.getvalue())
    return stream.getvalue()

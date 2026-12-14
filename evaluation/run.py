"""Offline benchmark. One relevant chunk per answerable question."""
import json
import statistics
import platform
from time import perf_counter_ns
from src.core.pipeline import Document, ROOT
from src.extraction.requirement_extractor import deadline_review
from src.evaluation.evaluate_retrieval import precision_at_k, recall_at_k, hit_rate_at_k

BASE = ROOT / "evaluation"


def evaluate(docs, examples, rerank):
    cases, timings = [], []
    for name, question, page, expected, field in examples:
        d = docs[name]
        for _ in range(5):
            start = perf_counter_ns()
            ranked = d.search(question, rerank)
            timings.append((perf_counter_ns() - start) / 1e6)
        ids = [r.chunk.chunk_id for r in ranked]
        hits = d.answer(question, rerank)
        record = dict(document=name, question=question, reference=expected, page=page,
                      retrieved_pages=[r.chunk.page_number for r in ranked[:3]],
                      returned=[h["quote"] for h in hits],
                      isolated=all(cid.startswith(d.id + ":") for cid in ids + [h["chunk_id"] for h in hits]))
        if page:
            gold = [f"{d.id}:p{page}:c1"]
            assert expected in next(c.text for c in d.chunks if c.chunk_id == gold[0])
            record.update(precision=precision_at_k(ids, gold, 3), recall=recall_at_k(ids, gold, 3),
                          hit=hit_rate_at_k(ids, gold, 3),
                          rr=1/(1+ids.index(gold[0])) if gold[0] in ids else 0,
                          correct_answer=any(expected in h["quote"] for h in hits),
                          citation_checks=[h["chunk_id"] in gold and expected in h["quote"]
                                           and h["quote"] in " ".join(d.pages[h["page"]-1].text.split())
                                           for h in hits])
            if field:
                record["field"] = field
                record["extracted"] = any(expected in x["quote"] and x["chunk_id"] in gold
                                          for x in d.extraction.evidence_map[field])
        else:
            record["abstained"] = not hits
        cases.append(record)
    metrics, counts = {}, {}
    for key in ["precision","recall","hit","rr","correct_answer","extracted","abstained","isolated","citation_checks"]:
        vals = [c[key] for c in cases if key in c]
        if key == "citation_checks":
            vals = [v for group in vals for v in group]
        counts[key] = len(vals)
        metrics[key] = round(statistics.mean(vals), 4) if vals else None
    conflict = deadline_review(docs.values())
    metrics["amendment"] = (list(conflict) == ["ML-8700"] and
                            {x["id"] for x in conflict["ML-8700"]} == {docs[k].id for k in ("library","revision")}
                            and any("2 August 2028" in x["quote"] and x["amended"] for x in conflict["ML-8700"]))
    metrics["median_ms"] = round(statistics.median(timings), 3)
    return dict(system="Hybrid + reranker" if rerank else "Hybrid", metrics=metrics, counts=counts, cases=cases)


def run():
    docs = {p.stem: Document(p.name, p.read_bytes()) for p in (BASE / "heldout").glob("*.pdf")}
    rows = json.loads((BASE / "reference.json").read_text())
    return dict(python=platform.python_version(), platform=platform.system(),
                document_hashes={k:v.id for k,v in docs.items()},
                runs=[evaluate(docs, rows, flag) for flag in [False, True]])


if __name__ == "__main__":
    result = run()
    (BASE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    for item in result["runs"]:
        print(item["system"], item["metrics"], item["counts"])
        for c in item["cases"]:
            if not all(c.get(k, True) for k in ["correct_answer","extracted","abstained","hit"]) or not all(c.get("citation_checks", [])):
                print(c["question"], c["returned"])

from pathlib import Path
import sys
import os
import time
import json
import re
from html import escape as esc

import streamlit as st
import pymupdf as fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.core.pipeline import ROOT, Document, replace
from src.core.archive import authenticate, archive
from src.extraction.requirement_extractor import deadline_review, reference
from src.analysis.categories import CATEGORIES, OVERVIEW, passages
from src.analysis.llm_client import stream
from src.evaluation.evaluate_qa import audit, judge_task
from src.reporting.exporter import bundle

st.set_page_config(page_title="Tender review | RFP Intelligence", layout="wide")
st.html(Path(__file__).with_name("theme.css"))
s = st.session_state
workspace = s.setdefault("workspace", {})
s.setdefault("backend", "lexical")
s.setdefault("epoch", 0)
s.setdefault("view", "Overview")
VIEWS = ["Overview", "Requirements", "Risk review", "Ask documents", "Source viewer",
         "Compare", "Prompt lab", "Evaluation", "History", "Export centre"]
LABELS = {"penalties_or_compliance_clauses": "Compliance", "scope_summary": "Scope",
          "portal_or_email": "Portal or email", "submission_deadline": "Closing date",
          "financial_qualifications": "Financial capacity"}


def label(k):
    return LABELS.get(k, k.replace("_", " ").capitalize())


def text(value):
    st.html('<div class="note">' + esc(value) + '</div>')


def go(view, page=1, quote=""):
    s.view, s.page, s.highlight = view, page, quote


def selected():
    go("Overview")


def load(pairs):
    try:
        if len(pairs) > 10 or len(workspace) + len(pairs) > 20:
            raise ValueError()
        docs = [Document(name, raw, s.backend) for name, raw in pairs]
        if len({doc.name for doc in docs}) != len(docs):
            raise ValueError("Duplicate filenames")
        for doc in docs:
            replace(workspace, doc)
        s.next_doc = docs[0].id
        s.epoch += 1
        go("Overview")
    except Exception:
        st.error("Import failed. Use unique names and up to 10 unlocked, searchable PDFs per batch, 10 MB and 200 pages each. Workspace limit 20.")
        return
    st.rerun()


def generate(task, evidence, history=()):
    box, output = st.empty(), ""
    try:
        for delta in stream(provider, task, evidence, history):
            output += delta
            box.text(output)
        if not output.strip():
            raise ValueError()
    except Exception:
        box.error("Provider unavailable. Check optional packages, model and credentials. Local evidence remains available.")
        return ""
    return output


def rows(hits):
    if not hits:
        st.caption("No matching passage. Check the original document.")
    html = ""
    for i, hit in enumerate(hits, 1):
        field = hit.get("field")
        title = label(field) if field else f"Evidence [{i}]"
        html += (f'<div class="quote"><b>{esc(title)}</b><span>{esc(hit["quote"])}</span>'
                 f'<span class="pageno">p. {hit["page"]}</span></div>')
    if html:
        st.html(html)


def inspect_hits(hits, key):
    if hits:
        with st.expander("Open a cited passage"):
            hit = st.selectbox("Passage", hits, format_func=lambda h: f'p. {h["page"]} · {h["quote"][:64]}',
                               key=key)
            st.button("View PDF page", on_click=go, args=("Source viewer", hit["page"], hit["quote"]),
                      key="jump" + key)


if "next_doc" in s:
    s.active = s.pop("next_doc")
if "active" not in s and not workspace:
    for path in sorted((ROOT / "examples").glob("*.pdf")):
        replace(workspace, Document(path.name, path.read_bytes(), s.backend))
    s.active = next(iter(workspace))

with st.sidebar:
    st.html('<div class="brand"><span class="mark">R</span> RFP Intelligence</div>')
    if workspace:
        st.selectbox("Active document", list(workspace), key="active", on_change=selected,
                     format_func=lambda k: workspace[k]["doc"].name)
    with st.expander("Document workspace", expanded=not workspace):
        files = st.file_uploader("Add or replace PDFs", type="pdf", accept_multiple_files=True, key=f"files{s.epoch}")
        st.caption("Same name replaces the previous review and chat.")
        if st.button("Import PDFs", disabled=not files):
            load([(f.name, f.getvalue()) for f in files])
        if st.button("Reload examples"):
            load([(f.name, f.read_bytes()) for f in sorted((ROOT / "examples").glob("*.pdf"))])
        if st.button("Clear session"):
            epoch = s.epoch + 1
            s.clear()
            s.epoch, s.active = epoch, None
            st.rerun()
    st.radio("Review tools", VIEWS, key="view")
    st.divider()
    provider = st.selectbox("Answer provider", ["Local", "Gemini", "OpenAI"])
    if provider != "Local":
        consent = st.checkbox("Send each requested prompt, selected quotes and recent questions to " + provider)
        if not consent:
            provider = "Local"
    if st.toggle("Offline semantic search", value=s.backend == "local",
                 help="Uses cached MiniLM weights only. Rebuilds the workspace index.") != (s.backend == "local"):
        s.backend = "local" if s.backend == "lexical" else "lexical"
        for item in workspace.values():
            old = item["doc"]
            item["doc"] = Document(old.name, old.raw, s.backend)
        st.rerun()
    if s.get("unlocked") and st.button("Lock and clear"):
        epoch = s.epoch + 1
        s.clear()
        s.epoch, s.active = epoch, None
        st.rerun()

view = s.view
if not workspace and view != "History":
    st.title("Document workspace")
    st.write("Import a searchable PDF, restore a saved review in History or reload the examples.")
    st.stop()
if workspace:
    entry = workspace[s.active]
    d = entry["doc"]
    fields = d.extraction.fields
    evidence = d.extraction.evidence_map
    conflicts = deadline_review([x["doc"] for x in workspace.values()]).get(reference(d) or d.id, [])
    dense = d.index.embedding_backend_kind == "sentence_transformers"
    if s.backend == "local" and not dense:
        st.warning("Offline embeddings unavailable. Using BM25 and TF-IDF.")
    mode = "Local only" if provider == "Local" else provider + " enabled"
    st.html(f'<div class="eyebrow">{esc(mode)} &nbsp; / &nbsp; {esc(reference(d) or d.id[:8])} &nbsp; / &nbsp; {len(d.pages)} pages</div>')
    title = Path(d.name).stem.replace("-", " ").lstrip("0123456789 ")
    if view == "Overview":
        st.html("<h1>" + esc(title or "Document") + "</h1>")
    else:
        st.title(view)
    st.caption(f"{re.sub(r'[^A-Za-z0-9._ -]', '_', d.name)}  ·  BM25 + TF-IDF" + (" + MiniLM" if dense else "") + "  ·  Reranking on")
    if conflicts and view in ("Overview", "Risk review", "Ask documents", "Compare"):
        detail = "<br>".join(f'{esc(x["filename"])} · p. {x["page"]} — {esc(x["quote"])}' for x in conflicts)
        st.html('<div class="notice"><b>Check the closing date before submission</b><br>' + detail + '</div>')
else:
    st.title("History")

if view == "Overview":
    def tile(key):
        hits = evidence[key]
        value, source = "Unverified", "Check original"
        if hits:
            value = re.split(r":\s+", hits[0]["quote"], maxsplit=1)[-1].rstrip(".")
            value = re.split(" excluding VAT| from the notice| at ", value)[0]
            source = f'Page {hits[0]["page"]} · {len(hits)} passage{"" if len(hits)==1 else "s"}'
        return f'<div class="tile"><div class="label">{("Date in this PDF" if key=="submission_deadline" and conflicts else label(key))}</div><strong>{esc(value)}</strong><div class="pageno">{source}</div></div>'

    st.html('<div class="deck">' + "".join(tile(k) for k in ["estimated_value", "contract_duration", "submission_deadline"]) + '</div>')
    st.subheader("Executive overview")
    st.caption("Extracted passages from the active document. Review amendments separately.")
    hits = [dict(h, field=k) for k in ["scope_summary", "issuing_authority", "evaluation_criteria",
            "deliverables", "amendment"] for h in evidence[k]]
    rows(hits)
    inspect_hits(hits, "summary")
    if provider != "Local":
        if st.button("Generate executive summary"):
            result = generate("Summarise the project, obligations and missing information.", passages(d, OVERVIEW))
            if result:
                entry["summaries"][provider] = result
                st.rerun()
        if provider in entry["summaries"]:
            text(entry["summaries"][provider])
            rows(passages(d, OVERVIEW))
    with st.container(horizontal=True):
        st.button("Review requirements", type="primary", on_click=go, args=("Requirements",))
        st.button("Ask a question", on_click=go, args=("Ask documents",))

elif view == "Requirements":
    category = st.selectbox("Review category", ["All fields"] + list(CATEGORIES))
    keys = CATEGORIES.get(category, list(fields))
    st.caption("A missing match requires review. It does not establish that the clause is absent.")
    hits = [dict(h, field=k) for k in keys for h in evidence[k]]
    rows(hits)
    inspect_hits(hits, "matrix")
    missing = [label(k) for k in keys if not fields[k]]
    if missing:
        st.info("Unverified fields · " + " · ".join(missing))

elif view == "Risk review":
    st.write("These rules flag passages for review. They do not determine compliance.")
    for risk in d.risks:
        with st.container(border=True):
            st.markdown(f"**{risk.severity.upper()}** · {label(risk.category)}")
            st.write(risk.message)
            if risk.citations:
                rows(risk.citations)
    st.subheader("Missing evidence")
    st.write(" · ".join(label(k) for k, v in fields.items() if not v) or "No missing fields.")

elif view == "Ask documents":
    st.caption("Answers use only the active PDF. For local follow-ups, repeat the subject.")
    for i, turn in enumerate(entry["chat"]):
        with st.chat_message("user"):
            text(turn["question"])
        with st.chat_message("assistant"):
            st.caption(turn["provider"])
            text(turn["answer"])
            rows(turn["evidence"])
            inspect_hits(turn["evidence"], f"qa{i}")
    question = st.chat_input("What is the submission deadline?", max_chars=800, key=d.id)
    if question:
        hits = d.answer(question)
        answer = "Insufficient matching evidence. Check the source or try the document's terminology."
        if hits:
            if provider != "Local":
                answer = generate(question, hits, [t["question"] for t in entry["chat"]])
                if not answer:
                    st.stop()
            else:
                answer = " ".join(f'{h["quote"]} [{i}]' for i, h in enumerate(hits, 1))
        entry["chat"].append(dict(provider=provider, question=question, answer=answer, evidence=hits))
        st.rerun()

elif view == "Source viewer":
    page = st.number_input("PDF page", min_value=1, max_value=len(d.pages), key="page")
    with fitz.open(stream=d.raw, filetype="pdf") as pdf:
        p = pdf[page-1]
        if s.get("highlight"):
            locations = p.search_for(s.highlight)
            if locations:
                p.add_highlight_annot(locations)
        pix = p.get_pixmap(matrix=fitz.Matrix(1150 / max(p.rect.width, p.rect.height), 1150 / max(p.rect.width, p.rect.height)))
        st.image(pix.tobytes("png"), width=720)
    with st.expander("Accessible page text and indexed passages"):
        text(d.pages[page-1].text)
        for c in d.chunks:
            if c.page_number == page:
                st.caption(c.chunk_id)
                text(c.text)

elif view == "Compare":
    other = [k for k in workspace if k != d.id]
    if not other:
        st.info("Import a second document to compare.")
    else:
        key = st.selectbox("Compare with", other, index=next((i for i,k in enumerate(other)
            if reference(d) and reference(workspace[k]["doc"]) == reference(d)), 0),
            format_func=lambda k: workspace[k]["doc"].name)
        alt = workspace[key]["doc"]
        st.caption("Each column preserves its own sources. Check amendment precedence manually.")
        for field in ["submission_deadline", "amendment", "estimated_value", "eligibility_criteria",
                      "evaluation_criteria", "contract_duration", "environmental_requirements"]:
            with st.container(border=True):
                st.markdown("**" + label(field) + "**")
                for col, doc in zip(st.columns(2), [d, alt]):
                    with col:
                        text(doc.name)
                        text(" ".join(f'{h["quote"]} (p. {h["page"]})' for h in doc.extraction.evidence_map[field]) or "Unverified")

elif view == "Prompt lab":
    st.caption("Compare two prompts on one PDF. Local prompts act as search queries. AI runs send the same evidence to both prompts.")
    a = st.text_area("Prompt A", "What is the submission deadline?", max_chars=1400)
    b = st.text_area("Prompt B", "What are the award criteria?", max_chars=1400)
    if st.button("Compare prompts", type="primary", disabled=not (a.strip() and b.strip())):
        groups = [d.answer(q) for q in (a, b)]
        shared = list({h["quote"]: h for group in groups for h in group}.values()) or passages(d, OVERVIEW)
        trial = []
        for prompt, hits in zip((a, b), groups):
            if provider != "Local":
                hits = shared
                result = generate(prompt, hits)
                if not result:
                    st.stop()
            else:
                result = "\n".join(f'{h["quote"]} [{i}]' for i,h in enumerate(hits, 1)) or "Insufficient evidence."
            trial.append(dict(provider=provider, prompt=prompt, result=result, evidence=hits))
        entry["experiments"].append(trial)
        st.rerun()
    if entry["experiments"]:
        run = st.selectbox("Comparison", list(range(len(entry["experiments"]), 0, -1)))
        for i, (col, case) in enumerate(zip(st.columns(2), entry["experiments"][run-1])):
            with col:
                st.caption(case["provider"])
                text(case["prompt"])
                text(case["result"])
                st.json(audit(case["result"], case["evidence"]))
                rows(case["evidence"])
                if provider != "Local" and case["evidence"]:
                    if st.button("Judge with " + provider, key=f"judge{i}"):
                        case["judge"] = generate(judge_task(case["result"], case["prompt"]), case["evidence"])
                        case["judge_model"] = provider
                if case.get("judge"):
                    st.caption(case["judge_model"] + " · automated opinion, requires review")
                    text(case["judge"])

elif view == "Evaluation":
    st.caption("Frozen synthetic benchmark · separate from your current uploads")
    report = json.loads((ROOT / "evaluation/results.json").read_text())
    st.write("Strict evidence IDs at K = 3. Citation checks require the reference passage and a literal source match.")
    st.dataframe([dict(system=r["system"], **r["metrics"]) for r in report["runs"]], hide_index=True)
    st.subheader("Question-level evidence")
    system = st.selectbox("Retrieval run", report["runs"], format_func=lambda r: r["system"])
    for case in system["cases"]:
        with st.expander(case["question"]):
            st.json(case)
    st.caption("Small constructed sample. See docs/methodology.md for denominators and limitations.")
    st.subheader("Prompt experiments")
    st.write(f'{len(entry["experiments"])} comparisons for this PDF. Reference counts only check citation syntax.')
    for group in entry["experiments"]:
        st.dataframe([dict(prompt=c["prompt"], provider=c["provider"], **audit(c["result"], c["evidence"])) for c in group])

elif view == "History":
    st.subheader("In this session")
    for k,item in list(workspace.items()):
        text(item["doc"].name)
        st.caption(f'{len(item["chat"])} questions · {len(item["experiments"])} comparisons')
        if st.button("Open review", key="select"+k):
            s.next_doc = k
            go("Overview")
            st.rerun()
    st.subheader("Private MongoDB archive")
    st.caption("Only for a single reviewer on a private deployment. Saving transfers the PDF, questions, answers, summaries and experiments.")
    if not all(os.getenv(k) for k in ("RFP_ARCHIVE_OWNER", "RFP_ARCHIVE_HASH", "RFP_MONGO_URI")):
        st.info("Persistence disabled. No database configured.")
    else:
        try:
            if not s.get("unlocked"):
                with st.form("unlock", clear_on_submit=True):
                    pwd = st.text_input("Archive passphrase", type="password")
                    if st.form_submit_button("Unlock") and time.time() >= s.get("retry", 0):
                        s.retry = time.time() + 5
                        if authenticate(pwd):
                            s.unlocked = True
                            st.rerun()
                        st.error("Unable to unlock. Wait five seconds before retrying.")
            else:
                if workspace and st.button("Save or replace active review"):
                    archive("save", {**{k:v for k,v in entry.items() if k != "doc"},
                                     "raw":d.raw, "name": d.name, "id": d.id})
                    st.success("Review saved.")
                for record in archive("list"):
                    text(record["name"])
                    if st.button("Restore saved review", key="restore"+record["id"]):
                        saved = archive("restore", record)
                        doc = Document(saved["name"], saved["raw"], s.backend)
                        replace(workspace, doc)
                        workspace[doc.id].update({k:saved[k] for k in ("chat","summaries","experiments")})
                        s.next_doc = doc.id
                        go("Overview")
                        st.rerun()
                    if st.checkbox("Confirm permanent deletion", key="confirm"+record["id"]):
                        if st.button("Delete archive copy", key="delete"+record["id"]):
                            archive("delete", record)
                            st.rerun()
        except Exception:
            st.error("Archive unavailable. Check your private database configuration and optional dependencies.")

elif view == "Export centre":
    st.write("Download the active review with page references, risk flags, chat and experiments. Includes related deadline warnings from this workspace.")
    st.caption("Contains document text. Keep the download private. Original PDFs are excluded.")
    st.download_button("Download review package", bundle(entry, conflicts), "review-" + d.id[:10] + ".zip", "application/zip", type="primary")

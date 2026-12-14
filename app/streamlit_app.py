from __future__ import annotations
import tempfile
import pandas as pd
import streamlit as st

from src.core.pipeline import RFPPipeline


st.set_page_config(page_title="RFP Intelligence System", layout="wide")
st.title("RFP Intelligence System")
st.caption("Evidence-grounded tender analysis with embeddings, reranking, stronger extraction, and exportable outputs")

pipeline = RFPPipeline()

if "state" not in st.session_state:
    st.session_state.state = None
if "qa" not in st.session_state:
    st.session_state.qa = None

with st.sidebar:
    st.header("System profile")
    st.markdown(
        """
- Streamlit UI  
- Hybrid retrieval  
- Real embeddings when available  
- Heuristic reranking  
- Grounded LLM answering when API key is present  
- Field-specific extraction  
- Gold evaluation files included
"""
    )

uploads = st.file_uploader(
    "Upload one or more tender / RFP PDFs",
    type=["pdf"],
    accept_multiple_files=True,
)

if uploads:
    temp_paths = []
    for uploaded in uploads:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(uploaded.getbuffer())
            temp_paths.append(tmp.name)
    st.session_state.state = pipeline.process_documents(temp_paths)

state = st.session_state.state

if state:
    stats = state["stats"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Documents", stats.document_count)
    c2.metric("Pages", stats.total_pages)
    c3.metric("Chunks", stats.total_chunks)
    c4.metric("Extraction completeness", state["extraction"].completeness_score)

    st.caption(f"Embedding backend in use: {state['retriever'].embedding_backend_kind}")

    tabs = st.tabs([
        "Overview",
        "Extraction",
        "Question Answering",
        "Risks",
        "Chunks",
        "Metrics",
        "Export",
    ])

    with tabs[0]:
        page_df = pd.DataFrame([p.model_dump() for p in state["pages"]])
        doc_summary = page_df.groupby("filename").agg(pages=("page_number", "count")).reset_index()
        st.dataframe(doc_summary, use_container_width=True)

    with tabs[1]:
        extraction = state["extraction"]
        req_df = pd.DataFrame([{"field": k, "value": v} for k, v in extraction.fields.items()])
        st.dataframe(req_df, use_container_width=True)
        if extraction.evidence_map:
            evidence_rows = []
            for field, cites in extraction.evidence_map.items():
                for cite in cites:
                    evidence_rows.append({"field": field, **cite})
            st.dataframe(pd.DataFrame(evidence_rows), use_container_width=True)

    with tabs[2]:
        example_questions = [
            "What is the tender submission deadline?",
            "What is the enquiry deadline?",
            "What are the award criteria?",
            "How should the tender be submitted?",
            "What are the conditions of participation?",
            "What is the estimated contract value?",
        ]
        question = st.selectbox("Example questions", example_questions)
        custom_q = st.text_input("Or ask your own question")
        final_q = custom_q.strip() or question
        if st.button("Run grounded QA", type="primary"):
            st.session_state.qa = pipeline.answer_question(state["retriever"], final_q)
        if st.session_state.qa:
            qa = st.session_state.qa
            st.write(qa.answer)
            st.markdown(f"**Confidence:** {qa.confidence}")
            st.markdown(f"**Answer type:** {qa.answer_type}")
            for ev, cite in zip(qa.evidence, qa.citations):
                st.markdown(f"- {ev}")
                st.caption(f"{cite.filename} | page {cite.page} | {cite.chunk_id} | {cite.section_title}")

    with tabs[3]:
        for risk in state["risks"]:
            if risk.severity == "high":
                st.error(f"{risk.category}: {risk.message}")
            elif risk.severity == "medium":
                st.warning(f"{risk.category}: {risk.message}")
            else:
                st.info(f"{risk.category}: {risk.message}")

    with tabs[4]:
        chunk_df = pd.DataFrame([
            {
                "chunk_id": c.chunk_id,
                "filename": c.filename,
                "page_number": c.page_number,
                "section_title": c.section_title,
                "word_count": c.metadata.get("word_count", 0),
                "text": c.text[:400],
            } for c in state["chunks"]
        ])
        st.dataframe(chunk_df, use_container_width=True)

    with tabs[5]:
        metrics_path = "data/eval/baseline_vs_upgraded_metrics.json"
        try:
            metrics = pd.read_json(metrics_path)
            st.dataframe(metrics, use_container_width=True)
        except Exception:
            st.info("Metrics file is included as JSON for report use.")
            try:
                import json
                with open(metrics_path, "r", encoding="utf-8") as f:
                    st.json(json.load(f))
            except Exception:
                pass

    with tabs[6]:
        corpus_summary = state["stats"].model_dump()
        if st.button("Export files"):
            paths = pipeline.export(st.session_state.qa, state["extraction"], state["risks"], corpus_summary=corpus_summary)
            st.success("Artifacts exported.")
            st.json(paths)
else:
    st.info("Upload one or more tender PDFs to begin.")

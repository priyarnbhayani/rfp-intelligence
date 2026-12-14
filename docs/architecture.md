# Review architecture

The unit of retrieval is one PDF. A SHA-256 digest identifies its contents. Page and chunk ordinals within the digest identify evidence. A tender reference joins deadline warnings across PDFs without sharing their indexes.

```mermaid
flowchart TB
  U[Streamlit browser session] --> W[Workspace keyed by PDF hash]
  W --> D[Document A]
  W --> B[Document B]
  D --> I[In-memory PyMuPDF pages]
  I --> C[220 words per chunk / 45 overlap]
  C --> T[BM25-style lexical score]
  C --> S[TF-IDF and optional cached MiniLM]
  T --> F[Normalised score fusion]
  S --> F
  F --> R[Procurement cue reranker]
  R --> Q{Sentence overlap sufficient?}
  Q -->|No| N[Abstain]
  Q -->|Yes| E[Up to five cited passages]
  E --> A[Local quoted answers]
  E -. optional .-> L[Streaming provider]
  L --> J[Optional AI review of prompt experiments]
  C --> X[Requirement rules and page references]
  X --> Y[Missing evidence and risk checks]
  X --> Z[Compare deadline passages by reference]
  B --> Z
  X --> P[Click through to PDF]
  E --> P
  W --> O[In-memory ZIP]
  W -. unlock and save .-> M[(Single-reviewer archive)]
```

## Implementation map

| Concern | Entry point |
|---|---|
| Session, history, navigation and downloads | [Streamlit app](../app/streamlit_app.py) |
| Document construction and answer selection | [Document](../src/core/pipeline.py) |
| Lexical and dense ranking | [HybridRetriever](../src/retrieval/hybrid_retriever.py) |
| Extraction and related notices | [Rules and reference grouping](../src/extraction/requirement_extractor.py) |
| Nine review categories | [Field mappings](../src/analysis/categories.py) |
| Streaming and archive boundaries | [Providers](../src/analysis/llm_client.py) and [archive](../src/core/archive.py) |
| Frozen regression suite | [Runner](../evaluation/run.py) |

The nine lenses are risk, food safety, compliance, cost, timeline, vendor, technical, quality and environment. Each filters the cited extractions. Reviewers can separately ask a provider to interpret a prompt. The historical prompt templates and JSON field lists are design references. Runtime extraction uses the Python rules, and the active provider instructions live in the provider and QA modules. The legacy dataset downloader expects a separate manifest and is unnecessary for this edition.

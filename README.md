# RFP Document Intelligence

[Inspect 18 recorded questions and the fictional tender PDFs](https://priyarnbhayani.github.io/#rfp)

The river crossings example shows why a procurement team needs to check amendments before recording a submission deadline. Page 1 of the original tender gives 14 May. A later notice for the same tender gives 28 May. The workspace surfaces both passages and lets the reviewer open each PDF before acting.

I worked on the prompt editor and the screens for comparing answers in our UCD team project. In the [demo results](evaluation/results.json), the search found the right page for all 14 answerable questions. Three still went unanswered because the sentence filter missed a paraphrase.

The Streamlit application runs locally. Reviewers can check procurement requirements, compare amendments and inspect the source passages behind each answer. The sample documents are fictional. No account, downloaded model or API key is needed for the default review.

![River crossings review showing two conflicting closing dates and the original source fields](docs/images/desktop.png)

## Run locally

Tested with Python 3.12 on Windows. From the repository root, create a virtual environment and activate it.

~~~
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m streamlit run app/streamlit_app.py --server.address 127.0.0.1 --server.port 8547
~~~

On macOS or Linux use `source .venv/bin/activate` and install `requirements.txt` for platform resolution. Open [the local workspace](http://127.0.0.1:8547). The three examples load automatically.

1. Open **Compare** to inspect the amendment against the original. Check the reference RC-2041 on both documents.
2. In **Ask documents**, ask “What are the award criteria?” Open the cited passage on page 2. Switch to the wetland contract to see a different set of criteria.
3. Filter **Requirements** by Environment or Vendor, then inspect **Risk review** for fields needing manual confirmation.
4. Compare two questions in **Prompt lab**. **Evaluation** displays a separate synthetic test run. **Export centre** downloads a ZIP with JSON, CSV, Excel and Markdown reports.

[Desktop and mobile gallery](docs/gallery.md) · [Architecture](docs/architecture.md) · [Privacy and optional modes](docs/privacy.md) · [Method and failures](docs/methodology.md)

## How the evidence moves

The application lets reviewers check procurement requirements against the passages in the original documents. The pipeline chunks documents, retrieves and reranks passages, then extracts requirements and answers questions with supporting evidence.

```mermaid
flowchart LR
  PDF[Searchable PDF] --> P[Pages + content hash]
  P --> C[Page-bounded chunks]
  C --> R[BM25 + TF-IDF + optional MiniLM]
  R --> H[Rerank and select quotes]
  H --> A[Extractive answer or abstention]
  H -. explicit consent .-> G[Gemini or OpenAI]
  C --> F[Fields and review flags]
  A --> V[Page inspection]
  G --> V
  F --> V
  V --> E[Local download]
  V -. explicit save .-> M[(Private MongoDB)]
```

Run `python -m pytest tests/test_smoke.py` to check retrieval precision.

## What the benchmark found

On 14 answerable questions across two small four-page PDFs, the target page ranked first every time. The application returned the expected answer for 11 of those 14 questions. The sentence filter rejected three paraphrases even when retrieval succeeded. Both retrieval variants gave the same accuracy. This experiment provides no evidence of a reranking gain.

| Local system | Precision@3 | Recall@3 | Hit@3 | MRR | Median search |
|---|---:|---:|---:|---:|---:|
| BM25 + TF-IDF | 0.3333 | 1.00 | 1.00 | 1.00 | 0.239 ms |
| Same + heuristic reranker | 0.3333 | 1.00 | 1.00 | 1.00 | 0.252 ms |

All 11 returned quotes passed the literal citation checks. The application abstained on all four unsupported questions. One amendment pair and eleven designated field checks passed. These are small synthetic regression tests. Production accuracy, generative factuality and procurement compliance remain unmeasured.

~~~
python -m pytest -q
python -m evaluation.run
~~~

[Questions and reference answers](evaluation/reference.json) · [Full recorded results](evaluation/results.json) · [Retrieval notebook](notebooks/01_retrieval.ipynb) · [Failure analysis notebook](notebooks/02_failures.ipynb)

## Project origins and credit

The demo uses fictional tenders. The original documents, account details and model weights are private.

This edition builds on the modular hybrid retrieval project and independently reimplements selected workflows from **RFP Analyzer Pro**, a four-person UCD COMP41860 project. The team report (Table 10) credits **Priya Bhayani** with Streamlit styling, upload and history workflows, summary interface, evaluation UI, prompt editor and comparisons, initial prompt work, shared prompt refinement and report preparation. The team collaborated on analysis and evaluation. Other team members led database design, authentication, deployment, PDF extraction and streaming chat.

The subsequent portfolio integration, fixtures, testing and documentation were developed with Codex assistance. This repository makes no claim of sole authorship of the original application or all prior research. The academic Git history, private documents and historic user data are excluded. TenderBench remains independent.

This portfolio edition has no public redistribution licence. Review source permissions, provider terms, model licences and PyMuPDF licensing before redistribution.

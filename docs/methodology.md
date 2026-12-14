# Evaluation protocol and observed failures

## Protocol

The [generator](../scripts/make_examples.py) produces three development PDFs under examples and a separate library tender, water testing tender and revision under evaluation/heldout. All six are synthetic. The evaluation examples were authored for this project and kept out of the default workspace. They share formatting with the demo, so this is a regression set with no independent human validation. There is no model training step.

[Reference rows](../evaluation/reference.json) contain document stem, question, 1-based page, expected answer substring and optional field name. Each evaluated page fits in one chunk. The runner asserts the substring exists in the exact reference chunk before scoring. Re-run with `python -m evaluation.run` from the repository root. This refreshes evaluation/results.json including timings. Keep the checked-in PDFs for matching hashes. Regeneration with another PDF library version may change byte identity.

## Retrieval and response

Each query unions the top eight BM25-style hits and top eight vector-index hits. Keyword scores are divided by the best positive score. The vector contribution uses TF-IDF unigrams and bigrams alone in the measured run. Optional dense mode weights TF-IDF by 0.35 and cosine similarity by 0.65. The reranker adds 0.15 per overlapping unique token and 0.4 per applicable deadline, evaluation or eligibility cue. Up to eight passages survive.

The local answer selector requires at least 65% of distinct non-stop query terms in one sentence. It returns up to five distinct quotes. Keyword overlap cannot establish meaning. Repeated boilerplate, negation, unusual headings, split clauses and ambiguous part numbers can mislead this rule. The interface preserves excerpts and flags missing evidence for review.

## Recorded checks

| Measure | Denominator and interpretation | Reranked result |
|---|---|---|
| Precision@3 | Relevant IDs divided by three, even for shorter lists | 0.3333, ceiling with one target |
| Recall@3 and Hit@3 | Fraction of relevant IDs and any relevant ID respectively | Both 14/14 |
| MRR | Mean reciprocal rank within returned list, missing targets score zero | 1.0 |
| Expected answer coverage | At least one output contains the reference substring | 11/14 |
| Citation correctness | Correct chunk, expected substring and literal normalised page match per emitted quote on answerable cases | 11/11 |
| Requirement extraction | Designated field includes expected substring on the correct chunk | 11/11 |
| Unsupported answers | Empty local response for unsupported questions | 4/4 |
| Document isolation | All returned hits and citations carry the selected content hash, including empty results | 18/18 |
| Amendment handling | Both library evidence sources grouped, revised quote marked, lab excluded | 1/1 |

Median retrieval latency covers 90 in-process searches per variant, five per question, using the Python performance counter. Parsing, index creation, generation, UI and network time are excluded. The small page count makes retrieval relatively easy. Normalised keyword scoring and the chosen cue bonuses have no demonstrated advantage here. Extraction checks measure reference recovery and do not penalise every extraneous field match.

## Failure analysis

| Query | Target evidence | Outcome |
|---|---|---|
| How is scoring allocated? | 40% to price | Allocates and allocated differ |
| What is the fleet accessibility policy? | Wheelchair lifts | Few shared words |
| How many wells are sampled? | Eight wells | Sampling and sampled differ |

In each case the correct chunk ranked first and the answer selector abstained. The reranker left all three misses unchanged. Preserve these rows when experimenting with stemming or semantic answer selection. A separate, larger independently labelled test set should include amendments, distractor dates, scanned pages, tables and unanswerable near-matches. Evaluate generated claims with independent human reviewers before claiming groundedness.

Historical group judge ratings and TenderBench experiments use different corpora, identifiers and scoring. They remain outside these figures. The prompt lab reports reference range checks and optional model opinions separately.

## Runtime verification

A fresh Python 3.12 environment on Windows passed 19 pytest tests. Both notebooks ran as Python cells. The Chrome walkthrough covered local startup, chat and citation navigation, all ten desktop views, two narrow layouts, PDF replacement, malformed upload, separate browser contexts, session clearing and ZIP download. To reproduce, start the app on port 8547, install Playwright 1.66.0 with Chrome available, then run `python tests/browser_check.py`. This replaces the gallery screenshots with fresh synthetic runs. Mobile captures use a 390-pixel viewport extended to capture the page. A physical phone and assistive technologies were not tested.

Provider streaming, dense-vector plumbing and MongoDB ownership were exercised using stand-ins. The password verifier ran locally. No live model, model download, database or production deployment was involved.

# Operating modes and data handling

## 1. Local review

Run on loopback. Streamlit processes data on the machine running Python. A remotely hosted copy would receive every upload. Keep this edition private and use trusted, approved PDFs. It does not sandbox the PDF parser. Limits include 10 MB per PDF, 200 pages, one million extracted characters and a 20-document workspace. OCR is unavailable.

Each Streamlit session has a separate workspace. Uploads and downloads stay in memory in application code. Reusing a filename replaces that review and resets its chat. Reimporting identical bytes also resets the review. Use **Clear session** to remove active reviews. Downloads, browser traces, provider records and explicit archive copies have independent retention. Document hashes can identify known files. Do not share exports indiscriminately.

Offline semantic search requires an independently installed sentence-transformers package and locally cached all-MiniLM-L6-v2 weights. Model loading is local-only. Missing weights or initialisation errors produce a visible lexical fallback. Selecting an AI provider leaves document indexing local.

## 2. Optional AI generation

Install the relevant SDK from [optional requirements](../requirements-optional.txt). Configure process environment variables using the names in [.env.example](../.env.example). No automatic dotenv loading. Supply a newly issued GEMINI_API_KEY or OPENAI_API_KEY and select an available model through GEMINI_MODEL or OPENAI_MODEL. Never reuse historical account details.

Choose the provider and tick the consent box only for approved content. A generation request can include the prompt, up to three prior user questions and up to 20 numbered quotes truncated to 1,200 characters each. Summary requests use selected overview passages. In Prompt lab both prompts use shared evidence, and judging sends the candidate output too. Select Local to disable generation. Model calls may incur fees and provider retention. Verify all generated claims manually, including cited numbers. Prompt instructions cannot guarantee resistance to malicious document text.

## 3. Optional MongoDB archive

Use a dedicated private, single-reviewer instance with network access controls. Install pymongo, provision a new TLS database account limited to the rfp_review database, and configure RFP_MONGO_URI and a unique RFP_ARCHIVE_OWNER. Run `python -m src.core.archive` privately. Store the resulting salted scrypt verifier in RFP_ARCHIVE_HASH using your secret manager. Keep the passphrase separate.

Open **History**, unlock and explicitly save the selected review. MongoDB receives the PDF bytes, filename, content hash, conversation, summaries and experiments. A save replaces the same owner and document pair. Restore reindexes the PDF. Delete removes the selected database record. Lock and clear ends the local review. Backups and retention remain the database operator's responsibility. Large conversations can exceed MongoDB document limits.

This archive gate protects the archive in a personal deployment. The rest of the app has no user login. Multi-user hosting requires separate identity, authorisation, quotas, audit and retention controls. Use the included synthetic examples for demonstrations.

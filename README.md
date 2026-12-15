# RFP intelligence

The application lets reviewers check procurement requirements against the passages in the original documents. The pipeline chunks documents, retrieves and reranks passages, then extracts requirements and answers questions with supporting evidence.

Use a separate Python environment and install dependencies with `python -m pip install -r requirements.txt`.

Run `python -m pytest tests/test_smoke.py` to check retrieval precision. Start the interface with `streamlit run app/streamlit_app.py`. Supply your own documents and configuration.

The original data, credentials and model weights are excluded from this branch of the repository. Some experiments require additional local inputs.

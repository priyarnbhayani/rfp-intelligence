# RFP intelligence

Review procurement requirements against source passages. The pipeline chunks documents, retrieves and reranks passages, then extracts requirements and answers questions with supporting evidence.

Use a separate Python environment and install dependencies with `python -m pip install -r requirements.txt`.

Run `python -m pytest tests/test_smoke.py` to check retrieval precision. Start the interface with `streamlit run app/streamlit_app.py`. Supply your own documents and configuration.

This source selection excludes the original data, credentials and model weights. Some experiments require additional local inputs.

from io import BytesIO
import json
import secrets
import socket
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pymupdf
import pytest
from evaluation.run import run
from src.analysis.categories import CATEGORIES
from src.analysis.llm_client import stream
from src.core.archive import authenticate, password_hash
from src.core.pipeline import Document, ROOT, replace
from src.evaluation.evaluate_qa import audit
from src.extraction.requirement_extractor import deadline_review
from src.ingestion.pdf_parser import parse_pdf
from src.reporting.exporter import bundle, safe
from src.retrieval.embeddings import EmbeddingBackend


@pytest.fixture
def docs():
    return [Document(p.name, p.read_bytes()) for p in sorted((ROOT / "examples").glob("*.pdf"))]


def test_demo_offline(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("unexpected network"))
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    d = Document("doc.pdf", (ROOT / "examples" / "01-River-crossings.pdf").read_bytes())
    assert d.index.embedding_backend_kind == "tfidf_fallback"
    assert d.search("award criteria")[0].chunk.page_number == 2
    assert "14 May" in d.answer("submission deadline")[0]["quote"]


def test_replacement_and_isolation(docs):
    a,b,_ = docs
    x,y = {},{}
    replace(x,a)
    replace(y,a)
    x[a.id]["chat"].append("private")
    assert not y[a.id]["chat"]
    replace(x, Document(a.name, b.raw))
    assert a.id not in x and not x[b.id]["chat"]
    assert a.id in y


def test_reference_scope(docs):
    a,b,c = docs
    assert not deadline_review([a,b])
    conflict = deadline_review(docs)
    assert set(conflict) == {"RC-2041"}
    assert [x["amended"] for x in conflict["RC-2041"]] == [False, True]
    assert not a.answer("wetlands nesting season")
    assert "9 June" in b.answer("submission deadline")[0]["quote"]
    assert "28 May" in c.answer("submission deadline")[0]["quote"]


def test_all_evidence_resolves(docs):
    assert len(CATEGORIES) == 9
    for doc in docs:
        for field,items in doc.extraction.evidence_map.items():
            assert bool(items) == bool(doc.extraction.fields[field])
            for hit in items:
                assert hit["chunk_id"].startswith(doc.id+":")
                assert hit["quote"] in " ".join(doc.pages[hit["page"]-1].text.split())
    assert any(r.category == "missing_information" for r in docs[2].risks)


def test_rerank_and_no_hit(docs):
    d = docs[0]
    assert d.search("deadline")[0].combined_score > d.search("deadline", False)[0].combined_score
    assert not d.search("xqzxqz")
    assert not d.answer("the")


def test_dense_path_offline(monkeypatch):
    class Fixed:
        def __init__(self, model, **kwargs):
            assert kwargs["local_files_only"] and not kwargs["trust_remote_code"]
        def encode(self, texts, **kwargs):
            return np.array([[1.,0.] if "register" in text else [0.,1.] for text in texts])
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Fixed))
    doc = Document("x.pdf", (ROOT / "examples" / "01-River-crossings.pdf").read_bytes(), "local")
    assert doc.search("register")[0].vector_score > 0.99


@pytest.mark.parametrize("blob", [b"", b"not a pdf", b"%PDF-12 broken", b"%PDF-"+bytes(10*1024**2)])
def test_bad_files(blob):
    with pytest.raises(ValueError):
        parse_pdf(blob,"bad.pdf")


def test_blank_and_locked():
    with pymupdf.open() as pdf:
        p = pdf.new_page()
        with pytest.raises(ValueError,match="OCR"):
            parse_pdf(pdf.tobytes(),"scan.pdf")
        p.insert_text((50,50),"Hello")
        with pytest.raises(ValueError,match="unlocked"):
            parse_pdf(pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                                  owner_pw=secrets.token_hex(16), user_pw=secrets.token_hex(16)), "locked.pdf")


def test_download(docs):
    workspace = {}
    replace(workspace,docs[0])
    with ZipFile(BytesIO(bundle(workspace[docs[0].id], []))) as z:
        assert json.loads(z.read("review.json"))["sha256"] == docs[0].id
        assert b"wetlands" not in z.read("review.json")
        assert "review.xlsx" in z.namelist()
    assert safe(" =SUM(A1)").startswith("'")


def test_passphrase(monkeypatch):
    password = secrets.token_hex(16)
    monkeypatch.setenv("RFP_ARCHIVE_HASH", password_hash(password))
    assert authenticate(password) and not authenticate(password + "x")


def test_judge_boundaries():
    assert audit("Answer [1] [5]", [{}])["invalid"] == [5]
    with pytest.raises(ValueError):
        list(stream("Local", "ignored", [{}]))


def test_reference_regression():
    baseline = json.loads((ROOT / "evaluation/results.json").read_text())
    actual = run()
    assert actual["document_hashes"] == baseline["document_hashes"]
    for a,b in zip(actual["runs"], baseline["runs"]):
        assert a["cases"] == b["cases"]
        assert a["metrics"]["amendment"]

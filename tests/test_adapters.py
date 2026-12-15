"""Offline contract checks. No external accounts or keys are used."""
from types import SimpleNamespace as Stub
import secrets
import sys
import pytest
from src.analysis.llm_client import stream
from src.core.archive import archive


class MockClient:
    def __init__(self, **kwargs):
        self.models = self
        self.chat = Stub(completions=self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def generate_content_stream(self, **args):
        assert "test clause" in args["contents"]
        return [Stub(text="A"), Stub(text="B")]

    def create(self, **args):
        assert "test clause" in args["messages"][-1]["content"] and args["stream"]
        return [Stub(choices=[Stub(delta=Stub(content=s))]) for s in "AB"]


@pytest.mark.parametrize("provider", ["Gemini", "OpenAI"])
def test_stream(monkeypatch, provider):
    monkeypatch.setenv("GEMINI_API_KEY", secrets.token_hex())
    monkeypatch.setenv("OPENAI_API_KEY", secrets.token_hex())
    monkeypatch.setitem(sys.modules, "google", Stub(genai=Stub(Client=MockClient)))
    monkeypatch.setitem(sys.modules, "openai", Stub(OpenAI=MockClient))
    assert "".join(stream(provider, "Review", [{"quote":"test clause"}])) == "AB"


def test_archive_owner_scope(monkeypatch):
    docs = {}
    class FakeMongo(MockClient):
        def __init__(self, uri, **opts):
            assert opts["tls"]
            self.rfp_review = Stub(documents=self)

        def replace_one(self, key, item, upsert):
            docs[key["owner"],key["id"]] = item

        def find_one(self, key):
            return docs.get((key["owner"],key["id"]))

        def find(self, key, projection):
            return [d for d in docs.values() if d["owner"] == key["owner"]]

        def delete_one(self, key):
            del docs[key["owner"],key["id"]]
    monkeypatch.setitem(sys.modules, "pymongo", Stub(MongoClient=FakeMongo))
    monkeypatch.setenv("RFP_MONGO_URI", "offline")
    monkeypatch.setenv("RFP_ARCHIVE_OWNER", "one")
    record = dict(id="doc", chat=["Q"])
    archive("save",record)
    assert archive("restore",record)["chat"] == ["Q"]
    monkeypatch.setenv("RFP_ARCHIVE_OWNER", "two")
    assert not archive("list") and not archive("restore",record)
    monkeypatch.setenv("RFP_ARCHIVE_OWNER", "one")
    archive("delete",record)
    assert not archive("list")

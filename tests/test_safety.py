import asyncio

from src.safety import check_input
from src import api, safety


def test_empty_is_blocked():
    ok, reason = check_input("")
    assert ok is False and reason


def test_passthrough_when_unconfigured(monkeypatch):
    monkeypatch.delenv("AZURE_CONTENT_SAFETY_ENDPOINT", raising=False)
    ok, reason = check_input("a normal soapy move")
    assert ok is True


def test_catalog_blocks_harmful_vibe(monkeypatch):
    # when the safety check fails, the catalog endpoint must refuse BEFORE calling the model
    monkeypatch.setattr(safety, "check_input", lambda t: (False, "nope"))
    out = asyncio.run(api.catalog(api.CatalogReq(vibe="something harmful")))
    assert out == {"shows": [], "blocked": "nope"}

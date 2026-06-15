from src.grounding import StubGrounding


def test_stub_returns_soap_citations():
    g = StubGrounding()
    cites = g.query("cliffhanger reveal at the end of an episode")
    assert len(cites) >= 1
    assert cites[0].source.endswith(".md")
    assert len(cites[0].text) > 0


def test_stub_ranks_relevant_doc_first():
    g = StubGrounding()
    cites = g.query("enemies to lovers romance slow burn beats")
    assert "romance" in cites[0].source

"""Grounding interface with a swappable backend.

The Showrunner and Drama Doctor call `query(topic)` to retrieve grounded soap-craft so episodes escalate
and cut on hooks. Backend resolves at runtime: Azure AI Search -> local stub (dev / offline).
"""
import os
import glob
import pathlib
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))


@dataclass
class Citation:
    text: str
    source: str


class Grounding:
    def query(self, topic: str, k: int = 2) -> list[Citation]:
        raise NotImplementedError


class StubGrounding(Grounding):
    """Offline backend: naive keyword overlap over the local realism corpus. No Azure needed."""

    def __init__(self, corpus_dir: str = "data/soap_corpus"):
        self.docs: list[tuple[str, str]] = []
        for p in glob.glob(f"{corpus_dir}/*.md"):
            self.docs.append((pathlib.Path(p).name, open(p, encoding="utf-8").read()))

    def query(self, topic: str, k: int = 2) -> list[Citation]:
        words = [w for w in topic.lower().split() if len(w) >= 3]

        def score(source: str, doc_text: str) -> int:
            t = doc_text.lower()
            fname = source.lower()
            # filename matches are strong signal; body counts add fine-grained ranking
            return sum(5 for w in words if w in fname) + sum(t.count(w) for w in words)

        ranked = sorted(self.docs, key=lambda d: score(d[0], d[1]), reverse=True)
        return [Citation(text=d[1][:600].strip(), source=d[0]) for d in ranked[:k] if d[1]]


def get_grounding() -> Grounding:
    """Select the best available backend. Azure AI Search if configured, else the local stub."""
    if os.getenv("SEARCH_INDEX") and os.getenv("SEARCH_KEY"):
        try:
            from src.grounding_search import DirectSearchGrounding
            return DirectSearchGrounding()
        except Exception:
            pass
    return StubGrounding()

"""Azure AI Search grounding backend (the retrieval layer Foundry IQ is built on).

Queries the realism index with semantic ranking (falls back to keyword search), returning cited snippets.
Synchronous client to match the Grounding.query interface used inside the engine.
"""
import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from src.grounding import Grounding, Citation

SEMANTIC_CONFIG = "realism-semantic"


class DirectSearchGrounding(Grounding):
    def __init__(self):
        self.client = SearchClient(
            endpoint=os.environ["SEARCH_ENDPOINT"],
            index_name=os.environ["SEARCH_INDEX"],
            credential=AzureKeyCredential(os.environ["SEARCH_KEY"]),
        )

    def query(self, topic: str, k: int = 2) -> list[Citation]:
        # semantic ranking first (what agentic retrieval uses); keyword fallback for resilience
        try:
            res = self.client.search(
                search_text=topic, top=k,
                query_type="semantic", semantic_configuration_name=SEMANTIC_CONFIG,
            )
            cites = [Citation(text=(r.get("content") or "")[:600], source=r.get("source", "")) for r in res]
            if cites:
                return cites
        except Exception:
            pass
        res = self.client.search(search_text=topic, top=k)
        return [Citation(text=(r.get("content") or "")[:600], source=r.get("source", "")) for r in res]

"""Create the Azure AI Search realism index and upload the synthetic corpus.

Run once after provisioning (reads SEARCH_* from .env). Idempotent: re-creates the index and re-uploads.
"""
import os
import glob
import pathlib
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchFieldDataType,
    SemanticConfiguration, SemanticPrioritizedFields, SemanticField, SemanticSearch,
)

ENDPOINT = os.environ["SEARCH_ENDPOINT"]
KEY = os.environ["SEARCH_KEY"]
INDEX = os.environ["SEARCH_INDEX"]
CORPUS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "soap_corpus")
cred = AzureKeyCredential(KEY)


def build():
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="source", type=SearchFieldDataType.String),
        SearchableField(name="content", type=SearchFieldDataType.String),
    ]
    semantic = SemanticSearch(configurations=[
        SemanticConfiguration(
            name="realism-semantic",
            prioritized_fields=SemanticPrioritizedFields(
                content_fields=[SemanticField(field_name="content")],
                title_field=SemanticField(field_name="source"),
            ),
        )
    ])
    idx = SearchIndex(name=INDEX, fields=fields, semantic_search=semantic)
    SearchIndexClient(ENDPOINT, cred).create_or_update_index(idx)
    print(f"index '{INDEX}' created/updated")

    docs = []
    for i, p in enumerate(glob.glob(f"{CORPUS}/*.md")):
        name = pathlib.Path(p).name
        text = open(p, encoding="utf-8").read()
        docs.append({"id": f"doc{i}", "source": name, "content": text})
    SearchClient(ENDPOINT, INDEX, cred).upload_documents(documents=docs)
    print(f"uploaded {len(docs)} corpus docs")


if __name__ == "__main__":
    build()

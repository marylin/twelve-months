# QUICKGUIDE.md

Step-by-step setup, run, and deploy guide for Twelve Months.

---

## 1. Prerequisites

- **Python 3.11+** and `pip` - [Install Python](https://www.python.org/downloads/)
- **Git** - [Install Git](https://git-scm.com/downloads)
- For live models and grounding: a **Microsoft Azure** subscription with Azure OpenAI (a chat deployment +
  an embeddings deployment) and Azure AI Search.
- For generated art (optional): the **Google Cloud SDK** (`gcloud`) authenticated to a project with Vertex
  AI. Without it, the game runs and art falls back to placeholders.

You can run the game locally with the offline grounding stub and placeholder art, but the writing itself
needs an Azure OpenAI chat deployment.

---

## 2. Clone and Install

```bash
git clone <repo-url> twelve-months
cd twelve-months

python -m venv .venv
. .venv/Scripts/activate          # Windows
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements.txt
```

---

## 3. Configure

```bash
cp .env.example .env
```

Fill in the Azure OpenAI endpoint, key, API version, and the chat + embeddings deployment names. To use
Foundry IQ (Azure AI Search) for grounding, also set the search endpoint, key, and index. Leave the search
values blank to use the offline soap-craft stub instead.

---

## 4. Run Locally

```bash
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**, type a vibe, pick a show, and play.

Tips:
- Use the project's virtual-environment Python so the dependencies resolve.
- To force the offline soap-craft grounding (instead of an Azure index), leave `SEARCH_INDEX` and
  `SEARCH_KEY` unset; the backend then reads the local corpus under `data/soap_corpus/`.
- The first beat takes a few seconds (casting plus image generation); art generates off the critical path.

---

## 5. Run Tests

```bash
python -m pytest tests/ -v
```

The suites cover the engine turn loop, state models, engine tools, grounding, and the art path. They run
offline with stubbed model, grounding, and art, so they need no live credentials and cannot touch cloud
state.

---

## 6. Configure Azure (for live models and grounding)

| Capability | Service |
|------------|---------|
| Writing + reasoning models | Azure OpenAI (chat deployment, e.g. gpt-4.1-mini) |
| Embeddings | Azure OpenAI (text-embedding-3-small) |
| Grounding (Foundry IQ) | Azure AI Search |
| Input safety (optional) | Azure AI Content Safety |

- **Secrets** go in the gitignored `.env` at the repo root; only `.env.example` is committed.
- **Art** uses Vertex Imagen via gcloud; it is optional and degrades gracefully.

---

## 7. Build the Grounding Index

To use Foundry IQ, load the soap-craft corpus into an Azure AI Search index:

```bash
python scripts/build_index.py
```

This embeds the documents under `data/soap_corpus/` and pushes them to the configured search index. After
it runs, set `SEARCH_ENDPOINT`, `SEARCH_KEY`, and `SEARCH_INDEX` in `.env` to switch grounding from the
offline stub to Azure AI Search.

---

## 8. Deploy to Azure Container Apps

```bash
bash scripts/deploy_azure.sh
```

This builds the container image in the cloud and deploys it to Azure Container Apps (consumption,
scale-to-zero) in the same subscription as the models and search, wiring the app to the Azure OpenAI and
Azure AI Search settings. It prints the live URL when it finishes.

**Self-host with Docker:** `docker compose up --build`, then open http://localhost:8000.

**Tear down** all Azure resources with `scripts/teardown.sh`.

---

## 9. Verify the Live Deployment

Do not trust "it deployed" as "it works." Check the live URL:

```bash
U=https://<your-app>.azurecontainerapps.io
curl -s -o /dev/null -w "root=%{http_code}\n" "$U/"
curl -s -X POST -H "Content-Type: application/json" "$U/api/catalog" -d '{"vibe":"small-town secrets"}' | head
```

Then open the app, type a vibe, pick a show, and confirm an episode plays with cast art and choices.

---

## 10. Troubleshooting

### Grounding returns nothing useful
If `SEARCH_INDEX`/`SEARCH_KEY` point at a stale or wrong index, retrieval will be off. Either rebuild the
index (section 7) or unset those variables to use the offline soap-craft stub.

### A bodyless POST fails
Send an explicit JSON body (`-d '{...}'` with `Content-Type: application/json`) for the POST endpoints.

### Port 8000 will not bind locally
After back-to-back runs the port can sit in TIME_WAIT. Wait about 60 seconds, or free it with
`npx kill-port 8000`, then restart.

### Art does not appear
Image generation needs gcloud authenticated to a Vertex AI project. Without it, the game runs and shows
placeholder art; this is expected.

### Module-not-found on run
Use the project's virtual-environment Python (the global interpreter will not have the dependencies).

### Verify, do not assume
After a deploy, re-run the live checks in section 9 and play one episode end to end.

---

## 11. Where Things Live

- **Backend entry:** `src/api.py` (FastAPI app and routes).
- **Engine:** `src/engine.py` (the season turn loop and regeneration gate).
- **Agents and prompts:** `src/agents.py`, `src/prompts.py`.
- **State models:** `src/state.py`.
- **Grounding:** `src/grounding.py`, `src/grounding_search.py`.
- **Art:** `src/art.py`.
- **Frontend:** `web/index.html`, `web/app.js`, `web/samples/`.
- **Project context:** `COPILOT.md`.

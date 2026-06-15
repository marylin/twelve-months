# Twelve Months: project context

Project context for GitHub Copilot and contributors working in this repository.

## Project

Twelve Months is an AI interactive soap drama for the Microsoft Agents League (Reasoning Agents track, Role
Play Game System). You type a vibe (or answer a who/want/secret/tone questionnaire) and pick an art style;
an AI showrunner invents a show and casts a season, and you play it out as 36 cliffhanger episodes. A FastAPI backend serves both the JSON API and a vertical, phone-native web
client. The reasoning core is a deterministic engine that orchestrates agents on Microsoft Foundry models,
grounded by Foundry IQ; art is generated with Vertex Imagen.

## Architecture

- Backend: FastAPI in `src/api.py` (the composition root); it wires the engine, agents, and art pipeline and
  serves the static client. Endpoints: `/api/catalog`, `/api/start`, `/api/choose`, `/api/session/{id}`.
- Engine: `src/engine.py` owns the season (12 months x 3 beats = 36 episodes), acts, central secret,
  threads, stakes, hooks, and the regeneration gate. The model proposes content; the engine mutates state.
- Agents: `src/agents.py` + `src/prompts.py` - catalog pitch, season casting, showrunner beat, in-character
  cast, continuity check, Drama Doctor. The Showrunner uses the strong Foundry deployment; cast, continuity,
  and critic use the fast one.
- Models: `src/llm.py` calls Azure OpenAI chat-completions directly (the responses-API client did not work
  on this resource). API-key auth from the environment.
- Grounding: `src/grounding.py` + `src/grounding_search.py` - Foundry IQ via Azure AI Search over a soap-
  craft corpus, with a local keyword stub over `data/soap_corpus/` when search is unset.
- State: `src/state.py` - Show, Character (role + emotion + appearance), Location, Thread, Game. State is
  in-session, keyed by session id.
- Art: `src/art.py` - expression sheets, show poster, and location backgrounds via Vertex Imagen, in one of
  four player-picked styles (webtoon, painted, watercolor, ink) for characters and places; seeded for
  consistency; negative prompt; graceful fallback to placeholders.
- Safety: `src/safety.py` - optional Azure AI Content Safety on player free-text; never raises into the loop.
- Frontend: `web/index.html` + `web/app.js`, with art-style samples in `web/samples/`.

## Key patterns

- The engine is the orchestrator and the only thing that mutates state; agents only propose content.
- Every beat is gated: ground, write, continuity check, Drama Doctor check, and regenerate on rejection
  (bounded). This is the reliability mechanism.
- A rolling story summary bounds agent context across a 36-episode season instead of replaying full history.
- Art is generated once per character expression and per location and reused; backgrounds and posters
  generate as fire-and-forget tasks off the critical path and must keep a strong reference.
- Grounding selects Azure AI Search when `SEARCH_INDEX` and `SEARCH_KEY` are set, else the offline soap stub.

## Commands

- Local run: `python -m uvicorn src.api:app --host 127.0.0.1 --port 8000` (leave `SEARCH_INDEX`/`SEARCH_KEY`
  unset to use the offline soap-craft grounding).
- Tests: `python -m pytest tests/ -v` (offline; stubbed model, grounding, and art).
- Build the grounding index: `python scripts/build_index.py`.
- Deploy: `bash scripts/deploy_azure.sh` (Azure Container Apps, scale-to-zero). Self-host:
  `docker compose up --build`. Teardown: `scripts/teardown.sh`.

## Product constraints

- It must read as a real game, not a chatbot or a dashboard: a character facing you, cliffhanger choices,
  felt relationships, never a panel of raw numbers.
- Synthetic data only; no real people, no PII. Secrets via the environment; only `.env.example` is committed.
- Generative fiction framing; the under-the-hood panel exposes the agent steps and grounding citations.

## File organization

```
src/      engine, agents, prompts, state, tools, api, art, grounding(+search), llm, safety, chronicle
web/      index.html, app.js, samples/ (art-style picker images)
data/     soap_corpus/ (Foundry IQ source), realism_corpus/ (earlier build)
scripts/  build_index.py, deploy_azure.sh, provision.sh, teardown.sh
tests/    engine, state, tools, grounding, art suites
```

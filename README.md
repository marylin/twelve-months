# Twelve Months

> An AI interactive soap drama. Type a vibe and an AI showrunner invents your show, casts a season, and
> plays it out as 36 cliffhanger episodes whose people remember what you did and whose twists stay earned.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Microsoft Agents League](https://img.shields.io/badge/Microsoft%20Agents%20League-Reasoning%20Agents-5E5AEC.svg)](AGENTS_USE.md)
[![Built on Microsoft Foundry](https://img.shields.io/badge/built%20on-Microsoft%20Foundry-0078D4.svg)](https://ai.azure.com)
[![Grounded by Foundry IQ](https://img.shields.io/badge/grounded%20by-Foundry%20IQ-00A4EF.svg)](https://ai.azure.com)

**[Play the live app](#live-demo)**  ·  **[Architecture](#architecture)**  ·  **[How it works](#how-it-works)**

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Segoe UI, sans-serif","lineColor":"#c9a24a","primaryColor":"#1b1320","primaryTextColor":"#f5eef6","primaryBorderColor":"#3a2f44","clusterBkg":"#120c18","clusterBorder":"#e6b34d"}}}%%
flowchart TD
  subgraph CLIENT["CLIENT: vertical phone-native web"]
    PICK["Pick a show<br/>type a vibe, the AI pitches a catalog"]
    PLAY["Episode player<br/>webtoon scene, cliffhanger choices, previously + teaser"]
    FIN["Season finale + judge panel<br/>recap, agent steps + citations"]
  end
  CS["Azure AI Content Safety<br/>screens the vibe and typed actions before any model call"]
  subgraph API["API: FastAPI"]
    EP["/api/catalog, /api/start, /api/choose, /api/session"]
  end
  subgraph ENGINE["DETERMINISTIC ENGINE: source of truth"]
    LOOP["Turn loop: 12 months x 3 = 36 episodes<br/>threads, relationships, stakes; hook / teaser / previously<br/>owns the regeneration gate"]
  end
  subgraph AGENTS["AGENT ROSTER: Microsoft Foundry models (gpt-4.1-mini)"]
    SR["Showrunner: writes the scene, voices everyone, cuts on a hook"]
    CASTING["Casting: vibe to catalog; roles, secret, mystery, threads"]
    CHARS["Characters: reason, remember you, react in role"]
    CONT["Continuity keeper: reveals earned, no contradictions"]
    DD["Drama Doctor: kills flat beats; the engine regenerates until it passes"]
    RES["Resolver: turns your choice into consequences"]
    CHRON["Chronicle: writes the season up"]
  end
  subgraph IQ["GROUNDING: Microsoft IQ"]
    FIQ["Foundry IQ over Azure AI Search<br/>soap-craft corpus, indexed with text-embedding-3-small"]
  end
  subgraph ART["ART: runtime"]
    IMG["Vertex Imagen<br/>expression sheets, show poster, location backgrounds (appearance + seed driven)"]
  end
  HOST["HOSTING + BUILDS<br/>Azure Container Apps (scale-to-zero); Container Registry + Container Instances (Kaniko) + Storage; self-hostable via Docker"]

  CLIENT -->|player input| CS
  CS -->|screened| API
  API <-->|play / state + episode JSON| ENGINE
  ENGINE <-->|orchestrate, gated content| AGENTS
  AGENTS <-->|retrieve craft + cite| IQ
  AGENTS -->|cast + scene art| ART
  ART -->|images| CLIENT
  HOST -.hosts.-> API

  classDef rose fill:#241322,stroke:#ff5d8f,color:#f5eef6;
  classDef gold fill:#1b1320,stroke:#e6b34d,color:#f5eef6;
  class CS rose;
  class SR,CASTING,DD,LOOP,FIQ gold;
```


Twelve Months turns the addictive vertical micro-drama format (think ReelShort or DramaBox) into something
generative: you do not watch a fixed show, you author one. You type a vibe, an AI showrunner pitches a
catalog of original shows, and when you pick one the season is cast on the spot, with a lead ensemble,
soap roles, a central secret, and a season-long mystery. You then play the year as 36 short episodes. Each
one is written as a real scene, voices the whole cast, and cuts on a cliffhanger; the people around you
reason in character and remember your choices; a grounding layer keeps every reveal earned; and a "Drama
Doctor" agent refuses to ship a flat episode. No two players get the same show, and the season ends in a
shareable finale recap.

Built for the Microsoft Agents League hackathon (Reasoning Agents track, Role Play Game System) on
Microsoft Foundry models and Foundry IQ.

## Key Facts

| Item | Value |
|------|-------|
| Episodes per season | 36 (12 months x 3 beats), grouped into acts with mid-season breaks |
| The show | Fully AI-invented from your vibe (or a quick who / want / secret / tone questionnaire): title, logline, central secret, season mystery, tropes |
| AI cast per show | Up to 4 leads with soap roles (love interest, rival, ally, wildcard, enemy) |
| Agents | Showrunner, show-pitch + casting, in-character cast, Continuity keeper, Drama Doctor |
| Models | Microsoft Foundry (gpt-4.1-mini): strong for the Showrunner, fast for cast / continuity / critic |
| IQ layer (required) | Foundry IQ / Azure AI Search over a synthetic soap-craft corpus, with citations |
| Reliability gate | Every episode is continuity-checked and Drama-Doctor-gated; flat beats are regenerated |
| Art | Vertex Imagen in one of four chosen styles (webtoon, painted, watercolor, ink): per-character expression sheets, show poster, location backgrounds, seeded for a consistent cast |
| Hosting | Azure Container Apps (consumption, scale-to-zero) + Docker self-host |
| Data | Synthetic only; no real people, no PII |
| Frontend | Vertical, phone-native web client served by FastAPI |
| Tests | Deterministic engine, art, grounding, and state suites |

Every playthrough is generated: the show, the cast, the secret, the mystery, the episodes, and the art.
The engine owns the rules; the models only propose content.

## Architecture

The diagram at the top of this README shows the full architecture.

A static SVG version of this diagram is in [assets/architecture.svg](assets/architecture.svg).

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python, FastAPI, Uvicorn |
| Models | Microsoft Foundry (gpt-4.1-mini deployments: storyteller + fast) |
| Reasoning core | Deterministic turn-loop engine orchestrating a multi-agent roster |
| Grounding (IQ) | Foundry IQ via Azure AI Search over a synthetic soap-craft corpus (local stub fallback) |
| Embeddings | Azure OpenAI text-embedding-3-small |
| Art | Vertex AI Imagen in four selectable styles (webtoon, painted, watercolor, ink), seeded for cast + location consistency |
| Input safety | Azure AI Content Safety (optional; no-ops when unset) |
| Hosting | Azure Container Apps (consumption, scale-to-zero) |
| Self-host | Docker + docker-compose |
| Frontend | Vertical, phone-native web client (plain JS), served by FastAPI |

## Project Structure

```
twelve-months/
  src/
    engine.py             # deterministic turn loop: episodes, acts, threads, regeneration gate
    agents.py             # agent calls: catalog, casting, showrunner beat, cast, continuity, drama doctor
    prompts.py            # the agent system prompts (soap craft, showrunner, drama doctor, ...)
    state.py              # game state models: Show, Character (role + emotion + appearance), Location, threads
    tools.py              # engine helpers (months, scene shaping, thread matching)
    api.py                # FastAPI app: /api/catalog, /api/start, /api/choose, /api/session/{id}
    art.py                # webtoon art via Vertex Imagen (expression sheets, poster, locations)
    grounding.py          # Foundry IQ wrapper; soap-craft retrieval with citations
    grounding_search.py   # Azure AI Search backend
    llm.py                # Azure OpenAI chat-completions wrapper
    safety.py             # optional input safety
    chronicle.py          # season-finale recap card
  web/
    index.html            # phone-native single-page client
    app.js                # episode player, choices, cast drawer, under-the-hood panel
    samples/              # art-style sample images for the style picker
  data/
    soap_corpus/          # synthetic soap-craft knowledge base (Foundry IQ source)
    realism_corpus/       # synthetic life-realism corpus (earlier build)
  scripts/
    build_index.py        # build the Azure AI Search index from a corpus
    deploy_azure.sh       # build + deploy to Azure Container Apps (scale-to-zero)
    provision.sh          # provision the Azure resources
    teardown.sh           # delete all Azure resources (stop spend)
  tests/                  # engine, art, grounding, and state suites
  Dockerfile              # runtime image
  docker-compose.yml      # self-host
  requirements.txt
  .env.example
```

## Features

### A show that did not exist before you played
- **Pitch from a vibe.** Type a mood, or answer a quick who / want / secret / tone questionnaire, and the showrunner agent invents a small catalog of original shows tuned to you, each with a title, logline, tropes, and a generated poster.
- **A season cast immediately.** Pick a show and the casting agent builds the year: a lead ensemble with soap roles, a central secret the engine plants and pays off, a season-long mystery, and recurring threads.
- **Choose your look.** Pick one of four art styles (webtoon, painted, watercolor, ink); it is applied to the whole cast and every location for the season.
- **36 cliffhanger episodes.** Each beat is a played-out scene that ends on a hook, with a "previously" recap and a teaser for the next one, plus consequential props (examining an item can unlock an extra choice).

### Agents that reason and remember
- **Showrunner** writes each episode, voices the whole cast, resolves your choice, handles act breaks, and writes the season finale.
- **In-character cast** each reason in role and remember what you did, so relationships shift over the year.
- **Continuity keeper** makes sure reveals are earned and nothing contradicts the story so far.
- **Drama Doctor** reviews each episode and sends it back to be rewritten if it is flat (no stakes, no change, a limp cliffhanger). This is the reliability gate.

### Grounded in craft
- **Foundry IQ** (Azure AI Search) grounds the writing in a synthetic soap-craft corpus, so episodes reliably escalate and hook instead of drifting. Retrieved guidance is cited in the judge-facing panel.

### A real game
- **Vertical, phone-native** presentation: a character facing you with an expression that changes per line, cliffhanger choices, inline micro-decisions, and atmospheric location backgrounds.
- **Consistent art** via Vertex Imagen: one base portrait per character drives a five-expression sheet; locations and posters are seeded for consistency, in the style you chose.
- **Under-the-hood panel** surfaces the agent steps and the grounding citations for reviewers.

## Quick Start

```bash
# 1. Clone
git clone <repo-url> twelve-months && cd twelve-months

# 2. Python deps
python -m venv .venv
. .venv/Scripts/activate        # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

# 3. Configure (bring your own Azure keys)
cp .env.example .env            # fill in Azure OpenAI + Azure AI Search endpoints, keys, deployments

# 4. Run
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
#    open http://127.0.0.1:8000
```

Art generation uses Vertex Imagen authenticated via gcloud; if it is unavailable the game runs fine and
art falls back gracefully. See [QUICKGUIDE.md](QUICKGUIDE.md) for full setup, deployment, and
troubleshooting.

**Docker (self-host):** `docker compose up --build`, then open http://localhost:8000.

## Live Demo

- **App:** https://twelve-months-soap.icymeadow-d613161d.eastus2.azurecontainerapps.io (Azure Container Apps, scale-to-zero; the first request after idle takes a few seconds to wake).
- **API docs:** https://twelve-months-soap.icymeadow-d613161d.eastus2.azurecontainerapps.io/docs
- **Source repo:** https://github.com/marylin/twelve-months
- **Demo video:** https://youtu.be/JWiwZbuCjNA

## How It Works

1. **Pitch.** You type a vibe (or answer a quick who / want / secret / tone questionnaire); the showrunner agent invents a catalog of original shows tuned to your answers.
2. **Cast and style.** You pick a show and an art style; the casting agent builds the season (roles, central secret, season mystery, threads, character appearances).
3. **Ground.** For each episode, Foundry IQ retrieves grounded soap-craft so the beat escalates and hooks.
4. **Write + gate.** The Showrunner writes the episode and its cliffhanger; the Continuity keeper and Drama Doctor review it; a flat or contradictory beat is regenerated before you ever see it.
5. **Illustrate.** Vertex Imagen renders the cast (a five-expression sheet per character), the show poster, and location backgrounds in the chosen style, seeded so the cast stays consistent all season.
6. **Play.** You choose, including inline micro-decisions and props that can unlock extra options; the consequence resolves and the cast remembers it. Episodes roll into acts and mid-season breaks, ending in a season-finale recap card.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) - System design and decisions
- [AGENTS_USE.md](AGENTS_USE.md) - The agent roster, orchestration, grounding, and reasoning evidence
- [SECURITY.md](SECURITY.md) - Security and responsible-AI notes (synthetic data, input safety, graceful fallbacks)
- [SCALING.md](SCALING.md) - Scaling strategy and cost drivers
- [QUICKGUIDE.md](QUICKGUIDE.md) - Setup, Azure configuration, deployment, and troubleshooting
- [DEMO.md](DEMO.md) - Guided walkthrough of the app for reviewers
- [JOURNEY.md](JOURNEY.md) - The non-technical story: goals, blockers, and lessons
- [COPILOT.md](COPILOT.md) - Project context (architecture, commands, structure)
- [.env.example](.env.example) - Environment variable template

## License

MIT License. See [LICENSE](LICENSE).

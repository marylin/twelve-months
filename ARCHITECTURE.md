# Architecture

How Twelve Months turns a one-line vibe into a fully generated soap season, plays it out as 36 cliffhanger
episodes that stay coherent and never go flat, and keeps a cast that remembers what you did.

## 1. System Overview

Twelve Months is a FastAPI backend that serves both the JSON API and a vertical, phone-native web client. A
deterministic engine owns the season and the rules; it orchestrates a roster of agents on Microsoft Foundry
models to write each episode, voice the cast, and gate the result for quality. Foundry IQ (Azure AI Search)
grounds the writing in a synthetic soap-craft corpus. Art is generated as premium webtoon illustration via
Vertex Imagen. The models only propose content; the engine decides what is canon.

### Component Summary

| Component | Responsibility |
|-----------|----------------|
| Deterministic engine (`src/engine.py`) | The season: 36 episodes, acts, central secret, threads, stakes, hooks, and the regeneration gate |
| Agents (`src/agents.py`, `src/prompts.py`) | Catalog pitch, season casting, showrunner beat, in-character cast, continuity, Drama Doctor |
| LLM wrapper (`src/llm.py`) | Azure OpenAI chat-completions on Microsoft Foundry deployments (API-key auth) |
| Grounding (`src/grounding.py`, `src/grounding_search.py`) | Foundry IQ via Azure AI Search over a soap-craft corpus, with a local stub fallback |
| Art (`src/art.py`) | Webtoon expression sheets, show poster, and location backgrounds via Vertex Imagen |
| State (`src/state.py`) | Game models: Show, Character (role + emotion + appearance), Location, Thread |
| Safety (`src/safety.py`) | Optional Azure AI Content Safety on player free-text |
| API (`src/api.py`) | FastAPI app and per-surface routes; serves the web client |
| Frontend (`web/`) | Vertical single-page client: episode player, choices, cast drawer, under-the-hood panel |

The composition root is `src/api.py`: it wires the engine, agents, and art pipeline, exposes the endpoints,
and serves the static client. The agents read state and propose content; only the engine mutates state.

## 2. The Season Model

`src/state.py` is the source of truth for a playthrough:

- **Show** - the AI-invented series: title, logline, central secret, season mystery, and tropes.
- **Characters** - up to four leads, each with a soap role (love interest, rival, ally, wildcard, enemy),
  a current emotion (the expression to show), an appearance spec (for art consistency), a hidden goal, a
  secret, an evolving arc, a relationship (closeness, trust, resentment), and memories of you.
- **Locations** - first-class places; the first description seen for a place is canonical and reused for
  art and continuity.
- **Threads** - recurring storylines planted early, escalated, and paid off or failed.
- **Stats** - stakes (stability, hope, money) that can bottom out and shape the year.

The season runs 12 months at three beats each, so a playthrough is 36 episodes (`src/engine.py`,
`BEATS_PER_MONTH = 3`), grouped into acts with mid-season breaks.

## 3. The Episode Loop

Each beat is produced and gated before the player ever sees it:

1. **Position.** The engine sets the beat's role in the month (opening, middle, or turn) and rolls an
   intensity for the beat category.
2. **Ground.** It retrieves soap-craft guidance from Foundry IQ for the beat.
3. **Write.** The Showrunner agent writes the episode as an ordered scene (4 to 7 elements including one or
   two inline micro-decisions), voices the whole cast, and ends on a cliffharger hook with a teaser.
4. **Gate.** The Continuity keeper checks the beat against the story so far, and the Drama Doctor checks it
   for flatness. If either rejects it, the engine regenerates the beat. This is the reliability mechanism.
5. **Resolve.** When the player chooses, the Showrunner resolves the consequence; relationships, stats, and
   threads update; the cast records what happened.
6. **Roll over.** At the end of a month the engine writes an act-break bridge; at the end of the season it
   writes the finale recap (`src/chronicle.py`).

## 4. Agent Design

All agents run on Microsoft Foundry models via `src/llm.py` (Azure OpenAI chat-completions). The Showrunner
uses the stronger deployment; the cast, continuity, and critic use the fast, cheap one.

- **Showrunner** (`showrunner_beat`, `resolve`, `rollover`, `chronicle`) writes the episode scene and its
  cliffhanger, resolves choices, bridges acts, and writes the season finale. It voices everyone.
- **Show pitch** (`generate_catalog`) turns the player's vibe, or an onboarding profile (who / want /
  secret / tone), into a small catalog of original shows tuned to the player.
- **Season casting** (`generate_show_setup`) casts the chosen show from the same profile: roles, central
  secret, season mystery, recurring threads, and per-character appearances.
- **Cast characters** (`character_react`) each speak and act only in role, briefly, remembering you.
- **Continuity keeper** (`continuity_check`) flags contradictions and unearned reveals.
- **Drama Doctor** (`critic_check`) rejects flat episodes (no stakes, no change, a limp or absent
  cliffhanger). It is the anti-cliche critic, repurposed for soap.

### Reasoning loop

The engine runs an explicit propose-and-gate loop rather than a single prompt: write the beat, check
continuity, check drama, and regenerate on failure up to a bounded number of attempts. Because the engine
owns the state and the gate, a weak or off-key generation is caught and replaced before it becomes canon.

## 5. Grounding (the IQ layer)

`src/grounding.py` exposes a `query(topic)` that returns cited soap-craft passages. `get_grounding()`
selects the backend at runtime: Azure AI Search (Foundry IQ) when `SEARCH_INDEX` and `SEARCH_KEY` are set,
otherwise a local keyword stub over `data/soap_corpus/`. The Showrunner and Drama Doctor both consult it so
episodes escalate and hook on craft, not guesswork. Retrieved citations surface in the judge-facing panel.

## 6. Art Pipeline

`src/art.py` generates illustration via Vertex Imagen from a locked style block in one of four styles the
player picks for the playthrough (webtoon, painted, watercolor, ink), applied to both characters and
locations, so the whole season stays cohesive and on-style:

- **Expression sheets.** One base portrait per character drives a five-expression set (neutral, shocked,
  smug, hurt, in love); a fixed per-character seed keeps them reading as the same person.
- **Show poster.** A vertical key-art poster for the chosen show.
- **Locations.** Vertical background images per place, seeded so a place looks the same across visits.
- **Negative prompt** suppresses baked-in text, borders, and artifacts.
- **Graceful fallback.** Every art call can fail to a placeholder, so the game never blocks on image
  generation. Backgrounds and posters generate as fire-and-forget tasks off the critical path.

## 7. Episode Flow

```
player vibe
   -> catalog pitch (Showrunner)         -> a few original shows
player picks a show
   -> season casting                     -> cast, central secret, season mystery, threads
each beat:
   -> ground (Foundry IQ soap-craft)
   -> Showrunner writes the episode + cliffhanger
   -> Continuity check + Drama Doctor gate  (regenerate if it fails)
   -> render: cast expressions, location background  (Vertex Imagen)
player chooses
   -> Showrunner resolves; relationships/threads/stats update; cast remembers
end of month -> act-break bridge ; end of season -> finale recap card
```

## 8. State and Storage

A playthrough's state lives in the running server session, keyed by a session id, and the client can resume
on refresh. State is intentionally simple for the hackathon build; a server restart clears in-progress
seasons. A durable on-disk or external session store is the first hardening step for a persistent
deployment.

## 9. Frontend Architecture

The client is a vertical, phone-native single-page app served by FastAPI. It plays each episode as a
dialogue scene (the character facing you, with a webtoon expression that swaps per line), set over a
generated location background, with inline micro-decisions and a main cliffhanger choice, plus a cast drawer
and an under-the-hood panel that shows the agent steps and grounding citations. Generated images are served
from the media path; static assets from the web path.

## 10. Deployment

- **Azure Container Apps**, consumption plan, scale-to-zero, in the same subscription as the models and
  search, so the app needs only the Azure OpenAI and Azure AI Search settings. The container image is built
  in the cloud and deployed by `scripts/deploy_azure.sh`.
- **Self-host** with the provided Dockerfile and docker-compose. Bring your own Azure keys.
- **Teardown** with `scripts/teardown.sh`, which removes all Azure resources to stop spend.

## 11. Technology Decisions

- **A deterministic engine over a single mega-prompt.** The engine owns the rules, the season structure,
  and the regeneration gate, so the model's job is bounded and its mistakes are catchable.
- **Continuity + Drama Doctor as a gate, not a suggestion.** Quality and coherence are enforced by
  regenerating rejected beats, which is what keeps a generative season from going flat or contradicting
  itself.
- **Foundry IQ grounding** so the writing is anchored in soap craft instead of free invention.
- **Direct Azure OpenAI chat-completions** in `src/llm.py` (the responses-API client did not work on this
  resource), keeping the model path simple and reliable.
- **Seeded, appearance-driven art** so a fully generated cast still looks consistent all season.
- **Graceful degradation** everywhere: grounding, art, and safety all fail soft so the core game keeps
  running.

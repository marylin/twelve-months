# Security

Twelve Months is a single-player generative fiction game on synthetic data. The security model protects the
request surface, bounds what the language model can do, keeps secrets out of the codebase, and treats honest
framing and safe generation as product properties.

## 1. Security Overview

### Defense layers

| Layer | Concern | Mechanism |
|-------|---------|-----------|
| 1. Request surface | Untrusted HTTP input, asset serving | Validated request bodies, scoped static mounts, CORS |
| 2. Generation guardrails | A language model writing scenes and resolving free-text | The engine owns all state; bounded regeneration; input content safety; in-fiction handling of absurd input |
| 3. Secrets and keys | Azure OpenAI, Azure AI Search, and image-gen credentials | Environment variables and a gitignored env file; only an `.env.example` is committed |
| 4. Data and responsible AI | Player input, model honesty | Synthetic data only, no PII, no accounts required, generative-fiction framing |

### Threat model
- **Malicious or malformed API input.** Mitigated by typed request models and validated fields on each
  endpoint.
- **Prompt-driven misbehavior.** The model only proposes content; it cannot mutate stats, relationships, or
  canon. State transitions are deterministic engine code, so a manipulated generation cannot change the
  rules of the game.
- **Harmful player free-text.** Mitigated by an optional Azure AI Content Safety check; absurd-but-harmless
  input is resolved in-fiction rather than complied with literally.
- **Leaking secrets via the repo or logs.** Mitigated by env-var configuration, a gitignored env file, and
  never echoing secret values.

Out of scope for this demonstration: multi-tenant authorization, account systems, and DDoS mitigation
beyond what the hosting platform provides.

## 2. Request Surface (Layer 1)

- **Typed endpoints.** Each route takes a typed request body and validates its fields before use.
- **Scoped static serving.** The web client and generated media are served from fixed mounts; the rest of
  the filesystem is not exposed.
- **Transport and CORS.** The hosted deployment serves over HTTPS. CORS is open for the demonstration;
  restricting origins to the deployment domain is the first hardening step for production.

## 3. Generation Guardrails (Layer 2)

The language model is the component with the widest reach, so its blast radius is constrained by design:

- **The engine owns the rules.** The model proposes scenes, options, and consequences; the deterministic
  engine decides what becomes canon and applies all stat, relationship, and thread changes. A bad
  generation cannot rewrite the game state.
- **Bounded regeneration.** The Continuity keeper and Drama Doctor gate each beat; rejected beats are
  regenerated a bounded number of times, so the loop cannot run away.
- **Input safety.** Player free-text passes an optional Azure AI Content Safety check (`src/safety.py`).
  When the service is configured, genuinely harmful input is declined; the check never raises into the game
  loop, so a service hiccup cannot block play.
- **In-fiction resolution.** Absurd or out-of-bounds player intent is resolved within the story by the
  Showrunner rather than executed literally.

## 4. Secrets and Key Management (Layer 3)

- **Configuration via environment.** Azure OpenAI and Azure AI Search endpoints, keys, deployment names,
  and the search index are read from environment variables (`src/llm.py`, `src/grounding.py`).
- **Local secrets.** Development keys go once into a gitignored env file at the repo root and are never
  committed; only `.env.example` is tracked.
- **Image generation.** Art uses Vertex Imagen authenticated through gcloud rather than a committed key;
  the hosted build can run without it and falls back to placeholders.
- **Repo hygiene.** `.gitignore` excludes env files, the virtual environment, generated media, and working
  notes. Secret values are never written to logs or commit messages.

## 5. Data Protection and Responsible AI (Layer 4)

### Data minimization
- **No accounts, no tracking** for the demonstration. A playthrough is keyed by an opaque session id.
- **Player input** is used only to drive the current story and is held in the session, not persisted to an
  external profile.

### Transparency
- The experience is framed as generative fiction. The under-the-hood panel shows the agent steps and the
  grounding citations behind each beat, so the reasoning is visible rather than hidden.

### Synthetic only
- The grounding corpus is synthetic soap-craft guidance; there is no real-person data anywhere in the
  system.

## 6. Testing

Automated suites guard the behavior that matters for correctness and safety, and run fully offline:

- Engine flow (the season turn loop, regeneration gate, rollover, and finish).
- State models (show, characters, relationships, threads).
- Engine tools and helpers.
- Grounding (retrieval and the offline stub).
- Art prompt building and the API art path.

The tests use the offline grounding stub and stubbed model and art paths, so they need no live credentials
and cannot touch any cloud state.

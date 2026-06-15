# AGENTS_USE.md

How Twelve Months uses agents: what they are, what they can do, how they are orchestrated and grounded, and
where to see the evidence.

## 1. Agent Overview

Twelve Months runs a small roster of agents on Microsoft Foundry models, coordinated by a deterministic
engine. They are not a single chatbot; each has a narrow job, and the engine decides what becomes canon:

1. **Showrunner** writes each episode, voices the cast, resolves choices, bridges acts, and writes the
   finale.
2. **Show pitch + season casting** invent the show from a vibe and cast the season.
3. **In-character cast** react in role and remember you.
4. **Continuity keeper** keeps the branching season coherent.
5. **Drama Doctor** rejects flat episodes so the season stays bingeable.

The Showrunner uses the stronger Foundry deployment; cast, continuity, and critic use the fast, cheap one.

## 2. Agents and Capabilities

### Agent: Showrunner
- **Model:** Microsoft Foundry (strong deployment).
- **Job:** write each beat as an ordered, played-out scene that voices everyone and ends on a cliffhanger;
  also resolve the player's choice, write act-break bridges, and write the season finale recap.
- **Grounding:** consults Foundry IQ soap-craft for the beat before writing.
- **Output:** structured JSON (scene spine, cast lines, three cliffhanger options, a hook, and a teaser).

### Agent: Show pitch + season casting
- **Model:** Microsoft Foundry (strong deployment).
- **Job:** turn a one-line vibe or an onboarding profile (who / want / secret / tone) into a small catalog
  of original shows tuned to the player; then cast the chosen show with roles, a central secret, a season
  mystery, recurring threads, and per-character appearances.
- **Output:** a catalog list, then a casting JSON the engine turns into Show + Characters + Threads.

### Agent: In-character cast
- **Model:** Microsoft Foundry (fast deployment).
- **Job:** speak and act only as one character, briefly and in role, shaped by that character's current
  relationship to the player.

### Agent: Continuity keeper
- **Model:** Microsoft Foundry (fast deployment).
- **Job:** given the story so far and a new beat, flag contradictions and unearned reveals.

### Agent: Drama Doctor
- **Model:** Microsoft Foundry (fast deployment).
- **Job:** judge a proposed beat and reject it if it is flat (no stakes, no change, no tension, a limp or
  absent cliffhanger). This is the quality gate.

## 3. Architecture and Orchestration

### Diagram

```
player vibe
   |
   v
+------------------+      +-------------------+
| Show pitch       | ---> |  player picks a   |
| (Showrunner)     |      |  show             |
+------------------+      +---------+---------+
                                    |
                          +---------v---------+
                          | Season casting    |  -> Show, cast, secret, mystery, threads
                          +---------+---------+
                                    |
                 per beat (deterministic engine drives this loop):
                                    |
      +--------------+   +----------v-----------+   +----------------+
      | Foundry IQ   |-->|  Showrunner writes   |-->|  Continuity    |
      | soap-craft   |   |  the episode + hook  |   |  + Drama Doctor |
      +--------------+   +----------+-----------+   +-------+--------+
                                    ^                       |
                                    |   regenerate if rejected
                                    +-----------------------+
                                    |
                          render cast expressions + location (Vertex Imagen)
                                    |
                          player chooses -> Showrunner resolves -> cast remembers
```

### Orchestration approach
A deterministic engine, not a model, is the orchestrator. It sets each beat's position and intensity,
calls the agents in order, enforces the continuity and drama gates by regenerating rejected beats, and is
the only thing that mutates game state. This keeps each agent's context small and its failure modes
isolated.

### State management
A playthrough's state (show, cast, relationships, threads, stats, memory log, rolling summary) lives in the
server session and is the single source of truth the agents read from. The rolling summary keeps agent
context bounded as the season grows.

### Error handling and handoff
- A rejected beat is regenerated up to a bounded number of attempts before the engine accepts the best
  available, so the loop cannot run forever.
- Grounding, art, and safety all fail soft: if a service is unavailable the beat still plays, and art falls
  back to a placeholder.

## 4. Context Engineering

### Context sources
- **Showrunner:** a compact state summary (goal, month, cast and relationship tones, open threads, the
  central secret), the beat position and category, and the retrieved soap-craft citations.
- **Cast:** one character's persona and current relationship status, plus the beat they are reacting to.
- **Continuity / Drama Doctor:** the story so far and the proposed beat.

### Strategy
Every agent is kept on a short leash: narrow instructions, small inputs, a fixed output schema. The engine
supplies exactly what each agent needs and nothing more, so generations stay on-task and parseable.

### Token management
The engine keeps a rolling story summary instead of replaying the full history, so per-beat context stays
bounded across a 36-episode season. Art is generated once per character expression and per location and
reused, not regenerated per beat.

### Grounding
The Showrunner and Drama Doctor consult Foundry IQ (Azure AI Search) over a synthetic soap-craft corpus, so
escalation and hooks are anchored in craft rather than invented. Citations are surfaced in the under-the-hood
panel. When Azure is not configured, a local keyword stub over the same corpus keeps grounding working
offline.

## 5. Use Cases

### Use case 1: Invent a show from a vibe
The player types "small-town inheritance betrayal," or answers the who / want / secret / tone
questionnaire. The show-pitch agent returns a few original shows tuned to that input, with titles,
loglines, and tropes; the casting agent builds the chosen season's cast, secret, mystery, and threads.

### Use case 2: Play an episode
The engine grounds the beat, the Showrunner writes the scene and a cliffhanger, the Continuity keeper and
Drama Doctor gate it, and the cast is rendered with the right expression over the location background. The
player chooses and the consequence resolves.

### Use case 3: A flat beat is caught
The Showrunner returns a beat with no real stakes. The Drama Doctor rejects it and the engine regenerates,
so the player only ever sees an episode that earns its cliffhanger.

### Use case 4: A reveal that would contradict the story
The Showrunner proposes a twist that conflicts with an earlier scene. The Continuity keeper flags it and the
engine regenerates, so the season stays coherent.

### Use case 5: The season finale
At the end of the year the Showrunner writes a recap card that pays off the central secret and the season
mystery from the full episode log.

## 6. Observability

### Under-the-hood panel
The web client exposes a judge-facing panel that shows, per beat, the agent steps taken (ground, write,
continuity, drama, resolve), whether the beat was regenerated, and the grounding citations used.

### Reasoning trace
Each beat carries a trace (position, category, intensity, regeneration count, citations) returned with the
episode, so reviewers can see the multi-step reasoning rather than just the final text.

## 7. Security and Guardrails

- **The engine owns the rules.** The model proposes content; it cannot change stats, relationships, or
  canon directly. State transitions are deterministic code.
- **Bounded regeneration.** The continuity and drama gates retry a bounded number of times, so the loop is
  capped.
- **Input safety.** Player free-text passes an optional Azure AI Content Safety check; harmful input is
  declined, and absurd-but-harmless input is handled in-fiction.
- **Graceful failure.** Grounding, art, and safety fail soft; the core game keeps running.
- **Honest framing.** It is presented as a generative fiction game on synthetic data; no real people, no
  PII.

See [SECURITY.md](SECURITY.md) for the full model.

## 8. Scalability

The agents do not scale with concurrent players in surprising ways: each playthrough is independent, the
rolling summary bounds per-beat context, and art is generated once per asset and reused. The cost drivers
are the model calls per beat and image generation latency. See [SCALING.md](SCALING.md).

## 9. Lessons Learned

### What worked well
- **A deterministic engine plus a critic gate.** Letting the engine own the rules and regenerating rejected
  beats is what keeps a fully generative season coherent and never flat.
- **Grounding the writing in craft.** Foundry IQ over a soap-craft corpus made episodes escalate and hook
  reliably instead of drifting.
- **Seeded, appearance-driven art.** A base portrait plus a fixed seed kept a generated cast consistent
  across a whole season.

### What we would do differently
- **Persist sessions from the start.** In-session state is simple but does not survive a restart; a durable
  store is the first hardening step.
- **Design art for control early.** Image control (suppressing text, keeping it on-style and safe) shapes
  the art backend choice; that constraint should drive the decision from day one.

### Key technical decisions
- Deterministic engine over a single mega-prompt.
- Continuity and Drama Doctor as an enforced regeneration gate.
- Foundry IQ grounding over a synthetic soap-craft corpus.
- Direct Azure OpenAI chat-completions for the model path.

## 10. Responsible AI

- **Transparency.** The under-the-hood panel shows the agent steps and citations; the experience is framed
  as generative fiction.
- **Safety.** Player input passes an optional content-safety check; the engine resolves absurd or harmful
  intent in-fiction rather than complying literally.
- **Privacy.** Synthetic data only; no accounts required for the demo; no real people or PII.
- **Accountability.** Each beat carries a reasoning trace, so the system's decisions are reviewable.

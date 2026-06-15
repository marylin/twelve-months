# Scaling

How Twelve Months behaves as the number of concurrent players and playthroughs grows, and where the real
cost and bottlenecks are.

## Current Capacity

Twelve Months runs as a single container on Azure Container Apps (consumption, scale-to-zero) that serves
both the API and the web client:

- **Playthroughs are independent.** Each session has its own show, cast, and state; there is no shared
  cross-player state, so players do not contend with each other except for raw compute.
- **State is in-session.** A playthrough's state lives in the running server keyed by a session id; the
  client resumes on refresh. A server restart clears in-progress seasons.
- **Per-beat cost is a few model calls.** Each episode costs a ground step, a write, a continuity check, a
  drama check (plus a regeneration if rejected), and a resolve on the player's choice.
- **Art is generated once per asset.** A character's expression sheet and a location background are
  generated once and reused across the season, not per beat.

Assumptions for the current version: single deployment, demonstration-scale concurrency, the Foundry model
deployments on their configured rate limits, and image generation on its provider quota.

## Where It Scales Cleanly

### Frontend
The client is static (HTML, plain JS) served by the backend. It scales trivially and could move behind a
CDN with no code change.

### Independent sessions
Because playthroughs share no state, horizontal scale is mostly a matter of running more replicas. Container
Apps autoscaling adds replicas under load and returns to zero when idle.

### Reused art
A consistent cast comes from one base portrait plus a fixed seed per character, and locations are seeded per
place, so the expensive image calls happen once per asset and are then reused for the whole season.

## Where the Bottlenecks Are

### Model calls per beat
Each episode is several model calls, and a rejected beat adds a regeneration. At high concurrency this is
the dominant backend cost and is bounded by the Foundry deployment rate limits. Levers: keep the fast model
on cast/continuity/critic, cap regenerations, and raise deployment capacity for the hot models.

### Image generation latency
Image generation is the latency floor (seconds per image). It is kept off the critical path: backgrounds and
posters generate as fire-and-forget tasks, and the game runs with placeholders if art is slow or
unavailable. Levers: pre-generate a per-show art set, cache aggressively, and treat art as enhancement, not
a blocker.

### In-session state
State held in the server process does not survive a restart and does not span replicas. For durable,
multi-replica play, sessions must move to an external store (for example a database or a key-value cache).
This is the first scaling change required for persistence.

### Cold starts
Scale-to-zero means the first request after idle pays a cold start. For a demo this is acceptable; for
steady traffic, set a minimum replica count.

## Cost Drivers

| Service | When it is called | Scaling lever |
|---------|-------------------|---------------|
| Microsoft Foundry (Showrunner) | Per beat write, per choice resolve, act break, finale | Bounded regenerations; strong model only where it shows |
| Microsoft Foundry (fast) | Cast, continuity, drama check per beat | Use the cheap deployment; keep inputs small |
| Foundry IQ / Azure AI Search | Per beat grounding query | Small top-k; cache per topic |
| Vertex Imagen | Once per character expression and per location | Generate once and reuse; pre-generate per show; fire-and-forget |

## Scaling Path

1. **Now:** single Container App, scale-to-zero, in-session state, independent playthroughs.
2. **Steady concurrency:** set a minimum replica count, raise Foundry deployment capacity for the hot
   models, and cap regenerations.
3. **Persistence and multi-replica:** move session state to an external store so seasons survive restarts
   and span replicas; pre-generate per-show art into that store.
4. **Many players:** front the static client with a CDN; the model and image quotas, not the app, become the
   ceiling, so capacity planning is about deployment limits.

## Observability at Scale

- **Per-beat reasoning trace** (position, category, intensity, regeneration count, citations) is returned
  with each episode and shown in the under-the-hood panel, so quality and regeneration rates are visible.
- **Platform logs and metrics** from Container Apps cover request volume, replica count, and latency.

## Architecture Decisions for Scale

- **Independent, share-nothing playthroughs** so horizontal scale is just more replicas.
- **Generate art once and reuse** so the expensive calls do not recur per beat.
- **Bounded regeneration** so the quality gate cannot blow up cost under load.
- **Scale-to-zero** so idle cost is near zero between demos.

## What Does Not Need to Scale

- **The grounding corpus** is small and read-only; it can be cached or served from the index for everyone.
- **Per-show art** is generated once per playthrough and reused for the whole season.

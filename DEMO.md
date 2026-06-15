# Demo Guide

A short walkthrough of Twelve Months for reviewers. Everything you see is generated at play time from your
input; nothing is pre-scripted.

**Live app:** https://twelve-months-soap.icymeadow-d613161d.eastus2.azurecontainerapps.io

## What it is, in one line

Twelve Months is an AI interactive soap drama: you type a vibe, an AI showrunner invents your show and casts
a season, and you play it out as 36 cliffhanger episodes whose cast remembers what you did and whose twists
stay earned, ending in a season finale recap.

## A 3-minute path

1. **Set the vibe.** On the start screen, either type a mood or premise (for example "small-town
   inheritance betrayal") or answer a quick four-question questionnaire (who you are, what you want, your
   secret, the tone you crave). An AI showrunner pitches a small catalog of original shows tuned to your
   answers, each with a title, logline, and a generated poster.

2. **Pick a show and a style.** Choose a show, then pick an art style (webtoon, painted, watercolor, or
   ink). The season is cast immediately: a lead ensemble with soap roles, a central secret the story will
   pay off, a season-long mystery, and recurring threads, all drawn in your chosen style.

3. **Play an episode.** Each episode plays as a scene: a character faces you with an expression that changes
   per line, set over a generated location background. Read the scene, make the inline micro-decisions
   (examining a consequential prop can unlock an extra option), and pick the cliffhanger choice that ends
   the episode. A "previously" line and a teaser bracket each one.

4. **Watch the cast remember.** Across episodes, relationships shift based on what you did; characters bring
   up earlier moments. The same faces stay consistent all season.

5. **Open the under-the-hood panel.** It shows the multi-step reasoning behind the episode you just played:
   the agent steps (ground, write, continuity check, drama check, resolve), whether the beat was
   regenerated, and the grounding citations the writing used.

6. **Reach the finale.** Play through the year's acts and mid-season breaks to the season-finale recap card,
   which pays off the central secret and the mystery from everything you chose.

## Under the hood

Underneath each scene is real orchestration. A deterministic engine runs the season and calls a
roster of agents on Microsoft Foundry: a Showrunner that writes each episode and cliffhanger, in-character
cast agents, a Continuity keeper, and a "Drama Doctor" that rejects flat episodes so the engine regenerates
them before you ever see them. Foundry IQ grounds the writing in a synthetic soap-craft corpus.

## What to look for

Every playthrough is unique: the show, the cast, the secret, the mystery, the episodes, and the art are all
generated, so no two players get the same season. The reasoning is visible, not hidden, in the under-the-hood
panel. The cast stays consistent because each character's expression sheet is built from one base portrait
with a fixed seed. And the writing holds up because it is grounded in craft and gated by a critic, rather
than free-running until it goes flat.

## Links

- App and API: https://twelve-months-soap.icymeadow-d613161d.eastus2.azurecontainerapps.io
- API docs: https://twelve-months-soap.icymeadow-d613161d.eastus2.azurecontainerapps.io/docs
- Demo video: _link to be added (<= 5 min)._

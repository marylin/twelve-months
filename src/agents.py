"""Agent role functions. Each wraps a Foundry model call (via src.llm) and parses strict-JSON output.

Models: the Storyteller uses the stronger deployment; cast/continuity/critic use the fast/cheap one.
"""
import os
import re
import json

from src import prompts
from src.llm import complete

STORY = os.getenv("FOUNDRY_MODEL_STORYTELLER", "gpt-4.1-mini")
FAST = os.getenv("FOUNDRY_MODEL_FAST", "gpt-4.1-mini")


def parse_json(text: str) -> dict:
    """Tolerant JSON extraction from a model reply (handles code fences and stray prose)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?", "", t).strip()
    t = re.sub(r"```$", "", t).strip()
    try:
        return json.loads(t)
    except Exception:
        m = re.search(r"\{.*\}", t, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
    return {}


def cites_text(citations) -> str:
    if not citations:
        return "(no soap notes)"
    return "\n\n".join(f"[{c.source}] {c.text}" for c in citations)


def profile_text(profile: dict | None) -> str:
    """Render the onboarding profile as one personalization line, or '' when empty.

    Maps the profile keys (who/want/secret/tone) onto the player-facing labels the prompts expect."""
    if not profile:
        return ""
    fields = (("who", "who"), ("want", "wants"), ("secret", "hiding"), ("tone", "craves"))
    parts = [f"{label}={str(profile[key]).strip()}" for key, label in fields if profile.get(key)]
    return "PLAYER WANTS TO PLAY: " + ", ".join(parts) if parts else ""


async def generate_catalog(vibe: str, profile: dict | None = None) -> list[dict]:
    """From a player's vibe (and optional onboarding profile), invent a small catalog of soap 'shows'."""
    msg = f"Vibe: {vibe.strip() or 'surprise me'}\nPitch the catalog."
    pt = profile_text(profile)
    if pt:
        msg += f"\n{pt}\nMake the three shows fit this player."
    out = parse_json(await complete(STORY, prompts.CATALOG_GEN, msg))
    return out.get("shows", [])[:3]


async def generate_show_setup(show: dict, profile: dict | None = None) -> dict:
    """Cast the chosen show's season: want, central secret, season mystery, cast (roles), threads."""
    msg = (f"SHOW: {show.get('title','')} - {show.get('logline','')}\n"
           f"Tropes: {', '.join(show.get('tropes', []))}\nCast the season.")
    pt = profile_text(profile)
    if pt:
        msg += (f"\n{pt}\nShape the cast and story so they fit this player's archetype, and make the "
                "central conflict push against their stated want.")
    # cast + per-character appearance schema is a large JSON payload; give it headroom so it isn't truncated
    return parse_json(await complete(STORY, prompts.SHOW_SETUP_GEN, msg, max_tokens=2200))


async def showrunner_beat(state_summary: str, position: str, category: str, roll: float, citations) -> dict:
    msg = (
        f"STATE:\n{state_summary}\n\n"
        f"EPISODE POSITION: {position}\n"
        f"EVENT CATEGORY: {category} (intensity {roll:.2f})\n\n"
        f"SOAP NOTES:\n{cites_text(citations)}\n\n"
        "Write this episode as a scene: a location, an ordered dialogue scene (lead with dialogue; "
        "characters talk to each other and to the player), any props that matter, 3 options, then a hook "
        "and a NEXT teaser."
    )
    # lower temperature: tighter, less generic prose (anti AI-slop)
    return parse_json(await complete(STORY, prompts.SHOWRUNNER_BEAT, msg, temperature=0.7))


async def character_react(character: dict, rel_status: str, beat: str) -> str:
    mems = "; ".join(character.get("memories", [])) or "(no specific memories yet)"
    msg = (
        f"You are {character['name']}. Persona: {character['persona']}. "
        f"Your current arc: {character.get('arc','')}. Hidden goal: {character['hidden_goal']}. "
        f"Secret: {character['secret']}. Standing with the player: {rel_status}. You remember: {mems}.\n\n"
        f"This just happened:\n{beat}\n\nRespond in character, briefly."
    )
    return await complete(FAST, prompts.CHARACTER, msg, temperature=0.7)


async def continuity_check(story_so_far: str, log_text: str, beat: str) -> dict:
    msg = f"STORY SO FAR:\n{story_so_far}\n\nLOG:\n{log_text}\n\nNEW BEAT:\n{beat}\n\nDoes it contradict?"
    out = parse_json(await complete(FAST, prompts.CONTINUITY, msg))
    return {"ok": bool(out.get("ok", True)), "reason": out.get("reason", "")}


async def critic_check(beat: str, citations) -> dict:
    msg = f"BEAT:\n{beat}\n\nSOAP NOTES:\n{cites_text(citations)}\n\nIs it flat / hookless / low-stakes?"
    out = parse_json(await complete(FAST, prompts.DRAMA_DOCTOR, msg))
    return {"ok": bool(out.get("ok", True)), "reason": out.get("reason", "")}


async def resolve(state_summary: str, beat: str, options: list[str], choice: str) -> dict:
    msg = (
        f"STATE:\n{state_summary}\n\nBEAT:\n{beat}\n\nOPTIONS:\n- " + "\n- ".join(options) +
        f"\n\nPLAYER CHOSE / WROTE:\n{choice}\n\nResolve it."
    )
    return parse_json(await complete(STORY, prompts.RESOLVE, msg, temperature=0.7))


async def rollover(state_summary: str) -> dict:
    msg = f"STATE at month's end:\n{state_summary}\n\nClose the month and turn to the next."
    return parse_json(await complete(FAST, prompts.ROLLOVER, msg))


async def chronicle(state_summary: str, log_text: str) -> dict:
    msg = f"FULL YEAR LOG:\n{log_text}\n\nFINAL STATE:\n{state_summary}\n\nWrite the year-in-review card."
    return parse_json(await complete(STORY, prompts.CHRONICLE, msg))

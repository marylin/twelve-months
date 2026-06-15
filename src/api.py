"""FastAPI backend for Twelve Months. Wraps the multi-agent engine and the art pipeline for the web game.

Async endpoints await the engine directly (FastAPI owns the loop). Art generation runs in threads so it
never blocks. Generated images are served from /media; the PixiJS frontend is served from /web.
"""
import os
import uuid
import asyncio
import hashlib
import pathlib

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src import engine, agents, art, safety

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
MEDIA = ROOT / "media"
MEDIA.mkdir(exist_ok=True)
SEED = os.getenv("GAME_SEED", "demo-1")
MAX_INPUT = 500   # cap player free-text (vibe / typed action) before it reaches a model

app = FastAPI(title="Twelve Months")
SESSIONS: dict[str, dict] = {}

# hold strong refs to fire-and-forget background tasks so the event loop can't GC them mid-run
_BG_TASKS: set = set()


def _spawn(coro):
    t = asyncio.create_task(coro)
    _BG_TASKS.add(t)
    t.add_done_callback(_BG_TASKS.discard)
    return t


# Cap concurrent Imagen calls: firing all cast expressions + catalog/scene/poster art at once
# triggers 429 RESOURCE_EXHAUSTED and slow retries. Queue them through one gate instead. The gate is
# created lazily and bound to the running loop (a module-level Semaphore would bind to the first loop
# and break across asyncio.run boundaries / a restarted server loop).
_ART_SEM = None
_ART_SEM_LOOP = None


def _art_gate():
    global _ART_SEM, _ART_SEM_LOOP
    loop = asyncio.get_running_loop()
    if _ART_SEM is None or _ART_SEM_LOOP is not loop:
        _ART_SEM = asyncio.Semaphore(int(os.getenv("ART_CONCURRENCY", "3")))
        _ART_SEM_LOOP = loop
    return _ART_SEM


async def _art(fn, *args):
    async with _art_gate():
        return await asyncio.to_thread(fn, *args)


# ---------- serialization ----------
def beat_json(game, turn, sid) -> dict:
    name2id = {c.name: c.id for c in game.characters}
    loc = turn.location or {}
    lid = loc.get("id", "")
    # Deterministic path regardless of whether the (non-blocking) background has finished writing yet;
    # the front-end retry-loads it and falls back to a gradient meanwhile.
    bg = f"/media/{sid}/loc_{lid}.png" if lid else None
    return {
        "month": turn.month, "date_label": turn.date_label, "beat_no": turn.beat_no,
        "position": turn.position, "narration": turn.narration, "options": turn.options,
        "bridge": turn.bridge, "ended": turn.ended,
        "hook": turn.hook, "teaser": turn.teaser, "episode_no": turn.episode_no,
        "previously": turn.previously, "emotion": turn.emotion, "focus_id": turn.focus_id,
        "scene": turn.scene, "props": turn.props,
        "location": {"id": lid, "name": loc.get("name", ""), "background": bg},
        "lines": [{"name": n, "id": name2id.get(n, ""), "line": l} for n, l in turn.character_lines],
        "trace": turn.trace,
    }


def state_json(game, sid) -> dict:
    show = game.show
    return {
        "show": {"title": show.title, "logline": show.logline, "tropes": show.tropes,
                 # Deterministic URL: the poster generates from the real cast in the background, so the
                 # front-end retry-loads this path (don't gate on the file existing yet).
                 "poster": f"/media/{sid}/poster.png",
                 } if show else None,
        "goal": game.goal, "month": game.month, "date_label": game.date_label, "stats": game.stats,
        "art_style": game.art_style,
        "characters": [{
            "id": c.id, "name": c.name, "role": c.role, "status": c.rel.tone(), "emotion": c.emotion,
            "portrait": f"/media/{sid}/{c.id}.png" if (MEDIA / sid / f"{c.id}.png").exists() else None,
            "expressions": {
                e: f"/media/{sid}/{c.id}_{e}.png"
                for e in art.EMOTIONS if (MEDIA / sid / f"{c.id}_{e}.png").exists()
            },
        } for c in game.characters],
        "threads": [{"title": t.title, "status": t.status} for t in game.open_threads()],
        "flags": game.flags,
    }


# ---------- art ----------
def _char_desc(c) -> str:
    return f"{c.name}, {c.persona[:80]}"


def _poster_cast_desc(c) -> str:
    """A poster cast line built from the CONTROLLED appearance fields (not free-text persona), so the
    poster depicts the same people the player meets: name + gender + role + key looks.
    e.g. "Aria, a woman, the love interest, long red hair, green eyes, in a crimson gown"."""
    a = c.appearance or {}
    parts = [c.name]
    gender = (a.get("gender") or "").strip()
    if gender:
        parts.append(f"a {gender}")
    role = (c.role or "").strip().replace("_", " ")
    if role:
        parts.append(f"the {role}")
    hair = (a.get("hair") or "").strip()
    if hair:
        parts.append(f"{hair} hair")
    eyes = (a.get("eyes") or "").strip()
    if eyes:
        parts.append(f"{eyes} eyes")
    signature = (a.get("signature") or "").strip()
    if signature:
        parts.append(f"in {signature}")
    return ", ".join(parts)


def _char_seed(game_seed: str, cid: str) -> int:
    """Deterministic per-character seed so a character's five expressions reuse one seed (same person)."""
    return int(hashlib.sha1(f"{game_seed}:{cid}".encode()).hexdigest()[:8], 16) % (2**31)


async def _one_expression(d, game, c, emotion, seed):
    img = await _art(art.character_image, c.appearance, emotion, seed, game.art_style)
    if img is None:
        # one retry: a single transient miss shouldn't drop a whole expression
        img = await _art(art.character_image, c.appearance, emotion, seed, game.art_style)
    if img:
        (d / f"{c.id}_{emotion}.png").write_bytes(img)
        if emotion == "neutral":
            (d / f"{c.id}.png").write_bytes(img)   # alias for the cast chip / fallback


async def _gen_cast_neutral(game, sid):
    """Fast path: generate ONLY the neutral portrait per character so the cast can be shown ASAP.
    The remaining expressions + show poster come later via _gen_cast_extras (background). Graceful."""
    d = MEDIA / sid
    d.mkdir(parents=True, exist_ok=True)
    await asyncio.gather(*[
        _one_expression(d, game, c, "neutral", _char_seed(game.seed, c.id))
        for c in game.characters
    ])


async def _gen_cast_extras(game, sid):
    """Background: the other four expressions per character + the show poster. The player already sees
    the cast (neutral); richer expressions and the finale poster fill in as they finish. Never raises."""
    d = MEDIA / sid
    d.mkdir(parents=True, exist_ok=True)
    rest = [e for e in art.EMOTIONS if e != "neutral"]

    async def one_character(c):
        seed = _char_seed(game.seed, c.id)
        await asyncio.gather(*[_one_expression(d, game, c, e, seed) for e in rest])
        # Fallback: ensure a neutral alias exists from any expression that landed.
        alias = d / f"{c.id}.png"
        if not alias.exists():
            for e in art.EMOTIONS:
                src = d / f"{c.id}_{e}.png"
                if src.exists():
                    try:
                        alias.write_bytes(src.read_bytes())
                    except Exception:
                        pass
                    break

    async def one_poster():
        show = game.show
        if not show:
            return
        # Build the poster from the REAL cast (controlled fields) in the committed art style, so the
        # one show poster matches the people the player meets and their portraits.
        cast = [_poster_cast_desc(c) for c in game.characters]
        img = await _art(art.poster, show.title, show.logline, cast, game.art_style)
        if img:
            (d / "poster.png").write_bytes(img)

    jobs = [one_character(c) for c in game.characters]
    jobs.append(one_poster())
    await asyncio.gather(*jobs)


async def _gen_location_art(game, sid, loc):
    """Generate a location's 9:16 webtoon background ONCE (cached as loc_{id}.png). Graceful.

    Recurring locations are instant: if the file already exists we skip generation entirely."""
    loc = loc or {}
    lid = (loc.get("id") or "").strip()
    desc = (loc.get("desc") or "").strip()
    if not lid or not desc:
        return
    d = MEDIA / sid
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"loc_{lid}.png"
    if path.exists():
        return
    img = await _art(art.place_image, desc, _char_seed(game.seed, "loc:" + lid),
                     game.art_style)
    if img:
        path.write_bytes(img)


# ---------- endpoints ----------
class CatalogReq(BaseModel):
    vibe: str = ""
    profile: dict = {}


class StartReq(BaseModel):
    show: dict
    style: str = "webtoon"
    profile: dict = {}


class ChoiceReq(BaseModel):
    session_id: str
    choice: str


@app.post("/api/catalog")
async def catalog(req: CatalogReq):
    vibe = (req.vibe or "")[:MAX_INPUT]
    if vibe.strip():                              # moderate a typed vibe (empty = "surprise me", allowed)
        ok, reason = safety.check_input(vibe)
        if not ok:
            return {"shows": [], "blocked": reason}
    shows = await agents.generate_catalog(vibe, req.profile)
    # The catalog stays instant: no poster image is generated here. The one show poster is built later
    # from the actual cast at season start (see _gen_cast_extras).
    return {"shows": [{**s, "poster": None} for s in shows]}


class BeatReq(BaseModel):
    session_id: str


async def _first_beat(sid):
    """Generate the opening episode in the background while the player reads the cast intro."""
    s = SESSIONS[sid]
    game = s["game"]
    turn = await engine.next_beat(game)
    s["turn"] = turn
    _spawn(_gen_location_art(game, sid, turn.location))  # non-blocking scene background
    return turn


@app.post("/api/start")
async def start(req: StartReq):
    sid = uuid.uuid4().hex[:12]
    show = {**req.show, "art_style": req.style}
    game = await engine.start_show(SEED, show, req.profile)
    await _gen_cast_neutral(game, sid)              # neutral portraits only: present the cast fast
    _spawn(_gen_cast_extras(game, sid))             # other expressions + poster generate in background
    # Return the cast immediately; generate the first episode in the background while the
    # player reads the intro. The client fetches it via /api/first-beat on "Start the season".
    SESSIONS[sid] = {"game": game, "turn": None, "beat_task": None}
    SESSIONS[sid]["beat_task"] = _spawn(_first_beat(sid))
    return {"session_id": sid, "state": state_json(game, sid)}


@app.post("/api/first-beat")
async def first_beat(req: BeatReq):
    s = SESSIONS.get(req.session_id)
    if not s:
        raise HTTPException(404, "session not found")
    if s.get("turn") is None and s.get("beat_task"):
        await s["beat_task"]                         # ready already, or finishes generating now
    game, turn = s["game"], s.get("turn")
    if turn is None:
        raise HTTPException(500, "beat unavailable")
    return {"state": state_json(game, req.session_id), "beat": beat_json(game, turn, req.session_id)}


@app.post("/api/choose")
async def choose(req: ChoiceReq):
    s = SESSIONS.get(req.session_id)
    if not s:
        raise HTTPException(404, "session not found")
    if s.get("turn") is None and s.get("beat_task"):
        await s["beat_task"]
    choice = (req.choice or "")[:MAX_INPUT].strip()
    ok, reason = safety.check_input(choice)        # block harmful/empty free-text before the model
    if not ok:
        return {"blocked": reason}
    game, turn = s["game"], s["turn"]
    out = await engine.resolve_choice(game, turn, choice)
    nxt = await engine.next_beat(game)
    _spawn(_gen_location_art(game, req.session_id, nxt.location))  # non-blocking scene bg
    s["turn"] = nxt
    resp = {"consequence": out["consequence"], "cross_reaction": out["cross_reaction"],
            "state": state_json(game, req.session_id)}
    if nxt.ended:
        resp["ended"] = True
        resp["chronicle"] = await engine.finish(game)
        resp["bridge"] = nxt.bridge
    else:
        resp["beat"] = beat_json(game, nxt, req.session_id)
    return resp


@app.get("/api/session/{sid}")
async def session(sid: str):
    """Rehydrate an in-progress session so a page refresh can resume the current episode."""
    s = SESSIONS.get(sid)
    if not s:
        raise HTTPException(404, "session not found")
    if s.get("turn") is None and s.get("beat_task"):
        await s["beat_task"]
    game, turn = s["game"], s.get("turn")
    resp = {"session_id": sid, "state": state_json(game, sid)}
    if turn is None:
        return resp                                 # opening episode not ready yet
    if turn.ended:
        resp["ended"] = True
    else:
        resp["beat"] = beat_json(game, turn, sid)
    return resp


# ---------- static ----------
app.mount("/media", StaticFiles(directory=str(MEDIA)), name="media")


@app.get("/")
async def index():
    return FileResponse(str(WEB / "index.html"))


if WEB.exists():
    app.mount("/web", StaticFiles(directory=str(WEB)), name="web")

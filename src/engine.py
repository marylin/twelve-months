"""The turn loop: multi-beat months, persistent character arcs, recurring threads, and stakes.

A month is a small chapter of several beats. Characters develop, threads are planted/advanced/paid-off or
fail, stats can bottom out, and stakes escalate toward December. The UI calls these via src.llm.run_sync.
"""
import asyncio
from dataclasses import dataclass, field

from src.state import Game, Character, Thread, Show, Location
from src import tools, agents
from src.grounding import get_grounding

BEATS_PER_MONTH = 3
POSITION = {1: "opening", 2: "middle", 3: "turn"}
MAX_REGEN = 2
# the five expressions the art sheet supports; anything else falls back to neutral
ALLOWED_EMOTIONS = {"neutral", "shocked", "smug", "hurt", "in_love"}


def episode_number(month: int, beat: int) -> int:
    """Map a (month, beat) into a 1..36 episode index. Beat = Episode; a month = a 3-episode act."""
    return (month - 1) * BEATS_PER_MONTH + beat


@dataclass
class TurnResult:
    month: int
    date_label: str
    beat_no: int
    position: str
    narration: str
    options: list[str]
    scene: list = field(default_factory=list)         # ordered [{type:narration|line, ...}] - the spine
    location: dict = field(default_factory=dict)      # {"id","name","desc"} (canonical)
    props: list = field(default_factory=list)         # [{name,desc,reveal}]
    character_lines: list[tuple[str, str]] = field(default_factory=list)
    citations: list = field(default_factory=list)
    trace: dict = field(default_factory=dict)
    bridge: str = ""          # set when a new month just began (the rollover bridge)
    ended: bool = False
    hook: str = ""            # the cliffhanger line this episode cuts on
    teaser: str = ""          # one-line tease of the next episode
    episode_no: int = 0       # 1..36
    previously: str = ""      # one-line "previously on..." recap
    emotion: str = "neutral"  # focus character's expression for this beat
    focus_id: str = ""        # id of the character the beat centers on (kept on screen at the choice)


def state_summary(game: Game) -> str:
    chars = "\n  ".join(
        f"- [{c.id}] {c.name} ({c.persona[:50]}; standing: {c.rel.status()}; arc: {c.arc[:80]})"
        for c in game.characters
    )
    threads = "\n  ".join(f"- [{t.id}] {t.title} [{t.status}]: {t.note[:70]}"
                          for t in game.threads if t.status in ("open", "advancing")) or "  (none yet)"
    stats = ", ".join(f"{k} {v}" for k, v in game.stats.items())
    flags = ", ".join(game.flags) or "none"
    return (
        f"Player: {game.player_name}. Month {game.month} ({game.date_label}), beat {game.beat}.\n"
        f"Premise: {game.premise}\nGoal: {game.goal}\nStats: {stats}. Flags: {flags}.\n"
        f"Cast:\n  {chars}\nThreads:\n  {threads}\n"
        f"Story so far: {game.story_so_far or '(just beginning)'}"
    )


def log_text(game: Game, last: int = 8) -> str:
    entries = game.log[-last:]
    return "\n".join(
        f"{tools.MONTHS[e.month-1]} b{e.beat_no}: {e.beat} -> you {e.choice} -> {e.consequence}"
        for e in entries
    ) or "(nothing yet)"


async def start_show(seed: str, show: dict, profile: dict | None = None) -> Game:
    profile = profile or {}
    game = Game(seed=seed, premise=show.get("logline", ""))
    game.profile = profile
    game.art_style = show.get("art_style") or "webtoon"
    setup = await agents.generate_show_setup(show, profile)
    game.show = Show(
        title=show.get("title", ""), logline=show.get("logline", ""),
        central_secret=setup.get("central_secret", ""), season_mystery=setup.get("season_mystery", ""),
        poster_desc=show.get("poster_desc", ""), tropes=show.get("tropes", []),
    )
    # The player's stated want (from onboarding) is the season goal when present; else use the setup's want.
    game.goal = (profile.get("want") or "").strip() or setup.get("want", "")
    for i, c in enumerate(setup.get("characters", [])[:4]):
        game.characters.append(Character(
            id=c.get("id", f"c{i}"), name=c.get("name", f"Person {i}"),
            persona=c.get("persona", ""), role=c.get("role", ""),
            hidden_goal=c.get("hidden_goal", ""), secret=c.get("secret", ""), arc=c.get("arc", ""),
            appearance=c.get("appearance", {}),
        ))
    for i, t in enumerate(setup.get("threads", [])[:3]):
        game.threads.append(Thread(id=f"t{i}", title=t.get("title", f"Thread {i}"),
                                   opened_month=1, note=t.get("note", "")))
    game.month, game.beat = 1, 0
    game.date_label = tools.MONTHS[0]
    return game


def _involved(game: Game, narration: str, focus_id: str) -> list[Character]:
    picked = []
    fc = game.character(focus_id) if focus_id else None
    if fc:
        picked.append(fc)
    for c in game.characters:
        if c not in picked and c.name.split()[0].lower() in narration.lower():
            picked.append(c)
    return picked[:3] or game.characters[:2]


def _scene_blob(game: Game, scene: list) -> str:
    """Flatten the ordered scene into a text blob for continuity/critic checks, resolve, and the log.
    Only narration + line text is joined (decisions are pre-authored and ignored here).
    Lines become "Name: text" (resolving speaker ids to names; "You" for the player); narration stays raw."""
    parts = []
    for el in scene:
        if not isinstance(el, dict):
            continue
        t = el.get("type")
        if t == "line":
            spk = (el.get("speaker") or "").strip()
            if spk == "you":
                name = "You"
            else:
                c = game.character(spk)
                name = c.name if c else (spk or "Someone")
            parts.append(f"{name}: {el.get('text', '')}".strip())
        elif t == "narration":
            parts.append((el.get("text") or "").strip())
    return "\n".join(p for p in parts if p)


def _clamp_scene(scene: list) -> list:
    """Return a copy of the scene with every line's emotion clamped to ALLOWED_EMOTIONS (unknown ->
    neutral). `decision` elements pass through unchanged; anything else becomes narration."""
    out = []
    for el in scene:
        if not isinstance(el, dict):
            continue
        t = el.get("type")
        if t == "line":
            emo = el.get("emotion", "neutral")
            if emo not in ALLOWED_EMOTIONS:
                emo = "neutral"
            out.append({"type": "line", "speaker": (el.get("speaker") or "").strip(),
                        "emotion": emo, "text": el.get("text", "")})
        elif t == "decision":
            out.append(el)
        else:
            out.append({"type": "narration", "text": el.get("text", "")})
    return out


def _match_thread(game: Game, tid: str, title: str):
    """Find an existing thread by id, else by (case-insensitive) title. Prevents duplicate threads."""
    if tid:
        t = next((t for t in game.threads if t.id == tid), None)
        if t:
            return t
    if title:
        return next((t for t in game.threads if t.title.lower() == title.lower()), None)
    return None


async def _month_rollover(game: Game) -> str:
    """Cross into the next month: apply slow drift, arc/thread shifts, escalate. Returns the bridge text."""
    out = await agents.rollover(state_summary(game))
    for u in out.get("arc_updates", []):
        c = game.character(u.get("character_id", ""))
        if c and u.get("arc"):
            c.arc = u["arc"]
    for u in out.get("thread_updates", []):
        t = _match_thread(game, u.get("id", ""), u.get("title", ""))
        if t:
            t.status = u.get("status", t.status)
            t.note = u.get("note", t.note)
    for k, v in out.get("stat_drift", {}).items():
        if k in game.stats:
            game.stats[k] = max(0, min(100, game.stats[k] + int(v)))
    return out.get("bridge", "")


async def next_beat(game: Game, grounding=None) -> TurnResult:
    grounding = grounding or get_grounding()
    bridge = ""
    game.beat += 1
    if game.beat > BEATS_PER_MONTH:
        bridge = await _month_rollover(game)
        game.month += 1
        game.beat = 1
        if game.month > 12:
            return TurnResult(13, "Epilogue", 0, "end", "", [], ended=True, bridge=bridge)
        game.date_label = tools.MONTHS[game.month - 1]

    position = POSITION.get(game.beat, "turn")
    cat, roll = tools.roll_life_event(game)
    # bias the retrieval topic toward live threads + the event category for grounded realism
    thread_hint = " ".join(t.title for t in game.open_threads())
    citations = grounding.query(f"{cat} {thread_hint} {game.premise}")

    summary = state_summary(game)
    regen = 0
    beat = await agents.showrunner_beat(summary, position, cat, roll, citations)
    while regen < MAX_REGEN:
        narration = _scene_blob(game, beat.get("scene", []) or [])
        cont, crit = await asyncio.gather(
            agents.continuity_check(game.story_so_far, log_text(game), narration),
            agents.critic_check(narration, citations),
        )
        if cont["ok"] and crit["ok"]:
            break
        regen += 1
        if regen >= MAX_REGEN:
            break
        beat = await agents.showrunner_beat(summary, position, cat, roll, citations)

    # Clamp every line's emotion, then flatten the scene into the text blob used downstream.
    scene = _clamp_scene(beat.get("scene", []) or [])
    narration = _scene_blob(game, scene)
    options = beat.get("options", [])[:3]
    props = beat.get("props", []) or []

    # Register the location once; the FIRST desc seen for an id is canonical (reused for art + consistency).
    loc_in = beat.get("location", {}) or {}
    lid = (loc_in.get("id") or "").strip()
    location = {}
    if lid:
        loc = game.location(lid)
        if loc is None:
            loc = Location(id=lid, name=loc_in.get("name", ""), desc=loc_in.get("desc", ""))
            game.locations.append(loc)
        location = {"id": loc.id, "name": loc.name, "desc": loc.desc}

    # Each speaking character wears their LAST line's (clamped) emotion.
    last_emotion: dict[str, str] = {}
    for el in scene:
        if el.get("type") == "line":
            spk = el.get("speaker", "")
            if spk and spk != "you":
                last_emotion[spk] = el.get("emotion", "neutral")
    for spk, emo in last_emotion.items():
        c = game.character(spk)
        if c:
            c.emotion = emo

    focus = game.character(beat.get("focus_character", ""))
    emotion = "neutral"
    if focus:
        emotion = last_emotion.get(focus.id, focus.emotion)
        focus.emotion = emotion
    previously = game.log[-1].consequence if game.log else ""

    trace = {
        "position": position, "category": cat, "intensity": round(roll, 2), "regenerations": regen,
        "continuity": cont, "critic": crit,
        "citation": (citations[0].source, citations[0].text[:200]) if citations else None,
        "agents_called": ["Showrunner", "Continuity", "Drama Doctor"],
        "open_threads": [t.title for t in game.open_threads()],
    }
    return TurnResult(
        game.month, game.date_label, game.beat, position, narration, options,
        scene=scene, location=location, props=props,
        citations=citations, trace=trace, bridge=bridge,
        hook=beat.get("hook", ""), teaser=beat.get("teaser", ""),
        episode_no=episode_number(game.month, game.beat), previously=previously, emotion=emotion,
        focus_id=focus.id if focus else "",
    )


async def resolve_choice(game: Game, turn: TurnResult, choice: str) -> dict:
    res = await agents.resolve(state_summary(game), turn.narration, turn.options, choice)
    consequence = res.get("consequence", "")
    for d in res.get("deltas", []):
        c = game.character(d.get("character_id", ""))
        if c:
            tools.mutate_relationship(c, d.get("d_close", 0), d.get("d_trust", 0), d.get("d_resent", 0))
            c.memories.append(f"{game.date_label}: {choice} -> {consequence}"[:160])
            if c.rel.status() == "estranged" and f"broke with {c.name}" not in game.flags:
                game.flags.append(f"broke with {c.name}")
    for k, v in res.get("stat_deltas", {}).items():
        if k in game.stats:
            game.stats[k] = max(0, min(100, game.stats[k] + int(v)))
    for u in res.get("arc_updates", []):
        c = game.character(u.get("character_id", ""))
        if c and u.get("arc"):
            c.arc = u["arc"]
    for u in res.get("thread_updates", []):
        t = _match_thread(game, u.get("id", ""), u.get("title", ""))
        if t:
            t.status = u.get("status", t.status)
            t.note = u.get("note", t.note)
        elif u.get("title"):
            game.threads.append(Thread(id=f"t{len(game.threads)}", title=u["title"],
                                       opened_month=game.month, status=u.get("status", "open"),
                                       note=u.get("note", "")))
    tools.record_memory_beat(game, turn.beat_no, turn.narration, choice, consequence)
    game.story_so_far = (game.story_so_far + f" {game.date_label}: {consequence}").strip()[-1600:]
    return {"consequence": consequence, "cross_reaction": res.get("cross_reaction", "")}


def is_over(game: Game) -> bool:
    return game.month > 12


async def finish(game: Game) -> dict:
    return await agents.chronicle(state_summary(game), log_text(game, last=40))

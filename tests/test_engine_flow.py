"""Structural test of the multi-beat engine with mocked agents + grounding (no Azure needed)."""
import asyncio

from src import agents, engine
from src.state import Game


class FakeGrounding:
    def query(self, topic, k=2):
        return []


def _patch(monkeypatch):
    async def fake_setup(show, profile=None):
        return {
            "want": "the inheritance",
            "central_secret": "she is the lost heir",
            "season_mystery": "who killed the patriarch",
            "characters": [
                {"id": "dmitri", "name": "Dmitri", "persona": "cold heir", "role": "love_interest",
                 "hidden_goal": "control", "secret": "in debt", "arc": "thawing"},
                {"id": "vera", "name": "Vera", "persona": "rival cousin", "role": "rival",
                 "hidden_goal": "the estate", "secret": "forged a page", "arc": "scheming"},
            ],
            "threads": [{"title": "the sealed will", "note": "locked in the study"}],
        }

    async def fake_beat(summary, position, cat, roll, cites):
        return {
            "location": {"id": "study", "name": "The Study",
                         "desc": "a dim oak-paneled study at midnight, rain on the glass"},
            "scene": [
                {"type": "narration", "text": "The door clicks shut behind you."},
                {"type": "line", "speaker": "dmitri", "emotion": "shocked",
                 "text": "The signature is yours."},
                {"type": "decision", "prompt": "Open the envelope now?",
                 "choices": [{"label": "Open it", "outcome": "Wax cracks under your thumb."},
                             {"label": "Leave it", "outcome": "You set it down, untouched."}]},
                {"type": "line", "speaker": "vera", "emotion": "furious",
                 "text": "You forged it, cousin."},
            ],
            "props": [{"name": "the will", "desc": "sealed cream envelope", "reveal": "names the lost heir"}],
            "options": ["A", "B", "C"],
            "hook": "The signature is yours.", "teaser": "NEXT: the lawyer lies.",
            "topic": "the will", "focus_character": "dmitri"}

    async def fake_ok(*a, **k):
        return {"ok": True, "reason": ""}

    async def fake_react(*a, **k):
        return "You shouldn't have seen that."

    async def fake_resolve(*a, **k):
        return {"consequence": "You pocket the will.",
                "deltas": [{"character_id": "dmitri", "d_trust": 5}],
                "cross_reaction": "Vera smiles too widely.", "stat_deltas": {"stability": 3, "money": -4},
                "arc_updates": [{"character_id": "dmitri", "arc": "wary of you now"}],
                "thread_updates": [{"id": "t0", "status": "advancing", "note": "you have the will"}]}

    async def fake_rollover(*a, **k):
        return {"bridge": "Three weeks of silence, then a knock.", "arc_updates": [], "thread_updates": [],
                "stat_drift": {"hope": -1}}

    monkeypatch.setattr(agents, "generate_show_setup", fake_setup)
    monkeypatch.setattr(agents, "showrunner_beat", fake_beat)
    monkeypatch.setattr(agents, "continuity_check", fake_ok)
    monkeypatch.setattr(agents, "critic_check", fake_ok)
    monkeypatch.setattr(agents, "character_react", fake_react)
    monkeypatch.setattr(agents, "resolve", fake_resolve)
    monkeypatch.setattr(agents, "rollover", fake_rollover)


def test_soap_flow(monkeypatch):
    _patch(monkeypatch)

    async def scenario():
        show = {"title": "Heir to Nothing", "logline": "A maid inherits an empire.",
                "tropes": ["secret heir"], "poster_desc": "moody mansion"}
        game = await engine.start_show("seed", show)
        assert game.show.title == "Heir to Nothing"
        assert game.show.central_secret and len(game.characters) == 2
        assert game.character("dmitri").role == "love_interest"

        bridges = 0
        last = None
        for _ in range(4):
            turn = await engine.next_beat(game, grounding=FakeGrounding())
            assert len(turn.options) == 3 and turn.scene
            # the scene is the spine: at least one spoken line
            line_els = [el for el in turn.scene if el.get("type") == "line"]
            assert line_els and line_els[0]["text"]
            assert turn.location["id"] == "study"          # location surfaced + registered
            assert turn.props and turn.props[0]["name"] == "the will"
            assert turn.hook and turn.teaser and turn.episode_no >= 1
            assert turn.emotion == "shocked"               # focus (dmitri) wears his last line's emotion
            # an out-of-vocab line emotion ("furious") is clamped to neutral
            vera_line = next(el for el in turn.scene if el.get("speaker") == "vera")
            assert vera_line["emotion"] == "neutral"
            # the decision element passes through the scene unchanged (2 choices, pre-authored outcomes)
            decisions = [el for el in turn.scene if el.get("type") == "decision"]
            assert decisions and len(decisions[0]["choices"]) == 2
            assert decisions[0]["choices"][0]["outcome"]
            if turn.bridge:
                bridges += 1
            last = turn
            await engine.resolve_choice(game, turn, turn.options[0])
        assert game.month == 2 and bridges == 1          # crossed an act break (3 episodes/act)
        assert last.episode_no == 4                       # 4th episode overall
        assert game.location("study") is not None         # location registered once in the game
        assert game.character("dmitri").emotion == "shocked"
        assert last.previously == "You pocket the will."  # recap = prior resolved consequence
        assert game.character("dmitri").rel.trust == 70   # 50 + 4 * +5
        assert game.threads[0].status == "advancing"
        assert len(game.log) == 4
        return True

    assert asyncio.run(scenario())


def test_catalog_and_setup_accept_profile(monkeypatch):
    """generate_catalog and generate_show_setup take a profile and weave it into the user message."""
    import asyncio
    from src import agents

    seen = {}

    async def fake_complete(model, system, user, *a, **k):
        seen[system[:20]] = user
        if "catalog" in system.lower() or "shows" in system.lower():
            return '{"shows":[{"title":"X","logline":"y","tropes":[],"poster_desc":"z"}]}'
        return '{"want":"w","central_secret":"s","season_mystery":"m","characters":[],"threads":[]}'

    monkeypatch.setattr(agents, "complete", fake_complete)
    profile = {"who": "a tired nurse", "want": "to be chosen", "secret": "a hidden twin",
               "tone": "slow-burn romance"}

    async def scenario():
        await agents.generate_catalog("vibe", profile)
        await agents.generate_show_setup({"title": "X", "logline": "y"}, profile)
        return True

    assert asyncio.run(scenario())
    joined = "\n".join(seen.values())
    assert "PLAYER WANTS TO PLAY:" in joined
    assert "who=a tired nurse" in joined and "wants=to be chosen" in joined
    assert "hiding=a hidden twin" in joined and "craves=slow-burn romance" in joined


def test_start_show_stores_profile_and_uses_want(monkeypatch):
    _patch(monkeypatch)

    async def scenario():
        show = {"title": "Heir to Nothing", "logline": "A maid inherits an empire.", "tropes": []}
        profile = {"who": "the overlooked assistant", "want": "to run the company"}
        game = await engine.start_show("seed", show, profile)
        assert game.profile == profile
        assert game.goal == "to run the company"   # profile want overrides the setup's want
        return True

    assert asyncio.run(scenario())


def test_episode_number_maps_36():
    from src import engine
    assert engine.episode_number(1, 1) == 1
    assert engine.episode_number(1, 3) == 3
    assert engine.episode_number(2, 1) == 4
    assert engine.episode_number(12, 3) == 36


def test_turnresult_has_soap_fields():
    from src.engine import TurnResult
    t = TurnResult(month=1, date_label="January", beat_no=1, position="opening",
                   narration="x", options=["a", "b", "c"])
    assert t.hook == "" and t.teaser == "" and t.episode_no == 0
    assert t.previously == "" and t.emotion == "neutral"


def test_catalog_and_setup_agents(monkeypatch):
    import asyncio
    from src import agents

    async def fake_complete(model, system, user, *a, **k):
        if "catalog" in system.lower() or "shows" in system.lower():
            return '{"shows":[{"title":"Heir to Nothing","logline":"A maid inherits an empire.","tropes":["secret heir"],"poster_desc":"moody mansion"}]}'
        return '{"want":"the inheritance","central_secret":"she is the heir","season_mystery":"who killed him","characters":[{"id":"dmitri","name":"Dmitri","persona":"cold heir","role":"love_interest","hidden_goal":"control","secret":"in debt","arc":"thawing"}],"threads":[{"title":"the will","note":"sealed"}]}'

    monkeypatch.setattr(agents, "complete", fake_complete)

    async def scenario():
        shows = await agents.generate_catalog("billionaire enemies to lovers")
        assert shows and shows[0]["title"] == "Heir to Nothing"
        setup = await agents.generate_show_setup(shows[0])
        assert setup["central_secret"] and setup["characters"][0]["role"] == "love_interest"
        return True

    assert asyncio.run(scenario())

import asyncio

from src import api, art
from src.state import Game, Character, Show


def _game():
    g = Game(seed="s", show=Show(title="Heir to Nothing", logline="A maid inherits an empire.",
                                 poster_desc="moody mansion"))
    g.characters = [
        Character(id="dmitri", name="Dmitri", persona="cold heir", hidden_goal="g", secret="x",
                  appearance={"age": "late 20s", "hair": "jet-black"}),
        Character(id="vera", name="Vera", persona="rival cousin", hidden_goal="g", secret="y",
                  appearance={"age": "early 30s", "hair": "auburn"}),
    ]
    return g


def test_gen_cast_art_writes_expression_sheet_and_poster(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "MEDIA", tmp_path)
    calls = []   # (appearance, emotion, seed)

    def fake_character_image(appearance, emotion, seed=None, style="webtoon"):
        calls.append((appearance, emotion, seed))
        return b"PNGDATA"

    monkeypatch.setattr(art, "character_image", fake_character_image)
    poster_calls = []
    monkeypatch.setattr(art, "poster",
                        lambda title, logline, cast, style="webtoon":
                        poster_calls.append((cast, style)) or b"POSTERDATA")

    game = _game()
    game.art_style = "painted"

    async def run():
        await api._gen_cast_neutral(game, "sess1")   # neutral portraits (fast path)
        await api._gen_cast_extras(game, "sess1")    # other expressions + poster (background)
    asyncio.run(run())

    d = tmp_path / "sess1"
    # 5 expressions + neutral alias per character
    for cid in ("dmitri", "vera"):
        for emo in art.EMOTIONS:
            assert (d / f"{cid}_{emo}.png").exists()
        assert (d / f"{cid}.png").read_bytes() == b"PNGDATA"
    # the poster: built from the real cast (controlled fields) in the committed art style
    assert (d / "poster.png").read_bytes() == b"POSTERDATA"
    assert len(poster_calls) == 1
    cast_lines, style = poster_calls[0]
    assert style == "painted"                                  # committed art style passed through
    assert any("Dmitri" in line for line in cast_lines)        # real cast member, not persona text

    # seed is constant across a character's five expressions, but differs between characters
    dmitri_seeds = {seed for app, emo, seed in calls if app == game.characters[0].appearance}
    vera_seeds = {seed for app, emo, seed in calls if app == game.characters[1].appearance}
    assert len(dmitri_seeds) == 1 and len(vera_seeds) == 1
    assert dmitri_seeds != vera_seeds
    # each character got all five emotions
    dmitri_emos = sorted(emo for app, emo, seed in calls if app == game.characters[0].appearance)
    assert dmitri_emos == sorted(art.EMOTIONS)


def test_gen_cast_neutral_writes_only_neutral(tmp_path, monkeypatch):
    """Fast path: only the neutral portrait (+ alias) is written; other expressions and the poster
    are deferred to _gen_cast_extras so the cast can be presented without waiting on all of them."""
    monkeypatch.setattr(api, "MEDIA", tmp_path)
    monkeypatch.setattr(art, "character_image",
                        lambda appearance, emotion, seed=None, style="webtoon": b"PNG")
    monkeypatch.setattr(art, "poster", lambda title, logline, cast, style="webtoon": b"POSTER")

    game = _game()
    asyncio.run(api._gen_cast_neutral(game, "sn"))

    d = tmp_path / "sn"
    for cid in ("dmitri", "vera"):
        assert (d / f"{cid}_neutral.png").exists()
        assert (d / f"{cid}.png").exists()                       # neutral alias for the cast chip
        for emo in ("shocked", "smug", "hurt", "in_love"):
            assert not (d / f"{cid}_{emo}.png").exists()         # deferred
    assert not (d / "poster.png").exists()                       # poster is part of extras


def test_catalog_returns_no_poster(monkeypatch):
    """The catalog stays instant: no poster image is generated and every show carries no poster URL."""
    from src import agents

    async def fake_catalog(vibe, profile):
        return [{"title": "Heir to Nothing", "logline": "A maid inherits.", "tropes": [],
                 "poster_desc": "moody mansion"},
                {"title": "Other Show", "logline": "l2", "tropes": [], "poster_desc": "d2"}]

    monkeypatch.setattr(agents, "generate_catalog", fake_catalog)
    # Catalog poster generation no longer exists; the art.poster must never be called from the catalog.
    monkeypatch.setattr(art, "poster",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("catalog must not gen poster")))

    out = asyncio.run(api.catalog(api.CatalogReq(vibe="")))
    assert [s["poster"] for s in out["shows"]] == [None, None]
    assert out["shows"][0]["title"] == "Heir to Nothing"


def test_gen_cast_art_retries_and_aliases_neutral(tmp_path, monkeypatch):
    """A neutral that fails twice still gets a fallback alias copied from a succeeding expression,
    and a single transient None triggers exactly one retry."""
    monkeypatch.setattr(api, "MEDIA", tmp_path)
    attempts = {}

    def fake_character_image(appearance, emotion, seed=None, style="webtoon"):
        attempts[emotion] = attempts.get(emotion, 0) + 1
        if emotion == "neutral":
            return None                       # neutral never succeeds (both attempts)
        if emotion == "smug" and attempts[emotion] == 1:
            return None                       # first smug attempt misses, retry succeeds
        return b"PNGDATA"

    monkeypatch.setattr(art, "character_image", fake_character_image)
    monkeypatch.setattr(art, "poster", lambda title, logline, cast, style="webtoon": None)

    game = _game()
    game.characters = game.characters[:1]     # one character is enough

    async def run():
        await api._gen_cast_neutral(game, "sess2")   # neutral fails twice here
        await api._gen_cast_extras(game, "sess2")    # survivors generate; alias copied from one
    asyncio.run(run())

    d = tmp_path / "sess2"
    assert attempts["neutral"] == 2           # failed first attempt -> one retry
    assert attempts["smug"] == 2              # transient None -> one retry, then success
    assert not (d / "dmitri_neutral.png").exists()     # neutral genuinely failed
    assert (d / "dmitri.png").exists()                 # but the alias was copied from a survivor
    assert (d / "dmitri.png").read_bytes() == b"PNGDATA"

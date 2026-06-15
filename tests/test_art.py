from src import art


def test_emotions_are_the_five():
    assert art.EMOTIONS == ["neutral", "shocked", "smug", "hurt", "in_love"]


def test_styles_registry_has_four_ids_with_labels():
    assert set(art.STYLES) == {"webtoon", "painted", "watercolor", "ink"}
    assert art.STYLES["webtoon"]["label"] == "Glossy Webtoon"
    assert art.STYLES["painted"]["label"] == "Cinematic Painted"
    assert art.STYLES["watercolor"]["label"] == "Soft Watercolor"
    assert art.STYLES["ink"]["label"] == "Bold Ink Comic"
    for block in art.STYLES.values():
        assert block["char"] and block["place"]


def test_styles_are_visually_distinct():
    """Each style carries a marker that pushes it away from the others (not all anime)."""
    painted = art.STYLES["painted"]["char"].lower()
    assert "not anime" in painted or "realistic" in painted
    water = art.STYLES["watercolor"]["char"].lower()
    assert "watercolor" in water and "paper" in water
    ink = art.STYLES["ink"]["char"].lower()
    assert "black-and-white" in ink or "monochrome" in ink


def test_style_label_defaults_to_id_for_unknown():
    assert art.style_label("watercolor") == "Soft Watercolor"
    assert art.style_label("nope") == "nope"


_STYLE_TOKENS = {"webtoon": "webtoon", "painted": "paint", "watercolor": "watercolor", "ink": "ink"}


def test_each_style_prompt_carries_its_distinctive_token():
    for sid, token in _STYLE_TOKENS.items():
        cp = art.character_prompt({"hair": "black"}, "neutral", style=sid)
        pp = art.place_prompt("a rooftop at dusk", style=sid)
        assert token in cp.lower(), (sid, cp)
        assert token in pp.lower(), (sid, pp)


def test_unknown_style_falls_back_to_webtoon():
    cp = art.character_prompt({"hair": "black"}, "neutral", style="bogus")
    pp = art.place_prompt("a rooftop", style="bogus")
    assert "webtoon" in cp.lower() and "webtoon" in pp.lower()
    assert art.STYLES["webtoon"]["char"] in cp
    assert art.STYLES["webtoon"]["place"] in pp


def test_expression_prompt_includes_style_and_emotion():
    p = art.expression_prompt("Dmitri, cold heir", "smug")
    assert "Dmitri" in p
    assert "webtoon" in p.lower()
    assert "smirk" in p.lower()          # the smug modifier
    assert "no text" in p.lower()


def test_expression_prompt_unknown_emotion_falls_back_to_neutral():
    p = art.expression_prompt("Vera", "rage")
    assert "composed" in p.lower() or "steady" in p.lower()


def test_poster_prompt_includes_title_and_cast():
    p = art.poster_prompt("Heir to Nothing", "A maid inherits an empire.", ["Dmitri, cold heir", "Vera, rival"])
    assert "Heir to Nothing" in p
    assert "Dmitri" in p and "Vera" in p
    assert "webtoon" in p.lower()


_APP_A = {"age": "late 20s", "build": "tall and lean", "hair": "jet-black slicked-back",
          "eyes": "ice-grey piercing", "skin": "pale", "signature": "a charcoal three-piece suit",
          "accent_color": "crimson"}
_APP_B = {"age": "early 30s", "build": "petite", "hair": "auburn waves",
          "eyes": "warm hazel", "skin": "olive", "signature": "a gold locket", "accent_color": "emerald"}


def test_character_prompt_includes_style_features_and_emotion():
    p = art.character_prompt(_APP_A, "smug")
    assert "webtoon" in p.lower()                 # shared style
    assert "jet-black slicked-back" in p.lower()  # hair feature
    assert "ice-grey piercing" in p.lower()       # eyes feature
    assert "smirk" in p.lower()                    # smug modifier


def test_character_prompt_shares_style_but_differs_in_features():
    a = art.character_prompt(_APP_A, "neutral")
    b = art.character_prompt(_APP_B, "neutral")
    assert art.WEBTOON_STYLE in a and art.WEBTOON_STYLE in b   # identical shared style
    # feature text differs
    assert a.replace(art.WEBTOON_STYLE, "") != b.replace(art.WEBTOON_STYLE, "")
    assert "auburn" in b.lower() and "auburn" not in a.lower()


def test_character_prompt_leads_with_gender_when_present():
    p = art.character_prompt({"gender": "woman", "hair": "auburn waves"}, "neutral")
    assert "a woman" in p.lower()                  # gender rendered as a controlled attribute
    assert p.lower().index("woman") < p.lower().index("auburn")   # gender leads the features
    assert "auburn" in p.lower()


def test_show_setup_schema_includes_gender():
    from src import prompts
    assert '"gender"' in prompts.SHOW_SETUP_GEN


def test_character_prompt_empty_appearance_is_safe():
    p = art.character_prompt({}, "neutral")
    assert p.strip()
    assert "webtoon" in p.lower()
    assert "None" not in p


def test_place_prompt_includes_style_and_desc():
    p = art.place_prompt("Eva's office, late afternoon, floor-to-ceiling windows")
    assert "Eva's office" in p                              # the given desc
    assert "webtoon" in p.lower()                           # shared webtoon family
    assert "no people" in p.lower()                         # empty location (no characters)
    assert "no text" in p.lower()
    assert art.PLACE_STYLE in p


def test_place_image_uses_9_16_and_seed(monkeypatch):
    seen = {}

    def fake_gen(prompt, aspect, seed=None):
        seen["prompt"], seen["aspect"], seen["seed"] = prompt, aspect, seed
        return b"BG"

    monkeypatch.setattr(art, "_gen", fake_gen)
    out = art.place_image("a rain-streaked rooftop at night", seed=42)
    assert out == b"BG"
    assert seen["aspect"] == "9:16" and seen["seed"] == 42
    assert "rain-streaked rooftop" in seen["prompt"]


def test_gen_retries_without_seed_when_seeded_request_fails(monkeypatch):
    """If the seeded attempt raises (model rejects the seed), _gen retries seedless and succeeds."""
    calls = []

    def fake_request(prompt, aspect, seed=None):
        calls.append(seed)
        if seed is not None:
            raise RuntimeError("seed parameter not supported")
        return b"image-bytes"

    monkeypatch.setattr(art, "_request", fake_request)
    out = art._gen("p", "1:1", seed=123)
    assert out == b"image-bytes"
    assert calls == [123, None]   # seeded attempt, then seedless retry


def test_gen_does_not_retry_when_first_attempt_succeeds(monkeypatch):
    """When the seeded attempt succeeds, no seedless retry happens (call count == 1)."""
    calls = []

    def fake_request(prompt, aspect, seed=None):
        calls.append(seed)
        return b"ok"

    monkeypatch.setattr(art, "_request", fake_request)
    out = art._gen("p", "1:1", seed=123)
    assert out == b"ok"
    assert len(calls) == 1

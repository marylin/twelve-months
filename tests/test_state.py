from src.state import Game, Character, Relationship


def test_game_defaults():
    g = Game(seed="x")
    assert g.month == 0
    assert g.stats["hope"] == 50
    assert g.characters == []


def test_game_art_style_defaults_to_webtoon():
    assert Game(seed="x").art_style == "webtoon"


def test_game_profile_defaults_to_empty_dict():
    assert Game(seed="x").profile == {}


def test_character_rel_default():
    c = Character(id="r", name="Mara", persona="p", hidden_goal="g", secret="s")
    assert c.rel.trust == 50
    assert c.memories == []


def test_relationship_status():
    assert Relationship(closeness=80, trust=70).status() == "close"
    assert Relationship(resentment=70).status() == "estranged"
    assert Relationship(closeness=10).status() == "distant"
    assert Relationship().status() == "steady"


def test_game_character_lookup():
    g = Game(seed="x", characters=[Character(id="a", name="A", persona="p", hidden_goal="g", secret="s")])
    assert g.character("a").name == "A"
    assert g.character("missing") is None


from src.state import Show


def test_relationship_tone():
    from src.state import Relationship
    assert Relationship(resentment=70).tone() == "at war"
    assert Relationship(closeness=80, trust=70).tone() == "devoted"
    assert Relationship(trust=20).tone() == "wary"
    assert Relationship(closeness=15, trust=40).tone() == "cooling"
    assert Relationship().tone() == "tangled"


def test_character_soap_fields():
    from src.state import Character
    c = Character(id="a", name="A", persona="p", hidden_goal="g", secret="s")
    assert c.role == ""
    assert c.emotion == "neutral"


def test_character_appearance_default():
    from src.state import Character
    c = Character(id="a", name="A", persona="p", hidden_goal="g", secret="s")
    assert c.appearance == {}


def test_show_model_and_game_show():
    from src.state import Game
    show = Show(title="Heir to Nothing", logline="A maid inherits an empire.",
                central_secret="she is the lost daughter", season_mystery="who killed the patriarch",
                poster_desc="moody mansion, two leads", tropes=["secret heir", "enemies to lovers"])
    g = Game(seed="x", show=show)
    assert g.show.title == "Heir to Nothing"
    assert g.show.tropes[0] == "secret heir"
    assert Game(seed="y").show is None

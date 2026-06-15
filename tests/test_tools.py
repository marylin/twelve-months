from src.state import Game, Character
from src.tools import advance_time, mutate_relationship, roll_life_event, record_memory, is_over


def test_advance_time():
    g = Game(seed="s")
    advance_time(g)
    assert g.month == 1 and g.date_label == "January"
    for _ in range(11):
        advance_time(g)
    assert g.month == 12 and g.date_label == "December"
    advance_time(g)
    assert g.month == 13 and g.date_label == "Epilogue"


def test_relationship_clamps():
    c = Character(id="i", name="n", persona="p", hidden_goal="g", secret="s")
    mutate_relationship(c, d_trust=999)
    assert c.rel.trust == 100
    mutate_relationship(c, d_trust=-999)
    assert c.rel.trust == 0


def test_roll_is_seed_deterministic():
    g1 = Game(seed="s"); g1.month = 3
    g2 = Game(seed="s"); g2.month = 3
    assert roll_life_event(g1) == roll_life_event(g2)


def test_roll_varies_by_month():
    g = Game(seed="s")
    g.month = 1
    a = roll_life_event(g)
    g.month = 2
    b = roll_life_event(g)
    assert a != b  # extremely unlikely to collide on both category and float


def test_record_memory():
    g = Game(seed="s"); g.month = 1
    record_memory(g, "b", "c", "x")
    assert g.log[0].consequence == "x" and g.log[0].month == 1


def test_is_over():
    g = Game(seed="s")
    g.month = 12
    assert not is_over(g)
    g.month = 13
    assert is_over(g)

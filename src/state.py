"""Deterministic game state models. Source of truth for a playthrough.

The engine and tools mutate these; the LLM agents only read them and propose content.
"""
from pydantic import BaseModel, Field


class Relationship(BaseModel):
    closeness: int = 50   # 0-100, how close you feel
    trust: int = 50       # 0-100, how much they trust you
    resentment: int = 0   # 0-100, accumulated grievance

    def status(self) -> str:
        if self.resentment >= 60:
            return "estranged"
        if self.closeness >= 70 and self.trust >= 60:
            return "close"
        if self.closeness <= 25:
            return "distant"
        return "steady"

    def tone(self) -> str:
        if self.resentment >= 60:
            return "at war"
        if self.closeness >= 70 and self.trust >= 60:
            return "devoted"
        if self.trust <= 25:
            return "wary"
        if self.closeness <= 25:
            return "cooling"
        return "tangled"


class Character(BaseModel):
    id: str
    name: str
    persona: str          # how they come across, voice, temperament
    hidden_goal: str      # what they secretly want this year
    secret: str           # something they are not saying outright
    arc: str = ""         # their current trajectory; evolves over the year (character development)
    role: str = ""        # soap archetype set at casting: love_interest|rival|ally|wildcard|enemy
    emotion: str = "neutral"  # current expression to show: neutral|shocked|smug|hurt|in_love
    appearance: dict = Field(default_factory=dict)  # physical features for art consistency (no style words)
    rel: Relationship = Field(default_factory=Relationship)
    memories: list[str] = Field(default_factory=list)  # what this character remembers of you


class Location(BaseModel):
    """A place a scene is set in. First desc seen for an id is canonical (reused for art + consistency)."""
    id: str
    name: str = ""
    desc: str = ""


class Thread(BaseModel):
    """A recurring storyline that spans months: planted early, escalates, pays off (or fails)."""
    id: str
    title: str
    status: str = "open"          # open | advancing | resolved | failed
    opened_month: int = 1
    note: str = ""                # latest state of the thread


class MemoryEntry(BaseModel):
    month: int
    beat_no: int = 1
    beat: str             # what happened
    choice: str           # what the player did
    consequence: str      # how it resolved


class Show(BaseModel):
    """An AI-generated soap 'show' the player binges for a season (one year)."""
    title: str = ""
    logline: str = ""
    central_secret: str = ""      # the engine plants and pays this off
    season_mystery: str = ""      # the season-long question
    poster_desc: str = ""         # art hint for the poster
    tropes: list[str] = Field(default_factory=list)


class Game(BaseModel):
    seed: str
    premise: str = ""
    art_style: str = "webtoon"           # the committed art style id for this playthrough
    profile: dict = Field(default_factory=dict)  # player profile from onboarding (who/want/secret/tone)
    goal: str = ""                       # the player's loose objective for the year (stakes)
    month: int = 0                       # 0 = not started, 1-12 = playing, 13 = ended
    beat: int = 0                        # beat within the current month (1..BEATS_PER_MONTH)
    date_label: str = "Before"
    player_name: str = "You"
    show: "Show | None" = None
    # stats are stakes: they can bottom out and shape how the year goes
    stats: dict[str, int] = Field(default_factory=lambda: {"stability": 50, "hope": 50, "money": 45})
    characters: list[Character] = Field(default_factory=list)
    locations: list[Location] = Field(default_factory=list)
    threads: list[Thread] = Field(default_factory=list)
    log: list[MemoryEntry] = Field(default_factory=list)
    story_so_far: str = ""               # rolling summary, keeps agent context bounded
    flags: list[str] = Field(default_factory=list)   # broken relationships, missed goals, etc.

    def character(self, cid: str) -> Character | None:
        return next((c for c in self.characters if c.id == cid), None)

    def location(self, lid: str) -> "Location | None":
        return next((l for l in self.locations if l.id == lid), None)

    def open_threads(self) -> list[Thread]:
        return [t for t in self.threads if t.status in ("open", "advancing")]

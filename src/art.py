"""Premium-webtoon art via Vertex AI Imagen (billed to the GCP project; no metered key).

Generates character portraits and scene backgrounds from a locked style block so the cast stays cohesive
and non-uncanny. Token is minted from gcloud (cached ~50 min). All failures are graceful: callers get
None and fall back to placeholder art, so the game never blocks on image generation.
"""
import os
import json
import time
import base64
import subprocess
import urllib.request

PROJECT = os.getenv("GCP_PROJECT", "centinela-498622")
LOCATION = os.getenv("GCP_LOCATION", "us-central1")
MODEL = "imagen-4.0-generate-001"
URL = (f"https://{LOCATION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{LOCATION}"
       f"/publishers/google/models/{MODEL}:predict")

# Art style registry: id -> {label, char token, place token}. The `char` token styles character
# busts/expressions; the `place` token styles environments. Unknown ids fall back to "webtoon".
STYLES: dict[str, dict[str, str]] = {
    "webtoon": {
        "label": "Glossy Webtoon",
        "char": ("premium webtoon / manhwa illustration, clean bold lineart, smooth cel shading, "
                 "vivid saturated color, large expressive eyes, glossy"),
        "place": ("premium webtoon / manhwa illustration, clean bold lineart, smooth cel shading, "
                  "vivid saturated color, glossy, dramatic cinematic lighting, environment background"),
    },
    "painted": {
        "label": "Cinematic Painted",
        "char": ("painterly semi-realistic portrait, realistic human proportions and facial features, "
                 "NOT anime, oil-painting brushwork, cinematic film-poster lighting, mature realistic look"),
        "place": ("painterly semi-realistic environment, realistic proportions, NOT anime, oil-painting "
                  "brushwork, cinematic film-poster lighting, mature realistic look"),
    },
    "watercolor": {
        "label": "Soft Watercolor",
        "char": ("loose watercolor painting, visible paper texture, soft bleeding washes, hand-painted, "
                 "gentle sketchy linework, storybook, NOT cel-shaded, NOT anime, muted palette"),
        "place": ("loose watercolor painting, visible paper texture, soft bleeding washes, hand-painted, "
                  "gentle sketchy linework, storybook, NOT anime, muted palette, environment"),
    },
    "ink": {
        "label": "Bold Ink Comic",
        "char": ("black-and-white manga noir ink, monochrome, stark high-contrast inking, heavy hatching "
                 "and spot blacks, graphic-novel, dramatic chiaroscuro, minimal or no color"),
        "place": ("black-and-white manga noir ink, monochrome, stark high-contrast inking, heavy hatching "
                  "and spot blacks, graphic-novel, dramatic chiaroscuro, minimal or no color, environment"),
    },
}

DEFAULT_STYLE = "webtoon"


def _style(style_id: str) -> dict:
    """Look up a style block, falling back to webtoon for unknown ids."""
    return STYLES.get(style_id, STYLES[DEFAULT_STYLE])


def style_label(style_id: str) -> str:
    """The plain label for a style id (defaults to the id itself if unknown)."""
    s = STYLES.get(style_id)
    return s["label"] if s else style_id


# Back-compat aliases: the webtoon tokens used to be standalone constants; keep imports working.
WEBTOON_STYLE = STYLES["webtoon"]["char"]
PLACE_STYLE = STYLES["webtoon"]["place"]

# Imagen rejects nothing here; this is appended to the request so the model avoids baking in text/UI.
NEGATIVE_PROMPT = ("text, words, letters, captions, subtitles, speech bubbles, watermark, "
                   "signature, logo, UI, frame, border, deformed")

# Generic key-art framing appended to the chosen style's char token to compose the show poster.
POSTER_FRAMING = (
    "key art poster, glamorous ensemble of the leads, dramatic cinematic lighting, vertical streaming "
    "poster composition, moody atmospheric background, high contrast, "
    "no text, no words, no letters, no logo, no watermark"
)

EMOTIONS = ["neutral", "shocked", "smug", "hurt", "in_love"]

_EMOTION_MOD = {
    "neutral": "calm and composed, a cool steady gaze",
    "shocked": "wide-eyed shock, lips parted, caught completely off guard",
    "smug": "a knowing smirk, one eyebrow raised, fully in control",
    "hurt": "wounded expression, glistening eyes, holding back tears",
    "in_love": "soft flushed gaze, tender and longing, lips slightly parted",
}


def expression_prompt(description: str, emotion: str, style: str = "webtoon") -> str:
    mod = _EMOTION_MOD.get(emotion, _EMOTION_MOD["neutral"])
    char = _style(style)["char"]
    return (f"{description}. {mod}. {char}, bust portrait chest up facing viewer, "
            "simple gradient background, no text no letters no watermark")


def character_prompt(appearance: dict, emotion: str, style: str = "webtoon") -> str:
    """Build a prompt from a SHARED style + this character's distinct physical features.

    The style token is identical for every character (one cohesive art style); only the feature
    fragments vary, so each character looks distinct but on-style.
    """
    a = appearance or {}
    gender = (a.get("gender") or "").strip()
    age = (a.get("age") or "").strip() or "adult"
    # Lead with gender (a fixed, controlled attribute) so the portrait renders the intended gender;
    # fall back to an age-only lead when gender is absent.
    pieces = [f"a {gender}", f"{age}"] if gender else [f"a {age} person"]
    for key, suffix in (("build", ""), ("hair", " hair"), ("eyes", " eyes"), ("skin", " skin")):
        v = (a.get(key) or "").strip()
        if v:
            pieces.append(f"{v}{suffix}")
    signature = (a.get("signature") or "").strip()
    if signature:
        pieces.append(f"wearing {signature}")
    accent = (a.get("accent_color") or "").strip()
    if accent:
        pieces.append(f"accent color {accent}")
    feats = ", ".join(pieces)
    mod = _EMOTION_MOD.get(emotion, _EMOTION_MOD["neutral"])
    char = _style(style)["char"]
    return (f"{feats}. {mod}. {char}, bust portrait chest up facing viewer, "
            "simple gradient background, no text no letters no watermark")


def poster_prompt(title: str, logline: str, cast_descs: list[str], style: str = "webtoon") -> str:
    """Compose the show poster in the chosen art style, depicting the real cast members."""
    cast = "; ".join(cast_descs[:4])
    char = _style(style)["char"]
    return f"{title}. {logline}. featuring {cast}. {char}, {POSTER_FRAMING}"

_tok = {"v": None, "t": 0}


def _sa_token() -> str | None:
    """Mint an access token from a service-account key in GCP_SA_KEY (inline JSON).

    This is the hosted path: containers have no gcloud, so credentials arrive as an env secret. Returns
    None if no key is set or the google-auth library is unavailable, so the caller falls back to gcloud.
    """
    raw = os.getenv("GCP_SA_KEY")
    if not raw:
        return None
    # The value may be raw JSON or base64-encoded JSON (easier to pass as a secret).
    if not raw.lstrip().startswith("{"):
        try:
            raw = base64.b64decode(raw).decode()
        except Exception:
            return None
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        creds = service_account.Credentials.from_service_account_info(
            json.loads(raw), scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(Request())
        return creds.token
    except Exception:
        return None


def _token():
    if _tok["v"] and time.time() - _tok["t"] < 3000:
        return _tok["v"]
    # Hosted: a service-account key in the environment. Local dev: gcloud.
    tok = _sa_token()
    if not tok:
        out = subprocess.run("gcloud auth print-access-token", shell=True, capture_output=True, text=True)
        tok = out.stdout.strip()
    if not tok:
        raise RuntimeError("no gcloud token")
    _tok["v"], _tok["t"] = tok, time.time()
    return tok


def _request(prompt: str, aspect: str, seed=None) -> bytes | None:
    """One HTTP attempt. Returns the decoded image bytes, or None if the response has no prediction.
    Raises on transport/HTTP/parameter errors so the caller can decide whether to retry."""
    params = {"sampleCount": 1, "aspectRatio": aspect, "negativePrompt": NEGATIVE_PROMPT}
    if seed is not None:
        # Imagen only honors a fixed seed when the watermark is disabled.
        params["seed"] = int(seed)
        params["addWatermark"] = False
    body = {"instances": [{"prompt": prompt}], "parameters": params}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {_token()}"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = json.load(r)
    preds = data.get("predictions", [])
    return base64.b64decode(preds[0]["bytesBase64Encoded"]) if preds else None


def _gen(prompt: str, aspect: str, seed=None) -> bytes | None:
    # First attempt: identity-locked when a seed is supplied.
    try:
        out = _request(prompt, aspect, seed)
        if out is not None:
            return out
    except Exception:
        pass
    # If the seeded attempt failed (the model may reject the seed parameter), retry once
    # without the seed so art still generates instead of silently becoming a placeholder.
    if seed is None:
        return None
    try:
        return _request(prompt, aspect, None)
    except Exception:
        return None


def portrait(description: str, emotion: str = "neutral") -> bytes | None:
    """A character bust portrait in a given expression. Square (1:1)."""
    return _gen(expression_prompt(description, emotion), "1:1")


def character_image(appearance: dict, emotion: str, seed: int | None = None,
                    style: str = "webtoon") -> bytes | None:
    """A bust portrait from a character's appearance spec, in the chosen art style. Reuse one seed
    across a character's five expressions so they read as the SAME person. Square (1:1)."""
    return _gen(character_prompt(appearance, emotion, style), "1:1", seed)


def poster(title: str, logline: str, cast_descs: list[str], style: str = "webtoon") -> bytes | None:
    """A vertical (9:16) show poster: glamorous ensemble key art in the chosen style, no text. Seedless."""
    return _gen(poster_prompt(title, logline, cast_descs, style), "9:16")


def place_prompt(desc: str, style: str = "webtoon") -> str:
    """Build a scene-background prompt from a location description + the chosen empty-place style."""
    place = _style(style)["place"]
    return (f"{desc}. {place}, empty location no people, vertical composition, "
            "no text no letters no watermark")


def place_image(desc: str, seed: int | None = None, style: str = "webtoon") -> bytes | None:
    """A vertical (9:16) BACKGROUND for a location (no people) in the chosen art style. Seeded for
    cross-visit consistency."""
    return _gen(place_prompt(desc, style), "9:16", seed)

"""Eyeball the webtoon art locally: writes one expression sheet + a poster to ./media/preview/.

Requires gcloud auth (Vertex Imagen). Graceful: missing auth -> no files, no crash.
"""
import pathlib
from src import art

OUT = pathlib.Path("media/preview")
OUT.mkdir(parents=True, exist_ok=True)

DESC = "Dmitri, a cold young heir in a dark tailored coat, sharp jaw, tired eyes"

for emo in art.EMOTIONS:
    img = art.portrait(DESC, emo)
    if img:
        (OUT / f"dmitri_{emo}.png").write_bytes(img)
        print("wrote", emo)

p = art.poster("Heir to Nothing", "A maid inherits an empire.", [DESC, "Vera, a scheming rival cousin"])
if p:
    (OUT / "poster.png").write_bytes(p)
    print("wrote poster")

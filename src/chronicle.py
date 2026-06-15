"""Render the end-of-year 'My Year in 12 Frames' chronicle card as HTML (screenshot-shaped)."""

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]

_STATUS_COLOR = {"close": "#2f9e44", "steady": "#1971c2", "distant": "#e8590c", "estranged": "#c92a2a"}


def render_card(chron: dict) -> str:
    title = chron.get("title", "Your Year")
    frames = chron.get("frames", [])
    rels = chron.get("relationships", [])

    frame_rows = ""
    for i, line in enumerate(frames[:12]):
        m = MONTHS[i] if i < 12 else ""
        frame_rows += (
            f"<div style='display:flex;gap:12px;padding:7px 0;border-bottom:1px solid #2a2a33;'>"
            f"<div style='width:78px;color:#8b8b9a;font-size:12px;text-transform:uppercase;letter-spacing:.06em;'>{m}</div>"
            f"<div style='flex:1;color:#e9e9ef;font-size:14px;line-height:1.45;'>{line}</div></div>"
        )

    rel_chips = ""
    for r in rels:
        col = _STATUS_COLOR.get(r.get("status", "steady"), "#1971c2")
        rel_chips += (
            f"<div style='margin:6px 0;'>"
            f"<span style='display:inline-block;min-width:70px;color:#e9e9ef;font-weight:600;font-size:13px;'>{r.get('name','')}</span>"
            f"<span style='color:{col};font-size:12px;text-transform:uppercase;letter-spacing:.05em;'>{r.get('status','')}</span>"
            f"<div style='color:#a9a9b8;font-size:12.5px;margin-top:1px;'>{r.get('line','')}</div></div>"
        )

    return f"""
    <div style="max-width:560px;margin:0 auto;background:linear-gradient(160deg,#16161d,#1d1d27);
                border:1px solid #2a2a33;border-radius:16px;padding:26px 28px;font-family:Georgia,serif;">
      <div style="color:#8b8b9a;font-size:11px;letter-spacing:.18em;text-transform:uppercase;">My Year in 12 Frames</div>
      <div style="color:#fff;font-size:25px;font-weight:700;margin:6px 0 16px;font-family:Georgia,serif;">{title}</div>
      {frame_rows}
      <div style="margin-top:18px;color:#8b8b9a;font-size:11px;letter-spacing:.14em;text-transform:uppercase;">Where you stand</div>
      <div style="margin-top:8px;">{rel_chips}</div>
      <div style="margin-top:16px;color:#6b6b78;font-size:11px;">Twelve Months · a life you authored · no two alike</div>
    </div>
    """

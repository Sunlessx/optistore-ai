"""Coloured boxes in the notebook, plain text everywhere else."""

import html

COLOURS = {
    "good": ("#1a7f37", "✅"),
    "bad": ("#c93c37", "❌"),
    "todo": ("#9a6700", "✏️"),
    "info": ("#0969da", "💾"),
}


def box(kind: str, title: str, body: str = "") -> None:
    colour, icon = COLOURS[kind]
    plain = f"{icon} {title}" + (f"\n{body}" if body else "")
    detail = (
        f'<div style="white-space:pre-wrap;font-family:monospace;font-size:0.92em;margin-top:4px">'
        f"{html.escape(body)}</div>"
        if body
        else ""
    )
    rich = (
        f'<div style="border-left:4px solid {colour};padding:6px 12px;margin:4px 0">'
        f"<b>{icon} {html.escape(title)}</b>{detail}</div>"
    )
    try:
        from IPython.display import display

        display({"text/plain": plain, "text/html": rich}, raw=True)
    except ImportError:
        print(plain)

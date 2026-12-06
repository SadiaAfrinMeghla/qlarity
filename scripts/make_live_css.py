"""Build frontend/assets/css/theme-live.css from theme-new.css: only the sidebar and the Projects page, for everyone.

The full new theme (theme-new.css) is a preview, on with ?theme=new. The live theme gives every visitor the parts of
it that are finished. Run this after changing theme-new.css, so the two stay the same:

    python scripts/make_live_css.py
    python scripts/make_live_css.py SRC OUT   (other paths)
"""

import re
import sys
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parent.parent / "frontend" / "assets" / "css"

# selectors (after ".theme-new ") that belong to the sidebar
SIDE = (".side", ".logo", ".lg-", ".mark", ".grp", ".nav", ".me", ".av", ".col ", ".app .lg-")
# selectors used on the Projects page; they are scoped to it
PAGE = (
    ".card", ".prow", ".btn", ".tip", ".badge", ".b-", ".tag", "input", "select", "textarea", ".tn-sel",
    "h1", "h2", "h3", "svg.lucide", ".eyebrow", ".pcount", ".seg", ".ptile", ".pname", ".pbar", ".pc", ".pl",
    ".pgrid", ".plist", ".empty", ".lnk", ".pview", ".prog-l",
)  # fmt: skip
# selectors for other pages, which keep their current look
OTHER = (
    ".kpi", ".qa", ".st", ".tab", ".js", ".j", ".next", ".nx", ".drop", ".fc", ".f1", ".f2", ".f3", ".checks",
    ".load", ".spin", ".modal", ".overlay", ".mf", ".toast", ".gate", ".top", ".crumb", ".icon-btn", "body", "code",
    "th", "td", "tbody", "tr", ".chip", ".dot", ".bar", ".ki",
)  # fmt: skip
PROJECTS = ".theme-live .pg-projects .content "

HEAD = """/* LIVE THEME: the new look for the sidebar and the Projects page, for everyone.
   Made from theme-new.css by scripts/make_live_css.py, so the two stay the same; the rest of the app keeps its
   current look. html gets class "theme-live" unless the full new theme (?theme=new) is on.
   app.js adds pg-<page> to .app. */
.theme-live .side{font-family:var(--body)}
.theme-live .pg-projects .content{font-family:var(--body);font-size:14.5px;color:var(--ink)}
"""
NO_MOTION = (
    ".theme-live .side *,.theme-live .pg-projects .content,.theme-live .pg-projects .content *,"
    ".theme-live .tn-pop,.theme-live .tn-pop *{animation:none!important;transition:none!important}"
)
TAIL = f"""
/* People who turn off motion in their system settings get none of it */
@media(prefers-reduced-motion:reduce){{
  {NO_MOTION}
}}
"""


def blocks(text: str) -> list[tuple[str, str]]:
    """Top-level (prelude, body) pairs, matching braces."""
    found, i = [], 0
    while (j := text.find("{", i)) >= 0:
        depth, k = 1, j + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(text[k], 0)
            k += 1
        found.append((text[i:j].strip(), text[j + 1 : k - 1]))
        i = k
    return found


def scope(selector: str) -> str | None:
    """The live version of one theme-new selector, or None when it is not for the sidebar or the Projects page."""
    s = selector.strip()
    if s.startswith("html.theme-new"):
        return s.replace("html.theme-new", "html.theme-live")
    if not s.startswith(".theme-new "):
        return None
    rest = s[len(".theme-new ") :]
    if rest.startswith((".tn-pop", ".tn-opt")):  # the dropdown list is added to <body>
        return ".theme-live " + rest
    if rest.startswith(".still "):  # a redraw of the same page does not replay the entrance
        return ".theme-live .still.pg-projects " + rest[len(".still ") :]
    if rest.startswith(SIDE):
        return ".theme-live " + rest
    if rest.startswith(OTHER):
        return None
    if rest.startswith(".content>"):
        return ".theme-live .pg-projects " + rest
    if rest.startswith(PAGE):
        return PROJECTS + rest
    return None


def convert(text: str) -> str:
    rules = []
    for prelude, body in blocks(text):
        if prelude.startswith(("@keyframes", "@property")):
            rules.append(f"{prelude}{{{body}}}")
        elif prelude.startswith("@media"):
            inner = convert(body)
            if inner.strip():
                rules.append(f"{prelude}{{\n{inner}\n}}")
        else:
            selectors = [x for x in (scope(s) for s in prelude.split(",")) if x]
            if selectors:
                rules.append(f"{','.join(selectors)}{{{body.strip()}}}")
    return "\n".join(rules)


def main() -> None:
    src, out = CSS_DIR / "theme-new.css", CSS_DIR / "theme-live.css"
    if len(sys.argv) > 2:
        src, out = sys.argv[1], sys.argv[2]
    css = re.sub(r"/\*.*?\*/", "", Path(src).read_text(encoding="utf-8"), flags=re.S)
    live = convert(css)
    Path(out).write_text(HEAD + live + "\n" + TAIL, encoding="utf-8")
    print(f"{out}: {live.count('{')} rules")


if __name__ == "__main__":
    main()

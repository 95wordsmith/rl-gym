"""Write the handbook the web application shows, from the chapters in docs/handbook.

    uv run python scripts/gen_web_handbook.py            write apps/web/src/content/handbook.json
    uv run python scripts/gen_web_handbook.py --check    exit 1 when that file is out of date

There is one handbook. In the application it has the same chapters, without the parts about installing, operating
and programming the platform itself. Marks in the chapters decide that; none of them is visible on GitHub:

    <!-- ui:skip -->                 everything up to <!-- /ui:skip --> is left out in the application; the two
    ...                              marks stand on lines of their own, or within or at the end of a line
    <!-- /ui:skip -->

    <!-- ui:only                     the text inside the comment is shown in the application only
    ...
    -->

    <!-- ui:summary ... -->          what the application says about the chapter in its table of contents, where
                                     the line in README.md would not fit

Links between chapters become links between pages, and a link to a gym's reference page leads to the gym itself.
A link that would lead nowhere, a chapter called by its number and a command for a terminal are errors: a reader in
the browser could do nothing with them.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "docs" / "handbook"
TARGET = REPO / "apps" / "web" / "src" / "content" / "handbook.json"

#: The chapters in reading order, under the headings of the navigation.
GROUPS: list[tuple[str, list[str]]] = [
    ("Start here", ["01-what-is-this", "02-getting-started"]),
    ("The practice world", ["03-gyms", "04-databases", "05-tools"]),
    ("Models", ["06-models", "07-chat"]),
    ("Tasks", ["08-tasks", "09-verifiers", "10-task-reviews"]),
    ("Results", ["11-runs", "12-batches-and-analytics"]),
    ("Training data", ["18-training-data"]),
    ("Client work", ["19-projects"]),
    ("Running the place", ["13-building-a-gym", "14-admin-and-settings", "15-security"]),
    ("Look it up", ["17-troubleshooting", "glossary"]),
]
#: Not part of the application's handbook.
LEFT_OUT = {"16-command-line", "README"}

SKIP = re.compile(r"^[ \t]*<!-- ui:skip -->[ \t]*\n.*?^[ \t]*<!-- /ui:skip -->[ \t]*\n?", re.S | re.M)
SKIP_INLINE = re.compile(r"<!-- ui:skip -->.*?<!-- /ui:skip -->", re.S)
ONLY = re.compile(r"^[ \t]*<!-- ui:only[ \t]*\n(.*?)^[ \t]*-->[ \t]*\n?", re.S | re.M)
SUMMARY = re.compile(r"^<!-- ui:summary (.+?) -->\n", re.M)
COMMENT = re.compile(r"<!--.*?-->\n?", re.S)
#: The line under the title and the last line of a chapter lead to its neighbours. The application has buttons for it.
NAVIGATION = re.compile(r"^(?:\[← |Next: \[)[^\n]*\n", re.M)
FENCE = re.compile(r"^([ \t]*)(```|~~~).*?^\1\2[ \t]*$", re.S | re.M)
LINK = re.compile(r"\[((?:`[^`]*`|[^\[\]])+)\]\(([^)\s]+)\)")
#: Signs that a passage is about operating the platform and not about using it.
OPERATING = re.compile(r"uv run|docker|\bnpm\b|\.env\b|scripts/|PowerShell|localhost|\bcompose\b", re.I)


class HandbookError(Exception):
    pass


def slug_of(stem: str) -> str:
    return re.sub(r"^\d+-", "", stem)


def anchor(heading: str) -> str:
    """The address of a heading, as GitHub and ``lib/markdown.ts`` form it."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading.strip().lower()).replace("`", "").replace("*", "")
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text))


def for_the_application(text: str, name: str) -> str:
    """Apply the marks and drop all other comments."""
    text = text.replace("\r\n", "\n")
    if swallowed := re.search(r"^[ \t]*<!-- /?ui:skip -->[ \t]*\S.*$", text, re.M):
        raise HandbookError(f"{name}: GitHub would not format a line that begins with a mark: {swallowed[0][:110]}")
    text = SKIP_INLINE.sub("", SKIP.sub("", text))
    text = ONLY.sub(lambda match: match[1], text)
    for mark in ("ui:skip", "ui:only"):
        if mark in text:
            raise HandbookError(f"{name}: a {mark} mark is not closed, or not where it may stand")
    text = NAVIGATION.sub("", COMMENT.sub("", text + "\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def split_title(text: str, name: str) -> tuple[str, str]:
    match = re.match(r"# (?:\d+\. )?(.+)\n", text)
    if match is None:
        raise HandbookError(f"{name}: the chapter does not begin with its title")
    return match[1].strip(), text[match.end() :].lstrip("\n")


def headings(text: str) -> set[str]:
    return {anchor(match[1]) for match in re.finditer(r"^#{1,6} (.+?)\s*$", FENCE.sub("", text), re.M)}


def summaries() -> dict[str, str]:
    """What each chapter covers: from the chapter itself, else from the table of contents of the handbook."""
    contents = (SOURCE / "README.md").read_text(encoding="utf-8")
    found = dict(re.findall(r"^\|[^|]*\| \[[^\]]+\]\(([\w-]+)\.md\) \| (.+?) \|$", contents, re.M))
    for path in SOURCE.glob("*.md"):
        if own := SUMMARY.search(path.read_text(encoding="utf-8")):
            found[path.stem] = own[1]
    return found


def build() -> dict[str, Any]:
    stems = [stem for _, chapters in GROUPS for stem in chapters]
    known = {path.stem for path in SOURCE.glob("*.md")}
    if missing := sorted(known - set(stems) - LEFT_OUT):
        raise HandbookError(f"not assigned to a heading of the navigation: {', '.join(missing)}")
    about = summaries()
    titles: dict[str, str] = {}
    bodies: dict[str, str] = {}
    for stem in [*stems, "README"]:
        text = for_the_application((SOURCE / f"{stem}.md").read_text(encoding="utf-8"), stem)
        titles[stem], bodies[stem] = split_title(text, stem)
    anchors = {stem: headings(body) for stem, body in bodies.items()}
    problems: list[str] = []

    def rewrite(stem: str) -> str:
        def link(match: re.Match[str]) -> str:
            label, target = match[1], match[2]
            if re.match(r"https?://|/", target):
                return match[0]
            path, _, fragment = target.partition("#")
            if not path:
                other = stem
            elif gym := re.fullmatch(r"gyms/([\w-]+)\.md", path):
                return f"[{label}](/gyms{'' if gym[1] == 'README' else '/' + gym[1]})"
            else:
                other = path.removesuffix(".md")
            if other not in bodies:
                problems.append(f"{stem}: the link [{label}]({target}) leads out of the application's handbook")
                return label
            if fragment and fragment not in anchors[other]:
                problems.append(f"{stem}: the link [{label}]({target}) leads to a heading the application does not show")
            # Numbers are for the files; the application shows titles.
            if re.fullmatch(r"(?:[Cc]hapter )?\d+", label):
                label = titles[other]
            label = re.sub(r"^\d+\. ", "", label)
            address = "" if not path else "/handbook" if other == "README" else f"/handbook/{slug_of(other)}"
            return f"[{label}]({address}{'#' + fragment if fragment else ''})"

        # Code is shown as it is; links are only looked for outside of it.
        out, last = [], 0
        body = bodies[stem]
        for block in FENCE.finditer(body):
            out += [LINK.sub(link, body[last : block.start()]), block[0]]
            last = block.end()
        out.append(LINK.sub(link, body[last:]))
        text = "".join(out)
        for number, line in enumerate(text.splitlines(), 1):
            if sign := OPERATING.search(line):
                problems.append(f"{stem}, line {number} of the application's version: “{sign[0]}” is about operating the platform: {line.strip()[:110]}")
            if re.search(r"\bchapter \d", line, re.I):
                problems.append(f"{stem}, line {number} of the application's version: a chapter is called by its number: {line.strip()[:110]}")
        return text

    groups = []
    for title, chapters in GROUPS:
        entries = []
        for stem in chapters:
            if stem not in about:
                problems.append(f"{stem}: missing in the table “All chapters” of README.md")
            entries.append({"slug": slug_of(stem), "title": titles[stem], "summary": re.sub(r"[*`]", "", about.get(stem, "")), "source": rewrite(stem)})
        groups.append({"title": title, "chapters": entries})
    start = {"title": titles["README"], "source": rewrite("README")}
    if problems:
        raise HandbookError("\n".join(problems))
    return {"note": "Generated by scripts/gen_web_handbook.py from docs/handbook. Do not edit.", "start": start, "groups": groups}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when the file is out of date, and change nothing")
    options = parser.parse_args(argv)
    try:
        content = json.dumps(build(), ensure_ascii=False, indent=1) + "\n"
    except HandbookError as exc:
        print(exc, file=sys.stderr)
        return 1
    name = TARGET.relative_to(REPO).as_posix()
    if options.check:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != content:
            print(f"{name} is out of date. Run: uv run python scripts/gen_web_handbook.py", file=sys.stderr)
            return 1
        print(f"{name} is up to date")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {name} ({len(content) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

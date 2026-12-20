#!/usr/bin/env python3
"""Checks docs against the repo with no model in the loop: paths named in docs exist, User
Guide pages name their code, API stubs match the packages. A pass means paths match, not that
what the docs say is right.

With --style it lists instead the sentences of more than 20 words in the User Guide pages that
follow the short-sentence style (`user_guide_style = "ste100"` in parallax.toml, minus the pages
under `style_pending`). That list is a report for a person or for parallax:dive, not a check."""
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

PARALLAX = Path(__file__).resolve().parents[1]
REPO = PARALLAX.parents[1]
PAGES = PARALLAX / "pages"
NOT_SOURCE = {"site-packages", "node_modules", "venv", "__pycache__"}
KNOWN_EXTENSIONS = {".py", ".md", ".toml", ".yml", ".yaml", ".json", ".sh", ".txt", ".js", ".ts",
                    ".rs", ".go", ".c", ".h", ".cpp", ".ini", ".cfg", ".html", ".css"}
NOT_A_PATH = re.compile(r"[\s<>*{}$]|://")
EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9]*$")
CODE_LINE = re.compile(r"^Code:\s+(.*)$")
INLINE = re.compile(r"`([^`\n]+)`")


def load_config():
    try:
        with (PARALLAX / "parallax.toml").open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        sys.exit(print(f"parallax.toml: cannot read it: {e}") or 1)


def is_ignored_dir(path):
    return any(part.startswith(".") or part in NOT_SOURCE for part in path.parts)


def git_files():
    """The files a clean clone would hold: tracked, or new and not ignored. None outside git.
    A file only git-ignored folders hold (a built corpus, a cache) is not among them, so the
    check says the same in a working copy and in CI."""
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    files = {p for p in out.stdout.split("\0") if p}
    return files | {parent.as_posix() for p in files for parent in Path(p).parents} - {"."}


KNOWN = git_files()


def exists(path):
    """On disk, and in git's view of the repository when there is one."""
    if not path.exists():
        return False
    rel = os.path.relpath(path, REPO)
    return KNOWN is None or rel == "." or rel.startswith("..") or Path(rel).as_posix() in KNOWN


def repo_filenames():
    """The names a bare file name in a page may refer to."""
    if KNOWN is not None:
        return {Path(p).name for p in KNOWN}
    return {p.name for p in REPO.rglob("*") if not is_ignored_dir(p.relative_to(REPO))}


def looks_like_path(token):
    """A known extension makes it a path; otherwise only a real top-level entry does, so
    `nowhere/b` stays prose."""
    if NOT_A_PATH.search(token) or token.startswith(("/", "..", "~")):
        return False
    if Path(token).suffix in KNOWN_EXTENSIONS:
        return True
    return "/" in token and (REPO / token.removeprefix("./").split("/")[0]).exists()


def path_exists(token, roots, names):
    return ("/" not in token and token in names) or any(exists(root / token) for root in roots)


def page_lines(page):
    fenced = False
    for number, line in enumerate(page.read_text().splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            yield number, line


def check_page(page, rel, require_code_line, names):
    problems, has_code_line = [], False
    for number, line in page_lines(page):
        code_line = CODE_LINE.match(line)
        if code_line:
            has_code_line = True
            tokens = [t.strip(" `") for t in code_line.group(1).split(",")]
            problems += [f"{rel}:{number}: missing path {t}" for t in tokens if not exists(REPO / t)]
            continue
        problems += [f"{rel}:{number}: missing path {t}" for t in INLINE.findall(line)
                     if looks_like_path(t) and not path_exists(t, (REPO, PAGES, page.parent), names)]
    if require_code_line and not has_code_line:
        problems.append(f"{rel}:1: User Guide page has no Code: line")
    return problems


MAX_WORDS = 20
NOT_PROSE = re.compile(r"^\s*(\||#|<|!!!|\?\?\?|Code:|---|===|:::|\[\^)")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[`*_]*[A-Z0-9])")


def paragraphs(page):
    """(line number, text) of each prose paragraph or list item, outside code fences, tables and HTML."""
    start, parts = None, []
    for number, line in list(page_lines(page)) + [(None, "")]:
        text = line.strip()
        item = re.match(r"([-*+]|\d+[.)])\s+", text)
        if not text or NOT_PROSE.match(line) or item:
            if parts:
                yield start, " ".join(parts)
            start, parts = None, []
            if not item:
                continue
            text = text[item.end():]
        if start is None:
            start = number
        parts.append(text)


def long_sentences(page, rel):
    found = []
    for number, text in paragraphs(page):
        text = re.sub(r"`[^`]*`", "code", text)                 # a quoted name is one word
        text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # a link reads as its text
        for sentence in SENTENCE_END.split(text):
            words = [w for w in sentence.split() if re.search(r"\w", w)]
            if len(words) > MAX_WORDS:
                found.append(f"{rel}:{number}: {len(words)} words: {' '.join(words[:8])} ...")
    return found


def check_style(cfg):
    if cfg.get("user_guide_style") != "ste100":
        return ["parallax.toml: user_guide_style is not \"ste100\": no page claims the short-sentence style"]
    pending = set(cfg.get("style_pending", []))
    found = []
    for page in sorted((PAGES / "user-guide").rglob("*.md")):
        if page.relative_to(PAGES).as_posix() not in pending:
            found += long_sentences(page, page.relative_to(REPO))
    return found


def packages(root):
    return {".".join(p.parent.relative_to(root).parts): p.parent for p in root.rglob("__init__.py")
            if not is_ignored_dir(p.parent.relative_to(root))}


def check_api_stubs(cfg):
    api = PAGES / "api"
    if not api.is_dir():
        return []
    problems, found = [], {}
    for source in cfg.get("source_roots", []):
        found.update({name: (path, api / path.relative_to(REPO / source) / "index.md")
                      for name, path in packages(REPO / source).items()})
    for name, (path, stub) in found.items():
        if not stub.is_file():
            problems.append(f"{stub.relative_to(REPO)}: missing API stub for {name}")
            continue
        text = stub.read_text()
        wanted = [name] + [f"{name}.{m.stem}" for m in path.glob("*.py") if m.name != "__init__.py"]
        problems += [f"{stub.relative_to(REPO)}: stub skips {w}" for w in wanted if f"::: {w}\n" not in text]
    stubs = {stub for _, stub in found.values()}
    nav = (PARALLAX / "mkdocs.yml").read_text()
    for stub in api.rglob("*.md"):
        rel = stub.relative_to(PAGES)
        if stub not in stubs:
            problems.append(f"{rel}: stub for a package that no longer exists")
        if str(rel) not in nav:
            problems.append(f"{rel}: not in the mkdocs nav")
    return problems


def main():
    cfg = load_config()
    if "--style" in sys.argv[1:]:
        found = check_style(cfg)
        print("\n".join(found) or "style report: no sentence over 20 words")
        return 1 if found else 0
    guide = PAGES / "user-guide"
    names = repo_filenames()
    problems = []
    for page in sorted(PAGES.rglob("*.md")):
        rel = page.relative_to(REPO)
        needs_code = page.is_relative_to(guide) and page.name != "index.md"
        problems += check_page(page, rel, needs_code, names)
    problems += check_api_stubs(cfg)
    print("\n".join(problems) or "docs check passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

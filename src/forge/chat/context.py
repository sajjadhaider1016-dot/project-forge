"""Pick the parts of a repository that are relevant to a question.

Retrieval is lexical and local: no embeddings, no network. Each file is scored by how
often the question's words appear in its path and content (rarer words count more),
and the best files are included whole when small or as numbered excerpts when large.
Every excerpt is passed through secret redaction, and sensitive files are never read.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from forge.paths import read_text_capped, relpath, walk_files
from forge.redaction import redact_text
from forge.secrets import SENSITIVE_FILENAMES, SKIP_SUFFIXES

MAX_FILE_BYTES = 512 * 1024
WHOLE_FILE_CHARS = 12_000
WINDOW_LINES = 25
DEFAULT_BUDGET_CHARS = 60_000
DOC_SUFFIXES = {".md", ".rst", ".txt", ".adoc"}

EXTRA_SKIP_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    ".mp4",
    ".mp3",
    ".wav",
    ".mov",
    ".webp",
    ".bmp",
    ".tar",
    ".tgz",
    ".7z",
    ".rar",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".class",
    ".jar",
    ".pyc",
    ".bundle",
    ".db",
    ".sqlite",
    ".bin",
    ".min.js",
    ".map",
}
SKIP_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock", "uv.lock"}

STOPWORDS = frozenset(
    """a an and are as at be but by can could do does did for from has have how i if in into is it its
    me my of on or our please should so tell than that the their them then there these this those to
    was we what when where which who why will with would you your about any all also code file files
    project repo repository explain want need does""".split()
)

_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d{3,}")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def is_sensitive(rel: str) -> bool:
    """Files that may hold credentials are never read for chat context."""
    name = Path(rel).name.lower()
    if name in SENSITIVE_FILENAMES or name in SKIP_NAMES:
        return True
    if name.startswith(".env") and name not in {".env.example", ".env.sample", ".env.template", ".env.dist"}:
        return True
    lowered = rel.lower()
    if any(lowered.endswith(s) for s in SKIP_SUFFIXES | EXTRA_SKIP_SUFFIXES):
        return True
    return name.startswith("id_") and "." not in name  # ssh keys such as id_rsa


def terms(text: str) -> list[str]:
    """Lower-case search terms; camelCase and snake_case words are also split into parts."""
    out: list[str] = []
    for word in _WORD.findall(text):
        low = word.lower()
        if len(low) >= 3 and low not in STOPWORDS:
            out.append(low)
        parts = [p.lower() for chunk in word.split("_") for p in _CAMEL.split(chunk)]
        if len(parts) > 1:
            out.extend(p for p in parts if len(p) >= 3 and p not in STOPWORDS)
    return out


@dataclass
class Snippet:
    path: str
    text: str
    whole: bool
    score: float

    def render(self) -> str:
        label = "whole file" if self.whole else "excerpts"
        return f'<file path="{self.path}" view="{label}">\n{self.text}\n</file>'


@dataclass
class Selection:
    snippets: list[Snippet] = field(default_factory=list)
    redactions: int = 0

    @property
    def chars(self) -> int:
        return sum(len(s.text) for s in self.snippets)

    @property
    def paths(self) -> list[str]:
        return [s.path for s in self.snippets]

    def render(self) -> str:
        return "\n\n".join(s.render() for s in self.snippets)


def _numbered(lines: list[str], start: int, end: int) -> str:
    width = len(str(end))
    return "\n".join(f"{i + 1:>{width}}| {lines[i]}" for i in range(start, end))


class RepoIndex:
    """A read-only index of a repository's text files."""

    def __init__(self, root: Path, max_files: int = 20000) -> None:
        self.root = root
        files, self.truncated = walk_files(root, max_files=max_files)
        self.paths: dict[str, Path] = {}
        self.skipped_sensitive: list[str] = []
        for f in files:
            rel = relpath(f, root)
            if is_sensitive(rel):
                self.skipped_sensitive.append(rel)
                continue
            self.paths[rel] = f
        self._text: dict[str, str | None] = {}
        self._tf: dict[str, Counter[str]] = {}
        self._df: Counter[str] | None = None

    # -- file access ------------------------------------------------------------------

    def text(self, rel: str) -> str | None:
        if rel not in self._text:
            path = self.paths.get(rel)
            content = None
            if path is not None:
                try:
                    if path.stat().st_size <= MAX_FILE_BYTES:
                        content, _note = read_text_capped(path, MAX_FILE_BYTES)
                except OSError:
                    content = None
            self._text[rel] = content
        return self._text[rel]

    def resolve(self, name: str) -> str | None:
        """Map a user-typed path (any slash style, or a unique file name) to an indexed path."""
        norm = name.strip().strip("\"'").replace("\\", "/").lstrip("./")
        if norm in self.paths:
            return norm
        matches = [p for p in self.paths if p.endswith("/" + norm)]
        return matches[0] if len(matches) == 1 else None

    def _ensure_index(self) -> Counter[str]:
        if self._df is None:
            df: Counter[str] = Counter()
            for rel in self.paths:
                body = self.text(rel)
                tf = Counter(terms(rel)) + Counter(terms(body or ""))
                self._tf[rel] = tf
                df.update(tf.keys())
            self._df = df
        return self._df

    # -- overview ---------------------------------------------------------------------

    def tree(self, limit: int = 300) -> str:
        names = sorted(self.paths)
        shown = names[:limit]
        more = f"\n... and {len(names) - limit} more files" if len(names) > limit else ""
        return "\n".join(shown) + more

    # -- retrieval --------------------------------------------------------------------

    def rank(self, query: str) -> list[tuple[str, float]]:
        q = Counter(terms(query))
        if not q:
            return []
        df = self._ensure_index()
        n = max(len(self.paths), 1)
        scores: list[tuple[str, float]] = []
        for rel, tf in self._tf.items():
            path_terms = set(terms(rel))
            score = 0.0
            for term, qcount in q.items():
                if term not in tf:
                    continue
                idf = math.log(1 + n / (1 + df[term]))
                score += qcount * idf * (1 + math.log(tf[term]))
                if term in path_terms:
                    score += 3 * idf
            if score > 0:
                if Path(rel).suffix.lower() in DOC_SUFFIXES:
                    score *= 0.8  # on equal evidence, prefer the code over prose about it
                scores.append((rel, score))
        scores.sort(key=lambda x: (-x[1], x[0]))
        return scores

    def excerpt(self, rel: str, query: str) -> tuple[str, bool] | None:
        body = self.text(rel)
        if body is None:
            return None
        lines = body.splitlines()
        if len(body) <= WHOLE_FILE_CHARS:
            return _numbered(lines, 0, len(lines)), True
        wanted = set(terms(query))
        hits = [i for i, line in enumerate(lines) if wanted & set(terms(line))]
        if not hits:
            return _numbered(lines, 0, min(len(lines), 2 * WINDOW_LINES)), False
        windows: list[list[int]] = []
        for i in hits:
            lo, hi = max(0, i - WINDOW_LINES // 2), min(len(lines), i + WINDOW_LINES // 2 + 1)
            if windows and lo <= windows[-1][1]:
                windows[-1][1] = max(windows[-1][1], hi)
            else:
                windows.append([lo, hi])
        parts: list[str] = []
        total = 0
        for lo, hi in windows:
            chunk = _numbered(lines, lo, hi)
            if total + len(chunk) > WHOLE_FILE_CHARS:
                break
            parts.append(chunk)
            total += len(chunk)
        return "\n...\n".join(parts), False

    def select(
        self, query: str, budget_chars: int = DEFAULT_BUDGET_CHARS, pinned: list[str] | None = None
    ) -> Selection:
        """Choose files for a question: pinned files first, then the best-ranked ones."""
        sel = Selection()
        seen: set[str] = set()

        def add(rel: str, score: float, force: bool = False) -> bool:
            if rel in seen:
                return True
            got = self.excerpt(rel, query)
            if got is None:
                return True
            text, whole = got
            text, n = redact_text(text)
            if not force and sel.chars + len(text) > budget_chars:
                return False
            seen.add(rel)
            sel.redactions += n
            sel.snippets.append(Snippet(rel, text, whole, score))
            return True

        for rel in pinned or []:
            add(rel, float("inf"), force=True)
        ranked = self.rank(query)
        if not ranked:
            ranked = [(r, 0.0) for r in self._fallback_files()]
        misses = 0
        for rel, score in ranked[:40]:
            if not add(rel, score):
                misses += 1
                if misses >= 5:
                    break
        return sel

    def _fallback_files(self) -> list[str]:
        """When the question names nothing in the code, show the project's front door."""
        preferred = ("README.md", "README.rst", "README", "pyproject.toml", "package.json", "Cargo.toml", "go.mod")
        return [p for p in preferred if p in self.paths]

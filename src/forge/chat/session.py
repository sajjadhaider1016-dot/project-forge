"""A conversation about one repository."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.chat.context import DEFAULT_BUDGET_CHARS, RepoIndex, Selection
from forge.chat.providers import Message, OnText, Provider, Reply
from forge.redaction import redact_text

MAX_HISTORY_TURNS = 8

INSTRUCTIONS = """You are Forge's code assistant. You answer questions about one software repository and help \
with it: explaining code, finding where things happen, debugging, reviewing, and suggesting changes.

How to answer:
- Base every statement about this repository on the files and evidence provided in the conversation. \
Cite them as path:line (for example src/app.py:42).
- The files shown are excerpts chosen by keyword search, not the whole repository. If what you need is \
not shown, say which file or symbol you would need to see and suggest the user run /add PATH.
- Keep "the code shows", "Forge's evidence shows" and "I expect / suggest" clearly separate. Never claim \
that tests pass, that a build works or that a bug is fixed unless the evidence below shows it.
- When suggesting a code change, show it as a small diff or a complete replacement of the relevant function.
- Values shown as [REDACTED] were secrets removed before sending; do not guess them.
- Be direct and concise. General programming questions that are not about this repository are fine to answer too."""


def overview(root: Path, index: RepoIndex) -> str:
    """A short, stable description of the repository: stack, entry points, layout."""
    from forge.inspect.repo import inventory

    lines = [f"Repository: {root.name}"]
    try:
        inv: dict[str, Any] = inventory(root)
    except OSError:
        inv = {}
    langs = inv.get("languages") or []
    if langs:
        lines.append("Languages: " + ", ".join(str(x.get("name", x)) if isinstance(x, dict) else str(x) for x in langs))
    fws = inv.get("frameworks") or []
    if fws:
        lines.append("Frameworks: " + ", ".join(str(x.get("name", x)) if isinstance(x, dict) else str(x) for x in fws))
    for ep in (inv.get("entry_points") or [])[:15]:
        lines.append(f"Entry point: {ep.get('path', '')} ({ep.get('reason', '')})")
    if inv.get("test_locations"):
        lines.append("Tests in: " + ", ".join(inv["test_locations"]))
    if inv.get("manifests"):
        lines.append("Manifests: " + ", ".join(m["path"] for m in inv["manifests"]))
    lines.append(f"\nFiles ({len(index.paths)} readable; secrets files are never read):")
    lines.append(index.tree())
    return "\n".join(lines)


def evidence_summary(paths: list[Path]) -> tuple[str, list[str]]:
    """Render Forge evidence files as text. Returns (text, problems)."""
    from forge.evidence.record import EvidenceLoadError, load_evidence
    from forge.evidence.report import render_text

    files: list[Path] = []
    for p in paths:
        files += sorted(p.glob("*.json")) if p.is_dir() else [p]
    records, problems = [], []
    for f in files:
        try:
            records.append(load_evidence(f))
        except (EvidenceLoadError, OSError) as exc:
            problems.append(f"{f}: {exc}")
    if not records:
        return "", problems
    return redact_text(render_text(records))[0], problems


@dataclass
class Turn:
    question: str
    reply: Reply
    selection: Selection


@dataclass
class ChatSession:
    root: Path
    provider: Provider | None
    budget_chars: int = DEFAULT_BUDGET_CHARS
    evidence_text: str = ""
    pinned: list[str] = field(default_factory=list)
    history: list[Message] = field(default_factory=list)
    index: RepoIndex = field(init=False)
    _overview: str = field(init=False, default="")

    def __post_init__(self) -> None:
        self.index = RepoIndex(self.root)

    @property
    def system(self) -> str:
        if not self._overview:
            self._overview = overview(self.root, self.index)
        parts = [INSTRUCTIONS, "<repository_overview>\n" + self._overview + "\n</repository_overview>"]
        if self.evidence_text:
            parts.append(
                "<forge_evidence>\nResults recorded by Forge (commands it actually ran and checks it made):\n"
                + self.evidence_text
                + "\n</forge_evidence>"
            )
        return "\n\n".join(parts)

    def pin(self, name: str) -> str | None:
        rel = self.index.resolve(name)
        if rel and rel not in self.pinned:
            self.pinned.append(rel)
        return rel

    def unpin(self, name: str) -> str | None:
        rel = self.index.resolve(name) or name
        if rel in self.pinned:
            self.pinned.remove(rel)
            return rel
        return None

    def clear(self) -> None:
        self.history.clear()

    def prepare(self, question: str) -> tuple[Selection, str]:
        """Pick files for this question and build the user message that carries them."""
        # The previous question helps follow-ups such as "and where is it called?".
        prior = next((m["content"] for m in reversed(self.history) if m["role"] == "user"), "")
        query = question + "\n" + prior.split("<question>")[-1] if prior else question
        sel = self.index.select(query, self.budget_chars, self.pinned)
        content = (
            "<repository_files>\n" + sel.render() + "\n</repository_files>\n\n" if sel.snippets else ""
        ) + f"<question>\n{question}\n</question>"
        return sel, content

    def ask(self, question: str, on_text: OnText | None = None) -> Turn:
        if self.provider is None:
            raise RuntimeError("no provider configured")
        sel, content = self.prepare(question)
        # Earlier turns keep only the question text, so repeated file excerpts don't pile up.
        messages = [*self.history, {"role": "user", "content": content}]
        reply = self.provider.reply(self.system, messages, on_text)
        self.history += [
            {"role": "user", "content": f"<question>\n{question}\n</question>"},
            {"role": "assistant", "content": reply.text or "(no answer)"},
        ]
        excess = len(self.history) - 2 * MAX_HISTORY_TURNS
        if excess > 0:
            del self.history[:excess]
        return Turn(question, reply, sel)

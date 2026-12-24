"""Shared paths, label definitions and the AIDev title rule."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Order and wording copied from AIDev's published analysis/classify_pr.py.
# The order matters: the title rule takes the first type that matches.
TYPES = {
    "feat": "A new feature",
    "fix": "A bug fix",
    "docs": "Documentation only changes",
    "style": "Changes that do not affect the meaning of the code (white-space, formatting, etc)",
    "refactor": "A code change that neither fixes a bug nor adds a feature",
    "perf": "A code change that improves performance",
    "test": "Adding missing tests or correcting existing tests",
    "build": "Changes that affect the build system or external dependencies",
    "ci": "Changes to our CI configuration files and scripts",
    "chore": "Changes to the build process or auxiliary tools",
    "other": "Any other changes that do not fit the above categories",
    "revert": "Reverts a previous commit",
}
UNCLEAR = "unclear"
COARSE = {**{t: t for t in TYPES}, "build": "maintenance", "ci": "maintenance",
          "chore": "maintenance", UNCLEAR: UNCLEAR}

# AIDev's title rule, unchanged. It accepts any non-word character after the
# type word, so a plain sentence such as "Build a dashboard" is labelled "build".
AIDEV_RULE = {t: re.compile(rf"^{t}(\([^)]*\))?!?(?=\W|$)", re.I) for t in TYPES}
# A real Conventional Commits prefix has a colon: "fix:", "feat(ui)!:".
TRUE_PREFIX = re.compile(rf"^\s*({'|'.join(TYPES)})(\([^)]*\))?!?:\s*", re.I)

SOURCES = ("prefix", "bare_word", "llm")
RULE_REASON = "title provides conventional commit label"


def rule_label(title) -> str | None:
    if not isinstance(title, str) or not title:
        return None
    first = (title.splitlines() or [""])[0]
    for t, p in AIDEV_RULE.items():
        if p.match(first):
            return t
    return None


def label_source(title) -> str:
    """Which path of AIDev's published procedure gives this title its label."""
    if rule_label(title) is None:
        return "llm"
    return "prefix" if TRUE_PREFIX.match(title.splitlines()[0]) else "bare_word"


def load_config() -> dict:
    return json.loads((REPO / "config.json").read_text())


def parser(doc: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=doc)
    p.add_argument("--root", type=Path, required=True,
                   help="project folder on Drive; holds data/ and outputs/")
    return p


def dirs(root: Path) -> tuple[Path, Path]:
    data, out = root / "data", root / "outputs"
    data.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    return data, out

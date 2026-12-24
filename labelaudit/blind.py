"""Hide what would reveal the author group or AIDev's label."""
from __future__ import annotations
import re
from .common import TRUE_PREFIX

MASK = "[hidden]"
# Whole lines that tools add to a description.
_LINES = re.compile(
    r"^.*(generated (with|by)\b|co-authored-by|created by (devin|codex|copilot|cursor|claude)"
    r"|link to devin|requested by|devin\.ai|chatgpt\.com|claude\.ai|claude\.com|cursor\.com"
    r"|copilot coding agent|copilot-instructions).*$", re.I | re.M)
# "cursor" alone is an ordinary programming word, so only tool phrases are hidden.
_NAMES = re.compile(
    r"\b(openai codex|codex|devin(?:-ai(?:-integration)?)?|github copilot|copilot|claude code|claude"
    r"|cursor (?:agent|bot|background agent)|cursoragent)\b(\[bot\])?", re.I)


def blind_text(text) -> str:
    if not isinstance(text, str):
        return ""
    return _NAMES.sub(MASK, _LINES.sub(MASK, text))


def blind_title(title) -> str:
    if not isinstance(title, str):
        return ""
    return blind_text(TRUE_PREFIX.sub("", title, count=1)).strip()

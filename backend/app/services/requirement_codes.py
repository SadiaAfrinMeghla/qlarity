"""Stable requirement codes: keep a code when a requirement comes back, never reuse a retired one.

When the analysis runs again, the AI describes the document from scratch. This module recognises which new
requirements are the old ones (so REQ-004 stays REQ-004 and everything that refers to it stays correct),
gives brand-new ones a fresh code, and reports what was added, changed and removed.
"""

import re
from typing import Any

from ..models.project import Project
from ..models.requirement import Requirement

# A change to any of these is a real change to what the requirement says. Where it came from is not.
COMPARED_FIELDS = ("module", "title", "description", "type", "status")


def normalize(text: str) -> str:
    """Compare text ignoring case, spacing and punctuation, so small rewordings still match."""
    return " ".join(re.sub(r"[^\w\s]", " ", text).casefold().split())


def reserve_code(project: Project, taken: set[str]) -> str:
    """The next REQ code. The project's counter only goes up, so a retired code is never handed out again."""
    number = project.requirement_counter + 1
    while f"REQ-{number:03d}" in taken:
        number += 1
    project.requirement_counter = number
    return f"REQ-{number:03d}"


def match_requirements(old: list[Requirement], new: list[dict[str, Any]]) -> dict[int, Requirement]:
    """Pair each new requirement (by its position) with the old one it is. Each old one is used at most once.

    First by the sentence quoted from the document, which is the strongest sign, then by the title.
    """
    matches: dict[int, Requirement] = {}
    used: set[int] = set()
    for key in (lambda r: normalize(r.get("quote", "")), lambda r: normalize(r.get("title", ""))):
        for index, item in enumerate(new):
            if index in matches or not key(item):
                continue
            for candidate in old:
                if candidate.id in used:
                    continue
                if key(_as_dict(candidate)) == key(item):
                    matches[index] = candidate
                    used.add(candidate.id)
                    break
    return matches


def _as_dict(requirement: Requirement) -> dict[str, Any]:
    return {field: getattr(requirement, field) for field in (*COMPARED_FIELDS, "quote")}


def changed_fields(old: Requirement, new: dict[str, Any]) -> list[str]:
    return [field for field in COMPARED_FIELDS if normalize(str(getattr(old, field))) != normalize(str(new[field]))]


def assign_codes(
    project: Project,
    old: list[Requirement],
    taken: set[str],
    result: dict[str, Any],
    others: list[Requirement] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the result with final codes everywhere, and a summary of what changed.

    `old` is the AI requirements being replaced; `taken` holds codes that must not be used (the manual ones).
    `others` is AI requirements outside the analysis's scope (other features). A new requirement that is one of
    them keeps its code, so the same requirement is never added twice; the ones that do not come back are left
    alone, not reported as removed. `old` is matched first.
    """
    new = result["requirements"]
    matches = match_requirements([*old, *others], new)
    taken = set(taken) | {requirement.code for requirement in matches.values()}

    new_codes: dict[str, str] = {}
    added, changed, unchanged = [], [], 0
    for index, item in enumerate(new):
        if index in matches:
            code = matches[index].code
            fields = changed_fields(matches[index], item)
            if fields:
                changed.append({"code": code, "title": item["title"], "fields": fields})
            else:
                unchanged += 1
        else:
            code = reserve_code(project, taken)
            taken.add(code)
            added.append({"code": code, "title": item["title"]})
        new_codes[item["id"]] = code

    matched_ids = {requirement.id for requirement in matches.values()}
    removed = [{"code": r.code, "title": r.title} for r in old if r.id not in matched_ids]
    changes = {
        "first": not old and not others,
        "added": added,
        "changed": changed,
        "removed": removed,
        "unchanged": unchanged,
    }
    return _rename(result, new_codes), changes


def _rename(result: dict[str, Any], new_codes: dict[str, str]) -> dict[str, Any]:
    """Update every reference inside the result. "—" (the whole document) and unknown codes stay as they are."""

    def renamed(code: str) -> str:
        return new_codes.get(code, code)

    updated = {**result, "requirements": [{**r, "id": renamed(r["id"])} for r in result["requirements"]]}
    for key in ("missing", "vague", "conflicts", "edge_cases", "questions"):
        updated[key] = [{**item, "req": renamed(item["req"])} for item in result[key]]
    return updated

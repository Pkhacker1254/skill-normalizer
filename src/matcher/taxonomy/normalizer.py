"""Find skills in free text and map them to one standard name."""

import json
import re
from functools import lru_cache
from pathlib import Path

TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"

# A skill must not touch another "word" character on either side.
# On the right, a dot only blocks the match when a letter follows it. This way
# "Python." at the end of a sentence matches, but "node" in "node.js" does not.
LEFT_EDGE = r"(?<![A-Za-z0-9_+#.])"
RIGHT_EDGE = r"(?![A-Za-z0-9_+#]|\.[A-Za-z])"

# These skills are also normal English words or single letters.
# They need extra proof before we accept them (see _is_real_skill).
AMBIGUOUS = {"go", "r", "c", "excel", "express", "rust", "spark", "spring", "swift"}

# "Go to market", "Excel at ...": a normal verb, not a skill.
VERB_USE = re.compile(r"\s+(?:to|at|above|beyond|ahead|live)\b", re.IGNORECASE)
JOINED_BEFORE = re.compile(r"[-&'’]$")
JOINED_AFTER = re.compile(r"^[-&'’]\w")
LIST_BEFORE = re.compile(r"(?:^|[,;|/•(\[:\n])[ \t]*$")
LIST_AFTER = re.compile(r"^[ \t]*(?:[,;|/•)\]\n]|\.?\s*$)")


@lru_cache(maxsize=1)
def _load_matcher() -> tuple[dict, re.Pattern]:
    """Read the taxonomy once and build one regex from all aliases."""
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    lookup = {
        alias.lower(): canonical
        for canonical, aliases in taxonomy.items()
        for alias in aliases
    }
    # Longest first, so "react native" is tried before "react".
    ordered = sorted(lookup, key=len, reverse=True)
    # A space in an alias matches any whitespace, including a line break.
    options = "|".join(
        r"\s+".join(re.escape(word) for word in alias.split()) for alias in ordered
    )
    pattern = re.compile(f"{LEFT_EDGE}(?:{options}){RIGHT_EDGE}", re.IGNORECASE)
    return lookup, pattern


def _is_real_skill(match: re.Match) -> bool:
    """Decide if an ambiguous word such as "Go" is used as a skill."""
    before = match.string[: match.start()]
    after = match.string[match.end() :]
    if JOINED_BEFORE.search(before) or JOINED_AFTER.search(after):
        return False  # R&D, C-level, go-to-market
    if VERB_USE.match(after):
        return False  # Go to market, Excel at
    if match.group()[0].isupper():
        return True
    # Lowercase is accepted only as its own list item: "python, go, docker"
    return bool(LIST_BEFORE.search(before) and LIST_AFTER.search(after))


def extract_skills(text: str) -> dict:
    """Return the skills found in ``text``.

    canonical_skills: unique standard names, sorted A-Z.
    matched_aliases: unique raw text that matched, in order of appearance.
    """
    if not text:
        return {"canonical_skills": [], "matched_aliases": []}

    lookup, pattern = _load_matcher()
    canonical = set()
    matched = {}  # a dict keeps order and removes duplicates

    for match in pattern.finditer(text):
        alias = " ".join(match.group().lower().split())
        if alias in AMBIGUOUS and not _is_real_skill(match):
            continue
        canonical.add(lookup[alias])
        matched[match.group()] = None

    return {"canonical_skills": sorted(canonical), "matched_aliases": list(matched)}

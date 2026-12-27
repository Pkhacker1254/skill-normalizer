"""Tests for the skill normalizer."""

import json
from pathlib import Path

import pytest

from src.matcher.taxonomy.normalizer import extract_skills

TAXONOMY_PATH = Path(__file__).resolve().parents[1] / "data" / "taxonomy.json"


def skills(text):
    return extract_skills(text)["canonical_skills"]


# --- The example from the task -------------------------------------------

def test_resume_and_job_text_give_the_same_skills():
    resume = "NodeJS, Vue 3, C++, sklearn"
    job = "Node.js, Vue.js, C++, scikit-learn"
    assert skills(resume) == ["cpp", "nodejs", "scikit-learn", "vue"]
    assert skills(job) == skills(resume)


def test_google_sheets_and_good_leadership_is_not_go():
    assert "go" not in skills("Google Sheets & good leadership")


# --- Skills with punctuation ---------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("C++", ["cpp"]),
        ("C#", ["csharp"]),
        (".NET", ["dotnet"]),
        ("Node.js", ["nodejs"]),
        ("CI/CD", ["ci-cd"]),
        ("C, C++ and C#", ["c", "cpp", "csharp"]),
        ("C/C++", ["c", "cpp"]),
    ],
)
def test_punctuation_skills(text, expected):
    assert skills(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("I know Python.", ["python"]),
        ("I write C++.", ["cpp"]),
        ("We use Node.js.", ["nodejs"]),
        ("(Docker), [AWS]; Redis!", ["aws", "docker", "redis"]),
    ],
)
def test_skill_next_to_sentence_punctuation(text, expected):
    assert skills(text) == expected


def test_version_number_after_skill():
    assert skills("Python3.11 and Java 17") == ["java", "python"]


# --- Output format -------------------------------------------------------

def test_duplicates_and_aliases_collapse_to_one_skill():
    result = extract_skills("Python, python3, PYTHON, Python")
    assert result["canonical_skills"] == ["python"]
    assert result["matched_aliases"] == ["Python", "python3", "PYTHON"]


def test_canonical_skills_are_sorted():
    assert skills("Redis, Docker, AWS") == ["aws", "docker", "redis"]


def test_matched_aliases_keep_the_original_text():
    assert extract_skills("NodeJS and sklearn")["matched_aliases"] == [
        "NodeJS",
        "sklearn",
    ]


@pytest.mark.parametrize("text", ["", "   \n\t ", None])
def test_empty_text(text):
    assert extract_skills(text) == {"canonical_skills": [], "matched_aliases": []}


def test_text_without_skills():
    assert skills("Friendly team player who enjoys hiking") == []


def test_alias_split_across_lines():
    assert skills("scikit\nlearn and machine\n  learning") == [
        "machine-learning",
        "scikit-learn",
    ]


# --- Longer names win over shorter ones ----------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("React Native", ["react-native"]),
        ("JavaScript", ["javascript"]),
        ("PostgreSQL", ["postgresql"]),
        ("GitHub Actions", ["github-actions"]),
    ],
)
def test_longest_alias_wins(text, expected):
    assert skills(text) == expected


# --- False-positive traps ------------------------------------------------

@pytest.mark.parametrize(
    "text, trap",
    [
        ("Google, Django, MongoDB", "go"),
        ("React and Redux", "r"),
        ("Objective-C", "c"),
        ("ready to go live", "go"),
        ("go-to-market strategy", "go"),
        ("Go to market planning", "go"),
        ("R&D department", "r"),
        ("C-level managers", "c"),
        ("I excel at teamwork", "excel"),
        ("express interest in the role", "express"),
        ("spark new ideas", "spark"),
        ("a swift reply", "swift"),
    ],
)
def test_false_positive_traps(text, trap):
    assert trap not in skills(text)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Go", ["go"]),
        ("go", ["go"]),
        ("golang", ["go"]),
        ("Backend in Go and R.", ["go", "r"]),
        ("python, go, docker", ["docker", "go", "python"]),
        ("Microsoft Excel, Apache Spark", ["excel", "spark"]),
    ],
)
def test_ambiguous_skills_still_match_when_real(text, expected):
    assert skills(text) == expected


# --- The taxonomy file ---------------------------------------------------

def test_taxonomy_meets_minimum_size():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    assert len(taxonomy) >= 60
    assert sum(len(aliases) for aliases in taxonomy.values()) >= 80


def test_no_alias_belongs_to_two_skills():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    aliases = [a.lower() for group in taxonomy.values() for a in group]
    assert len(aliases) == len(set(aliases))


def test_every_alias_maps_to_its_own_skill():
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    for canonical, aliases in taxonomy.items():
        for alias in aliases:
            assert skills(alias) == [canonical], alias

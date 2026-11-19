from dataclasses import dataclass
from pathlib import Path

from .comicvine import Issue
from .parsing import Parsed, parse_filename


@dataclass
class Assignment:
    src: Path
    parsed: Parsed
    issue: Issue | None


def issue_int(issue: Issue) -> int | None:
    try:
        return int(float(issue.number))
    except (ValueError, OverflowError):
        return None


def associate(files: list[Path], issues: list[Issue]) -> list[Assignment]:
    by_number: dict[int, Issue] = {}
    for issue in issues:
        n = issue_int(issue)
        if n is not None:
            by_number.setdefault(n, issue)
    out = []
    for f in files:
        parsed = parse_filename(f.name)
        issue = by_number.get(parsed.number) if parsed.number is not None else None
        out.append(Assignment(f, parsed, issue))
    return out

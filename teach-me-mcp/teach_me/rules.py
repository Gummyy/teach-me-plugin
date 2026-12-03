"""The rules of a good plan, shared by the `teach-me` tools and the `teach-vault` command of `teach-them`.

The common ground : every skill of the course is evaluated, and the student never stays long without
showing what they can do. Each skill decides what "long" means for its own steps :

- `teach-me` : no more than 3 classes in a row without a quiz or a deliverable (`plan.warnings`).
- `teach-them` : no more than 2 autonomy half days in a row without a deliverable or an activity (`vault/check.py`).

Pure functions on plain values : nothing here reads a note.
"""

from __future__ import annotations

from typing import Iterable, Sequence


def unevaluated(skills: Iterable[str], exams: Iterable[Iterable[str]]) -> list[str]:
    """The skills that no exam evaluates, in the order of `skills`. `exams` holds the skills of each exam."""
    evaluated = {skill for exam in exams for skill in exam}
    return [skill for skill in skills if skill not in evaluated]


def long_runs(kinds: Sequence[str], counted: Iterable[str], breaks: Iterable[str], limit: int) -> list[tuple[int, int]]:
    """The runs of more than `limit` steps of a `counted` kind with no step of a `breaks` kind in between.

    Steps of any other kind neither count nor break a run. Each run is given as the indexes of its
    first and last counted steps in `kinds`.
    """
    counted, breaks = set(counted), set(breaks)
    runs, run = [], []
    for index, kind in enumerate([*kinds, None]):
        if kind in counted:
            run.append(index)
        elif kind is None or kind in breaks:
            if len(run) > limit:
                runs.append((run[0], run[-1]))
            run = []
    return runs


def missing(kinds: Iterable[str], kind: str, minimum: int) -> int:
    """How many steps of `kind` the plan lacks to reach `minimum` (0 when it has enough)."""
    return max(minimum - sum(1 for k in kinds if k == kind), 0)

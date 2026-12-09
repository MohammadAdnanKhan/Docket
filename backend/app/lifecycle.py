"""The task lifecycle, as pure functions with no database access.

    Backlog -> In Progress -> In Review -> Done
                   |              |
                   +-> Blocked <--+      (unblock returns to where it came from)
    Done -> In Progress                  (reopen)

Every legal move is listed in `_MOVES`. Anything not listed is rejected, with a
message saying why and what *is* possible from the current state.
"""

from dataclasses import dataclass

from .errors import Conflict, Invalid
from .models import STATUSES

LABELS = {
    "backlog": "Backlog",
    "in_progress": "In Progress",
    "in_review": "In Review",
    "done": "Done",
    "blocked": "Blocked",
}

# (from, to) -> the verb the interface shows for that move.
_MOVES: dict[tuple[str, str], str] = {
    ("backlog", "in_progress"): "Start work",
    ("in_progress", "in_review"): "Send to review",
    ("in_review", "done"): "Mark done",
    ("in_progress", "blocked"): "Mark blocked",
    ("in_review", "blocked"): "Mark blocked",
    ("blocked", "in_progress"): "Unblock",
    ("blocked", "in_review"): "Unblock",
    ("done", "in_progress"): "Reopen",
}


@dataclass(frozen=True)
class Move:
    to: str
    label: str


@dataclass(frozen=True)
class Outcome:
    status: str
    blocked_from: str | None


def possible_moves(status: str, blocked_from: str | None) -> list[Move]:
    """Moves the lifecycle allows from this state, ignoring blocking tasks."""
    moves = [Move(to, label) for (frm, to), label in _MOVES.items() if frm == status]
    if status == "blocked":
        moves = [m for m in moves if m.to == blocked_from]
    return moves


def _why_not(status: str, blocked_from: str | None, target: str) -> str:
    here, there = LABELS[status], LABELS[target]
    if target == "blocked":
        return f"Only tasks that are In Progress or In Review can be marked Blocked. This one is {here}."
    if status == "blocked":
        return (
            f"A blocked task can only be unblocked back to {LABELS[blocked_from or 'in_progress']}, "
            "the state it was blocked from."
        )
    if target == "done":
        return f"A task has to pass through In Review before it can be Done. This one is {here}."
    if status == "done":
        return "A finished task can only be reopened, which moves it back to In Progress."
    options = ", ".join(LABELS[m.to] for m in possible_moves(status, blocked_from))
    return f"A task can't jump from {here} to {there}. From {here} it can move to: {options}."


def check_move(
    status: str,
    blocked_from: str | None,
    target: str,
    unfinished_blockers: list[str],
) -> Outcome:
    """Validate a move and return the resulting state, or raise with the reason.

    `unfinished_blockers` holds display keys (e.g. "SHOP-3") of tasks blocking this one
    that are not Done yet.
    """
    if target not in STATUSES:
        raise Invalid(f"'{target}' is not a status. Use one of: {', '.join(STATUSES)}.")
    if target == status:
        raise Conflict(f"This task is already {LABELS[status]}.")
    if (status, target) not in _MOVES or (status == "blocked" and target != blocked_from):
        raise Conflict(_why_not(status, blocked_from, target))
    if target == "done" and unfinished_blockers:
        raise Conflict(
            "This task can't be Done while tasks blocking it are unfinished: "
            + ", ".join(unfinished_blockers)
            + "."
        )
    return Outcome(status=target, blocked_from=status if target == "blocked" else None)

"""The lifecycle rules as pure functions, without HTTP or a database."""

import pytest

from app.errors import Conflict, Invalid
from app.lifecycle import check_move, possible_moves


@pytest.mark.parametrize(
    "status, blocked_from, target, expect_blocked_from",
    [
        ("backlog", None, "in_progress", None),
        ("in_progress", None, "in_review", None),
        ("in_review", None, "done", None),
        ("in_progress", None, "blocked", "in_progress"),
        ("in_review", None, "blocked", "in_review"),
        ("blocked", "in_progress", "in_progress", None),
        ("blocked", "in_review", "in_review", None),
        ("done", None, "in_progress", None),
    ],
)
def test_legal_moves(status, blocked_from, target, expect_blocked_from):
    out = check_move(status, blocked_from, target, [])
    assert out.status == target
    assert out.blocked_from == expect_blocked_from


@pytest.mark.parametrize(
    "status, blocked_from, target, phrase",
    [
        ("backlog", None, "done", "through In Review"),
        ("backlog", None, "in_review", "can't jump from Backlog"),
        ("backlog", None, "blocked", "Only tasks that are In Progress or In Review"),
        ("in_progress", None, "done", "through In Review"),
        ("in_progress", None, "backlog", "can't jump"),
        ("blocked", "in_progress", "in_review", "back to In Progress"),
        ("blocked", "in_review", "done", "back to In Review"),
        ("done", None, "backlog", "reopened"),
    ],
)
def test_illegal_moves_explain_why(status, blocked_from, target, phrase):
    with pytest.raises(Conflict) as err:
        check_move(status, blocked_from, target, [])
    assert phrase in err.value.message


def test_done_is_refused_while_blockers_are_unfinished():
    with pytest.raises(Conflict) as err:
        check_move("in_review", None, "done", ["ACME-1 (In Progress)"])
    assert "ACME-1" in err.value.message


def test_same_state_and_unknown_status():
    with pytest.raises(Conflict):
        check_move("backlog", None, "backlog", [])
    with pytest.raises(Invalid):
        check_move("backlog", None, "archived", [])


def test_blocked_task_offers_only_its_way_back():
    assert [m.to for m in possible_moves("blocked", "in_review")] == ["in_review"]
    assert [m.to for m in possible_moves("in_review", None)] == ["done", "blocked"]

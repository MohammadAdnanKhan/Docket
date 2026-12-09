"""The cross-project task list: search, filters, sorting, paging. All of it runs in SQL.

The same filter object drives the paged list, the CSV export and "select all
matching" in the interface, so what you export is exactly what you were looking at.
"""

import re
from dataclasses import dataclass

from fastapi import Query
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from .. import clock
from ..errors import Invalid
from ..models import STATUSES, Project, Task, User, task_assignees
from .access import visible_project_ids

SORTS = ("due", "priority", "updated")
_KEY_SEARCH = re.compile(r"^([A-Za-z][A-Za-z0-9]{1,9})-(\d+)$")


@dataclass
class TaskFilters:
    q: str | None = None
    project_id: int | None = None
    status: str | None = None  # one status, or "open" for anything not Done
    assignee: str | None = None  # a user id, "me", or "none"
    priority: int | None = None
    overdue: bool = False
    include_archived: bool = False
    sort: str = "updated"
    order: str | None = None  # "asc" | "desc"; default depends on sort


def task_filters(
    q: str | None = Query(None, max_length=200),
    project_id: int | None = None,
    status: str | None = None,
    assignee: str | None = None,
    priority: int | None = Query(None, ge=0, le=3),
    overdue: bool = False,
    include_archived: bool = False,
    sort: str = "updated",
    order: str | None = None,
) -> TaskFilters:
    """FastAPI dependency: reads filters from the query string and validates them."""
    if status is not None and status not in (*STATUSES, "open"):
        raise Invalid(f"Unknown status filter '{status}'.")
    if sort not in SORTS:
        raise Invalid(f"Sort by one of: {', '.join(SORTS)}.")
    if order not in (None, "asc", "desc"):
        raise Invalid("Order must be asc or desc.")
    if assignee not in (None, "me", "none") and not (assignee or "").isdigit():
        raise Invalid("Assignee must be a user id, 'me' or 'none'.")
    return TaskFilters(q, project_id, status, assignee, priority, overdue, include_archived, sort, order)


def filtered_tasks(viewer: User, f: TaskFilters) -> Select:
    stmt = (
        select(Task)
        .join(Task.project)
        .where(Task.deleted_at.is_(None), Task.project_id.in_(visible_project_ids(viewer)))
    )
    if not f.include_archived and f.project_id is None:
        # Archived projects drop out of default views, but opening one still shows its tasks.
        stmt = stmt.where(Project.archived_at.is_(None))
    if f.project_id is not None:
        stmt = stmt.where(Task.project_id == f.project_id)
    if f.status == "open":
        stmt = stmt.where(Task.status != "done")
    elif f.status:
        stmt = stmt.where(Task.status == f.status)
    if f.priority is not None:
        stmt = stmt.where(Task.priority == f.priority)
    if f.overdue:
        stmt = stmt.where(Task.status != "done", Task.due_date < clock.today())
    if f.assignee == "none":
        stmt = stmt.where(~Task.id.in_(select(task_assignees.c.task_id)))
    elif f.assignee:
        user_id = viewer.id if f.assignee == "me" else int(f.assignee)
        stmt = stmt.where(
            Task.id.in_(select(task_assignees.c.task_id).where(task_assignees.c.user_id == user_id))
        )
    if f.q and f.q.strip():
        term = f.q.strip().lower()
        text_match = or_(
            func.lower(Task.title).contains(term, autoescape=True),
            func.lower(Task.description).contains(term, autoescape=True),
        )
        key = _KEY_SEARCH.match(f.q.strip())
        if key:  # "SHOP-12" jumps straight to that task
            text_match = or_(
                text_match, and_(Project.key == key.group(1).upper(), Task.number == int(key.group(2)))
            )
        stmt = stmt.where(text_match)
    return stmt


def _ordered(stmt: Select, f: TaskFilters) -> Select:
    no_due_last = Task.due_date.is_(None)
    if f.sort == "due":
        due = Task.due_date.desc() if f.order == "desc" else Task.due_date.asc()
        return stmt.order_by(no_due_last, due, Task.priority.desc(), Task.id)
    if f.sort == "priority":
        prio = Task.priority.asc() if f.order == "asc" else Task.priority.desc()
        return stmt.order_by(prio, no_due_last, Task.due_date.asc(), Task.id)
    updated = Task.updated_at.asc() if f.order == "asc" else Task.updated_at.desc()
    return stmt.order_by(updated, Task.id.desc())


def _with_row_data(stmt: Select) -> Select:
    return stmt.options(contains_eager(Task.project), selectinload(Task.assignees))


def page_of_tasks(db: Session, viewer: User, f: TaskFilters, page: int, page_size: int) -> tuple[list[Task], int]:
    base = filtered_tasks(viewer, f)
    total = db.scalar(select(func.count()).select_from(base.with_only_columns(Task.id).subquery()))
    rows = db.scalars(_with_row_data(_ordered(base, f)).offset((page - 1) * page_size).limit(page_size))
    return list(rows), total or 0


def all_tasks(db: Session, viewer: User, f: TaskFilters) -> list[Task]:
    return list(db.scalars(_with_row_data(_ordered(filtered_tasks(viewer, f), f))))


def matching_ids(db: Session, viewer: User, f: TaskFilters, limit: int) -> list[int]:
    return list(db.scalars(_ordered(filtered_tasks(viewer, f), f).with_only_columns(Task.id).limit(limit)))

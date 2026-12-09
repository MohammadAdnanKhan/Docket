"""Request and response shapes. Requests are validated here; responses are built in serializers.py."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Title = Annotated[str, Field(min_length=1, max_length=200)]
Priority = Annotated[int, Field(ge=0, le=3)]


def _strip(v):
    return v.strip() if isinstance(v, str) else v


# ---------- auth / users ----------


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


class LoginOut(BaseModel):
    token: str
    user: UserOut


# ---------- projects ----------

_KEY_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}$")


def _check_key(v: str) -> str:
    v = v.strip().upper()
    if not _KEY_RE.match(v):
        raise ValueError("Use 2–10 letters or digits, starting with a letter (for example SHOP).")
    return v


class ProjectCreate(BaseModel):
    key: str
    name: Annotated[str, Field(min_length=1, max_length=120)]
    description: str = ""
    owner_id: int
    member_ids: list[int] = []

    _key = field_validator("key")(_check_key)
    _name = field_validator("name", mode="before")(_strip)


class ProjectPatch(BaseModel):
    key: str | None = None
    name: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    description: str | None = None
    owner_id: int | None = None

    @field_validator("key")
    @classmethod
    def _key(cls, v: str | None) -> str | None:
        return None if v is None else _check_key(v)


class MembersIn(BaseModel):
    user_ids: list[int]


class ProjectOut(BaseModel):
    id: int
    key: str
    name: str
    description: str
    owner: UserOut
    archived: bool
    archived_at: datetime | None
    created_at: datetime
    member_count: int
    open_count: int
    overdue_count: int


class ProjectDetail(ProjectOut):
    members: list[UserOut]


# ---------- tasks ----------


class TaskCreate(BaseModel):
    project_id: int
    title: Title
    description: str = ""
    priority: Priority = 1
    due_date: date | None = None
    assignee_ids: list[int] = []
    blocker_ids: list[int] = []

    _title = field_validator("title", mode="before")(_strip)


class TaskPatch(BaseModel):
    """Every field optional. A field left out is untouched; due_date: null clears it."""

    title: Title | None = None
    description: str | None = None
    priority: Priority | None = None
    due_date: date | None = None
    assignee_ids: list[int] | None = None
    blocker_ids: list[int] | None = None

    _title = field_validator("title", mode="before")(_strip)


class MoveIn(BaseModel):
    to: str


class CommentIn(BaseModel):
    body: Annotated[str, Field(min_length=1, max_length=5000)]

    _body = field_validator("body", mode="before")(_strip)


class ProjectRef(BaseModel):
    id: int
    key: str
    name: str
    archived: bool


class TaskRef(BaseModel):
    id: int
    key: str
    title: str
    status: str


class TaskRow(BaseModel):
    id: int
    key: str
    title: str
    project: ProjectRef
    status: str
    blocked_from: str | None
    priority: int
    due_date: date | None
    overdue: bool
    assignees: list[UserOut]
    created_at: datetime
    updated_at: datetime


class TaskPage(BaseModel):
    items: list[TaskRow]
    total: int
    page: int
    page_size: int


class MoveOut(BaseModel):
    to: str
    label: str


class EventOut(BaseModel):
    id: int
    kind: str
    field: str | None
    old_value: str | None
    new_value: str | None
    body: str | None
    actor: UserOut
    created_at: datetime


class TaskDetail(TaskRow):
    description: str
    created_by: UserOut
    completed_at: datetime | None
    blockers: list[TaskRef]
    blocking: list[TaskRef]
    moves: list[MoveOut]
    # Unfinished blockers that keep "Mark done" off the list of moves.
    held_by: list[TaskRef]
    can_edit: bool
    can_delete: bool
    events: list[EventOut]


# ---------- bulk ----------


class BulkMove(BaseModel):
    type: Literal["status"]
    to: str


class BulkAssign(BaseModel):
    type: Literal["assign"]
    user_id: int
    mode: Literal["add", "remove"]


class BulkDue(BaseModel):
    type: Literal["due_date"]
    due_date: date | None


class BulkIn(BaseModel):
    task_ids: Annotated[list[int], Field(min_length=1, max_length=200)]
    action: Annotated[BulkMove | BulkAssign | BulkDue, Field(discriminator="type")]


class BulkItemResult(BaseModel):
    task_id: int
    key: str | None
    ok: bool
    error: str | None = None


class BulkOut(BaseModel):
    succeeded: int
    failed: int
    results: list[BulkItemResult]


# ---------- dashboard / alerts ----------


class CountBy(BaseModel):
    key: str
    label: str
    count: int


class AssigneeLoad(BaseModel):
    user: UserOut | None  # None = unassigned
    open: int
    overdue: int


class WeekCount(BaseModel):
    week_start: date
    count: int


class DashboardOut(BaseModel):
    open: int
    overdue: int
    due_this_week: int
    completed_this_week: int
    by_status: list[CountBy]
    by_assignee: list[AssigneeLoad]
    completions: list[WeekCount]


class AlertOut(BaseModel):
    task: TaskRow
    days_overdue: int
    assigned_to_me: bool


class AlertCount(BaseModel):
    count: int

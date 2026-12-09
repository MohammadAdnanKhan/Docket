from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import clock
from .db import Base, UTCDateTime

ROLES = ("manager", "member")
STATUSES = ("backlog", "in_progress", "in_review", "done", "blocked")
PRIORITIES = {0: "Low", 1: "Medium", 2: "High", 3: "Urgent"}


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="member")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)

    __table_args__ = (CheckConstraint("role IN ('manager', 'member')", name="ck_users_role"),)

    @property
    def is_manager(self) -> bool:
        return self.role == "manager"


project_members = Table(
    "project_members",
    Base.metadata,
    Column("project_id", ForeignKey("projects.id"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True, index=True),
    Column("added_at", UTCDateTime, default=clock.now, nullable=False),
)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(10), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # Counter behind task keys like "SHOP-14". Bumped under a row lock when a task is created.
    next_task_number: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now, onupdate=clock.now)

    owner: Mapped[User] = relationship()
    members: Mapped[list[User]] = relationship(secondary=project_members, order_by=User.name)

    @property
    def archived(self) -> bool:
        return self.archived_at is not None


task_assignees = Table(
    "task_assignees",
    Base.metadata,
    Column("task_id", ForeignKey("tasks.id"), primary_key=True),
    Column("user_id", ForeignKey("users.id"), primary_key=True, index=True),
    Column("assigned_at", UTCDateTime, default=clock.now, nullable=False),
)

# task_id is blocked by blocker_id. Same-project and no-cycles are checked in services/tasks.py.
task_dependencies = Table(
    "task_dependencies",
    Base.metadata,
    Column("task_id", ForeignKey("tasks.id"), primary_key=True),
    Column("blocker_id", ForeignKey("tasks.id"), primary_key=True, index=True),
    CheckConstraint("task_id <> blocker_id", name="ck_dependency_not_self"),
)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="backlog")
    # Only set while status == 'blocked': the state that unblocking returns to.
    blocked_from: Mapped[str | None] = mapped_column(String(20), default=None)
    priority: Mapped[int] = mapped_column(SmallInteger, default=1)
    due_date: Mapped[date | None] = mapped_column(Date, default=None)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)
    # Denormalised from the timeline so the dashboard doesn't have to scan events.
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)
    # Tasks are soft-deleted so their timeline survives; see docs/decisions.md.
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)

    project: Mapped[Project] = relationship()
    created_by: Mapped[User] = relationship()
    assignees: Mapped[list[User]] = relationship(secondary=task_assignees, order_by=User.name)
    blockers: Mapped[list[Task]] = relationship(
        secondary=task_dependencies,
        primaryjoin=lambda: Task.id == task_dependencies.c.task_id,
        secondaryjoin=lambda: Task.id == task_dependencies.c.blocker_id,
        order_by=lambda: Task.number,
    )
    blocking: Mapped[list[Task]] = relationship(
        secondary=task_dependencies,
        primaryjoin=lambda: Task.id == task_dependencies.c.blocker_id,
        secondaryjoin=lambda: Task.id == task_dependencies.c.task_id,
        order_by=lambda: Task.number,
        viewonly=True,
    )

    __table_args__ = (
        UniqueConstraint("project_id", "number", name="uq_task_project_number"),
        CheckConstraint(
            "status IN ('backlog', 'in_progress', 'in_review', 'done', 'blocked')",
            name="ck_task_status",
        ),
        CheckConstraint("priority BETWEEN 0 AND 3", name="ck_task_priority"),
        CheckConstraint(
            "(status = 'blocked' AND blocked_from IN ('in_progress', 'in_review'))"
            " OR (status <> 'blocked' AND blocked_from IS NULL)",
            name="ck_task_blocked_from",
        ),
        Index("ix_tasks_project_status", "project_id", "status"),
        Index("ix_tasks_due_date", "due_date"),
        Index("ix_tasks_updated_at", "updated_at"),
        Index("ix_tasks_completed_at", "completed_at"),
    )

    @property
    def key(self) -> str:
        return f"{self.project.key}-{self.number}"

    @property
    def is_overdue(self) -> bool:
        return self.due_date is not None and self.status != "done" and self.due_date < clock.today()


class TaskEvent(Base):
    """One entry in a task's timeline. Insert-only: guarded by triggers in db.py."""

    __tablename__ = "task_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # created | changed | assigned | unassigned | blocker_added | blocker_removed | comment | deleted
    kind: Mapped[str] = mapped_column(String(30))
    field: Mapped[str | None] = mapped_column(String(40), default=None)
    old_value: Mapped[str | None] = mapped_column(Text, default=None)
    new_value: Mapped[str | None] = mapped_column(Text, default=None)
    body: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)

    actor: Mapped[User] = relationship()

    __table_args__ = (Index("ix_task_events_task_created", "task_id", "created_at"),)


class AlertDismissal(Base):
    """A user hid the overdue alert for a task, for the due date it had at the time.

    The alert is hidden only while task.due_date still equals due_date here, so any
    change to the due date brings it back without anyone having to remember to clear it.
    """

    __tablename__ = "alert_dismissals"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"), primary_key=True)
    due_date: Mapped[date] = mapped_column(Date)
    dismissed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.now)

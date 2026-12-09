from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .lifecycle import possible_moves
from .models import Project, Task, TaskEvent, User
from .schemas import (
    EventOut,
    MoveOut,
    ProjectDetail,
    ProjectOut,
    ProjectRef,
    TaskDetail,
    TaskRef,
    TaskRow,
    UserOut,
)


def user_out(user: User) -> UserOut:
    return UserOut.model_validate(user)


def project_out(project: Project, stats: dict[str, int]) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        key=project.key,
        name=project.name,
        description=project.description,
        owner=user_out(project.owner),
        archived=project.archived,
        archived_at=project.archived_at,
        created_at=project.created_at,
        **stats,
    )


def project_detail(project: Project, stats: dict[str, int]) -> ProjectDetail:
    return ProjectDetail(
        **project_out(project, stats).model_dump(),
        members=[user_out(u) for u in project.members],
    )


def task_ref(task: Task) -> TaskRef:
    return TaskRef(id=task.id, key=task.key, title=task.title, status=task.status)


def task_row(task: Task) -> TaskRow:
    p = task.project
    return TaskRow(
        id=task.id,
        key=task.key,
        title=task.title,
        project=ProjectRef(id=p.id, key=p.key, name=p.name, archived=p.archived),
        status=task.status,
        blocked_from=task.blocked_from,
        priority=task.priority,
        due_date=task.due_date,
        overdue=task.is_overdue,
        assignees=[user_out(u) for u in task.assignees],
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def task_detail(db: Session, task: Task, viewer: User) -> TaskDetail:
    events = db.scalars(
        select(TaskEvent)
        .where(TaskEvent.task_id == task.id)
        .options(selectinload(TaskEvent.actor))
        .order_by(TaskEvent.created_at, TaskEvent.id)
    )
    held_by = [b for b in task.blockers if b.status != "done"]
    editable = not task.project.archived
    moves = possible_moves(task.status, task.blocked_from) if editable else []
    if held_by:
        # The interface only offers moves that are legal right now.
        moves = [m for m in moves if m.to != "done"]

    return TaskDetail(
        **task_row(task).model_dump(),
        description=task.description,
        created_by=user_out(task.created_by),
        completed_at=task.completed_at,
        blockers=[task_ref(t) for t in task.blockers],
        blocking=[task_ref(t) for t in task.blocking if t.deleted_at is None],
        moves=[MoveOut(to=m.to, label=m.label) for m in moves],
        held_by=[task_ref(t) for t in held_by],
        can_edit=editable,
        can_delete=viewer.is_manager,
        events=[
            EventOut(
                id=e.id,
                kind=e.kind,
                field=e.field,
                old_value=e.old_value,
                new_value=e.new_value,
                body=e.body,
                actor=user_out(e.actor),
                created_at=e.created_at,
            )
            for e in events
        ],
    )

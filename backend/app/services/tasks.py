"""Every change to a task goes through this module, and every change writes its timeline entry.

The routes and the bulk endpoint both call these functions, so the rules (lifecycle,
membership, same-project blockers, archived projects) are enforced in exactly one place.

Each function validates everything first and only then mutates, so a rejected
change leaves the task untouched.
"""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import clock
from ..errors import Conflict, Forbidden, Invalid
from ..lifecycle import LABELS, check_move
from ..models import PRIORITIES, AlertDismissal, Project, Task, TaskEvent, User, task_dependencies
from ..schemas import TaskCreate, TaskPatch
from .access import ensure_writable, project_for

_TRACKED_FIELDS = ("title", "description", "priority", "due_date")


def record(
    db: Session,
    task: Task,
    actor: User,
    kind: str,
    *,
    field: str | None = None,
    old: str | None = None,
    new: str | None = None,
    body: str | None = None,
) -> None:
    db.add(
        TaskEvent(
            task_id=task.id,
            actor_id=actor.id,
            kind=kind,
            field=field,
            old_value=old,
            new_value=new,
            body=body,
            created_at=clock.now(),
        )
    )


def _display(field: str, value) -> str | None:
    """Timeline values are stored as display text: the log shows what people saw at the time."""
    if value is None:
        return None
    if field == "priority":
        return PRIORITIES[value]
    if field == "status":
        return LABELS[value]
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


# ---------- validation helpers ----------


def _project_members(project: Project, user_ids: list[int]) -> list[User]:
    wanted = list(dict.fromkeys(user_ids))
    members = {u.id: u for u in project.members}
    outsiders = [uid for uid in wanted if uid not in members]
    if outsiders:
        raise Invalid(
            f"Only members of {project.key} can be assigned to its tasks. "
            "Add the person to the project first."
        )
    return [members[uid] for uid in wanted]


def _dependency_graph(db: Session, project_id: int) -> dict[int, set[int]]:
    """task id -> ids of the tasks blocking it, for one project."""
    rows = db.execute(
        select(task_dependencies.c.task_id, task_dependencies.c.blocker_id)
        .join(Task, Task.id == task_dependencies.c.task_id)
        .where(Task.project_id == project_id)
    ).all()
    graph: dict[int, set[int]] = {}
    for task_id, blocker_id in rows:
        graph.setdefault(task_id, set()).add(blocker_id)
    return graph


def _reaches(graph: dict[int, set[int]], start: int, target: int) -> bool:
    stack, seen = [start], set()
    while stack:
        node = stack.pop()
        if node == target:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(graph.get(node, ()))
    return False


def _blocking_tasks(db: Session, project: Project, blocker_ids: list[int], task: Task | None) -> list[Task]:
    wanted = list(dict.fromkeys(blocker_ids))
    if not wanted:
        return []
    if task is not None and task.id in wanted:
        raise Invalid("A task can't block itself.")

    found = {
        t.id: t
        for t in db.scalars(select(Task).where(Task.id.in_(wanted), Task.deleted_at.is_(None)))
    }
    if len(found) != len(wanted):
        raise Invalid("One of the blocking tasks doesn't exist or was deleted.")
    for t in found.values():
        if t.project_id != project.id:
            raise Invalid(f"{t.key} is in another project. A task can only be blocked by tasks in its own project.")

    # Cycle check across whole chains, not just direct pairs (stretch goal). Replace this
    # task's current edges with the proposed ones, then make sure no new blocker already
    # depends on this task.
    if task is not None:
        graph = _dependency_graph(db, project.id)
        graph[task.id] = set(wanted)
        for blocker_id in wanted:
            if _reaches(graph, blocker_id, task.id):
                raise Invalid(
                    f"{found[blocker_id].key} already waits on {task.key}, directly or through other "
                    "tasks. Letting it block this task would create a loop nobody could finish."
                )
    return [found[i] for i in wanted]


# ---------- operations ----------


def create_task(db: Session, actor: User, data: TaskCreate) -> Task:
    project = project_for(db, actor, data.project_id, lock=True)
    ensure_writable(project)
    assignees = _project_members(project, data.assignee_ids)
    blockers = _blocking_tasks(db, project, data.blocker_ids, task=None)

    number = project.next_task_number
    project.next_task_number = number + 1
    now = clock.now()
    task = Task(
        project=project,
        number=number,
        title=data.title,
        description=data.description,
        priority=data.priority,
        due_date=data.due_date,
        created_by_id=actor.id,
        created_at=now,
        updated_at=now,
    )
    task.assignees = assignees
    task.blockers = blockers
    db.add(task)
    db.flush()

    record(db, task, actor, "created", new=task.title)
    for user in assignees:
        record(db, task, actor, "assigned", new=user.name)
    for blocker in blockers:
        record(db, task, actor, "blocker_added", new=f"{blocker.key} {blocker.title}")
    return task


def update_task(db: Session, actor: User, task: Task, patch: TaskPatch) -> Task:
    ensure_writable(task.project)
    changes = patch.model_dump(exclude_unset=True)
    for required in ("title", "priority"):
        if required in changes and changes[required] is None:
            raise Invalid(f"{required.capitalize()} can't be empty.")

    # Validate set-valued fields before touching anything.
    new_assignees = (
        _project_members(task.project, changes["assignee_ids"]) if "assignee_ids" in changes else None
    )
    new_blockers = (
        _blocking_tasks(db, task.project, changes["blocker_ids"], task) if "blocker_ids" in changes else None
    )

    changed = False
    for field in _TRACKED_FIELDS:
        if field not in changes or changes[field] == getattr(task, field):
            continue
        record(db, task, actor, "changed", field=field,
               old=_display(field, getattr(task, field)), new=_display(field, changes[field]))
        setattr(task, field, changes[field])
        changed = True
        if field == "due_date":
            # A new due date is a new deadline: earlier dismissals no longer apply.
            db.execute(delete(AlertDismissal).where(AlertDismissal.task_id == task.id))

    if new_assignees is not None:
        changed |= _sync_assignees(db, actor, task, new_assignees)
    if new_blockers is not None:
        changed |= _sync_blockers(db, actor, task, new_blockers)

    if changed:
        task.updated_at = clock.now()
    return task


def _sync_assignees(db: Session, actor: User, task: Task, wanted: list[User]) -> bool:
    current = {u.id for u in task.assignees}
    target = {u.id for u in wanted}
    for user in [u for u in task.assignees if u.id not in target]:
        task.assignees.remove(user)
        record(db, task, actor, "unassigned", old=user.name)
    for user in [u for u in wanted if u.id not in current]:
        task.assignees.append(user)
        record(db, task, actor, "assigned", new=user.name)
    return current != target


def _sync_blockers(db: Session, actor: User, task: Task, wanted: list[Task]) -> bool:
    current = {t.id for t in task.blockers}
    target = {t.id for t in wanted}
    for blocker in [t for t in task.blockers if t.id not in target]:
        task.blockers.remove(blocker)
        record(db, task, actor, "blocker_removed", old=f"{blocker.key} {blocker.title}")
    for blocker in [t for t in wanted if t.id not in current]:
        task.blockers.append(blocker)
        record(db, task, actor, "blocker_added", new=f"{blocker.key} {blocker.title}")
    return current != target


def move_task(db: Session, actor: User, task: Task, target: str) -> Task:
    ensure_writable(task.project)
    unfinished = [f"{b.key} ({LABELS[b.status]})" for b in task.blockers if b.status != "done"]
    outcome = check_move(task.status, task.blocked_from, target, unfinished)

    previous = task.status
    task.status = outcome.status
    task.blocked_from = outcome.blocked_from
    if outcome.status == "done":
        task.completed_at = clock.now()
    elif previous == "done":
        task.completed_at = None
    task.updated_at = clock.now()
    record(db, task, actor, "changed", field="status",
           old=_display("status", previous), new=_display("status", outcome.status))
    return task


def assign(db: Session, actor: User, task: Task, user_id: int) -> Task:
    ensure_writable(task.project)
    if any(u.id == user_id for u in task.assignees):
        raise Conflict("Already assigned to this person.")
    (user,) = _project_members(task.project, [user_id])
    task.assignees.append(user)
    task.updated_at = clock.now()
    record(db, task, actor, "assigned", new=user.name)
    return task


def unassign(db: Session, actor: User, task: Task, user_id: int) -> Task:
    ensure_writable(task.project)
    user = next((u for u in task.assignees if u.id == user_id), None)
    if user is None:
        raise Conflict("This person isn't assigned to the task.")
    task.assignees.remove(user)
    task.updated_at = clock.now()
    record(db, task, actor, "unassigned", old=user.name)
    return task


def add_comment(db: Session, actor: User, task: Task, body: str) -> None:
    # Comments are allowed on archived projects: discussion of old work is still useful.
    record(db, task, actor, "comment", body=body)
    task.updated_at = clock.now()


def delete_task(db: Session, actor: User, task: Task) -> None:
    """Soft delete. The task leaves every list, but it and its timeline stay in the database."""
    if not actor.is_manager:
        # The route already requires a manager; repeated here so the rule lives with the operation.
        raise Forbidden("Only managers can delete tasks.")
    for dependent in list(task.blocking):
        dependent.blockers.remove(task)
        record(db, dependent, actor, "blocker_removed", old=f"{task.key} {task.title} (deleted)")
    task.blockers.clear()
    task.deleted_at = clock.now()
    record(db, task, actor, "deleted")

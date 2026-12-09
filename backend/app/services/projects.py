from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from .. import clock
from ..errors import Conflict, Invalid
from ..models import Project, Task, User, project_members
from ..schemas import ProjectCreate, ProjectPatch
from .access import visible_project_ids
from .tasks import record


def _users(db: Session, ids: list[int]) -> list[User]:
    wanted = list(dict.fromkeys(ids))
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(wanted)))}
    if len(users) != len(wanted):
        raise Invalid("One of the selected people doesn't exist.")
    return [users[i] for i in wanted]


def _ensure_key_free(db: Session, key: str, project_id: int | None = None) -> None:
    clash = db.scalar(select(Project.id).where(Project.key == key, Project.id != (project_id or 0)))
    if clash:
        raise Conflict(f"The key {key} is already used by another project.")


def project_stats(db: Session, project_ids: list[int]) -> dict[int, dict[str, int]]:
    """Open, overdue and member counts per project, in two grouped queries."""
    stats = {pid: {"open_count": 0, "overdue_count": 0, "member_count": 0} for pid in project_ids}
    if not project_ids:
        return stats
    open_ = Task.status != "done"
    rows = db.execute(
        select(
            Task.project_id,
            func.sum(case((open_, 1), else_=0)),
            func.sum(case((open_ & (Task.due_date < clock.today()), 1), else_=0)),
        )
        .where(Task.project_id.in_(project_ids), Task.deleted_at.is_(None))
        .group_by(Task.project_id)
    )
    for pid, open_count, overdue_count in rows:
        stats[pid]["open_count"] = int(open_count or 0)
        stats[pid]["overdue_count"] = int(overdue_count or 0)
    members = db.execute(
        select(project_members.c.project_id, func.count())
        .where(project_members.c.project_id.in_(project_ids))
        .group_by(project_members.c.project_id)
    )
    for pid, count in members:
        stats[pid]["member_count"] = count
    return stats


def list_projects(db: Session, viewer: User, view: str) -> list[Project]:
    stmt = select(Project).where(Project.id.in_(visible_project_ids(viewer))).order_by(Project.name)
    if view == "active":
        stmt = stmt.where(Project.archived_at.is_(None))
    elif view == "archived":
        stmt = stmt.where(Project.archived_at.is_not(None))
    return list(db.scalars(stmt))


def create_project(db: Session, data: ProjectCreate) -> Project:
    _ensure_key_free(db, data.key)
    (owner,) = _users(db, [data.owner_id])
    members = _users(db, [data.owner_id, *data.member_ids])
    project = Project(key=data.key, name=data.name, description=data.description, owner=owner)
    project.members = members
    db.add(project)
    db.flush()
    return project


def update_project(db: Session, project: Project, patch: ProjectPatch) -> Project:
    changes = patch.model_dump(exclude_unset=True)
    if "key" in changes and changes["key"] != project.key:
        _ensure_key_free(db, changes["key"], project.id)
        project.key = changes["key"]
    if changes.get("name"):
        project.name = changes["name"]
    if changes.get("description") is not None:
        project.description = changes["description"]
    if changes.get("owner_id") and changes["owner_id"] != project.owner_id:
        (owner,) = _users(db, [changes["owner_id"]])
        project.owner = owner
        if owner not in project.members:
            project.members.append(owner)
    return project


def set_archived(project: Project, archived: bool) -> Project:
    if archived and project.archived:
        raise Conflict(f"{project.key} is already archived.")
    if not archived and not project.archived:
        raise Conflict(f"{project.key} isn't archived.")
    project.archived_at = clock.now() if archived else None
    return project


def set_members(db: Session, actor: User, project: Project, user_ids: list[int]) -> Project:
    if project.archived:
        raise Conflict(f"{project.key} is archived. Restore it to change who is on it.")
    if project.owner_id not in user_ids:
        raise Invalid(f"{project.owner.name} owns this project. Pick a new owner before removing them.")
    wanted = _users(db, user_ids)
    wanted_ids = {u.id for u in wanted}
    removed = [u for u in project.members if u.id not in wanted_ids]

    if removed:
        # Leaving a project means leaving its tasks: unassign, and say so on each timeline.
        removed_ids = {u.id for u in removed}
        tasks = db.scalars(select(Task).where(Task.project_id == project.id, Task.deleted_at.is_(None)))
        for task in tasks:
            for user in [u for u in task.assignees if u.id in removed_ids]:
                task.assignees.remove(user)
                record(db, task, actor, "unassigned", old=user.name, body="Removed from the project")
                task.updated_at = clock.now()

    project.members = wanted
    return project

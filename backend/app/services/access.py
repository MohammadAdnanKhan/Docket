"""Who can see what. Every query that returns projects or tasks starts from here.

Managers see every project. Members see only projects they belong to. Anything a
user can't see is reported as "not found" rather than "forbidden", so the API
doesn't confirm that a project or task they aren't on exists.
"""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ..errors import Conflict, NotFound
from ..models import Project, Task, User, project_members


def visible_project_ids(user: User) -> Select:
    if user.is_manager:
        return select(Project.id)
    return select(project_members.c.project_id).where(project_members.c.user_id == user.id)


def project_for(db: Session, user: User, project_id: int, *, lock: bool = False) -> Project:
    stmt = select(Project).where(Project.id == project_id, Project.id.in_(visible_project_ids(user)))
    if lock:
        # Serialises task numbering per project on Postgres. SQLite ignores it, which is
        # fine: SQLite allows one writer at a time anyway.
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    project = db.scalar(stmt)
    if project is None:
        raise NotFound("Project not found.")
    return project


def task_for(db: Session, user: User, task_id: int) -> Task:
    task = db.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.deleted_at.is_(None),
            Task.project_id.in_(visible_project_ids(user)),
        )
    )
    if task is None:
        raise NotFound("Task not found.")
    return task


def ensure_writable(project: Project) -> None:
    if project.archived:
        raise Conflict(f"{project.key} is archived. Restore the project to make changes to its tasks.")

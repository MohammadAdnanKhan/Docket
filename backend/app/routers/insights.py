"""The dashboard and overdue alerts: the two read-mostly views that answer
"what is overdue" and "who is overloaded"."""

from collections import Counter
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from .. import clock
from ..deps import current_user, get_db
from ..errors import Conflict, Forbidden
from ..lifecycle import LABELS
from ..models import STATUSES, AlertDismissal, Project, Task, User, task_assignees
from ..schemas import AlertCount, AlertOut, AssigneeLoad, CountBy, DashboardOut, WeekCount
from ..serializers import task_row, user_out
from ..services.access import task_for, visible_project_ids

router = APIRouter(prefix="/api", tags=["insights"])


def _in_scope(viewer: User):
    """Live tasks in non-archived projects the viewer can see."""
    return and_(
        Task.deleted_at.is_(None),
        Task.project_id.in_(visible_project_ids(viewer)),
        Project.archived_at.is_(None),
    )


def _start_of(day) -> datetime:
    return datetime.combine(day, time.min, tzinfo=timezone.utc)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    today = clock.today()
    monday = clock.week_start(today)
    sunday = monday + timedelta(days=6)
    scope = _in_scope(user)
    is_open = Task.status != "done"

    def count(*conds) -> int:
        return db.scalar(select(func.count(Task.id)).join(Task.project).where(scope, *conds)) or 0

    by_status = dict(
        db.execute(select(Task.status, func.count()).join(Task.project).where(scope).group_by(Task.status)).all()
    )

    load_rows = db.execute(
        select(
            User,
            func.count(Task.id),
            func.sum(case((Task.due_date < today, 1), else_=0)),
        )
        .join(task_assignees, task_assignees.c.user_id == User.id)
        .join(Task, Task.id == task_assignees.c.task_id)
        .join(Task.project)
        .where(scope, is_open)
        .group_by(User.id)
        .order_by(func.count(Task.id).desc(), User.name)
    ).all()
    by_assignee = [AssigneeLoad(user=user_out(u), open=n, overdue=int(late or 0)) for u, n, late in load_rows]
    unassigned = ~Task.id.in_(select(task_assignees.c.task_id))
    unassigned_open = count(is_open, unassigned)
    if unassigned_open:
        by_assignee.append(
            AssigneeLoad(user=None, open=unassigned_open, overdue=count(is_open, unassigned, Task.due_date < today))
        )

    # Completions per week for the last eight weeks, current week last. Bucketed in Python
    # because week truncation is spelled differently in SQLite and Postgres.
    first_week = monday - timedelta(weeks=7)
    done_times = db.scalars(
        select(Task.completed_at).join(Task.project).where(scope, Task.completed_at >= _start_of(first_week))
    )
    per_week = Counter(clock.week_start(ts.date()) for ts in done_times)

    return DashboardOut(
        open=count(is_open),
        overdue=count(is_open, Task.due_date < today),
        due_this_week=count(is_open, Task.due_date >= today, Task.due_date <= sunday),
        completed_this_week=count(Task.completed_at >= _start_of(monday)),
        by_status=[CountBy(key=s, label=LABELS[s], count=by_status.get(s, 0)) for s in STATUSES],
        by_assignee=by_assignee,
        completions=[
            WeekCount(week_start=first_week + timedelta(weeks=i), count=per_week.get(first_week + timedelta(weeks=i), 0))
            for i in range(8)
        ],
    )


def _active_alerts(viewer: User):
    """Overdue, unfinished tasks the viewer can see and hasn't dismissed at the current due date."""
    return (
        select(Task)
        .join(Task.project)
        .outerjoin(
            AlertDismissal,
            and_(
                AlertDismissal.task_id == Task.id,
                AlertDismissal.user_id == viewer.id,
                AlertDismissal.due_date == Task.due_date,
            ),
        )
        .where(
            _in_scope(viewer),
            Task.status != "done",
            Task.due_date < clock.today(),
            AlertDismissal.task_id.is_(None),
        )
    )


@router.get("/alerts", response_model=list[AlertOut])
def alerts(db: Session = Depends(get_db), user: User = Depends(current_user)):
    tasks = db.scalars(
        _active_alerts(user).options(contains_eager(Task.project), selectinload(Task.assignees))
    ).all()
    today = clock.today()
    out = [
        AlertOut(
            task=task_row(t),
            days_overdue=(today - t.due_date).days,
            assigned_to_me=any(u.id == user.id for u in t.assignees),
        )
        for t in tasks
    ]
    # Your own alerts first, then the longest overdue.
    out.sort(key=lambda a: (not a.assigned_to_me, -a.days_overdue, a.task.key))
    return out


@router.get("/alerts/count", response_model=AlertCount)
def alert_count(db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = _active_alerts(user).with_only_columns(func.count(Task.id))
    return AlertCount(count=db.scalar(stmt) or 0)


@router.post("/alerts/{task_id}/dismiss", status_code=204)
def dismiss_alert(task_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    task = task_for(db, user, task_id)
    if not task.is_overdue:
        raise Conflict("This task isn't overdue, so there's no alert to dismiss.")
    if not any(u.id == user.id for u in task.assignees):
        raise Forbidden("You can only dismiss alerts for tasks assigned to you.")
    dismissal = db.get(AlertDismissal, (user.id, task.id))
    if dismissal is None:
        db.add(AlertDismissal(user_id=user.id, task_id=task.id, due_date=task.due_date, dismissed_at=clock.now()))
    else:
        dismissal.due_date = task.due_date
        dismissal.dismissed_at = clock.now()
    db.commit()

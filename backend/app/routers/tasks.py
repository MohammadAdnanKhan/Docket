import csv
import io

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from .. import clock
from ..deps import current_user, get_db, manager_only
from ..errors import DomainError
from ..lifecycle import LABELS
from ..models import PRIORITIES, User
from ..schemas import (
    BulkAssign,
    BulkDue,
    BulkIn,
    BulkItemResult,
    BulkMove,
    BulkOut,
    CommentIn,
    MoveIn,
    TaskCreate,
    TaskDetail,
    TaskPage,
    TaskPatch,
)
from ..serializers import task_detail, task_row
from ..services import queries
from ..services import tasks as svc
from ..services.access import task_for

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=TaskPage)
def list_tasks(
    filters: queries.TaskFilters = Depends(queries.task_filters),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    items, total = queries.page_of_tasks(db, user, filters, page, page_size)
    return TaskPage(items=[task_row(t) for t in items], total=total, page=page, page_size=page_size)


@router.get("/ids", response_model=list[int])
def matching_task_ids(
    filters: queries.TaskFilters = Depends(queries.task_filters),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Ids of every match (up to the bulk limit), for "select all matching"."""
    return queries.matching_ids(db, user, filters, limit=200)


def _csv_cell(value: str) -> str:
    # Spreadsheet apps run cells that start with these characters as formulas.
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


@router.get("/export.csv")
def export_csv(
    filters: queries.TaskFilters = Depends(queries.task_filters),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    buf = io.StringIO()
    out = csv.writer(buf)
    out.writerow(["Key", "Title", "Project", "Status", "Priority", "Assignees", "Due date", "Overdue", "Last updated"])
    for t in queries.all_tasks(db, user, filters):
        out.writerow([
            t.key,
            _csv_cell(t.title),
            _csv_cell(t.project.name),
            LABELS[t.status],
            PRIORITIES[t.priority],
            "; ".join(u.name for u in t.assignees),
            t.due_date.isoformat() if t.due_date else "",
            "yes" if t.is_overdue else "",
            t.updated_at.strftime("%Y-%m-%d %H:%M UTC"),
        ])
    filename = f"docket-tasks-{clock.today().isoformat()}.csv"
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/bulk", response_model=BulkOut)
def bulk_update(body: BulkIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Apply one change to many tasks. Each task succeeds or fails on its own.

    Every task runs inside its own SAVEPOINT: a rejected task rolls back only its own
    changes and is reported with the reason, and the rest still go through.
    """
    results: list[BulkItemResult] = []
    action = body.action
    for task_id in dict.fromkeys(body.task_ids):
        key = None
        try:
            with db.begin_nested():
                task = task_for(db, user, task_id)
                key = task.key
                if isinstance(action, BulkMove):
                    svc.move_task(db, user, task, action.to)
                elif isinstance(action, BulkAssign) and action.mode == "add":
                    svc.assign(db, user, task, action.user_id)
                elif isinstance(action, BulkAssign):
                    svc.unassign(db, user, task, action.user_id)
                elif isinstance(action, BulkDue):
                    svc.update_task(db, user, task, TaskPatch(due_date=action.due_date))
            results.append(BulkItemResult(task_id=task_id, key=key, ok=True))
        except DomainError as e:
            results.append(BulkItemResult(task_id=task_id, key=key, ok=False, error=e.message))
    db.commit()
    ok = sum(r.ok for r in results)
    return BulkOut(succeeded=ok, failed=len(results) - ok, results=results)


@router.post("", response_model=TaskDetail, status_code=201)
def create_task(body: TaskCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
    task = svc.create_task(db, user, body)
    db.commit()
    return task_detail(db, task, user)


@router.get("/{task_id}", response_model=TaskDetail)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return task_detail(db, task_for(db, user, task_id), user)


@router.patch("/{task_id}", response_model=TaskDetail)
def update_task(task_id: int, body: TaskPatch, db: Session = Depends(get_db), user: User = Depends(current_user)):
    task = svc.update_task(db, user, task_for(db, user, task_id), body)
    db.commit()
    return task_detail(db, task, user)


@router.post("/{task_id}/move", response_model=TaskDetail)
def move_task(task_id: int, body: MoveIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    task = svc.move_task(db, user, task_for(db, user, task_id), body.to)
    db.commit()
    return task_detail(db, task, user)


@router.post("/{task_id}/comments", response_model=TaskDetail, status_code=201)
def add_comment(task_id: int, body: CommentIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    task = task_for(db, user, task_id)
    svc.add_comment(db, user, task, body.body)
    db.commit()
    return task_detail(db, task, user)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(manager_only)):
    svc.delete_task(db, user, task_for(db, user, task_id))
    db.commit()
    return Response(status_code=204)

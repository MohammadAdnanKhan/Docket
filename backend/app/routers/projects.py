from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..deps import current_user, get_db, manager_only
from ..models import User
from ..schemas import MembersIn, ProjectCreate, ProjectDetail, ProjectOut, ProjectPatch
from ..serializers import project_detail, project_out
from ..services import projects as svc
from ..services.access import project_for

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _detail(db: Session, project) -> ProjectDetail:
    return project_detail(project, svc.project_stats(db, [project.id])[project.id])


@router.get("", response_model=list[ProjectOut])
def list_projects(
    view: Literal["active", "archived", "all"] = "active",
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    projects = svc.list_projects(db, user, view)
    stats = svc.project_stats(db, [p.id for p in projects])
    return [project_out(p, stats[p.id]) for p in projects]


@router.post("", response_model=ProjectDetail, status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db), _: User = Depends(manager_only)):
    project = svc.create_project(db, body)
    db.commit()
    return _detail(db, project)


@router.get("/{project_id}", response_model=ProjectDetail)
def get_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _detail(db, project_for(db, user, project_id))


@router.patch("/{project_id}", response_model=ProjectDetail)
def update_project(
    project_id: int, body: ProjectPatch, db: Session = Depends(get_db), user: User = Depends(manager_only)
):
    project = svc.update_project(db, project_for(db, user, project_id), body)
    db.commit()
    return _detail(db, project)


@router.post("/{project_id}/archive", response_model=ProjectDetail)
def archive_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(manager_only)):
    project = svc.set_archived(project_for(db, user, project_id), True)
    db.commit()
    return _detail(db, project)


@router.post("/{project_id}/restore", response_model=ProjectDetail)
def restore_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(manager_only)):
    project = svc.set_archived(project_for(db, user, project_id), False)
    db.commit()
    return _detail(db, project)


@router.put("/{project_id}/members", response_model=ProjectDetail)
def set_members(
    project_id: int, body: MembersIn, db: Session = Depends(get_db), user: User = Depends(manager_only)
):
    project = svc.set_members(db, user, project_for(db, user, project_id), body.user_ids)
    db.commit()
    return _detail(db, project)

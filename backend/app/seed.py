"""Demo data: 6 people, 5 client projects (one archived), about 35 tasks with history.

Deterministic (fixed random seed) and relative to today, so the demo always has
overdue work, things due this week, and eight weeks of completions.

    python -m app.seed           # reset and seed the local database
    SEED_IF_EMPTY=1 on boot       # what the hosted instance uses
"""

import random
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import clock
from .db import Base, SessionLocal, engine, init_db
from .models import Project, Task, TaskEvent, User
from .lifecycle import LABELS
from .security import hash_password

DEMO_PASSWORD = "docket-demo"

PEOPLE = [
    ("Sarah Lee", "sarah@example.com", "manager"),
    ("David Cole", "david@example.com", "manager"),
    ("Tom Hart", "tom@example.com", "member"),
    ("Emma Hill", "emma@example.com", "member"),
    ("Jack Reed", "jack@example.com", "member"),
    ("Lucy Ward", "lucy@example.com", "member"),
]

# key, name, description, owner, members, archived
PROJECTS = [
    ("BAKE", "Bakery website", "New website with online orders.", "Sarah", ["Tom", "Emma"], False),
    ("GYM", "Gym booking app", "Members book classes from their phone.", "David", ["Jack", "Tom"], False),
    ("SHOP", "Online shop", "Product pages, cart and checkout.", "Sarah", ["Lucy", "Emma"], False),
    ("SCHOOL", "School portal", "Timetables and notices for staff.", "David", ["Lucy", "Jack", "Tom"], False),
    ("SALE", "Summer sale pages", "Landing pages for the summer sale. Finished.", "Sarah", ["Lucy", "Jack"], True),
]

TITLES = [
    "Kick-off meeting with the client", "Collect logins and access", "Sketch the main pages",
    "Design the home page", "Write the page text", "Set up hosting", "Build the contact form",
    "Connect online payments", "Add a cookie banner", "Check it works on phones",
    "Make images load faster", "Import the old customer list", "Set up email notifications",
    "Add search", "Write a short user guide", "Client review", "Fix bugs from the review",
    "Set up backups", "Prepare the launch checklist", "Go live", "Send the final invoice",
    "Train the client's staff",
]

DESCRIPTIONS = [
    "Keep it simple for the first version.",
    "Check with the client before starting.",
    "",
    "",
    "",
]

COMMENTS = [
    "Started on this today.",
    "The client is happy with it.",
    "Waiting for the client's photos.",
    "Moved the date after today's call.",
    "My part is done, needs a quick check.",
]

STATUS_PATHS = {
    "backlog": [],
    "in_progress": ["in_progress"],
    "in_review": ["in_progress", "in_review"],
    "done": ["in_progress", "in_review", "done"],
    "blocked_ip": ["in_progress", "blocked"],
    "blocked_ir": ["in_progress", "in_review", "blocked"],
}


def _reset(db: Session) -> None:
    db.close()
    Base.metadata.drop_all(engine)
    init_db(engine)


def seed(db: Session) -> None:
    rng = random.Random(21)
    now = clock.now()
    today = clock.today()

    pw = hash_password(DEMO_PASSWORD)
    users = {}
    for name, email, role in PEOPLE:
        u = User(name=name, email=email, role=role, password_hash=pw, created_at=now - timedelta(days=120))
        db.add(u)
        users[name.split()[0]] = u
    db.flush()

    events: list[TaskEvent] = []
    done_count = 0

    def ev(task: Task, actor: User, at: datetime, kind: str, *, field=None, old=None, new=None, body=None) -> None:
        events.append(TaskEvent(
            task_id=task.id, actor_id=actor.id, kind=kind, created_at=at,
            field=field, old_value=old, new_value=new, body=body,
        ))

    for key, name, desc, owner, member_names, archived in PROJECTS:
        owner_user = users[owner]
        members = [users[m] for m in member_names]
        project = Project(
            key=key, name=name, description=desc, owner=owner_user,
            created_at=now - timedelta(days=rng.randint(70, 110)),
        )
        project.members = [owner_user, *members]
        if archived:
            project.archived_at = now - timedelta(days=12)
        db.add(project)
        db.flush()

        titles = rng.sample(TITLES, rng.randint(6, 9))
        tasks: list[Task] = []
        for title in titles:
            kind = rng.choices(
                list(STATUS_PATHS), weights=[18, 22, 12, 40, 4, 4] if not archived else [0, 0, 0, 1, 0, 0]
            )[0]
            path = STATUS_PATHS[kind]
            if kind == "done":
                # Finished tasks take turns across the last eight weeks, so every week of the
                # chart has some. Each one started 4-18 days before it finished.
                if archived:
                    days_back = rng.randint(14, 50)  # before the project was archived
                else:
                    week = done_count % 8
                    done_count += 1
                    days_back = max(0, today.weekday() + 7 * week - rng.randint(0, 6))
                end = now - timedelta(days=days_back, minutes=rng.randint(20, 300))
                created = end - timedelta(days=rng.randint(4, 18))
                due = (end + timedelta(days=rng.randint(-3, 6))).date()
            else:
                end = now - timedelta(hours=rng.randint(2, 200))
                created = now - timedelta(days=rng.randint(12, 50), hours=rng.randint(0, 9))
                # About one open task in seven runs late; the rest are due over the next month.
                roll = rng.random()
                if roll < 0.15:
                    due = None
                elif roll < 0.29:
                    due = today - timedelta(days=rng.randint(1, 14))
                else:
                    due = today + timedelta(days=rng.randint(0, 30))
            number = project.next_task_number
            project.next_task_number += 1
            assignees = rng.sample(members, k=min(len(members), rng.choice([0, 1, 1, 1, 2])))
            task = Task(
                project=project, number=number, title=title, description=rng.choice(DESCRIPTIONS),
                priority=rng.choices([0, 1, 2, 3], weights=[2, 5, 3, 1])[0], due_date=due,
                created_by_id=owner_user.id, created_at=created, updated_at=created,
            )
            task.assignees = assignees
            db.add(task)
            db.flush()
            tasks.append(task)

            actor = owner_user
            ev(task, actor, created, "created", new=title)
            for a in assignees:
                ev(task, actor, created + timedelta(minutes=2), "assigned", new=a.name)

            # Walk the task through its status path, the last move landing on `end`.
            if path:
                end = max(end, created + timedelta(hours=len(path) * 3))
                step = (end - created) / len(path)
                previous, at = "backlog", created
                for i, status in enumerate(path, start=1):
                    at = created + step * i
                    who = rng.choice(assignees) if assignees else actor
                    ev(task, who, at, "changed", field="status", old=LABELS[previous], new=LABELS[status])
                    previous = status
                task.status = path[-1]
                if task.status == "blocked":
                    task.blocked_from = path[-2]
                if task.status == "done":
                    task.completed_at = at
                task.updated_at = at

            if rng.random() < 0.25:
                at = min(now, task.updated_at + timedelta(hours=rng.randint(1, 30)))
                author = rng.choice(assignees or [actor])
                ev(task, author, at, "comment", body=rng.choice(COMMENTS))
                task.updated_at = max(task.updated_at, at)

        # A few dependencies inside the project. A Done task only ever depends on Done tasks.
        for task in tasks[3:]:
            if rng.random() < 0.25:
                blocker = rng.choice(tasks[: tasks.index(task)])
                if task.status == "done" and blocker.status != "done":
                    continue
                task.blockers.append(blocker)
                ev(task, users[owner], task.created_at + timedelta(minutes=5), "blocker_added",
                   new=f"{key}-{blocker.number} {blocker.title}")

    db.flush()

    # Make sure the member demo account (Tom) has something overdue to dismiss.
    tom = users["Tom"]
    bake = db.scalar(select(Project).where(Project.key == "BAKE"))
    late = Task(
        project=bake, number=bake.next_task_number, title="Send the price list to the client",
        description="They need it before launch.", priority=2, status="in_progress",
        due_date=today - timedelta(days=3), created_by_id=users["Sarah"].id,
        created_at=now - timedelta(days=9), updated_at=now - timedelta(days=4),
    )
    bake.next_task_number += 1
    late.assignees = [tom]
    db.add(late)
    db.flush()
    ev(late, users["Sarah"], late.created_at, "created", new=late.title)
    ev(late, users["Sarah"], late.created_at + timedelta(minutes=1), "assigned", new=tom.name)
    ev(late, tom, now - timedelta(days=4), "changed", field="status", old="Backlog", new="In Progress")

    # And one task that is ready for review but can't be marked done, because the task it
    # waits on is unfinished. SUBMISSION.md suggests trying this first.
    shop = db.scalar(select(Project).where(Project.key == "SHOP"))
    waiting_on = db.scalar(
        select(Task).where(Task.project_id == shop.id, Task.status != "done").order_by(Task.number)
    )
    lucy = users["Lucy"]
    held = Task(
        project=shop, number=shop.next_task_number, title="Test the checkout from start to finish",
        description="", priority=2, status="in_review", due_date=today + timedelta(days=5),
        created_by_id=users["Sarah"].id, created_at=now - timedelta(days=10), updated_at=now - timedelta(days=1),
    )
    shop.next_task_number += 1
    held.assignees = [lucy]
    held.blockers = [waiting_on]
    db.add(held)
    db.flush()
    ev(held, users["Sarah"], held.created_at, "created", new=held.title)
    ev(held, users["Sarah"], held.created_at + timedelta(minutes=1), "assigned", new=lucy.name)
    ev(held, users["Sarah"], held.created_at + timedelta(minutes=3), "blocker_added",
       new=f"SHOP-{waiting_on.number} {waiting_on.title}")
    ev(held, lucy, now - timedelta(days=6), "changed", field="status", old="Backlog", new="In Progress")
    ev(held, lucy, now - timedelta(days=1), "changed", field="status", old="In Progress", new="In Review")

    db.add_all(events)
    db.commit()


def seed_if_empty(db: Session) -> None:
    if not db.scalar(select(func.count(User.id))):
        seed(db)


if __name__ == "__main__":
    with SessionLocal() as session:
        _reset(session)
    with SessionLocal() as session:
        seed(session)
        print(f"Seeded. Sign in as sarah@example.com (manager) or tom@example.com (member), password '{DEMO_PASSWORD}'.")

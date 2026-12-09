"""Demo data: 9 people, 10 client projects (one archived), ~130 tasks with history.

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
    ("Maya Okafor", "maya@example.com", "manager"),
    ("Tomas Lindqvist", "tomas@example.com", "manager"),
    ("Leo Brandt", "leo@example.com", "member"),
    ("Priya Raman", "priya@example.com", "member"),
    ("Sami Haddad", "sami@example.com", "member"),
    ("Iris Novak", "iris@example.com", "member"),
    ("Kofi Mensah", "kofi@example.com", "member"),
    ("Ana Ruiz", "ana@example.com", "member"),
    ("Jun Park", "jun@example.com", "member"),
]

# key, name, description, owner, members, archived
PROJECTS = [
    ("HAL", "Halden Bakery website", "Rebuild of the shop site with online pre-orders.", "Maya", ["Leo", "Priya", "Iris"], False),
    ("ORB", "Orbit Freight portal", "Customer portal for shipment tracking and invoices.", "Tomas", ["Sami", "Kofi", "Jun", "Leo"], False),
    ("MRW", "Marrow Clinic onboarding", "Patient intake forms and the staff handbook.", "Maya", ["Ana", "Priya"], False),
    ("PIN", "Pinesky retainer", "Monthly support and small improvements.", "Tomas", ["Iris", "Jun"], False),
    ("VLT", "Velt Insurance migration", "Moving policy records off the legacy CRM.", "Maya", ["Kofi", "Sami", "Ana", "Leo"], False),
    ("QRY", "Quarry Coffee app", "Loyalty app for iOS and Android.", "Tomas", ["Jun", "Priya", "Leo"], False),
    ("NBL", "Nobel Street rebrand", "New identity, signage and templates.", "Maya", ["Iris", "Ana"], False),
    ("TDE", "Tide Analytics dashboard", "Internal reporting dashboard for their ops team.", "Tomas", ["Sami", "Kofi"], False),
    ("FRN", "Fernwood School intranet", "Staff intranet with timetables and notices.", "Maya", ["Priya", "Jun"], False),
    ("KLP", "Kelp & Co. spring campaign", "Seasonal campaign landing pages. Wrapped up.", "Tomas", ["Iris", "Ana"], True),
]

TITLES = [
    "Kick-off workshop notes", "Audit the current sitemap", "Draft the content model",
    "Set up the staging environment", "Wireframe the checkout flow", "Write migration script for customer records",
    "Accessibility pass on forms", "Agree the analytics events", "Design the email templates",
    "Load test the search endpoint", "Hand over brand assets", "Fix date parsing on imported records",
    "Write the deploy runbook", "Review copy with the client", "Build the invoice PDF export",
    "Configure SSO for staff accounts", "Image optimisation pipeline", "Map legacy fields to the new schema",
    "Cookie consent banner", "Usability test with five customers", "Weekly status report template",
    "Set up error monitoring", "Translate the onboarding screens", "Prepare launch checklist",
    "Clean up duplicate contacts", "Push notification opt-in screen", "Timetable import from CSV",
    "Sign-off meeting with stakeholders", "Write release notes", "Archive the old site",
]

DESCRIPTIONS = [
    "Client asked for this in the last check-in. Keep it small for the first pass.",
    "See the shared folder for the latest brief. Questions go in the comments here.",
    "Blocked on access last time; credentials are now in the team vault.",
    "Needs a quick review from whoever owns the project before it goes out.",
    "",
]

COMMENTS = [
    "Picked this up, should have a first version by tomorrow.",
    "Client replied, they're happy with the direction.",
    "Waiting on the client for the final assets.",
    "Moved the deadline after the call this morning.",
    "Left notes in the doc, a couple of open questions.",
    "This turned out bigger than expected. Splitting the follow-up into a new task.",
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
    rng = random.Random(7)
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

        titles = rng.sample(TITLES, rng.randint(12, 18))
        tasks: list[Task] = []
        for title in titles:
            kind = rng.choices(
                list(STATUS_PATHS), weights=[18, 22, 12, 40, 4, 4] if not archived else [0, 0, 0, 1, 0, 0]
            )[0]
            path = STATUS_PATHS[kind]
            if kind == "done":
                # Finished at some point in the last eight weeks, started 4-18 days before that.
                end = now - timedelta(days=rng.randint(0, 52), hours=rng.randint(1, 8))
                created = end - timedelta(days=rng.randint(4, 18))
                due = (end + timedelta(days=rng.randint(-3, 6))).date()
            else:
                end = now - timedelta(hours=rng.randint(2, 200))
                created = now - timedelta(days=rng.randint(12, 50), hours=rng.randint(0, 9))
                # About one open task in six runs late; the rest are due over the next month.
                roll = rng.random()
                if roll < 0.15:
                    due = None
                elif roll < 0.32:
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

            if rng.random() < 0.35:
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

    # Make sure the member demo account (Leo) has something overdue to dismiss.
    leo = users["Leo"]
    hal = db.scalar(select(Project).where(Project.key == "HAL"))
    late = Task(
        project=hal, number=hal.next_task_number, title="Send the pre-order terms to the client",
        description="They need these before the soft launch.", priority=2, status="in_progress",
        due_date=today - timedelta(days=3), created_by_id=users["Maya"].id,
        created_at=now - timedelta(days=9), updated_at=now - timedelta(days=4),
    )
    hal.next_task_number += 1
    late.assignees = [leo]
    db.add(late)
    db.flush()
    ev(late, users["Maya"], late.created_at, "created", new=late.title)
    ev(late, users["Maya"], late.created_at + timedelta(minutes=1), "assigned", new=leo.name)
    ev(late, leo, now - timedelta(days=4), "changed", field="status", old="Backlog", new="In Progress")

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
        print(f"Seeded. Sign in as maya@example.com (manager) or leo@example.com (member), password '{DEMO_PASSWORD}'.")

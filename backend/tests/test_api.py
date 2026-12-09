from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app import clock
from conftest import move, walk

TODAY = clock.today()


# ---------- 1. roles are enforced on the server ----------


def test_members_cannot_do_manager_things(client, auth, people, project, make_task):
    task = make_task()
    pid = project["id"]
    member = auth["ann"]
    assert client.post("/api/projects", json={"key": "NOPE", "name": "x", "owner_id": people["ann"]}, headers=member).status_code == 403
    assert client.post(f"/api/projects/{pid}/archive", headers=member).status_code == 403
    assert client.put(f"/api/projects/{pid}/members", json={"user_ids": [people["boss"]]}, headers=member).status_code == 403
    assert client.patch(f"/api/projects/{pid}", json={"name": "Renamed"}, headers=member).status_code == 403
    assert client.delete(f"/api/tasks/{task['id']}", headers=member).status_code == 403
    assert client.delete(f"/api/tasks/{task['id']}", headers=auth["boss"]).status_code == 204


def test_members_only_see_their_projects(client, auth, project, make_task):
    task = make_task()
    outsider = auth["out"]
    assert client.get("/api/projects", headers=outsider).json() == []
    assert client.get(f"/api/projects/{project['id']}", headers=outsider).status_code == 404
    assert client.get(f"/api/tasks/{task['id']}", headers=outsider).status_code == 404
    assert client.get("/api/tasks", headers=outsider).json()["total"] == 0


def test_requests_without_a_token_are_rejected(client):
    assert client.get("/api/tasks").status_code == 401


# ---------- 2. archiving ----------


def test_archive_hides_project_and_its_tasks_but_keeps_them(client, auth, project, make_task):
    task = make_task()
    boss = auth["boss"]
    client.post(f"/api/projects/{project['id']}/archive", headers=boss)

    assert client.get("/api/projects", headers=boss).json() == []
    assert len(client.get("/api/projects?view=archived", headers=boss).json()) == 1
    assert client.get("/api/tasks", headers=boss).json()["total"] == 0
    assert client.get(f"/api/tasks?project_id={project['id']}", headers=boss).json()["total"] == 1

    r = client.patch(f"/api/tasks/{task['id']}", json={"title": "x"}, headers=boss)
    assert r.status_code == 409 and "archived" in r.json()["detail"]

    client.post(f"/api/projects/{project['id']}/restore", headers=boss)
    assert client.get("/api/tasks", headers=boss).json()["total"] == 1


# ---------- 4. lifecycle over HTTP ----------


def test_illegal_jump_is_rejected_with_reason(client, auth, make_task):
    task = make_task()
    r = move(client, auth["ann"], task["id"], "done")
    assert r.status_code == 409
    assert "In Review" in r.json()["detail"]


def test_detail_offers_only_legal_moves(client, auth, make_task):
    task = make_task()
    assert [m["to"] for m in task["moves"]] == ["in_progress"]
    t = walk(client, auth["ann"], task["id"], "in_progress", "blocked")
    assert t["blocked_from"] == "in_progress"
    assert [m["to"] for m in t["moves"]] == ["in_progress"]


def test_unfinished_blocker_holds_done(client, auth, make_task):
    blocker = make_task(title="First")
    task = make_task(title="Second", blocker_ids=[blocker["id"]])
    t = walk(client, auth["ann"], task["id"], "in_progress", "in_review")
    assert "done" not in [m["to"] for m in t["moves"]]
    assert [b["key"] for b in t["held_by"]] == ["ACME-1"]

    r = move(client, auth["ann"], task["id"], "done")
    assert r.status_code == 409 and "ACME-1" in r.json()["detail"]

    walk(client, auth["ann"], blocker["id"], "in_progress", "in_review", "done")
    assert walk(client, auth["ann"], task["id"], "done")["status"] == "done"


def test_reopen_clears_completion(client, auth, make_task):
    task = make_task()
    t = walk(client, auth["ann"], task["id"], "in_progress", "in_review", "done")
    assert t["completed_at"] is not None
    t = walk(client, auth["ann"], task["id"], "in_progress")
    assert t["completed_at"] is None


def test_dependency_cycles_are_refused(client, auth, make_task):
    a = make_task(title="A")
    b = make_task(title="B", blocker_ids=[a["id"]])
    c = make_task(title="C", blocker_ids=[b["id"]])
    r = client.patch(f"/api/tasks/{a['id']}", json={"blocker_ids": [c["id"]]}, headers=auth["ann"])
    assert r.status_code == 422 and "loop" in r.json()["detail"]


# ---------- 5. assignment ----------


def test_only_project_members_can_be_assigned(client, auth, people, make_task):
    task = make_task()
    r = client.patch(f"/api/tasks/{task['id']}", json={"assignee_ids": [people["out"]]}, headers=auth["ann"])
    assert r.status_code == 422


def test_removing_a_member_unassigns_them(client, auth, people, project, make_task):
    task = make_task(assignee_ids=[people["ben"]])
    r = client.put(
        f"/api/projects/{project['id']}/members",
        json={"user_ids": [people["boss"], people["ann"]]},
        headers=auth["boss"],
    )
    assert r.status_code == 200
    t = client.get(f"/api/tasks/{task['id']}", headers=auth["ann"]).json()
    assert t["assignees"] == []
    assert t["events"][-1]["kind"] == "unassigned"


def test_my_work_lists_only_my_tasks(client, auth, people, make_task):
    make_task(title="Mine", assignee_ids=[people["ann"]])
    make_task(title="Not mine", assignee_ids=[people["ben"]])
    titles = [t["title"] for t in client.get("/api/tasks?assignee=me", headers=auth["ann"]).json()["items"]]
    assert titles == ["Mine"]


# ---------- 6. server-side finding ----------


def test_search_filter_sort_and_paging(client, auth, make_task):
    for i in range(7):
        make_task(title=f"Invoice export {i}", priority=i % 4, due_date=str(TODAY + timedelta(days=i - 3)))
    make_task(title="Something else", description="mentions invoice in the body")
    h = auth["ann"]

    r = client.get("/api/tasks?q=invoice&page_size=3&page=1&sort=due", headers=h).json()
    assert r["total"] == 8 and len(r["items"]) == 3
    assert r["items"][0]["title"] == "Invoice export 0"

    overdue = client.get("/api/tasks?overdue=true", headers=h).json()
    assert overdue["total"] == 3 and all(t["overdue"] for t in overdue["items"])

    urgent = client.get("/api/tasks?priority=3", headers=h).json()
    assert {t["priority"] for t in urgent["items"]} == {3}

    assert client.get("/api/tasks?q=ACME-2", headers=h).json()["items"][0]["key"] == "ACME-2"
    assert client.get("/api/tasks?status=nope", headers=h).status_code == 422


def test_csv_export_respects_filters(client, auth, make_task):
    make_task(title="=HYPERLINK(evil)")
    make_task(title="Plain")
    r = client.get("/api/tasks/export.csv?q=plain", headers=auth["ann"])
    lines = r.text.strip().splitlines()
    assert r.headers["content-type"].startswith("text/csv")
    assert len(lines) == 2 and "Plain" in lines[1]
    everything = client.get("/api/tasks/export.csv", headers=auth["ann"]).text
    assert "'=HYPERLINK(evil)" in everything


# ---------- 7. bulk ----------


def test_bulk_reports_per_task(client, auth, make_task):
    started = make_task(title="Started")
    walk(client, auth["ann"], started["id"], "in_progress")
    fresh = make_task(title="Fresh")

    r = client.post(
        "/api/tasks/bulk",
        json={"task_ids": [started["id"], fresh["id"], 9999], "action": {"type": "status", "to": "in_review"}},
        headers=auth["ann"],
    ).json()
    assert r["succeeded"] == 1 and r["failed"] == 2
    by_id = {x["task_id"]: x for x in r["results"]}
    assert by_id[started["id"]]["ok"]
    assert "Backlog" in by_id[fresh["id"]]["error"]
    assert by_id[9999]["error"] == "Task not found."
    # The rejected task was left alone.
    assert client.get(f"/api/tasks/{fresh['id']}", headers=auth["ann"]).json()["status"] == "backlog"


def test_bulk_assign_and_due_date(client, auth, people, make_task):
    a, b = make_task(), make_task(assignee_ids=[people["ben"]])
    r = client.post(
        "/api/tasks/bulk",
        json={"task_ids": [a["id"], b["id"]], "action": {"type": "assign", "user_id": people["ben"], "mode": "add"}},
        headers=auth["ann"],
    ).json()
    assert [x["ok"] for x in r["results"]] == [True, False]
    assert "Already assigned" in r["results"][1]["error"]

    due = str(TODAY + timedelta(days=5))
    r = client.post(
        "/api/tasks/bulk",
        json={"task_ids": [a["id"], b["id"]], "action": {"type": "due_date", "due_date": due}},
        headers=auth["ann"],
    ).json()
    assert r["succeeded"] == 2


# ---------- 8. dashboard ----------


def test_dashboard_numbers(client, auth, people, make_task):
    make_task(due_date=str(TODAY - timedelta(days=2)), assignee_ids=[people["ann"]])
    make_task(due_date=str(TODAY))
    done = make_task()
    walk(client, auth["ann"], done["id"], "in_progress", "in_review", "done")

    d = client.get("/api/dashboard", headers=auth["ann"]).json()
    assert d["open"] == 2
    assert d["overdue"] == 1
    assert d["due_this_week"] == 1
    assert d["completed_this_week"] == 1
    assert d["completions"][-1]["count"] == 1 and len(d["completions"]) == 8
    assert {s["key"]: s["count"] for s in d["by_status"]}["backlog"] == 2
    ann = next(x for x in d["by_assignee"] if x["user"] and x["user"]["id"] == people["ann"])
    assert ann == {**ann, "open": 1, "overdue": 1}


# ---------- 9. history ----------


def test_timeline_records_everything_in_order(client, auth, people, make_task):
    task = make_task()
    h = auth["ann"]
    client.patch(f"/api/tasks/{task['id']}", json={"priority": 3, "assignee_ids": [people["ben"]]}, headers=h)
    walk(client, h, task["id"], "in_progress")
    t = client.post(f"/api/tasks/{task['id']}/comments", json={"body": "On it"}, headers=h).json()

    kinds = [(e["kind"], e["field"]) for e in t["events"]]
    assert kinds == [("created", None), ("changed", "priority"), ("assigned", None), ("changed", "status"), ("comment", None)]
    prio = t["events"][1]
    assert (prio["old_value"], prio["new_value"], prio["actor"]["name"]) == ("Medium", "Urgent", "Ann")


def test_timeline_cannot_be_rewritten(client, auth, db_session, make_task):
    task = make_task()
    t = client.post(f"/api/tasks/{task['id']}/comments", json={"body": "hi"}, headers=auth["boss"]).json()
    event_id = t["events"][-1]["id"]
    # No route exists for editing or deleting events...
    assert client.delete(f"/api/tasks/{task['id']}/comments/{event_id}", headers=auth["boss"]).status_code in (404, 405)
    # ...and the database refuses even if some future code tried.
    with db_session() as db, pytest.raises(DatabaseError):
        db.execute(text("UPDATE task_events SET body = 'edited' WHERE id = :id"), {"id": event_id})
    with db_session() as db, pytest.raises(DatabaseError):
        db.execute(text("DELETE FROM task_events WHERE id = :id"), {"id": event_id})


def test_deleted_task_keeps_its_history(client, auth, make_task, db_session):
    task = make_task()
    client.delete(f"/api/tasks/{task['id']}", headers=auth["boss"])
    assert client.get(f"/api/tasks/{task['id']}", headers=auth["boss"]).status_code == 404
    with db_session() as db:
        kinds = db.execute(text("SELECT kind FROM task_events WHERE task_id = :id"), {"id": task["id"]}).scalars().all()
    assert kinds == ["created", "deleted"]


# ---------- 10. alerts ----------


def test_alert_dismissal_and_return(client, auth, people, make_task):
    late = make_task(due_date=str(TODAY - timedelta(days=1)), assignee_ids=[people["ann"]])
    h = auth["ann"]
    assert client.get("/api/alerts/count", headers=h).json()["count"] == 1

    # Ben can see it but it isn't his, so he can't dismiss it.
    assert client.post(f"/api/alerts/{late['id']}/dismiss", headers=auth["ben"]).status_code == 403

    assert client.post(f"/api/alerts/{late['id']}/dismiss", headers=h).status_code == 204
    assert client.get("/api/alerts/count", headers=h).json()["count"] == 0
    assert client.get("/api/alerts/count", headers=auth["ben"]).json()["count"] == 1

    # Moving the due date (still in the past) brings the alert back.
    client.patch(f"/api/tasks/{late['id']}", json={"due_date": str(TODAY - timedelta(days=2))}, headers=auth["boss"])
    alerts = client.get("/api/alerts", headers=h).json()
    assert [a["task"]["id"] for a in alerts] == [late["id"]]
    assert alerts[0]["assigned_to_me"] and alerts[0]["days_overdue"] == 2


def test_cannot_dismiss_a_task_that_is_not_overdue(client, auth, people, make_task):
    task = make_task(due_date=str(TODAY + timedelta(days=3)), assignee_ids=[people["ann"]])
    assert client.post(f"/api/alerts/{task['id']}/dismiss", headers=auth["ann"]).status_code == 409

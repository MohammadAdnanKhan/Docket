import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Status, type TaskDetail, type TaskEvent } from "../api";
import { PRIORITY_LABEL, STATUS_LABEL, formatDay, formatStamp } from "../format";
import { useOpenTask } from "../hooks";
import { Avatar, ErrorNote, PeoplePicker, PriorityBars, StatusTag } from "./bits";

const STATIONS: Status[] = ["backlog", "in_progress", "in_review", "done"];

/** Where the task sits in its lifecycle. Blocked hangs off the station it was blocked from. */
function LifecycleRail({ task }: { task: TaskDetail }) {
  const here = task.status === "blocked" ? task.blocked_from! : task.status;
  const at = STATIONS.indexOf(here);
  return (
    <ol className="lifecycle" aria-label={`Status: ${STATUS_LABEL[task.status]}`}>
      {STATIONS.map((s, i) => {
        const state = i < at ? "past" : i === at ? "here" : "ahead";
        const blocked = i === at && task.status === "blocked";
        return (
          <li key={s} className={`lifecycle__stop is-${state} ${blocked ? "is-blocked" : ""}`}>
            <span className="lifecycle__node" aria-hidden />
            <span className="lifecycle__name">{STATUS_LABEL[s]}</span>
            {blocked && <span className="lifecycle__flag">Blocked</span>}
          </li>
        );
      })}
    </ol>
  );
}

const FIELD_LABEL: Record<string, string> = {
  title: "title",
  description: "description",
  priority: "priority",
  due_date: "due date",
  status: "status",
};

function displayValue(field: string | null, v: string | null) {
  if (v === null) return <em>none</em>;
  if (field === "due_date") return <b>{formatDay(v)}</b>;
  return <b>{v}</b>;
}

function EventLine({ e }: { e: TaskEvent }) {
  const who = <b>{e.actor.name}</b>;
  switch (e.kind) {
    case "created":
      return <>{who} created the task</>;
    case "comment":
      return <>{who} commented</>;
    case "assigned":
      return <>{who} assigned {displayValue(null, e.new_value)}</>;
    case "unassigned":
      return (
        <>
          {who} unassigned {displayValue(null, e.old_value)}
          {e.body && <span className="muted"> ({e.body.toLowerCase()})</span>}
        </>
      );
    case "blocker_added":
      return <>{who} added blocker {displayValue(null, e.new_value)}</>;
    case "blocker_removed":
      return <>{who} removed blocker {displayValue(null, e.old_value)}</>;
    case "deleted":
      return <>{who} deleted the task</>;
    case "changed":
      if (e.field === "status")
        return (
          <>
            {who} moved it from {displayValue(null, e.old_value)} to {displayValue(null, e.new_value)}
          </>
        );
      if (e.field === "description") return <>{who} edited the description</>;
      return (
        <>
          {who} changed the {FIELD_LABEL[e.field ?? ""] ?? e.field} from {displayValue(e.field, e.old_value)} to{" "}
          {displayValue(e.field, e.new_value)}
        </>
      );
  }
}

function Timeline({ events }: { events: TaskEvent[] }) {
  return (
    <ol className="timeline">
      {events.map((e) => (
        <li key={e.id} className={`timeline__item timeline__item--${e.kind}`}>
          <div className="timeline__line">
            <EventLine e={e} />
            <time dateTime={e.created_at}>{formatStamp(e.created_at)}</time>
          </div>
          {e.kind === "comment" && <p className="timeline__comment">{e.body}</p>}
          {e.kind === "changed" && e.field === "description" && (
            <details className="timeline__diff">
              <summary>Show change</summary>
              <p>
                <span className="muted">Before:</span> {e.old_value || <em>empty</em>}
              </p>
              <p>
                <span className="muted">After:</span> {e.new_value || <em>empty</em>}
              </p>
            </details>
          )}
        </li>
      ))}
    </ol>
  );
}

export default function TaskDrawer({ taskId, onClose }: { taskId: number; onClose: () => void }) {
  const qc = useQueryClient();
  const openTask = useOpenTask();
  const panel = useRef<HTMLElement>(null);
  const task = useQuery({ queryKey: ["task", taskId], queryFn: () => api.task(taskId) });
  const projectId = task.data?.project.id;
  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.project(projectId!),
    enabled: !!projectId,
  });
  const siblings = useQuery({
    queryKey: ["tasks", { project_id: String(projectId), page_size: "200", sort: "due" }],
    queryFn: () => api.tasks({ project_id: String(projectId), page_size: "200", sort: "due" }),
    enabled: !!projectId,
  });

  const [editing, setEditing] = useState<null | "title" | "description" | "people" | "blockers">(null);
  const [draft, setDraft] = useState<string>("");
  const [ids, setIds] = useState<number[]>([]);
  const [comment, setComment] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && !document.querySelector("dialog[open]") && onClose();
    window.addEventListener("keydown", onKey);
    panel.current?.focus();
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const save = useMutation({
    mutationFn: (fn: () => Promise<TaskDetail>) => fn(),
    onSuccess: (t) => {
      qc.setQueryData(["task", taskId], t);
      setEditing(null);
      setComment("");
      qc.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "task" });
    },
  });
  const remove = useMutation({
    mutationFn: () => api.deleteTask(taskId),
    onSuccess: () => {
      qc.invalidateQueries();
      onClose();
    },
  });

  const t = task.data;

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="drawer" ref={panel} tabIndex={-1} aria-label={t ? `${t.key} ${t.title}` : "Task"}>
        {task.isLoading && <p className="drawer__pad muted">Loading task…</p>}
        <ErrorNote error={task.error} />
        {t && (
          <>
            <header className="drawer__head">
              <div>
                <span className="key">{t.key}</span>
                <Link className="drawer__project" to={`/projects/${t.project.id}`} onClick={onClose}>
                  {t.project.name}
                </Link>
              </div>
              <button className="icon-btn" onClick={onClose} aria-label="Close task">
                ×
              </button>
            </header>

            <div className="drawer__pad">
              {!t.can_edit && (
                <p className="notice">This project is archived. Its tasks are read-only until it's restored.</p>
              )}

              {editing === "title" ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    save.mutate(() => api.updateTask(t.id, { title: draft }));
                  }}
                >
                  <input
                    className="title-input"
                    value={draft}
                    autoFocus
                    maxLength={200}
                    onChange={(e) => setDraft(e.target.value)}
                    onBlur={() => draft.trim() && draft !== t.title ? save.mutate(() => api.updateTask(t.id, { title: draft })) : setEditing(null)}
                  />
                </form>
              ) : (
                <h2
                  className={`drawer__title ${t.can_edit ? "is-editable" : ""}`}
                  onClick={() => {
                    if (!t.can_edit) return;
                    setDraft(t.title);
                    setEditing("title");
                  }}
                >
                  {t.title}
                </h2>
              )}

              <LifecycleRail task={t} />

              {t.moves.length > 0 && (
                <div className="moves">
                  {t.moves.map((m, i) => (
                    <button
                      key={m.to}
                      className={i === 0 && m.to !== "blocked" ? "btn btn--ink" : "btn"}
                      disabled={save.isPending}
                      onClick={() => save.mutate(() => api.moveTask(t.id, m.to))}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              )}
              {t.held_by.length > 0 && t.status === "in_review" && (
                <p className="held">
                  Can't be marked done until {t.held_by.map((b) => b.key).join(", ")}{" "}
                  {t.held_by.length === 1 ? "is" : "are"} finished.
                </p>
              )}
              <ErrorNote error={save.error} />

              <dl className="facts">
                <dt>Priority</dt>
                <dd>
                  {t.can_edit ? (
                    <select
                      className="bare-select"
                      value={t.priority}
                      onChange={(e) => save.mutate(() => api.updateTask(t.id, { priority: Number(e.target.value) }))}
                    >
                      {PRIORITY_LABEL.map((l, i) => (
                        <option key={l} value={i}>
                          {l}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <PriorityBars value={t.priority} showLabel />
                  )}
                </dd>

                <dt>Due</dt>
                <dd>
                  <input
                    type="date"
                    className={`bare-date ${t.overdue ? "is-late" : ""}`}
                    value={t.due_date ?? ""}
                    disabled={!t.can_edit}
                    onChange={(e) => save.mutate(() => api.updateTask(t.id, { due_date: e.target.value || null }))}
                  />
                  {t.overdue && <span className="late-tag">Overdue</span>}
                </dd>

                <dt>Assigned</dt>
                <dd>
                  {editing === "people" ? (
                    <div className="inline-edit">
                      <PeoplePicker people={project.data?.members ?? []} selected={ids} onChange={setIds} />
                      <div className="row">
                        <button className="btn btn--ink" onClick={() => save.mutate(() => api.updateTask(t.id, { assignee_ids: ids }))}>
                          Save people
                        </button>
                        <button className="btn btn--quiet" onClick={() => setEditing(null)}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="people-line">
                      {t.assignees.length === 0 && <span className="muted">Nobody yet</span>}
                      {t.assignees.map((u) => (
                        <span key={u.id} className="person">
                          <Avatar user={u} size={22} /> {u.name}
                        </span>
                      ))}
                      {t.can_edit && (
                        <button
                          className="link-btn"
                          onClick={() => {
                            setIds(t.assignees.map((u) => u.id));
                            setEditing("people");
                          }}
                        >
                          Change
                        </button>
                      )}
                    </div>
                  )}
                </dd>

                <dt>Blocked by</dt>
                <dd>
                  {editing === "blockers" ? (
                    <div className="inline-edit">
                      <div className="picker picker--tasks">
                        {(siblings.data?.items ?? [])
                          .filter((s) => s.id !== t.id)
                          .map((s) => (
                            <label key={s.id} className={`picker__item ${ids.includes(s.id) ? "is-on" : ""}`}>
                              <input
                                type="checkbox"
                                checked={ids.includes(s.id)}
                                onChange={() =>
                                  setIds(ids.includes(s.id) ? ids.filter((x) => x !== s.id) : [...ids, s.id])
                                }
                              />
                              <span className="key">{s.key}</span>
                              <span className="picker__title">{s.title}</span>
                              <StatusTag status={s.status} />
                            </label>
                          ))}
                      </div>
                      <div className="row">
                        <button className="btn btn--ink" onClick={() => save.mutate(() => api.updateTask(t.id, { blocker_ids: ids }))}>
                          Save blockers
                        </button>
                        <button className="btn btn--quiet" onClick={() => setEditing(null)}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="refs">
                      {t.blockers.length === 0 && <span className="muted">Nothing</span>}
                      {t.blockers.map((b) => (
                        <button key={b.id} className="ref" onClick={() => openTask(b.id)}>
                          <span className="key">{b.key}</span> {b.title} <StatusTag status={b.status} />
                        </button>
                      ))}
                      {t.can_edit && (
                        <button
                          className="link-btn"
                          onClick={() => {
                            setIds(t.blockers.map((b) => b.id));
                            setEditing("blockers");
                          }}
                        >
                          Change
                        </button>
                      )}
                    </div>
                  )}
                </dd>

                {t.blocking.length > 0 && (
                  <>
                    <dt>Holding up</dt>
                    <dd className="refs">
                      {t.blocking.map((b) => (
                        <button key={b.id} className="ref" onClick={() => openTask(b.id)}>
                          <span className="key">{b.key}</span> {b.title} <StatusTag status={b.status} />
                        </button>
                      ))}
                    </dd>
                  </>
                )}
              </dl>

              <section className="drawer__section">
                <h3>Description</h3>
                {editing === "description" ? (
                  <div className="inline-edit">
                    <textarea rows={6} value={draft} autoFocus onChange={(e) => setDraft(e.target.value)} />
                    <div className="row">
                      <button className="btn btn--ink" onClick={() => save.mutate(() => api.updateTask(t.id, { description: draft }))}>
                        Save description
                      </button>
                      <button className="btn btn--quiet" onClick={() => setEditing(null)}>
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div
                    className={`prose ${t.can_edit ? "is-editable" : ""}`}
                    onClick={() => {
                      if (!t.can_edit) return;
                      setDraft(t.description);
                      setEditing("description");
                    }}
                  >
                    {t.description || <span className="muted">{t.can_edit ? "Add a description" : "No description"}</span>}
                  </div>
                )}
              </section>

              <section className="drawer__section">
                <h3>History</h3>
                <Timeline events={t.events} />
                <form
                  className="comment-box"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (comment.trim()) save.mutate(() => api.comment(t.id, comment));
                  }}
                >
                  <textarea
                    rows={2}
                    placeholder="Write a comment. Comments can't be edited once posted."
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) e.currentTarget.form?.requestSubmit();
                    }}
                  />
                  <button className="btn btn--ink" disabled={!comment.trim() || save.isPending}>
                    Post comment
                  </button>
                </form>
              </section>

              {t.can_delete && (
                <footer className="drawer__danger">
                  {confirmDelete ? (
                    <>
                      <span>Delete {t.key}? Its history is kept, but it leaves every list.</span>
                      <button className="btn btn--danger" onClick={() => remove.mutate()} disabled={remove.isPending}>
                        Delete task
                      </button>
                      <button className="btn btn--quiet" onClick={() => setConfirmDelete(false)}>
                        Keep it
                      </button>
                    </>
                  ) : (
                    <button className="link-btn link-btn--danger" onClick={() => setConfirmDelete(true)}>
                      Delete task
                    </button>
                  )}
                  <ErrorNote error={remove.error} />
                </footer>
              )}
            </div>
          </>
        )}
      </aside>
    </>
  );
}

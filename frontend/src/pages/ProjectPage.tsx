import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useMe } from "../auth";
import { STATUS_LABEL, STATUS_ORDER } from "../format";
import { useOpenTask } from "../hooks";
import { Avatar, AvatarStack, DueDate, ErrorNote, PriorityBars } from "../components/bits";
import NewTaskDialog from "../components/NewTaskDialog";
import { MembersDialog, ProjectDialog } from "../components/ProjectDialogs";

export default function ProjectPage() {
  const id = Number(useParams().id);
  const me = useMe();
  const qc = useQueryClient();
  const openTask = useOpenTask();
  const [dialog, setDialog] = useState<null | "edit" | "members" | "task">(null);

  const project = useQuery({ queryKey: ["project", id], queryFn: () => api.project(id) });
  const tasks = useQuery({
    queryKey: ["tasks", { project_id: String(id), page_size: "200", sort: "priority" }],
    queryFn: () => api.tasks({ project_id: String(id), page_size: "200", sort: "priority" }),
  });
  const toggleArchive = useMutation({
    mutationFn: () => (project.data!.archived ? api.restoreProject(id) : api.archiveProject(id)),
    onSuccess: () => qc.invalidateQueries(),
  });

  if (project.error) return <div className="page"><ErrorNote error={project.error} /></div>;
  const p = project.data;
  if (!p) return <div className="page muted">Loading…</div>;
  const manager = me.role === "manager";

  return (
    <div className="page">
      <Link to="/projects" className="back">
        Projects
      </Link>
      <header className="page__head">
        <div>
          <h1>
            <span className="project-key">{p.key}</span>
            {p.name}
          </h1>
          {p.description && <p className="page__sub">{p.description}</p>}
        </div>
        <div className="row">
          {manager && (
            <>
              <button className="btn" onClick={() => setDialog("edit")}>
                Edit
              </button>
              <button className="btn" onClick={() => toggleArchive.mutate()} disabled={toggleArchive.isPending}>
                {p.archived ? "Restore" : "Archive"}
              </button>
            </>
          )}
          {!p.archived && (
            <button className="btn btn--ink" onClick={() => setDialog("task")}>
              New task
            </button>
          )}
        </div>
      </header>
      <ErrorNote error={toggleArchive.error} />

      {p.archived && (
        <p className="notice">
          Archived. This project and its tasks are hidden from the overview, lists and alerts, and are read-only.
        </p>
      )}

      <div className="crew">
        <span className="crew__owner">
          <Avatar user={p.owner} size={26} />
          <span>
            <b>{p.owner.name}</b> owns this project
          </span>
        </span>
        <span className="crew__people">
          {p.members
            .filter((m) => m.id !== p.owner.id)
            .map((m) => (
              <Avatar key={m.id} user={m} size={26} />
            ))}
        </span>
        {manager && !p.archived && (
          <button className="link-btn" onClick={() => setDialog("members")}>
            Change people
          </button>
        )}
      </div>

      <div className="lanes">
        {STATUS_ORDER.map((s) => {
          const lane = tasks.data?.items.filter((t) => t.status === s) ?? [];
          return (
            <section key={s} className={`lane lane--${s}`}>
              <h2>
                {STATUS_LABEL[s]} <span className="muted">{lane.length}</span>
              </h2>
              <ul>
                {lane.map((t) => (
                  <li key={t.id}>
                    <button className="chit" onClick={() => openTask(t.id)}>
                      <span className="chit__title">{t.title}</span>
                      <span className="chit__foot">
                        <span className="key">{t.key}</span>
                        <PriorityBars value={t.priority} />
                        <DueDate date={t.due_date} done={t.status === "done"} />
                        <AvatarStack users={t.assignees} max={2} />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>

      {dialog === "edit" && <ProjectDialog project={p} onClose={() => setDialog(null)} />}
      {dialog === "members" && <MembersDialog project={p} onClose={() => setDialog(null)} />}
      {dialog === "task" && <NewTaskDialog projectId={p.id} onClose={() => setDialog(null)} />}
    </div>
  );
}

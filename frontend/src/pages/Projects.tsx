import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useMe } from "../auth";
import { Avatar, ErrorNote } from "../components/bits";
import { ProjectDialog } from "../components/ProjectDialogs";

export default function Projects() {
  const me = useMe();
  const [view, setView] = useState<"active" | "archived">("active");
  const [creating, setCreating] = useState(false);
  const projects = useQuery({ queryKey: ["projects", view], queryFn: () => api.projects(view) });

  return (
    <div className="page">
      <header className="page__head">
        <div>
          <h1>Projects</h1>
          <p className="page__sub">
            {me.role === "manager" ? "Every client project." : "The client projects you're on."}
          </p>
        </div>
        <div className="row">
          <div className="segmented" role="group" aria-label="Show">
            <button className={view === "active" ? "is-on" : ""} onClick={() => setView("active")}>
              Active
            </button>
            <button className={view === "archived" ? "is-on" : ""} onClick={() => setView("archived")}>
              Archived
            </button>
          </div>
          {me.role === "manager" && (
            <button className="btn btn--ink" onClick={() => setCreating(true)}>
              New project
            </button>
          )}
        </div>
      </header>
      <ErrorNote error={projects.error} />

      <ul className="projects">
        {projects.data?.map((p) => (
          <li key={p.id}>
            <Link to={`/projects/${p.id}`} className="project-row">
              <span className="project-row__key">{p.key}</span>
              <span className="project-row__main">
                <span className="project-row__name">{p.name}</span>
                <span className="project-row__desc">{p.description}</span>
              </span>
              <span className="project-row__owner">
                <Avatar user={p.owner} size={22} />
                {p.owner.name}
              </span>
              <span className="project-row__stat">
                <b>{p.open_count}</b> open
              </span>
              <span className={`project-row__stat ${p.overdue_count ? "is-late" : ""}`}>
                <b>{p.overdue_count}</b> overdue
              </span>
              <span className="project-row__stat muted">{p.member_count} people</span>
            </Link>
          </li>
        ))}
      </ul>
      {projects.data?.length === 0 && (
        <div className="empty">
          <p>{view === "archived" ? "No archived projects." : "You're not on any projects yet. A manager can add you."}</p>
        </div>
      )}
      {creating && <ProjectDialog onClose={() => setCreating(false)} />}
    </div>
  );
}

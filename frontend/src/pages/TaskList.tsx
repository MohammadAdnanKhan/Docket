import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
import { api, type Status, type TaskQuery } from "../api";
import { useMe } from "../auth";
import { PRIORITY_LABEL, STATUS_LABEL, timeAgo } from "../format";
import { useOpenTask } from "../hooks";
import { AvatarStack, DueDate, ErrorNote, PriorityBars, StatusTag } from "../components/bits";
import BulkBar from "../components/BulkBar";
import NewTaskDialog from "../components/NewTaskDialog";

const PAGE_SIZE = 25;
const FILTER_KEYS = ["q", "project_id", "status", "assignee", "priority", "overdue", "sort", "order", "page"];

export default function TaskList({ mode }: { mode: "all" | "mine" }) {
  const me = useMe();
  const [params, setParams] = useSearchParams();
  const openTask = useOpenTask();
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [creating, setCreating] = useState(false);
  const [search, setSearch] = useState(params.get("q") ?? "");

  const get = (k: string) => params.get(k) ?? "";
  const statusParam = get("status") || (mode === "mine" ? "open" : "");

  // The URL is the source of truth for filters, so a filtered view can be shared or reloaded.
  const query: TaskQuery = useMemo(
    () => ({
      q: get("q"),
      project_id: get("project_id"),
      status: statusParam === "any" ? "" : statusParam,
      assignee: mode === "mine" ? "me" : get("assignee"),
      priority: get("priority"),
      overdue: get("overdue"),
      sort: get("sort") || "updated",
      order: get("order"),
    }),
    [params, mode],
  );
  const page = Number(get("page")) || 1;

  const list = useQuery({
    queryKey: ["tasks", { ...query, page, mode }],
    queryFn: () => api.tasks({ ...query, page: String(page), page_size: String(PAGE_SIZE) }),
    placeholderData: keepPreviousData,
  });
  const projects = useQuery({ queryKey: ["projects", "all"], queryFn: () => api.projects("all") });
  const users = useQuery({ queryKey: ["users"], queryFn: api.users });

  const setFilter = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v);
    else next.delete(k);
    if (k !== "page") next.delete("page");
    setParams(next, { replace: true });
  };

  // Debounce typing into the search box before it hits the URL (and the server).
  useEffect(() => {
    const id = setTimeout(() => search !== get("q") && setFilter("q", search), 300);
    return () => clearTimeout(id);
  }, [search]);

  // A selection made under one set of filters shouldn't silently carry over to another.
  const filterSignature = JSON.stringify(query);
  useEffect(() => setSelected(new Set()), [filterSignature]);

  const selectAll = useMutation({
    mutationFn: () => api.taskIds(query),
    onSuccess: (ids) => setSelected(new Set(ids)),
  });
  const exportCsv = useMutation({ mutationFn: () => api.exportCsv(query) });

  const data = list.data;
  const items = data?.items ?? [];
  const pageIds = items.map((t) => t.id);
  const allOnPage = pageIds.length > 0 && pageIds.every((id) => selected.has(id));
  const hasFilters = FILTER_KEYS.some((k) => params.has(k) && k !== "sort" && k !== "order");
  const first = data ? (data.page - 1) * data.page_size + 1 : 0;
  const last = data ? Math.min(data.total, data.page * data.page_size) : 0;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  const toggle = (id: number) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };

  return (
    <div className="page">
      <header className="page__head">
        <div>
          <h1>{mode === "mine" ? "My work" : "All tasks"}</h1>
          <p className="page__sub">
            {mode === "mine"
              ? `Everything assigned to you, ${me.name.split(" ")[0]}, across every project.`
              : "Every task in the projects you can see."}
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => exportCsv.mutate()} disabled={exportCsv.isPending || !data?.total}>
            Export CSV
          </button>
          <button className="btn btn--ink" onClick={() => setCreating(true)}>
            New task
          </button>
        </div>
      </header>
      <ErrorNote error={exportCsv.error} />

      <div className="filters">
        <input
          className="filters__search"
          type="search"
          placeholder="Search titles and descriptions"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          data-search
          aria-label="Search tasks"
        />
        <select value={get("project_id")} onChange={(e) => setFilter("project_id", e.target.value)} aria-label="Project">
          <option value="">All projects</option>
          {projects.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.key} {p.name}
              {p.archived ? " (archived)" : ""}
            </option>
          ))}
        </select>
        <select value={statusParam} onChange={(e) => setFilter("status", e.target.value)} aria-label="Status">
          <option value={mode === "mine" ? "any" : ""}>Any status</option>
          <option value="open">Not done</option>
          {(Object.keys(STATUS_LABEL) as Status[]).map((s) => (
            <option key={s} value={s}>
              {STATUS_LABEL[s]}
            </option>
          ))}
        </select>
        {mode === "all" && (
          <select value={get("assignee")} onChange={(e) => setFilter("assignee", e.target.value)} aria-label="Assignee">
            <option value="">Anyone</option>
            <option value="me">Me</option>
            <option value="none">Unassigned</option>
            {users.data?.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        )}
        <select value={get("priority")} onChange={(e) => setFilter("priority", e.target.value)} aria-label="Priority">
          <option value="">Any priority</option>
          {PRIORITY_LABEL.map((l, i) => (
            <option key={l} value={i}>
              {l}
            </option>
          ))}
        </select>
        <label className={`toggle ${get("overdue") ? "is-on" : ""}`}>
          <input type="checkbox" checked={!!get("overdue")} onChange={(e) => setFilter("overdue", e.target.checked ? "true" : "")} />
          Overdue only
        </label>
        <span className="filters__spacer" />
        <label className="sort">
          <span className="muted">Sort</span>
          <select value={query.sort} onChange={(e) => setFilter("sort", e.target.value)}>
            <option value="updated">Last updated</option>
            <option value="due">Due date</option>
            <option value="priority">Priority</option>
          </select>
          <button
            className="icon-btn"
            onClick={() => setFilter("order", flipOrder(query.sort!, query.order!))}
            aria-label="Reverse order"
            title="Reverse order"
          >
            {isAscending(query.sort!, query.order!) ? "↑" : "↓"}
          </button>
        </label>
      </div>

      <div className="table-wrap" aria-busy={list.isFetching}>
        <table className="tasks">
          <thead>
            <tr>
              <th className="tasks__check">
                <input
                  type="checkbox"
                  aria-label="Select this page"
                  checked={allOnPage}
                  onChange={() => {
                    const next = new Set(selected);
                    pageIds.forEach((id) => (allOnPage ? next.delete(id) : next.add(id)));
                    setSelected(next);
                  }}
                />
              </th>
              <th>Task</th>
              <th>Status</th>
              <th>Priority</th>
              <th>People</th>
              <th>Due</th>
              <th className="tasks__updated">Updated</th>
            </tr>
          </thead>
          <tbody>
            {items.map((t) => (
              <tr key={t.id} className={selected.has(t.id) ? "is-selected" : ""} onClick={() => openTask(t.id)}>
                <td className="tasks__check" onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" checked={selected.has(t.id)} onChange={() => toggle(t.id)} aria-label={`Select ${t.key}`} />
                </td>
                <td>
                  <button className="tasks__title" onClick={(e) => (e.stopPropagation(), openTask(t.id))}>
                    {t.title}
                  </button>
                  <span className="tasks__meta">
                    <span className="key">{t.key}</span> {t.project.name}
                  </span>
                </td>
                <td>
                  <StatusTag status={t.status} />
                </td>
                <td>
                  <PriorityBars value={t.priority} />
                </td>
                <td>
                  <AvatarStack users={t.assignees} />
                </td>
                <td>
                  <DueDate date={t.due_date} done={t.status === "done"} />
                </td>
                <td className="tasks__updated muted">{timeAgo(t.updated_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {data && data.total === 0 && (
          <div className="empty">
            <p>{mode === "mine" && !hasFilters ? "Nothing is assigned to you right now." : "No tasks match these filters."}</p>
            {hasFilters && (
              <button
                className="btn"
                onClick={() => {
                  setSearch("");
                  setParams(new URLSearchParams(), { replace: true });
                }}
              >
                Clear filters
              </button>
            )}
          </div>
        )}
        <ErrorNote error={list.error} />
      </div>

      {data && data.total > 0 && (
        <footer className="pager">
          <span>
            {first}–{last} of {data.total} {data.total === 1 ? "task" : "tasks"}
            {selected.size > 0 && allOnPage && selected.size < data.total && (
              <button className="link-btn" onClick={() => selectAll.mutate()} disabled={selectAll.isPending}>
                Select all {Math.min(data.total, 200)} matching
              </button>
            )}
          </span>
          <span className="row">
            <button className="btn" disabled={page <= 1} onClick={() => setFilter("page", String(page - 1))}>
              Previous
            </button>
            <span className="muted">
              Page {page} of {pages}
            </span>
            <button className="btn" disabled={page >= pages} onClick={() => setFilter("page", String(page + 1))}>
              Next
            </button>
          </span>
        </footer>
      )}

      {selected.size > 0 && <BulkBar ids={[...selected]} onClear={() => setSelected(new Set())} />}
      {creating && <NewTaskDialog onClose={() => setCreating(false)} />}
    </div>
  );
}

// Each sort has a natural direction: soonest due first, most urgent first, newest first.
const isAscending = (sort: string, order: string) => (order ? order === "asc" : sort === "due");
const flipOrder = (sort: string, order: string) => (isAscending(sort, order) ? "desc" : "asc");

// Thin client for the Docket API. Every list is filtered and paged on the server;
// the browser only ever holds the page it is showing.

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

export type Role = "manager" | "member";
export type Status = "backlog" | "in_progress" | "in_review" | "done" | "blocked" ;

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
}

export interface ProjectRef {
  id: number;
  key: string;
  name: string;
  archived: boolean;
}

export interface Project extends ProjectRef {
  description: string;
  owner: User;
  archived_at: string | null;
  created_at: string;
  member_count: number;
  open_count: number;
  overdue_count: number;
}

export interface ProjectDetail extends Project {
  members: User[];
}

export interface TaskRow {
  id: number;
  key: string;
  title: string;
  project: ProjectRef;
  status: Status;
  blocked_from: Status | null;
  priority: number;
  due_date: string | null;
  overdue: boolean;
  assignees: User[];
  created_at: string;
  updated_at: string;
}

export interface TaskRef {
  id: number;
  key: string;
  title: string;
  status: Status;
}

export interface TaskEvent {
  id: number;
  kind: "created" | "changed" | "assigned" | "unassigned" | "blocker_added" | "blocker_removed" | "comment" | "deleted";
  field: string | null;
  old_value: string | null;
  new_value: string | null;
  body: string | null;
  actor: User;
  created_at: string;
}

export interface TaskDetail extends TaskRow {
  description: string;
  created_by: User;
  completed_at: string | null;
  blockers: TaskRef[];
  blocking: TaskRef[];
  moves: { to: Status; label: string }[];
  held_by: TaskRef[];
  can_edit: boolean;
  can_delete: boolean;
  events: TaskEvent[];
}

export interface TaskPage {
  items: TaskRow[];
  total: number;
  page: number;
  page_size: number;
}

export interface Dashboard {
  open: number;
  overdue: number;
  due_this_week: number;
  completed_this_week: number;
  by_status: { key: Status; label: string; count: number }[];
  by_assignee: { user: User | null; open: number; overdue: number }[];
  completions: { week_start: string; count: number }[];
}

export interface Alert {
  task: TaskRow;
  days_overdue: number;
  assigned_to_me: boolean;
}

export type BulkAction =
  | { type: "status"; to: Status }
  | { type: "assign"; user_id: number; mode: "add" | "remove" }
  | { type: "due_date"; due_date: string | null };

export interface BulkResult {
  succeeded: number;
  failed: number;
  results: { task_id: number; key: string | null; ok: boolean; error: string | null }[];
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const TOKEN_KEY = "docket.token";
export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  let res: Response;
  try {
    res = await fetch(API_URL + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the server. If it was asleep it may take a minute to wake up; try again shortly.");
  }
  if (res.status === 401 && token) onUnauthorized();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.detail ?? `Request failed (${res.status}).`);
  }
  return res;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request(path, init);
  return res.status === 204 ? (undefined as T) : res.json();
}

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

/** Task-list filters, exactly as they appear in the page URL and the API query string. */
export type TaskQuery = Record<string, string>;
const qs = (q: TaskQuery) => {
  const p = new URLSearchParams();
  Object.entries(q).forEach(([k, v]) => v !== "" && v != null && p.set(k, v));
  const s = p.toString();
  return s ? `?${s}` : "";
};

export const api = {
  login: (email: string, password: string) =>
    json<{ token: string; user: User }>("/api/auth/login", send("POST", { email, password })),
  me: () => json<User>("/api/auth/me"),
  users: () => json<User[]>("/api/users"),

  projects: (view: "active" | "archived" | "all" = "active") => json<Project[]>(`/api/projects?view=${view}`),
  project: (id: number) => json<ProjectDetail>(`/api/projects/${id}`),
  createProject: (body: { key: string; name: string; description: string; owner_id: number; member_ids: number[] }) =>
    json<ProjectDetail>("/api/projects", send("POST", body)),
  updateProject: (id: number, body: Partial<{ key: string; name: string; description: string; owner_id: number }>) =>
    json<ProjectDetail>(`/api/projects/${id}`, send("PATCH", body)),
  archiveProject: (id: number) => json<ProjectDetail>(`/api/projects/${id}/archive`, send("POST")),
  restoreProject: (id: number) => json<ProjectDetail>(`/api/projects/${id}/restore`, send("POST")),
  setMembers: (id: number, user_ids: number[]) =>
    json<ProjectDetail>(`/api/projects/${id}/members`, send("PUT", { user_ids })),

  tasks: (q: TaskQuery) => json<TaskPage>(`/api/tasks${qs(q)}`),
  taskIds: (q: TaskQuery) => json<number[]>(`/api/tasks/ids${qs(q)}`),
  task: (id: number) => json<TaskDetail>(`/api/tasks/${id}`),
  createTask: (body: {
    project_id: number;
    title: string;
    description: string;
    priority: number;
    due_date: string | null;
    assignee_ids: number[];
  }) => json<TaskDetail>("/api/tasks", send("POST", body)),
  updateTask: (
    id: number,
    body: Partial<{
      title: string;
      description: string;
      priority: number;
      due_date: string | null;
      assignee_ids: number[];
      blocker_ids: number[];
    }>,
  ) => json<TaskDetail>(`/api/tasks/${id}`, send("PATCH", body)),
  moveTask: (id: number, to: Status) => json<TaskDetail>(`/api/tasks/${id}/move`, send("POST", { to })),
  comment: (id: number, body: string) => json<TaskDetail>(`/api/tasks/${id}/comments`, send("POST", { body })),
  deleteTask: (id: number) => json<void>(`/api/tasks/${id}`, send("DELETE")),
  bulk: (task_ids: number[], action: BulkAction) => json<BulkResult>("/api/tasks/bulk", send("POST", { task_ids, action })),
  exportCsv: async (q: TaskQuery) => {
    const res = await request(`/api/tasks/export.csv${qs(q)}`);
    const name = /filename="(.+?)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "tasks.csv";
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    a.click();
    URL.revokeObjectURL(url);
  },

  dashboard: () => json<Dashboard>("/api/dashboard"),
  alerts: () => json<Alert[]>("/api/alerts"),
  alertCount: () => json<{ count: number }>("/api/alerts/count"),
  dismissAlert: (taskId: number) => json<void>(`/api/alerts/${taskId}/dismiss`, send("POST")),
};

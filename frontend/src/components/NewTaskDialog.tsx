import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { PRIORITY_LABEL } from "../format";
import { useOpenTask } from "../hooks";
import { Dialog, ErrorNote, PeoplePicker } from "./bits";

export default function NewTaskDialog({ projectId, onClose }: { projectId?: number; onClose: () => void }) {
  const qc = useQueryClient();
  const openTask = useOpenTask();
  const projects = useQuery({ queryKey: ["projects", "active"], queryFn: () => api.projects("active") });
  const [form, setForm] = useState({
    project_id: projectId ?? 0,
    title: "",
    description: "",
    priority: 1,
    due_date: "",
    assignee_ids: [] as number[],
  });
  const chosen = form.project_id || projects.data?.[0]?.id || 0;
  const project = useQuery({ queryKey: ["project", chosen], queryFn: () => api.project(chosen), enabled: !!chosen });

  const create = useMutation({
    mutationFn: () => api.createTask({ ...form, project_id: chosen, due_date: form.due_date || null }),
    onSuccess: (t) => {
      qc.invalidateQueries();
      onClose();
      openTask(t.id);
    },
  });

  return (
    <Dialog title="New task" onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        {!projectId && (
          <label className="field">
            <span>Project</span>
            <select
              value={chosen}
              onChange={(e) => setForm({ ...form, project_id: Number(e.target.value), assignee_ids: [] })}
            >
              {projects.data?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.key} {p.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="field">
          <span>Title</span>
          <input required autoFocus maxLength={200} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        </label>
        <label className="field">
          <span>Description</span>
          <textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <div className="form__pair">
          <label className="field">
            <span>Priority</span>
            <select value={form.priority} onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })}>
              {PRIORITY_LABEL.map((l, i) => (
                <option key={l} value={i}>
                  {l}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Due date</span>
            <input type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
          </label>
        </div>
        <div className="field">
          <span>Assign to</span>
          <PeoplePicker
            people={project.data?.members ?? []}
            selected={form.assignee_ids}
            onChange={(ids) => setForm({ ...form, assignee_ids: ids })}
          />
        </div>
        <ErrorNote error={create.error} />
        <div className="form__actions">
          <button type="button" className="btn btn--quiet" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--ink" disabled={create.isPending || !chosen}>
            Create task
          </button>
        </div>
      </form>
    </Dialog>
  );
}

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type ProjectDetail } from "../api";
import { Dialog, ErrorNote, PeoplePicker } from "./bits";

/** Create a project, or edit one when `project` is given. Managers only. */
export function ProjectDialog({ project, onClose }: { project?: ProjectDetail; onClose: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const users = useQuery({ queryKey: ["users"], queryFn: api.users });
  const [form, setForm] = useState({
    key: project?.key ?? "",
    name: project?.name ?? "",
    description: project?.description ?? "",
    owner_id: project?.owner.id ?? 0,
    member_ids: [] as number[],
  });
  const managers = users.data?.filter((u) => u.role === "manager") ?? [];
  const owner = form.owner_id || managers[0]?.id || 0;

  const save = useMutation({
    mutationFn: () =>
      project
        ? api.updateProject(project.id, { key: form.key, name: form.name, description: form.description, owner_id: owner })
        : api.createProject({ ...form, owner_id: owner }),
    onSuccess: (p) => {
      qc.invalidateQueries();
      onClose();
      if (!project) navigate(`/projects/${p.id}`);
    },
  });

  return (
    <Dialog title={project ? `Edit ${project.key}` : "New project"} onClose={onClose}>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="form__pair form__pair--key">
          <label className="field">
            <span>Key</span>
            <input
              required
              value={form.key}
              maxLength={10}
              placeholder="SHOP"
              onChange={(e) => setForm({ ...form, key: e.target.value.toUpperCase() })}
            />
          </label>
          <label className="field">
            <span>Name</span>
            <input required maxLength={120} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </label>
        </div>
        <p className="field__hint">The key prefixes every task in the project, like {form.key || "SHOP"}-12.</p>
        <label className="field">
          <span>Description</span>
          <textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <label className="field">
          <span>Owner</span>
          <select value={owner} onChange={(e) => setForm({ ...form, owner_id: Number(e.target.value) })}>
            {users.data?.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        </label>
        {!project && (
          <div className="field">
            <span>People on the project</span>
            <PeoplePicker
              people={users.data?.filter((u) => u.id !== owner) ?? []}
              selected={form.member_ids}
              onChange={(ids) => setForm({ ...form, member_ids: ids })}
            />
          </div>
        )}
        <ErrorNote error={save.error} />
        <div className="form__actions">
          <button type="button" className="btn btn--quiet" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--ink" disabled={save.isPending}>
            {project ? "Save project" : "Create project"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export function MembersDialog({ project, onClose }: { project: ProjectDetail; onClose: () => void }) {
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["users"], queryFn: api.users });
  const [ids, setIds] = useState(project.members.map((m) => m.id));
  const removed = project.members.filter((m) => !ids.includes(m.id));

  const save = useMutation({
    mutationFn: () => api.setMembers(project.id, ids),
    onSuccess: () => {
      qc.invalidateQueries();
      onClose();
    },
  });

  return (
    <Dialog title={`People on ${project.key}`} onClose={onClose}>
      <div className="form">
        <PeoplePicker people={users.data ?? []} selected={ids} onChange={setIds} locked={[project.owner.id]} />
        {removed.length > 0 && (
          <p className="notice">
            {removed.map((r) => r.name).join(", ")} will be unassigned from every {project.key} task they hold.
          </p>
        )}
        <ErrorNote error={save.error} />
        <div className="form__actions">
          <button className="btn btn--quiet" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--ink" onClick={() => save.mutate()} disabled={save.isPending}>
            Save people
          </button>
        </div>
      </div>
    </Dialog>
  );
}

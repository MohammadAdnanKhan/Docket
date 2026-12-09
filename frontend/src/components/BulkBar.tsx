import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type BulkAction, type BulkResult, type Status } from "../api";
import { STATUS_LABEL } from "../format";
import { Dialog, ErrorNote } from "./bits";

type Kind = "status" | "add" | "remove" | "due_date";

export default function BulkBar({ ids, onClear }: { ids: number[]; onClear: () => void }) {
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["users"], queryFn: api.users });
  const [kind, setKind] = useState<Kind>("status");
  const [status, setStatus] = useState<Status>("in_progress");
  const [userId, setUserId] = useState<number>(0);
  const [due, setDue] = useState("");
  const [result, setResult] = useState<BulkResult | null>(null);

  const action = (): BulkAction => {
    if (kind === "status") return { type: "status", to: status };
    if (kind === "due_date") return { type: "due_date", due_date: due || null };
    return { type: "assign", user_id: userId || users.data![0].id, mode: kind };
  };

  const apply = useMutation({
    mutationFn: () => api.bulk(ids, action()),
    onSuccess: (r) => {
      setResult(r);
      qc.invalidateQueries();
    },
  });

  return (
    <>
      <div className="bulkbar" role="region" aria-label="Change selected tasks">
        <span className="bulkbar__count">{ids.length} selected</span>
        <select value={kind} onChange={(e) => setKind(e.target.value as Kind)} aria-label="Change">
          <option value="status">Move to</option>
          <option value="add">Assign</option>
          <option value="remove">Unassign</option>
          <option value="due_date">Set due date</option>
        </select>
        {kind === "status" && (
          <select value={status} onChange={(e) => setStatus(e.target.value as Status)} aria-label="Status">
            {(Object.keys(STATUS_LABEL) as Status[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABEL[s]}
              </option>
            ))}
          </select>
        )}
        {(kind === "add" || kind === "remove") && (
          <select value={userId} onChange={(e) => setUserId(Number(e.target.value))} aria-label="Person">
            {users.data?.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        )}
        {kind === "due_date" && (
          <input type="date" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" />
        )}
        <button className="btn btn--saffron" onClick={() => apply.mutate()} disabled={apply.isPending}>
          {apply.isPending ? "Applying…" : `Apply to ${ids.length}`}
        </button>
        <button className="bulkbar__clear" onClick={onClear}>
          Clear
        </button>
        <ErrorNote error={apply.error} />
      </div>

      {result && (
        <Dialog
          title={result.failed ? `${result.succeeded} changed, ${result.failed} not changed` : `All ${result.succeeded} changed`}
          onClose={() => {
            setResult(null);
            if (!result.failed) onClear();
          }}
        >
          <ul className="results">
            {result.results.map((r) => (
              <li key={r.task_id} className={r.ok ? "is-ok" : "is-no"}>
                <span className="results__mark" aria-hidden>
                  {r.ok ? "✓" : "✕"}
                </span>
                <span className="key">{r.key ?? `#${r.task_id}`}</span>
                <span>{r.ok ? "Changed" : r.error}</span>
              </li>
            ))}
          </ul>
        </Dialog>
      )}
    </>
  );
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Alert } from "../api";
import { formatDay, plural } from "../format";
import { useOpenTask } from "../hooks";
import { AvatarStack, ErrorNote, StatusTag } from "../components/bits";

function AlertRow({ a }: { a: Alert }) {
  const qc = useQueryClient();
  const openTask = useOpenTask();
  const dismiss = useMutation({
    mutationFn: () => api.dismissAlert(a.task.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["alerts"] });
      qc.invalidateQueries({ queryKey: ["alertCount"] });
    },
  });
  return (
    <li className="alert">
      <span className="alert__late">
        <b>{a.days_overdue}</b>
        {a.days_overdue === 1 ? "day" : "days"} late
      </span>
      <button className="alert__main" onClick={() => openTask(a.task.id)}>
        <span className="alert__title">{a.task.title}</span>
        <span className="tasks__meta">
          <span className="key">{a.task.key}</span> {a.task.project.name}, was due {formatDay(a.task.due_date!)}
        </span>
      </button>
      <StatusTag status={a.task.status} />
      <AvatarStack users={a.task.assignees} />
      {a.assigned_to_me ? (
        <button className="btn" onClick={() => dismiss.mutate()} disabled={dismiss.isPending}>
          Dismiss
        </button>
      ) : (
        <span className="alert__spacer" />
      )}
      <ErrorNote error={dismiss.error} />
    </li>
  );
}

export default function Alerts() {
  const alerts = useQuery({ queryKey: ["alerts"], queryFn: api.alerts });
  const mine = alerts.data?.filter((a) => a.assigned_to_me) ?? [];
  const others = alerts.data?.filter((a) => !a.assigned_to_me) ?? [];

  return (
    <div className="page">
      <header className="page__head">
        <div>
          <h1>Alerts</h1>
          <p className="page__sub">
            Unfinished tasks past their due date. Dismissing hides an alert for you until its due date changes.
          </p>
        </div>
      </header>
      <ErrorNote error={alerts.error} />

      {alerts.data && alerts.data.length === 0 && (
        <div className="empty">
          <p>Nothing is overdue. Every open task is on schedule.</p>
        </div>
      )}

      {mine.length > 0 && (
        <section className="alert-group">
          <h2>Yours, {plural(mine.length, "task")}</h2>
          <ul>
            {mine.map((a) => (
              <AlertRow key={a.task.id} a={a} />
            ))}
          </ul>
        </section>
      )}
      {others.length > 0 && (
        <section className="alert-group">
          <h2>On your projects, {plural(others.length, "task")}</h2>
          <p className="panel__note">Only the people assigned can dismiss these.</p>
          <ul>
            {others.map((a) => (
              <AlertRow key={a.task.id} a={a} />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
